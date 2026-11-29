"""Bounded metrics and payload-free request telemetry."""

import json
import logging
import os
import re
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from uuid import uuid4

from opentelemetry import context as otel_context
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.types import ASGIApp, Message, Receive, Scope, Send

correlation: ContextVar[str] = ContextVar("correlation", default="")
request_context: ContextVar[otel_context.Context | None] = ContextVar(
    "request_context", default=None
)
propagator = TraceContextTextMapPropagator()
LOG = logging.getLogger("flagship")


class JsonLog(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "time": datetime.now(UTC).isoformat(),
                "level": record.levelname.lower(),
                "event": record.getMessage(),
                **getattr(record, "fields", {}),
            }
        )


class RedactedServerLog(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        fields = (
            {"error_type": record.exc_info[0].__name__}
            if record.exc_info and record.exc_info[0]
            else {}
        )
        LOG.log(record.levelno, "server_runtime_notice", extra={"fields": fields})


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLog())
    LOG.handlers[:] = [handler]
    LOG.propagate = False
    LOG.setLevel(logging.INFO)
    uvicorn = logging.getLogger("uvicorn.error")
    uvicorn.handlers[:] = [RedactedServerLog()]
    uvicorn.setLevel(logging.WARNING)
    uvicorn.propagate = False
    # SDK exception logs can contain input values. The app logs fixed event codes.
    for name in (
        "a2a",
        "mcp",
        "httpx",
        "httpx2",
        "httpcore",
        "httpcore2",
        "opentelemetry",
        "sse_starlette",
    ):
        sdk_logger = logging.getLogger(name)
        sdk_logger.handlers[:] = [logging.NullHandler()]
        sdk_logger.propagate = False
        sdk_logger.disabled = True


def trace_id() -> str:
    return format(trace.get_current_span().get_span_context().trace_id, "032x")


def outgoing_headers() -> dict[str, str]:
    headers = {"x-correlation-id": correlation.get()}
    propagator.inject(headers)
    return headers


class Telemetry:
    def __init__(self, service: str, exporter: SpanExporter | None = None) -> None:
        self.service = service
        self.provider = TracerProvider(resource=Resource.create({"service.name": service}))
        otlp_url = os.getenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
        if exporter is None and otlp_url:
            exporter = OTLPSpanExporter(endpoint=otlp_url, timeout=2)
        if exporter is not None:
            self.provider.add_span_processor(BatchSpanProcessor(exporter))
        self.tracer = self.provider.get_tracer("flagship")
        self.registry = CollectorRegistry()
        self.request = Histogram(
            "flagship_request_seconds", "Request duration", ["operation"], registry=self.registry
        )
        self.requests = Counter(
            "flagship_requests", "HTTP requests", ["operation", "result"], registry=self.registry
        )
        self.routing = Counter(
            "flagship_routing",
            "Requested skills by outcome",
            ["skill", "result"],
            registry=self.registry,
        )
        self.tool = Histogram(
            "flagship_tool_seconds",
            "MCP server tool duration",
            ["tool", "result"],
            registry=self.registry,
        )
        self.sqlite = Histogram(
            "flagship_sqlite_seconds",
            "SQLite execution time in worker",
            ["tool"],
            registry=self.registry,
        )
        self.retries = Counter(
            "flagship_retries", "Delegation retries", ["agent"], registry=self.registry
        )
        self.timeouts = Counter(
            "flagship_timeouts", "Timed-out operations", ["layer"], registry=self.registry
        )
        self.tokens = Counter(
            "flagship_model_tokens", "Model tokens by direction", ["kind"], registry=self.registry
        )

    def event(self, name: str, **fields: str | int | float) -> None:
        LOG.info(
            name,
            extra={
                "fields": {
                    "service": self.service,
                    "correlation_id": correlation.get(),
                    "trace_id": trace_id(),
                    **fields,
                }
            },
        )

    def failure(self, code: str, error: Exception | None = None) -> None:
        span = trace.get_current_span()
        span.set_status(trace.StatusCode.ERROR, code)
        span.set_attribute("error.type", type(error).__name__ if error else code)
        fields = {"error_type": type(error).__name__} if error else {}
        self.event(code, **fields)

    @contextmanager
    def span(
        self,
        name: str,
        attributes: Mapping[str, str] | None = None,
        *,
        parent: otel_context.Context | None = None,
    ) -> Iterator[trace.Span]:
        with self.tracer.start_as_current_span(
            name,
            context=parent,
            attributes=attributes,
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            yield span

    async def health(self, request: Request) -> Response:
        return JSONResponse({"status": "alive", "service": self.service})

    async def metrics(self, request: Request) -> Response:
        return Response(generate_latest(self.registry), media_type=CONTENT_TYPE_LATEST)

    def routes(self) -> list[Route]:
        return [Route("/healthz", self.health), Route("/metrics", self.metrics)]


class Observe:
    def __init__(self, app: ASGIApp, telemetry: Telemetry, operations: dict[str, str]) -> None:
        self.app = app
        self.telemetry = telemetry
        self.operations = operations

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        operation = self.operations.get(scope.get("path", ""))
        if scope["type"] != "http" or operation is None:
            await self.app(scope, receive, send)
            return
        incoming = Headers(scope=scope)
        supplied = incoming.get("x-correlation-id", "")
        trusted = scope.get("state", {}).get("harbor_trusted_link", False)
        request_id = (
            supplied if trusted and re.fullmatch(r"[0-9a-f]{32}", supplied) else uuid4().hex
        )
        pointer = correlation.set(request_id)
        supplied_context = propagator.extract(dict(incoming))
        external = trace.get_current_span(supplied_context).get_span_context()
        context = supplied_context if trusted else otel_context.Context()
        links = [trace.Link(external)] if external.is_valid and not trusted else []
        status_code = 500

        async def respond(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
                headers = MutableHeaders(scope=message)
                headers["x-correlation-id"] = request_id
                headers["x-trace-id"] = trace_id()
            await send(message)

        start = time.monotonic()
        try:
            with self.telemetry.tracer.start_as_current_span(
                operation,
                context=context,
                links=links,
                kind=trace.SpanKind.SERVER,
                record_exception=False,
                set_status_on_exception=False,
            ) as span:
                request_pointer = request_context.set(otel_context.get_current())
                try:
                    await self.app(scope, receive, respond)
                except Exception as error:
                    self.telemetry.failure("http_unexpected_error", error)
                    raise
                finally:
                    request_context.reset(request_pointer)
                    duration = time.monotonic() - start
                    self.telemetry.request.labels(operation).observe(duration)
                    self.telemetry.requests.labels(operation, str(status_code)).inc()
                    span.set_attribute("http.response.status_code", status_code)
                    if status_code >= 500:
                        span.set_status(trace.StatusCode.ERROR, "http_server_error")
                    self.telemetry.event(
                        "request",
                        operation=operation,
                        status=status_code,
                        duration_ms=round(duration * 1000, 2),
                    )
        finally:
            correlation.reset(pointer)
