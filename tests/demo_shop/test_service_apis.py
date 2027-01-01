import httpx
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


def test_product_metrics_share_one_route_label() -> None:
    with TestClient(catalog_app) as client:
        client.get("/products/101")
        client.get("/products/102")
        client.get("/no-such-page")
        metrics = client.get("/metrics").text
    assert 'path="/products/{product_id}"' in metrics
    assert "/products/101" not in metrics
    assert 'path="unmatched"' in metrics


def _checkout_with(handler) -> httpx.Response:
    with TestClient(checkout_app) as client:
        checkout_app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
        return client.post("/checkout", json={"product_id": 1, "quantity": 2})


def test_checkout_calls_catalog_then_payment() -> None:
    paths = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/authorize":
            return httpx.Response(200, json={"approved": True})
        return httpx.Response(200, json={"price": 5})

    response = _checkout_with(handler)
    assert response.status_code == 200
    assert response.json()["status"] == "accepted"
    assert paths == ["/products/1", "/authorize"]


def test_checkout_reports_a_failed_dependency() -> None:
    assert _checkout_with(lambda request: httpx.Response(503)).status_code == 502
