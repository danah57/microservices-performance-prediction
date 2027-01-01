"""Checkout orchestration endpoint for the demonstration shop."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from examples.demo_shop.service_api import create_service_app, use_cpu

CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:8001")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://localhost:8003")
TIMEOUT_SECONDS = float(os.getenv("PAYMENT_TIMEOUT_SECONDS", "2.0"))
MAX_CONNECTIONS = int(os.getenv("CHECKOUT_MAX_CONNECTIONS", "100"))


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Share one connection pool; creating a client per request is expensive."""
    limits = httpx.Limits(
        max_connections=MAX_CONNECTIONS, max_keepalive_connections=MAX_CONNECTIONS
    )
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, limits=limits) as client:
        app.state.client = client
        yield


app = create_service_app("checkout", lifespan=lifespan)


class CheckoutRequest(BaseModel):
    product_id: int = Field(default=1, ge=1)
    quantity: int = Field(default=1, ge=1, le=20)


@app.post("/checkout", tags=["checkout"])
async def checkout(payload: CheckoutRequest, request: Request) -> dict[str, object]:
    order_id = str(uuid4())
    client: httpx.AsyncClient = request.app.state.client
    use_cpu("CHECKOUT_CPU_MS")
    try:
        product_response = await client.get(f"{CATALOG_URL}/products/{payload.product_id}")
        product_response.raise_for_status()
        product = product_response.json()
        payment_response = await client.post(
            f"{PAYMENT_URL}/authorize",
            json={"order_id": order_id, "amount": product["price"] * payload.quantity},
        )
        payment_response.raise_for_status()
        payment = payment_response.json()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail={"message": "A downstream service failed", "error_type": type(exc).__name__},
        ) from exc

    return {
        "order_id": order_id,
        "status": "accepted" if payment.get("approved") else "payment_declined",
        "product": product,
        "quantity": payload.quantity,
        "payment": payment,
        "persistence": "not_implemented_in_scaffold",
    }
