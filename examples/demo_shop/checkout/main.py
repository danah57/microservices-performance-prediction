"""Checkout orchestration endpoint for the demonstration shop."""

import os
from uuid import uuid4

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, Field

from examples.demo_shop.service_api import create_service_app

app = create_service_app("checkout")
CATALOG_URL = os.getenv("CATALOG_URL", "http://localhost:8001")
PAYMENT_URL = os.getenv("PAYMENT_URL", "http://localhost:8003")
TIMEOUT_SECONDS = float(os.getenv("PAYMENT_TIMEOUT_SECONDS", "2.0"))


class CheckoutRequest(BaseModel):
    product_id: int = Field(default=1, ge=1)
    quantity: int = Field(default=1, ge=1, le=20)


@app.post("/checkout", tags=["checkout"])
async def checkout(payload: CheckoutRequest) -> dict[str, object]:
    order_id = str(uuid4())
    timeout = httpx.Timeout(TIMEOUT_SECONDS)
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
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
