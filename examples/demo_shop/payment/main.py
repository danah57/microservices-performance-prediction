"""Mock payment endpoint. It never calls a real payment provider."""

import asyncio
import os
from typing import Annotated

from fastapi import Body

from examples.demo_shop.service_api import create_service_app, use_cpu

app = create_service_app("payment")


@app.post("/authorize", tags=["payment"])
async def authorize(payload: Annotated[dict[str, object], Body()]) -> dict[str, object]:
    use_cpu("PAYMENT_CPU_MS")
    delay_ms = max(0.0, float(os.getenv("PAYMENT_DELAY_MS", "25")))
    if delay_ms:
        await asyncio.sleep(delay_ms / 1000.0)
    return {
        "approved": True,
        "authorization_id": f"mock-{payload.get('order_id', 'demo')}",
        "mode": "mock-only",
    }
