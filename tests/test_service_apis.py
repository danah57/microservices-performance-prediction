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
