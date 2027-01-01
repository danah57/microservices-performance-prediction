from decimal import Decimal
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from examples.demo_shop.catalog import admin
from examples.demo_shop.catalog.images import MAX_BYTES, prepare_image
from examples.demo_shop.catalog.main import app
from scripts.setup_env import fill_secrets

PASSWORD = "test-only-password"
HEADERS = {"X-Admin-Request": "1"}
FORM = {"name": " Mug ", "category": "Carry", "description": "Holds tea", "price": "9.50"}


class FakePool:
    def __init__(self, rows) -> None:
        self.rows, self.calls = rows, []

    def acquire(self, timeout: float) -> "FakePool":
        return self

    async def __aenter__(self) -> "FakePool":
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None

    async def fetch(self, sql: str, *args: object) -> list:
        self.calls.append((sql, args))
        return self.rows


ROW = {
    "id": 9,
    "name": "Mug",
    "category": "Carry",
    "description": "Holds tea",
    "price": Decimal("9.50"),
    "currency": "USD",
    "image_version": "abc",
}


def png(size: tuple[int, int] = (30, 20)) -> bytes:
    output = BytesIO()
    Image.new("RGB", size, "red").save(output, "PNG")
    return output.getvalue()


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", PASSWORD)
    monkeypatch.setenv("ADMIN_SESSION_SECRET", "s" * 32)
    monkeypatch.setattr(admin, "COOKIE_PATH", "/admin")
    with TestClient(app, headers=HEADERS) as test_client:
        app.state.pool = FakePool([ROW])
        yield test_client


@pytest.fixture
def signed_in(client):
    assert client.post("/admin/login", json={"password": PASSWORD}).status_code == 204
    return client


def test_products_cannot_be_managed_without_signing_in(client) -> None:
    assert client.get("/admin/products").status_code == 401
    upload = {"image": ("mug.png", png())}
    assert client.post("/admin/products", data=FORM, files=upload).status_code == 401
    assert client.put("/admin/products/1", data=FORM).status_code == 401
    assert client.delete("/admin/products/1").status_code == 401
    assert app.state.pool.calls == []


@pytest.mark.parametrize("cookie", ["", "9999999999.", "9999999999.forged", "x.y", "1.2.3"])
def test_forged_sessions_are_rejected(client, cookie: str) -> None:
    client.cookies.set(admin.COOKIE, cookie)
    assert client.get("/admin/products").status_code == 401


def test_sessions_expire(signed_in, monkeypatch) -> None:
    assert signed_in.get("/admin/products").status_code == 200
    later = admin.time.time() + admin.SESSION_SECONDS + 1
    monkeypatch.setattr(admin.time, "time", lambda: later)
    assert signed_in.get("/admin/products").status_code == 401


def test_changing_the_password_ends_sessions(signed_in, monkeypatch) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "another-password")
    assert signed_in.get("/admin/products").status_code == 401


def test_wrong_password_is_rejected(client) -> None:
    assert client.post("/admin/login", json={"password": "wrong"}).status_code == 401


def test_admin_is_disabled_without_a_strong_password(client, monkeypatch) -> None:
    monkeypatch.setenv("ADMIN_PASSWORD", "")
    assert client.post("/admin/login", json={"password": ""}).status_code == 503


def test_requests_from_other_sites_are_blocked(signed_in) -> None:
    response = signed_in.delete("/admin/products/1", headers={"X-Admin-Request": ""})
    assert response.status_code == 403


def test_product_is_created_with_a_converted_image(signed_in) -> None:
    response = signed_in.post("/admin/products", data=FORM, files={"image": ("mug.png", png())})
    assert response.status_code == 201
    [(_, args)] = app.state.pool.calls
    assert args[:4] == ("Mug", "Carry", "Holds tea", Decimal("9.50"))
    assert Image.open(BytesIO(args[5])).format == "WEBP"


def test_product_can_be_updated_without_a_new_image(signed_in) -> None:
    assert signed_in.put("/admin/products/9", data=FORM).status_code == 200
    assert app.state.pool.calls[0][1][4:] == (None, None, 9)


@pytest.mark.parametrize("change", [{"name": "  "}, {"price": "0"}, {"price": "1.999"}])
def test_invalid_details_are_rejected(signed_in, change: dict[str, str]) -> None:
    upload = {"image": ("mug.png", png())}
    response = signed_in.post("/admin/products", data=FORM | change, files=upload)
    assert response.status_code == 422
    assert app.state.pool.calls == []


def test_a_file_that_is_not_an_image_is_rejected(signed_in) -> None:
    upload = {"image": ("photo.png", b"<svg onload='alert(1)'/>")}
    response = signed_in.post("/admin/products", data=FORM, files=upload)
    assert response.status_code == 422
    assert "JPEG" in response.json()["detail"]["message"]


def test_removing_an_unknown_product_returns_404(signed_in) -> None:
    app.state.pool = FakePool([])
    assert signed_in.delete("/admin/products/99").status_code == 404


def test_large_images_are_reduced() -> None:
    data, version = prepare_image(png((2400, 1200)))
    assert Image.open(BytesIO(data)).size == (1000, 500)
    assert len(version) == 16


def test_oversized_and_damaged_images_are_rejected() -> None:
    with pytest.raises(ValueError, match="5 MB"):
        prepare_image(b"x" * (MAX_BYTES + 1))
    with pytest.raises(ValueError, match="JPEG"):
        prepare_image(png((200, 200))[:60])


def test_setup_fills_only_empty_secrets() -> None:
    text = fill_secrets("A=1\nADMIN_PASSWORD=keep-this-one\nADMIN_SESSION_SECRET=\nB=2\n")
    assert "ADMIN_PASSWORD=keep-this-one\n" in text
    assert "ADMIN_SESSION_SECRET=\n" not in text
    assert text.startswith("A=1\n") and text.endswith("B=2\n")
