import logging

from opentelemetry.trace import format_span_id, format_trace_id

from phoenix.server.telemetry import get_server_span_context


class NonErrorFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno <= logging.INFO


class ServerSpanCorrelationFilter(logging.Filter):
    """Add the active server span's ``trace_id`` and ``span_id`` to each record.

    Must run in the thread that made the logging call: the span is not visible from
    a ``QueueListener`` thread.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        if (span_context := get_server_span_context()) is not None:
            record.trace_id = format_trace_id(span_context.trace_id)
            record.span_id = format_span_id(span_context.span_id)
        return True
