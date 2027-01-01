"""Checkout service: prices an order, takes a mock payment and saves the order."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from decimal import Decimal
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, field_validator

from examples.demo_shop.database import check_database, open_pool, query
from examples.demo_shop.service_api import create_service_app, use_cpu

CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:8001")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://localhost:8003")
TIMEOUT_SECONDS = float(os.getenv("PAYMENT_TIMEOUT_SECONDS", "2.0"))
MAX_CONNECTIONS = int(os.getenv("CHECKOUT_MAX_CONNECTIONS", "100"))


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Share the HTTP and database connections; creating them per request is expensive."""
    limits = httpx.Limits(
        max_connections=MAX_CONNECTIONS, max_keepalive_connections=MAX_CONNECTIONS
    )
    async with (
        open_pool() as pool,
        httpx.AsyncClient(timeout=TIMEOUT_SECONDS, limits=limits) as client,
    ):
        app.state.pool = pool
        app.state.client = client
        yield


app = create_service_app("checkout", lifespan=lifespan, readiness_check=check_database)


class CartItem(BaseModel):
    product_id: int = Field(ge=1, le=2_147_483_647)
    quantity: int = Field(ge=1, le=20)


class Customer(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    address: str = Field(min_length=1, max_length=200)
    city: str = Field(min_length=1, max_length=100)


class CheckoutRequest(BaseModel):
    items: list[CartItem] = Field(min_length=1, max_length=20)
    customer: Customer

    @field_validator("items")
    @classmethod
    def validate_unique_products(cls, items: list[CartItem]) -> list[CartItem]:
        if len({item.product_id for item in items}) != len(items):
            raise ValueError("Each product may appear only once; use quantity instead")
        return items


# One statement, so an order is never saved without its items.
SAVE_ORDER = """
WITH new_order AS (
    INSERT INTO orders (id, customer_name, email, address, city, total, currency, status)
    VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
)
INSERT INTO order_items (order_id, product_id, quantity, unit_price)
SELECT $1, * FROM unnest($9::integer[], $10::integer[], $11::numeric[])
"""


@app.post("/checkout", tags=["checkout"])
async def checkout(payload: CheckoutRequest, request: Request) -> dict[str, object]:
    """Place an order with one Catalog call, one Payment call and one database write."""
    order_id = uuid4()
    client: httpx.AsyncClient = request.app.state.client
    product_ids = [item.product_id for item in payload.items]
    use_cpu("CHECKOUT_CPU_MS")
    try:
        response = await client.get(f"{CATALOG_URL}/products", params={"ids": product_ids})
        response.raise_for_status()
        products = {product["product_id"]: product for product in response.json()}
        if set(product_ids) - set(products):
            raise HTTPException(
                status_code=404,
                detail={"message": "A product in your cart is no longer available"},
            )
        prices = [Decimal(str(products[product_id]["price"])) for product_id in product_ids]
        quantities = [item.quantity for item in payload.items]
        total = sum(
            (price * quantity for price, quantity in zip(prices, quantities, strict=True)),
            Decimal(0),
        )
        response = await client.post(
            f"{PAYMENT_URL}/authorize",
            json={"order_id": str(order_id), "amount": float(total)},
        )
        response.raise_for_status()
        payment = response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail={"message": "A downstream service failed", "error_type": type(exc).__name__},
        ) from exc

    status = "accepted" if payment.get("approved") else "payment_declined"
    customer = payload.customer
    currency = products[product_ids[0]]["currency"]
    await query(
        request.app.state.pool,
        SAVE_ORDER,
        order_id,
        customer.name,
        customer.email,
        customer.address,
        customer.city,
        total,
        currency,
        status,
        product_ids,
        quantities,
        prices,
    )
    return {
        "order_id": str(order_id),
        "status": status,
        "total": float(total),
        "currency": currency,
    }


@app.get("/orders/{order_id}", tags=["checkout"])
async def get_order(order_id: UUID, request: Request) -> dict[str, object]:
    """Return one order. There is no list, because orders contain personal details."""
    rows = await query(
        request.app.state.pool,
        "SELECT o.*, i.product_id, i.quantity, i.unit_price, p.name AS product_name "
        "FROM orders o JOIN order_items i ON i.order_id = o.id "
        "JOIN products p ON p.id = i.product_id WHERE o.id = $1 ORDER BY i.product_id",
        order_id,
    )
    if not rows:
        raise HTTPException(status_code=404, detail={"message": "Order not found"})
    order = rows[0]
    return {
        "order_id": str(order["id"]),
        "status": order["status"],
        "created_at": order["created_at"].isoformat(),
        "customer": {key: order[key] for key in ("email", "address", "city")}
        | {"name": order["customer_name"]},
        "items": [
            {
                "product_id": row["product_id"],
                "name": row["product_name"],
                "quantity": row["quantity"],
                "unit_price": float(row["unit_price"]),
            }
            for row in rows
        ],
        "total": float(order["total"]),
        "currency": order["currency"],
    }
