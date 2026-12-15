import io
import json
import logging
from collections.abc import Callable, Iterator
from types import SimpleNamespace

import pytest
import uvicorn
from fastapi import FastAPI
from opentelemetry.sdk._logs import LoggerProvider
from opentelemetry.sdk._logs.export import InMemoryLogRecordExporter, SimpleLogRecordProcessor
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.trace import Span, format_span_id, format_trace_id
from sqlalchemy import create_engine

from phoenix.config import LoggingMode
from phoenix.logging import _config as logging_config
from phoenix.logging import setup_logging
from phoenix.server.telemetry import _OtelLoggingHandler, bind_server_span
from phoenix.settings import Settings
from phoenix.tracers import detached_otel_context


@pytest.fixture
def run_logging(monkeypatch: pytest.MonkeyPatch) -> Iterator[Callable[[Callable[[], None]], str]]:
    """Run ``setup_logging``, call the given function, and return what reached stdout."""
    root_logger = logging.getLogger()
    saved_handlers = list(root_logger.handlers)
    uvicorn_logger_names = ("uvicorn", "uvicorn.access", "uvicorn.asgi", "uvicorn.error")
    saved_levels = {
        name: logging.getLogger(name).level
        for name in ("", "phoenix", "sqlalchemy", *uvicorn_logger_names)
    }
    engine_logger = logging.getLogger("sqlalchemy.engine.Engine")
    monkeypatch.setattr(engine_logger, "handlers", list(engine_logger.handlers))
    stop_listeners: list[Callable[[], None]] = []
    monkeypatch.setattr(logging_config, "atexit", SimpleNamespace(register=stop_listeners.append))

    def run(log_records: Callable[[], None]) -> str:
        # Any uvicorn.Config built earlier in the process, such as ThreadServer's, applies
        # uvicorn's default dictConfig, which gives the uvicorn and uvicorn.access loggers
        # their own handlers, stops them from propagating and raises their levels.
        for name in uvicorn_logger_names:
            uvicorn_logger = logging.getLogger(name)
            monkeypatch.setattr(uvicorn_logger, "handlers", [])
            monkeypatch.setattr(uvicorn_logger, "propagate", True)
            monkeypatch.setattr(uvicorn_logger, "disabled", False)
            uvicorn_logger.setLevel(logging.NOTSET)
        captured_stdout = io.StringIO()
        monkeypatch.setattr(logging_config, "stdout", captured_stdout)
        setup_logging()
        log_records()
        for stop_listener in stop_listeners:
            stop_listener()
        return captured_stdout.getvalue()

    yield run

    root_logger.handlers[:] = saved_handlers
    for name, level in saved_levels.items():
        logging.getLogger(name).setLevel(level)


def _log_inside_and_outside_server_spans(
    *,
    server_provider: TracerProvider,
    other_provider: TracerProvider,
) -> Span:
    test_logger = logging.getLogger("phoenix.test_logging")
    test_logger.info("outside any span")
    with server_provider.get_tracer("fastapi").start_as_current_span("GET /test") as http_span:
        with bind_server_span(http_span, server_provider), detached_otel_context():
            with other_provider.get_tracer("openinference").start_as_current_span("agent"):
                test_logger.info("inside bound server span")
    with other_provider.get_tracer("openinference").start_as_current_span("agent"):
        test_logger.info("inside other tracing plane")
    with server_provider.get_tracer("daemon").start_as_current_span("job"):
        test_logger.info("inside unbound server span")
    return http_span


@pytest.mark.parametrize("logging_mode", list(LoggingMode))
def test_setup_logging_adds_server_span_ids_across_the_queue(
    logging_mode: LoggingMode,
    monkeypatch: pytest.MonkeyPatch,
    run_logging: Callable[[Callable[[], None]], str],
) -> None:
    monkeypatch.setattr(Settings, "logging_mode", logging_mode)
    monkeypatch.setattr(Settings, "logging_level", logging.INFO)
    server_provider, other_provider = TracerProvider(), TracerProvider()
    spans: list[Span] = []

    def log_records() -> None:
        spans.append(
            _log_inside_and_outside_server_spans(
                server_provider=server_provider, other_provider=other_provider
            )
        )

    output = run_logging(log_records)
    (http_span,) = spans

    ids_by_message: dict[str, tuple[str, str] | None] = {}
    for line in output.splitlines():
        match logging_mode:
            case LoggingMode.STRUCTURED:
                record = json.loads(line)
                trace_id, span_id = record.get("trace_id"), record.get("span_id")
                message = record["message"]
                ids_by_message[message] = (trace_id, span_id) if trace_id else None
            case LoggingMode.DEFAULT:
                prefix, _, message = line.partition(": ")
                if "[trace_id=" in prefix:
                    correlation = prefix.split("[", 1)[1].rstrip("]")
                    trace_part, span_part = correlation.split(" ")
                    ids_by_message[message] = (
                        trace_part.removeprefix("trace_id="),
                        span_part.removeprefix("span_id="),
                    )
                else:
                    ids_by_message[message] = None

    def expected_ids(span: Span) -> tuple[str, str]:
        span_context = span.get_span_context()
        return format_trace_id(span_context.trace_id), format_span_id(span_context.span_id)

    assert ids_by_message["outside any span"] is None
    assert ids_by_message["inside bound server span"] == expected_ids(http_span)
    assert ids_by_message["inside other tracing plane"] is None
    assert ids_by_message["inside unbound server span"] is None


@pytest.mark.parametrize("logging_mode", list(LoggingMode))
def test_setup_logging_routes_sql_echo_once(
    logging_mode: LoggingMode,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    run_logging: Callable[[Callable[[], None]], str],
) -> None:
    monkeypatch.setattr(Settings, "logging_mode", logging_mode)
    monkeypatch.setattr(Settings, "db_logging_level", logging.WARNING)
    monkeypatch.setattr(logging.getLogger("sqlalchemy.engine.Engine"), "handlers", [])

    def execute_statement() -> None:
        engine = create_engine("sqlite://", echo=True)
        try:
            with engine.connect() as connection:
                connection.exec_driver_sql("SELECT 1")
        finally:
            engine.dispose()

    output = run_logging(execute_statement)
    assert output.count("SELECT 1") == 1
    assert "SELECT 1" not in capsys.readouterr().out


@pytest.mark.parametrize(
    ("logging_mode", "show_library_info"),
    [(LoggingMode.DEFAULT, False), (LoggingMode.STRUCTURED, True)],
)
def test_setup_logging_controls_library_verbosity(
    logging_mode: LoggingMode,
    show_library_info: bool,
    monkeypatch: pytest.MonkeyPatch,
    run_logging: Callable[[Callable[[], None]], str],
) -> None:
    monkeypatch.setattr(Settings, "logging_mode", logging_mode)
    monkeypatch.setattr(Settings, "logging_level", logging.INFO)
    captured_stderr = io.StringIO()
    monkeypatch.setattr(logging_config, "stderr", captured_stderr)

    def log_records() -> None:
        library_logger = logging.getLogger("test_third_party")
        library_logger.info("library info")
        library_logger.warning("library warning")
        logging.getLogger("phoenix.test_logging").info("phoenix info")
        logging.getLogger("uvicorn.access").info("uvicorn info")

    output = run_logging(log_records)
    assert ("library info" in output) == show_library_info
    assert "library warning" in captured_stderr.getvalue()
    assert "phoenix info" in output
    assert "uvicorn info" in output


def test_run_logging_isolates_uvicorn_loggers_configured_by_uvicorn_config(
    monkeypatch: pytest.MonkeyPatch,
    run_logging: Callable[[Callable[[], None]], str],
) -> None:
    monkeypatch.setattr(Settings, "logging_mode", LoggingMode.DEFAULT)
    monkeypatch.setattr(Settings, "logging_level", logging.INFO)
    for name in ("uvicorn", "uvicorn.access", "uvicorn.error"):
        uvicorn_logger = logging.getLogger(name)
        monkeypatch.setattr(uvicorn_logger, "handlers", list(uvicorn_logger.handlers))
        monkeypatch.setattr(uvicorn_logger, "propagate", uvicorn_logger.propagate)
    # What tests/unit/session/test_root_path.py leaves in the process when it builds a ThreadServer.
    uvicorn.Config(app=FastAPI(), log_level=logging.ERROR)
    assert logging.getLogger("uvicorn.access").propagate is False

    output = run_logging(lambda: logging.getLogger("uvicorn.access").info("uvicorn info"))
    assert "uvicorn info" in output


def test_setup_logging_leaves_otlp_attributes_unchanged(
    monkeypatch: pytest.MonkeyPatch,
    run_logging: Callable[[Callable[[], None]], str],
) -> None:
    monkeypatch.setattr(Settings, "logging_mode", LoggingMode.STRUCTURED)
    monkeypatch.setattr(Settings, "logging_level", logging.INFO)
    tracer_provider = TracerProvider()
    logger_provider = LoggerProvider()
    exporter = InMemoryLogRecordExporter()  # type: ignore[no-untyped-call]
    logger_provider.add_log_record_processor(SimpleLogRecordProcessor(exporter))

    def log_record() -> None:
        handler = _OtelLoggingHandler(
            logger_provider=logger_provider, tracer_provider=tracer_provider
        )
        logging.getLogger().addHandler(handler)
        with tracer_provider.get_tracer(__name__).start_as_current_span("GET /test") as span:
            with bind_server_span(span, tracer_provider):
                logging.getLogger("phoenix.test_logging").info("correlated log")

    try:
        output = run_logging(log_record)
        terminal_record = json.loads(output.splitlines()[-1])
        (exported,) = exporter.get_finished_logs()
        record = exported.log_record
        assert record.trace_id is not None
        assert record.span_id is not None
        assert terminal_record["trace_id"] == format_trace_id(record.trace_id)
        assert terminal_record["span_id"] == format_span_id(record.span_id)
        assert record.attributes is not None
        assert "trace_id" not in record.attributes
        assert "span_id" not in record.attributes
    finally:
        logger_provider.shutdown()
        tracer_provider.shutdown()
