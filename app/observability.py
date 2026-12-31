import json
import os
import time

from fastapi import FastAPI, Request, Response
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

REQUESTS = Counter("http_requests_total", "HTTP requests", ["method", "route", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP response time", ["method", "route"])
EVENTS = Counter("driverguard_events_total", "Events received, by result", ["result"])

if os.getenv("TRACING", "on").lower() != "off":  # FastAPI creates the spans, we print them as one-line JSON
    trace.set_tracer_provider(TracerProvider())  # service name: OTEL_SERVICE_NAME in the Dockerfile
    trace.get_tracer_provider().add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter(
        formatter=lambda span: span.to_json(indent=None) + "\n")))


def log_request(request: Request, status: int, duration: float, error: str | None) -> None:
    level = "ERROR" if status >= 500 else "WARNING" if status >= 400 else "INFO"
    trace_id = trace.format_trace_id(trace.get_current_span().get_span_context().trace_id)
    print(json.dumps({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "level": level,
                      "message": "request", "method": request.method, "path": request.url.path, "status": status,
                      "duration_ms": round(duration * 1000, 2), "trace_id": trace_id, "error": error}), flush=True)


def setup_observability(app: FastAPI) -> None:
    @app.middleware("http")
    async def observe(request: Request, call_next):
        start, status, error = time.perf_counter(), 500, None  # 500 stays if the route crashes
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        except Exception as exc:
            error = type(exc).__name__
            raise
        finally:
            duration = time.perf_counter() - start
            route = getattr(request.scope.get("route"), "path", "unmatched")
            REQUESTS.labels(request.method, route, status).inc()
            LATENCY.labels(request.method, route).observe(duration)
            log_request(request, status, duration, error)

    @app.get("/metrics", include_in_schema=False)
    def metrics() -> Response:
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)