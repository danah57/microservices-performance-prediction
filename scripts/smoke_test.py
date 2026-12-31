"""Local smoke test for the three service endpoints and end-to-end checkout path."""

import json
import sys
from urllib.error import URLError
from urllib.request import Request, urlopen


CHECKS = {
    "catalog health": ("http://localhost:8001/healthz", None),
    "payment health": ("http://localhost:8003/healthz", None),
    "checkout health": ("http://localhost:8002/healthz", None),
    "checkout flow": (
        "http://localhost:8002/checkout",
        {"product_id": 1, "quantity": 1},
    ),
}


def main() -> None:
    failures: list[str] = []
    for label, (url, payload) in CHECKS.items():
        try:
            data = json.dumps(payload).encode("utf-8") if payload is not None else None
            request = Request(url, data=data, headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=5) as response:
                body = response.read().decode("utf-8")
                print(f"PASS {label}: HTTP {response.status} {body[:160]}")
        except (URLError, TimeoutError, ValueError) as exc:
            failures.append(label)
            print(f"FAIL {label}: {exc}")
    if failures:
        print(f"\n{len(failures)} smoke check(s) failed: {', '.join(failures)}")
        sys.exit(1)
    print("\nAll smoke checks passed.")


if __name__ == "__main__":
    main()
