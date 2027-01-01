"""Common health endpoints and Prometheus HTTP metrics for demo services."""

import os
from collections.abc import Awaitable, Callable
from time import perf_counter, thread_time

from fastapi import FastAPI, Request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from starlette.responses import Response

REQUESTS = Counter(
    "service_http_requests_total",
    "HTTP requests handled by a demo service.",
    ["service", "method", "path", "status"],
)
LATENCY = Histogram(
    "service_http_request_duration_seconds",
    "HTTP request duration in seconds.",
    ["service", "method", "path"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)


def use_cpu(variable: str) -> None:
    """Use the CPU time, in milliseconds, configured by an environment variable.

    This deliberately blocks the event loop, as real computation would, so the service can
    saturate. It counts CPU time rather than elapsed time, so container CPU limits slow it down.
    Windows measures CPU time in steps of about 16 ms; use the Linux containers to benchmark.
    """
    seconds = max(0.0, float(os.getenv(variable, "0"))) / 1000.0
    if seconds:
        end = thread_time() + seconds
        while thread_time() < end:
            pass


def _route_path(request: Request) -> str:
    """Return the route template, so /products/1 and /products/2 share one metric."""
    return getattr(request.scope.get("route"), "path", "unmatched")


def create_service_app(
    service_name: str,
    lifespan=None,
    readiness_check: Callable[[Request], Awaitable[None]] | None = None,
) -> FastAPI:
    app = FastAPI(
        title=f"Demo {service_name.title()} Service", version="0.1.0", lifespan=lifespan
    )

    @app.middleware("http")
    async def observe_requests(request: Request, call_next):
        start = perf_counter()
        status = 500  # Reported if the endpoint raises an unhandled exception.
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            if request.url.path != "/metrics":
                path = _route_path(request)
                duration = perf_counter() - start
                REQUESTS.labels(service_name, request.method, path, str(status)).inc()
                LATENCY.labels(service_name, request.method, path).observe(duration)

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "service": service_name}

    @app.get("/readyz", tags=["health"])
    async def readyz(request: Request) -> dict[str, str]:
        if readiness_check:
            await readiness_check(request)
        return {"status": "ready", "service": service_name}

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app
