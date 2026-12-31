"""Common health endpoints and Prometheus HTTP metrics for demo services."""

from time import perf_counter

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


def create_service_app(service_name: str) -> FastAPI:
    app = FastAPI(title=f"Demo {service_name.title()} Service", version="0.1.0")

    @app.middleware("http")
    async def observe_requests(request: Request, call_next):
        start = perf_counter()
        response = await call_next(request)
        duration = perf_counter() - start
        if request.url.path != "/metrics":
            REQUESTS.labels(
                service_name, request.method, request.url.path, str(response.status_code)
            ).inc()
            LATENCY.labels(service_name, request.method, request.url.path).observe(duration)
        return response

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok", "service": service_name}

    @app.get("/readyz", tags=["health"])
    async def readyz() -> dict[str, str]:
        # Extend this with dependency checks as integration work progresses.
        return {"status": "ready", "service": service_name}

    @app.get("/metrics", include_in_schema=False)
    async def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    return app
