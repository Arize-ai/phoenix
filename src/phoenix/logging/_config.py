import atexit
import logging
import logging.config
import logging.handlers
import queue
from sys import stderr, stdout
from typing import Final

from opentelemetry.trace import format_span_id, format_trace_id
from typing_extensions import assert_never

from phoenix.config import LoggingMode
from phoenix.logging._filter import NonErrorFilter
from phoenix.server.telemetry import get_bound_server_span
from phoenix.settings import Settings

from ._formatter import PhoenixJSONFormatter, PhoenixTextFormatter

_JSON_FMT_KEYS: Final[dict[str, str]] = {
    "level": "levelname",
    "message": "message",
    "timestamp": "timestamp",
    "logger": "name",
    "module": "module",
    "function": "funcName",
    "line": "lineno",
    "thread_name": "threadName",
}

_UVICORN_LOGGERS: Final[tuple[str, ...]] = (
    "uvicorn",
    "uvicorn.access",
    "uvicorn.asgi",
    "uvicorn.error",
)


class _TerminalQueueHandler(logging.handlers.QueueHandler):
    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        # Capture the span in the caller's thread and enrich only the queued copy.
        queued_record: logging.LogRecord = super().prepare(record)
        if (binding := get_bound_server_span()) is not None:
            span, _ = binding
            span_context = span.get_span_context()
            queued_record.trace_id = format_trace_id(span_context.trace_id)
            queued_record.span_id = format_span_id(span_context.span_id)
        return queued_record


def setup_logging() -> None:
    """
    Routes all logs through stdout and stderr, as text or as JSON per the logging mode.
    """
    logging.getLogger("phoenix").setLevel(Settings.logging_level)
    for logger_name in _UVICORN_LOGGERS:
        uvicorn_logger = logging.getLogger(logger_name)
        uvicorn_logger.handlers = []
        uvicorn_logger.propagate = True
        uvicorn_logger.setLevel(
            Settings.logging_level if logger_name == "uvicorn" else logging.NOTSET
        )
    logging.getLogger("sqlalchemy").setLevel(Settings.db_logging_level)
    engine_logger = logging.getLogger("sqlalchemy.engine.Engine")
    if not engine_logger.handlers:
        # SQLAlchemy echo installs a stdout handler when the engine logger has none.
        engine_logger.addHandler(logging.NullHandler())
    root_logger = logging.getLogger()

    formatter: logging.Formatter
    logging_mode = Settings.logging_mode
    if logging_mode is LoggingMode.DEFAULT:
        root_logger.setLevel(logging.WARNING)
        formatter = PhoenixTextFormatter()
    elif logging_mode is LoggingMode.STRUCTURED:
        root_logger.setLevel(Settings.logging_level)
        formatter = PhoenixJSONFormatter(fmt_keys=_JSON_FMT_KEYS)
    else:
        assert_never(logging_mode)

    stdout_handler = logging.StreamHandler(stdout)
    stdout_handler.setFormatter(formatter)
    stdout_handler.addFilter(NonErrorFilter())

    stderr_handler = logging.StreamHandler(stderr)
    stderr_handler.setFormatter(formatter)
    stderr_handler.setLevel(logging.WARNING)

    log_queue = queue.Queue()  # type:ignore
    root_logger.addHandler(_TerminalQueueHandler(log_queue))
    queue_listener = logging.handlers.QueueListener(
        log_queue, stdout_handler, stderr_handler, respect_handler_level=True
    )
    queue_listener.start()
    atexit.register(queue_listener.stop)
    logging.getLogger("phoenix").info("Logging ready")
