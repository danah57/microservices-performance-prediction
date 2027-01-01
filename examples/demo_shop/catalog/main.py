"""Small catalog service used to exercise request load and service dependencies."""

import asyncio
import os

from examples.demo_shop.service_api import create_service_app, use_cpu

app = create_service_app("catalog")


@app.get("/products/{product_id}", tags=["catalog"])
async def get_product(product_id: int) -> dict[str, object]:
    use_cpu("CATALOG_CPU_MS")
    delay_ms = max(0.0, float(os.getenv("CATALOG_DELAY_MS", "0")))
    if delay_ms:
        await asyncio.sleep(delay_ms / 1000.0)
    return {
        "product_id": product_id,
        "name": f"Demo product {product_id}",
        "price": 19.99,
        "currency": "USD",
        "source": "synthetic-demo-data",
    }
