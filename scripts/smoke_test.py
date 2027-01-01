"""Smoke test for the running demo shop, from the web page to the saved order."""

import json
import sys
from urllib.request import Request, urlopen

SHOP = "http://localhost:8080"
ORDER = {
    "items": [{"product_id": 1, "quantity": 2}, {"product_id": 5, "quantity": 1}],
    "customer": {
        "name": "Smoke Test",
        "email": "smoketest@example.com",
        "address": "1 Test Street",
        "city": "Cairo",
    },
}


def call(url: str, payload: dict[str, object] | None = None) -> str:
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    request = Request(url, data=data, headers={"Content-Type": "application/json"})
    with urlopen(request, timeout=5) as response:
        return response.read().decode("utf-8")


def check_products() -> None:
    assert json.loads(call(f"{SHOP}/api/products")), "no products returned"


def check_order_is_saved() -> None:
    order = json.loads(call(f"{SHOP}/api/checkout", ORDER))
    assert order["status"] == "accepted", f"order status was {order['status']}"
    saved = json.loads(call(f"{SHOP}/api/orders/{order['order_id']}"))
    assert len(saved["items"]) == 2, "the order items were not saved"
    assert saved["total"] == order["total"], "the saved total is different"


CHECKS = {
    "catalog health": lambda: call("http://localhost:8001/healthz"),
    "checkout health": lambda: call("http://localhost:8002/healthz"),
    "payment health": lambda: call("http://localhost:8003/healthz"),
    "shop page": lambda: call(SHOP),
    "products from the database": check_products,
    "order is placed and saved": check_order_is_saved,
}


def main() -> None:
    failures = 0
    for label, check in CHECKS.items():
        try:
            check()
            print(f"PASS {label}")
        except (OSError, ValueError, AssertionError) as exc:
            failures += 1
            print(f"FAIL {label}: {exc}")
    if failures:
        sys.exit(f"\n{failures} smoke check(s) failed.")
    print("\nAll smoke checks passed.")


if __name__ == "__main__":
    main()
