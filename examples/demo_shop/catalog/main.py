"""Catalog service: reads products from PostgreSQL."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Request, Response

from examples.demo_shop.catalog import admin
from examples.demo_shop.catalog.products import COLUMNS, ProductId, to_product
from examples.demo_shop.database import check_database, open_pool, query
from examples.demo_shop.service_api import create_service_app, use_cpu


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with open_pool() as pool:
        app.state.pool = pool
        yield


app = create_service_app("catalog", lifespan=lifespan, readiness_check=check_database)
app.include_router(admin.session_router)
app.include_router(admin.router)


async def _simulate_work() -> None:
    use_cpu("CATALOG_CPU_MS")
    delay_ms = max(0.0, float(os.getenv("CATALOG_DELAY_MS", "0")))
    if delay_ms:
        await asyncio.sleep(delay_ms / 1000.0)


@app.get("/products", tags=["catalog"])
async def list_products(
    request: Request, ids: Annotated[list[int] | None, Query(max_length=50)] = None
) -> list[dict[str, object]]:
    """Return all products, or only those requested with ?ids=1&ids=2."""
    await _simulate_work()
    rows = await query(
        request.app.state.pool,
        f"SELECT {COLUMNS} FROM products "
        "WHERE active AND ($1::bigint[] IS NULL OR id = ANY($1)) ORDER BY id",
        ids,
    )
    return [to_product(row) for row in rows]


@app.get("/products/{product_id}", tags=["catalog"])
async def get_product(product_id: ProductId, request: Request) -> dict[str, object]:
    await _simulate_work()
    rows = await query(
        request.app.state.pool,
        f"SELECT {COLUMNS} FROM products WHERE id = $1 AND active",
        product_id,
    )
    if not rows:
        raise HTTPException(status_code=404, detail={"message": "Product not found"})
    return to_product(rows[0])


@app.get("/products/{product_id}/image", tags=["catalog"])
async def get_product_image(product_id: ProductId, request: Request) -> Response:
    rows = await query(
        request.app.state.pool, "SELECT data FROM product_images WHERE product_id = $1", product_id
    )
    if not rows:
        raise HTTPException(status_code=404, detail={"message": "Image not found"})
    # The address includes the image version, so a cached copy never becomes outdated.
    return Response(
        rows[0]["data"],
        media_type="image/webp",
        headers={"Cache-Control": "public, max-age=31536000, immutable"},
    )
