"""Password-protected endpoints for managing products."""

import hmac
import os
import time
from decimal import Decimal
from typing import Annotated, NamedTuple

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, UploadFile
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, StringConstraints

from examples.demo_shop.catalog.images import MAX_BYTES, prepare_image
from examples.demo_shop.catalog.products import COLUMNS, ProductId, to_product
from examples.demo_shop.database import query

COOKIE = "shop_admin"
COOKIE_PATH = "/api/admin"
SESSION_SECONDS = 8 * 60 * 60


def _credentials() -> tuple[str, bytes]:
    """Return the password and signing key, refusing to run with missing or weak ones."""
    password = os.getenv("ADMIN_PASSWORD", "")
    secret = os.getenv("ADMIN_SESSION_SECRET", "")
    if len(password) < 12 or len(secret) < 32:
        raise HTTPException(
            status_code=503,
            detail={"message": "Admin is not set up. Run scripts/setup_env.py, then restart."},
        )
    # Including the password means that changing it signs everyone out.
    return password, f"{secret}{password}".encode()


def _sign(expires: str, key: bytes) -> str:
    return hmac.new(key, expires.encode(), "sha256").hexdigest()


def _check_header(request: Request) -> None:
    """Block requests forged by other sites, which cannot send a custom header."""
    if request.headers.get("X-Admin-Request") != "1":
        raise HTTPException(status_code=403, detail={"message": "Request not allowed"})


def require_admin(request: Request) -> None:
    _, key = _credentials()
    _check_header(request)
    expires, _, signature = request.cookies.get(COOKIE, "").partition(".")
    valid = hmac.compare_digest(signature.encode(), _sign(expires, key).encode())
    if not valid or int(expires) < time.time():
        raise HTTPException(status_code=401, detail={"message": "Please sign in"})


class Login(BaseModel):
    password: str


session_router = APIRouter(prefix="/admin", tags=["admin"])
router = APIRouter(prefix="/admin/products", tags=["admin"], dependencies=[Depends(require_admin)])


@session_router.post("/login", status_code=204)
async def login(payload: Login, request: Request, response: Response) -> None:
    password, key = _credentials()
    _check_header(request)
    if not hmac.compare_digest(payload.password.encode(), password.encode()):
        raise HTTPException(status_code=401, detail={"message": "Wrong password"})
    expires = str(int(time.time()) + SESSION_SECONDS)
    response.set_cookie(
        COOKIE,
        f"{expires}.{_sign(expires, key)}",
        max_age=SESSION_SECONDS,
        path=COOKIE_PATH,
        httponly=True,
        samesite="strict",
        # Set ADMIN_COOKIE_SECURE=true when the shop is served over HTTPS.
        secure=os.getenv("ADMIN_COOKIE_SECURE", "false").lower() == "true",
    )


@session_router.post("/logout", status_code=204)
async def logout(response: Response) -> None:
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


class ProductDetails(NamedTuple):
    name: str
    category: str
    description: str
    price: Decimal


def _text(max_length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


def product_details(
    name: Annotated[str, _text(100), Form()],
    category: Annotated[str, _text(40), Form()],
    description: Annotated[str, _text(1000), Form()],
    price: Annotated[Decimal, Form(gt=0, max_digits=8, decimal_places=2)],
) -> ProductDetails:
    return ProductDetails(name, category, description, price)


Details = Annotated[ProductDetails, Depends(product_details)]


async def _read_image(upload: UploadFile) -> tuple[bytes, str]:
    data = await upload.read(MAX_BYTES + 1)
    try:
        # Converting uses a lot of CPU, so keep it off the event loop.
        return await run_in_threadpool(prepare_image, data)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc)}) from exc


@router.get("")
async def list_products(request: Request) -> list[dict[str, object]]:
    rows = await query(
        request.app.state.pool, f"SELECT {COLUMNS} FROM products WHERE active ORDER BY id DESC"
    )
    return [to_product(row) for row in rows]


@router.post("", status_code=201)
async def create_product(
    details: Details, image: UploadFile, request: Request
) -> dict[str, object]:
    data, version = await _read_image(image)
    [row] = await query(
        request.app.state.pool,
        f"""
        WITH saved AS (
            INSERT INTO products (name, category, description, price, image_version)
            VALUES ($1, $2, $3, $4, $5) RETURNING {COLUMNS}
        ), stored AS (
            INSERT INTO product_images (product_id, data) SELECT id, $6 FROM saved
        )
        SELECT * FROM saved
        """,
        *details,
        version,
        data,
    )
    return to_product(row)


@router.put("/{product_id}")
async def update_product(
    product_id: ProductId, details: Details, request: Request, image: UploadFile | None = None
) -> dict[str, object]:
    """Update a product, keeping its current image unless a new one is sent."""
    data, version = await _read_image(image) if image else (None, None)
    rows = await query(
        request.app.state.pool,
        f"""
        WITH saved AS (
            UPDATE products
            SET name = $1, category = $2, description = $3, price = $4,
                image_version = COALESCE($5, image_version)
            WHERE id = $7 AND active RETURNING {COLUMNS}
        ), stored AS (
            INSERT INTO product_images (product_id, data)
            SELECT id, $6::bytea FROM saved WHERE $6::bytea IS NOT NULL
            ON CONFLICT (product_id) DO UPDATE SET data = EXCLUDED.data
        )
        SELECT * FROM saved
        """,
        *details,
        version,
        data,
        product_id,
    )
    if not rows:
        raise HTTPException(status_code=404, detail={"message": "Product not found"})
    return to_product(rows[0])


@router.delete("/{product_id}", status_code=204)
async def remove_product(product_id: ProductId, request: Request) -> None:
    """Hide a product from the shop. Past orders still show it."""
    rows = await query(
        request.app.state.pool,
        "UPDATE products SET active = false WHERE id = $1 AND active RETURNING id",
        product_id,
    )
    if not rows:
        raise HTTPException(status_code=404, detail={"message": "Product not found"})
