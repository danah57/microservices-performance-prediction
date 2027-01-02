"""Compare calls.yaml with what the Demo Shop code and configuration really do."""

import re
from collections.abc import Iterator
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import pytest
import yaml
from fastapi.testclient import TestClient
from PIL import Image

from digital_twin.ingestion.kubernetes import load_kubernetes_manifests
from digital_twin.twin.topology import build_topology, edges_without_calls, load_call_map
from examples.demo_shop.catalog import admin
from examples.demo_shop.catalog.main import app as catalog_app
from examples.demo_shop.checkout import main as checkout
from examples.demo_shop.payment.main import app as payment_app

ROOT = Path(__file__).resolve().parents[2]
DEMO = ROOT / "examples" / "demo_shop"
TOPOLOGY = build_topology("demo-shop", load_kubernetes_manifests(DEMO / "k8s"))
CALLS = load_call_map(DEMO / "calls.yaml", TOPOLOGY)
APPS = {"catalog": catalog_app, "checkout": checkout.app, "payment": payment_app}
HEALTH = {"/healthz", "/readyz"}

EDGES = {
    ("frontend", "catalog"),
    ("frontend", "checkout"),
    ("checkout", "catalog"),
    ("checkout", "payment"),
    ("checkout", "postgres"),
    ("catalog", "postgres"),
}


def operations(service: str) -> set[str]:
    """Every endpoint the service really has, apart from health checks."""
    return {
        f"{method.upper()} {path}"
        for path, methods in APPS[service].openapi()["paths"].items()
        if path not in HEALTH
        for method in methods
    }


def compose_services() -> dict:
    return yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))["services"]


def test_manifests_give_the_expected_graph() -> None:
    assert {(edge.source, edge.target) for edge in TOPOLOGY.edges} == EDGES
    assert set(TOPOLOGY.nodes) == {"frontend", "catalog", "checkout", "payment", "postgres"}
    assert edges_without_calls(TOPOLOGY, CALLS) == []


def test_docker_compose_has_the_same_graph() -> None:
    services, edges = compose_services(), set()
    for name in TOPOLOGY.nodes:
        for variable, value in services[name].get("environment", {}).items():
            host = value if variable == "DATABASE_HOST" else urlsplit(str(value)).hostname
            if host in TOPOLOGY.nodes:
                edges.add((name, host))
    assert edges == EDGES


def test_evidence_files_exist() -> None:
    assert all((DEMO / call.evidence).is_file() for call in CALLS.calls)


def proxied_calls() -> Iterator[tuple[str, str, str]]:
    """Apply the nginx rules to every endpoint the services have."""
    text = (DEMO / "frontend" / "nginx.conf.template").read_text(encoding="utf-8")
    rules = re.findall(r"location (=|~) (\S+) \{[^}]*?set \$upstream \$\{(\w+)\}", text)
    assert len(rules) == text.count("proxy_pass")
    environment = compose_services()["frontend"]["environment"]
    for service in APPS:
        for operation in operations(service):
            method, path = operation.split(" ")
            public = f"/api{path}"
            for kind, pattern, variable in rules:
                if public == pattern if kind == "=" else re.search(pattern, public):
                    target = urlsplit(environment[variable]).hostname
                    yield f"{method} {public}", target, operation
                    break


def test_frontend_calls_match_the_nginx_rules() -> None:
    listed = [call for call in CALLS.calls if call.source == "frontend"]
    actual = set(proxied_calls())
    assert {(c.source_operation, c.target, c.operation) for c in listed} == actual
    assert len(listed) == len(actual)
    # nginx passes a request on once and waits for the reply.
    assert {(c.protocol, c.mode, c.calls_per_request) for c in listed} == {
        ("http", "synchronous", 1)
    }


class Recorder:
    """Stands in for PostgreSQL and the other services, recording calls in order."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def acquire(self, timeout: float) -> "Recorder":
        return self

    async def __aenter__(self) -> "Recorder":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    async def fetch(self, sql: str, *args: object) -> list:
        self.calls.append(("postgres", sql))
        return [
            {
                "id": UUID(int=1), "product_id": 1, "name": "Mug", "category": "Carry",
                "description": "Holds tea", "price": 9.5, "unit_price": 9.5, "total": 9.5,
                "currency": "USD", "image_version": None, "data": b"image", "quantity": 1,
                "product_name": "Mug", "customer_name": "Mona", "email": "m@example.com",
                "address": "1 Nile St", "city": "Cairo", "status": "accepted",
                "created_at": datetime(2027, 1, 1, tzinfo=UTC),
            }
        ]

    def http(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((request.url.host, f"{request.method} {request.url.path}"))
        if request.url.host == "payment":
            return httpx.Response(200, json={"approved": True})
        return httpx.Response(200, json=[{"product_id": 1, "price": 9.5, "currency": "USD"}])


def _request_bodies() -> dict[str, dict]:
    image = BytesIO()
    Image.new("RGB", (30, 20), "red").save(image, "PNG")
    product = {
        "data": {"name": "Mug", "category": "Carry", "description": "Tea", "price": "9.50"},
        "files": {"image": ("mug.png", image.getvalue())},
    }
    customer = {"name": "Mona", "email": "m@example.com", "address": "1 Nile", "city": "Cairo"}
    return {
        "POST /checkout": {
            "json": {"items": [{"product_id": 1, "quantity": 1}], "customer": customer}
        },
        "POST /authorize": {"json": {"order_id": "1", "amount": 9.5}},
        "POST /admin/login": {"json": {"password": "test-only-password"}},
        "POST /admin/products": product,
        "PUT /admin/products/{product_id}": product,
    }


@pytest.mark.parametrize(
    ("service", "operation"),
    [(service, operation) for service in APPS for operation in sorted(operations(service))],
)
def test_each_endpoint_makes_exactly_the_listed_calls(service, operation, monkeypatch) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "test-only-password")
    monkeypatch.setenv("ADMIN_SESSION_SECRET", "s" * 32)
    monkeypatch.setattr(admin, "COOKIE_PATH", "/admin")
    monkeypatch.setattr(checkout, "CATALOG_URL", "http://catalog:8001")
    monkeypatch.setattr(checkout, "PAYMENT_URL", "http://payment:8003")
    method, path = operation.split(" ")
    path = path.format(product_id=1, order_id=UUID(int=1)) if "{" in path else path
    app, recorder = APPS[service], Recorder()
    with TestClient(app, headers={"X-Admin-Request": "1"}) as client:
        app.state.pool = recorder
        app.state.client = httpx.AsyncClient(transport=httpx.MockTransport(recorder.http))
        if path.startswith("/admin/products"):
            client.post("/admin/login", json={"password": "test-only-password"})
        response = client.request(method, path, **_request_bodies().get(operation, {}))
    assert response.is_success, response.text

    listed = CALLS.calls_from(service, operation)
    assert all(call.mode == "synchronous" for call in listed)
    expected = [call for call in listed for _ in range(call.calls_per_request)]
    assert [target for target, _ in recorder.calls] == [call.target for call in expected]
    for (_, actual), call in zip(recorder.calls, expected, strict=True):
        if call.protocol == "http":
            assert actual == call.operation
        else:
            verb, tables = call.operation.split(" ", 1)
            assert re.search(rf"\b{verb}\b", actual)
            used = re.findall(r"\b(?:FROM|JOIN|INTO|UPDATE) ((?:product|order)\w*)", actual)
            assert set(used) == set(tables.split(", "))


def test_every_listed_source_operation_exists() -> None:
    for call in CALLS.calls:
        if call.source != "frontend":
            assert call.source_operation in operations(call.source)
