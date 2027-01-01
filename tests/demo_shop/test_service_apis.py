from datetime import UTC, datetime
from decimal import Decimal
from uuid import UUID

import asyncpg
import httpx
import pytest
from fastapi.testclient import TestClient

from examples.demo_shop.catalog.main import app as catalog_app
from examples.demo_shop.checkout.main import app as checkout_app
from examples.demo_shop.payment.main import app as payment_app


def test_all_services_expose_health_and_metrics() -> None:
    for app, expected_service in [
        (catalog_app, "catalog"),
        (checkout_app, "checkout"),
        (payment_app, "payment"),
    ]:
        with TestClient(app) as client:
            health = client.get("/healthz")
            assert health.status_code == 200
            assert health.json()["service"] == expected_service
            metrics = client.get("/metrics")
            assert metrics.status_code == 200
            assert "service_http_requests_total" in metrics.text


PRODUCT = {
    "id": 1,
    "name": "Desk lamp",
    "category": "Home",
    "description": "USB powered",
    "price": Decimal("19.99"),
    "currency": "USD",
    "image_version": None,
}


class FakePool:
    """Stands in for asyncpg: records each statement and returns prepared rows."""

    def __init__(self, rows=(), error: Exception | None = None) -> None:
        self.rows, self.error, self.calls = list(rows), error, []

    def acquire(self, timeout: float) -> "FakePool":
        return self

    async def __aenter__(self) -> "FakePool":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    async def fetch(self, sql: str, *args: object) -> list:
        self.calls.append((sql, args))
        if self.error:
            raise self.error
        return self.rows


def _get(app, path: str, pool: FakePool) -> httpx.Response:
    with TestClient(app) as client:
        app.state.pool = pool
        return client.get(path)


def test_product_is_read_from_the_database() -> None:
    pool = FakePool([PRODUCT])
    response = _get(catalog_app, "/products/1", pool)
    assert response.status_code == 200
    assert response.json()["price"] == 19.99
    assert pool.calls[0][1] == (1,)


def test_missing_product_returns_404() -> None:
    assert _get(catalog_app, "/products/99", FakePool()).status_code == 404


@pytest.mark.parametrize("error", [OSError("refused"), asyncpg.PostgresError("failed")])
def test_database_problem_returns_503(error: Exception) -> None:
    assert _get(catalog_app, "/products", FakePool(error=error)).status_code == 503


def test_product_metrics_share_one_route_label() -> None:
    with TestClient(catalog_app) as client:
        catalog_app.state.pool = FakePool([PRODUCT])
        client.get("/products/101")
        client.get("/products/102")
        client.get("/no-such-page")
        metrics = client.get("/metrics").text
    assert 'path="/products/{product_id}"' in metrics
    assert "/products/101" not in metrics
    assert 'path="unmatched"' in metrics


def _order(*items: tuple[int, int], **customer: str) -> dict[str, object]:
    details = {"name": "Mona", "email": "mona@example.com", "address": "1 Nile St", "city": "Cairo"}
    return {
        "items": [{"product_id": product, "quantity": quantity} for product, quantity in items],
        "customer": details | customer,
    }


def _checkout_with(handler, pool: FakePool, order: dict[str, object]) -> httpx.Response:
    with TestClient(checkout_app) as client:
        checkout_app.state.pool = pool
        checkout_app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        return client.post("/checkout", json=order)


CATALOG = [
    {"product_id": 1, "price": 19.99, "currency": "USD"},
    {"product_id": 2, "price": 5.5, "currency": "USD"},
]


@pytest.mark.parametrize(
    ("approved", "status"), [(True, "accepted"), (False, "payment_declined")]
)
def test_checkout_calls_each_dependency_once_and_saves(approved: bool, status: str) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.raw_path.decode())
        if request.url.path == "/authorize":
            return httpx.Response(200, json={"approved": approved})
        return httpx.Response(200, json=CATALOG)

    pool = FakePool()
    response = _checkout_with(handler, pool, _order((2, 1), (1, 3)))
    assert response.status_code == 200
    assert response.json()["status"] == status
    assert response.json()["total"] == 65.47
    assert calls == ["/products?ids=2&ids=1", "/authorize"]
    [(_, args)] = pool.calls
    assert args[1:8] == (
        "Mona", "mona@example.com", "1 Nile St", "Cairo", Decimal("65.47"), "USD", status
    )
    assert args[8:] == ([2, 1], [1, 3], [Decimal("5.5"), Decimal("19.99")])


@pytest.mark.parametrize(
    ("response", "expected"),
    [(httpx.Response(503), 502), (httpx.Response(200, json=[]), 404)],
)
def test_failed_checkout_saves_nothing(response: httpx.Response, expected: int) -> None:
    pool = FakePool()
    assert _checkout_with(lambda request: response, pool, _order((1, 1))).status_code == expected
    assert pool.calls == []


@pytest.mark.parametrize(
    "order",
    [_order(), _order((1, 0)), _order((1, 1), (1, 2)), _order((1, 1), email="x"),
     _order((1, 1), name="  ")],
    ids=["empty cart", "zero quantity", "repeated product", "bad email", "blank name"],
)
def test_invalid_orders_are_rejected(order: dict[str, object]) -> None:
    pool = FakePool()
    response = _checkout_with(lambda request: httpx.Response(500), pool, order)
    assert response.status_code == 422
    assert pool.calls == []


def test_order_is_returned_with_its_items() -> None:
    order_id = UUID(int=1)
    row = {
        "id": order_id,
        "customer_name": "Mona",
        "email": "mona@example.com",
        "address": "1 Nile St",
        "city": "Cairo",
        "total": Decimal("39.98"),
        "currency": "USD",
        "status": "accepted",
        "created_at": datetime(2027, 1, 1, tzinfo=UTC),
        "product_id": 1,
        "product_name": "Desk lamp",
        "quantity": 2,
        "unit_price": Decimal("19.99"),
    }
    order = _get(checkout_app, f"/orders/{order_id}", FakePool([row])).json()
    assert order["customer"]["name"] == "Mona"
    assert order["items"][0] == {
        "product_id": 1, "name": "Desk lamp", "quantity": 2, "unit_price": 19.99
    }


def test_unknown_order_returns_404() -> None:
    assert _get(checkout_app, f"/orders/{UUID(int=2)}", FakePool()).status_code == 404


def test_readiness_depends_on_the_database() -> None:
    assert _get(catalog_app, "/readyz", FakePool()).status_code == 200
    assert _get(checkout_app, "/readyz", FakePool(error=OSError())).status_code == 503
