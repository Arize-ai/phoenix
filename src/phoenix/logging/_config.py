import atexit
import logging
import logging.config
import logging.handlers
import queue
from sys import stderr, stdout
from typing import Final

from typing_extensions import assert_never

from phoenix.config import LoggingMode
from phoenix.logging._filter import NonErrorFilter, ServerSpanCorrelationFilter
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


def setup_logging() -> None:
    """
    Routes all logs through stdout and stderr, as text or as JSON per the logging mode.
    """
    logging.getLogger("phoenix").setLevel(Settings.logging_level)
    logging.getLogger("sqlalchemy").setLevel(Settings.db_logging_level)
    engine_logger = logging.getLogger("sqlalchemy.engine.Engine")
    if not engine_logger.handlers:
        # SQLAlchemy echo installs a stdout handler when the engine logger has none.
        engine_logger.addHandler(logging.NullHandler())
    root_logger = logging.getLogger()
    root_logger.setLevel(Settings.logging_level)

    formatter: logging.Formatter
    logging_mode = Settings.logging_mode
    if logging_mode is LoggingMode.DEFAULT:
        formatter = PhoenixTextFormatter()
    elif logging_mode is LoggingMode.STRUCTURED:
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
    queue_handler = logging.handlers.QueueHandler(log_queue)
    queue_handler.addFilter(ServerSpanCorrelationFilter())
    root_logger.addHandler(queue_handler)
    queue_listener = logging.handlers.QueueListener(
        log_queue, stdout_handler, stderr_handler, respect_handler_level=True
    )
    queue_listener.start()
    atexit.register(queue_listener.stop)
    logging.getLogger("phoenix").info("Logging ready")
