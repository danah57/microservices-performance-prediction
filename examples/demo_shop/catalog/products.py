"""How products are read from the database and shown to clients."""

from collections.abc import Mapping
from typing import Annotated, Any

from fastapi import Path

COLUMNS = "id, name, category, description, price, currency, image_version"
ProductId = Annotated[int, Path(ge=1, le=2_147_483_647)]


def to_product(row: Mapping[str, Any]) -> dict[str, object]:
    return {
        "product_id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "description": row["description"],
        "price": float(row["price"]),
        "currency": row["currency"],
        "image_version": row["image_version"],
    }
