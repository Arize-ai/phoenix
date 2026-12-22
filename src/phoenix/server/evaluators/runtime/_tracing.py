"""OpenTelemetry context isolation for server-side evaluator tracing."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Optional

from opentelemetry.context import Context
from opentelemetry.trace import (
    Link,
    NoOpTracer,
    Span,
    SpanKind,
    Status,
    StatusCode,
    Tracer,
    set_span_in_context,
)
from opentelemetry.util.types import Attributes


class _IsolatedTracer(Tracer):
    """Tracer wrapper that tracks evaluator spans in a private ContextVar.

    Evaluator spans stay parented to each other under an isolated root trace
    without attaching to OpenTelemetry's global ambient context, so Phoenix
    server code running alongside an evaluator keeps its own request span.
    """

    def __init__(self, tracer: Tracer) -> None:
        self._tracer = tracer
        self._context: ContextVar[Context] = ContextVar(
            f"phoenix_evaluator_otel_context_{id(self)}", default=Context()
        )

    def start_span(
        self,
        name: str,
        context: Optional[Context] = None,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Attributes = None,
        links: Optional[Sequence[Link]] = None,
        start_time: Optional[int] = None,
        record_exception: bool = True,
        set_status_on_exception: bool = True,
    ) -> Span:
        parent_ctx = self._context.get() if context is None else context
        return self._tracer.start_span(
            name,
            context=parent_ctx,
            kind=kind,
            attributes=attributes,
            links=links,
            start_time=start_time,
            record_exception=record_exception,
            set_status_on_exception=set_status_on_exception,
        )

    @contextmanager
    def start_as_current_span(
        self,
        name: str,
        context: Optional[Context] = None,
        kind: SpanKind = SpanKind.INTERNAL,
        attributes: Attributes = None,
        links: Optional[Sequence[Link]] = None,
        start_time: Optional[int] = None,
        record_exception: bool = True,
        set_status_on_exception: bool = True,
        end_on_exit: bool = True,
    ) -> Iterator[Span]:
        parent_ctx = self._context.get() if context is None else context
        span = self._tracer.start_span(
            name,
            context=parent_ctx,
            kind=kind,
            attributes=attributes,
            links=links,
            start_time=start_time,
            record_exception=record_exception,
            set_status_on_exception=set_status_on_exception,
        )
        token = self._context.set(set_span_in_context(span, parent_ctx))
        try:
            yield span
        except BaseException as exc:
            if record_exception and span.is_recording():
                span.record_exception(exc)
            if set_status_on_exception and span.is_recording():
                span.set_status(Status(StatusCode.ERROR, f"{type(exc).__name__}: {exc}"))
            raise
        finally:
            self._context.reset(token)
            if end_on_exit:
                span.end()


def isolate_evaluator_tracer(tracer: Optional[Tracer]) -> Tracer:
    """Return an isolated tracer for evaluator spans, or a NoOpTracer when tracing is off."""
    if tracer is None or isinstance(tracer, NoOpTracer):
        return NoOpTracer()
    inner: Any = tracer._tracer if isinstance(tracer, _IsolatedTracer) else tracer
    return _IsolatedTracer(inner)
