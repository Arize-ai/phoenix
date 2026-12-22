"""Tests for OpenTelemetry context isolation in server-side evaluators."""

from __future__ import annotations

import asyncio
import logging

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from phoenix.db.types.annotation_configs import (
    CategoricalAnnotationValue,
    CategoricalOutputConfig,
    OptimizationDirection,
)
from phoenix.db.types.evaluators import InputMapping
from phoenix.server.evaluators.runtime._tracing import isolate_evaluator_tracer
from phoenix.server.evaluators.runtime.builtin import ContainsEvaluator


def _make_tracer() -> tuple[trace.Tracer, InMemorySpanExporter]:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider.get_tracer("test"), exporter


def _contains_output_config() -> CategoricalOutputConfig:
    return CategoricalOutputConfig(
        type="CATEGORICAL",
        name="contains",
        optimization_direction=OptimizationDirection.MAXIMIZE,
        values=[
            CategoricalAnnotationValue(label="true", score=1.0),
            CategoricalAnnotationValue(label="false", score=0.0),
        ],
    )


class TestEvaluatorTracingIsolation:
    @pytest.mark.asyncio
    async def test_builtin_evaluator_failure_log_keeps_server_trace_context(self) -> None:
        server_tracer, _ = _make_tracer()
        eval_tracer, eval_exporter = _make_tracer()

        seen_trace_ids: list[int] = []

        class _CaptureTraceIdHandler(logging.Handler):
            def emit(self, record: logging.LogRecord) -> None:
                if "Builtin evaluator 'contains' failed" in record.getMessage():
                    seen_trace_ids.append(trace.get_current_span().get_span_context().trace_id)

        logger = logging.getLogger("phoenix.server.evaluators.runtime.builtin")
        handler = _CaptureTraceIdHandler()
        logger.addHandler(handler)
        try:
            evaluator = ContainsEvaluator()
            with server_tracer.start_as_current_span("server.request") as request_span:
                server_trace_id = request_span.get_span_context().trace_id
                results = await evaluator.evaluate(
                    context={},
                    input_mapping=InputMapping(
                        path_mapping={"text": "missing", "words": "missing"},
                        literal_mapping={},
                    ),
                    name="contains",
                    output_configs=[_contains_output_config()],
                    tracer=eval_tracer,
                )
                assert trace.get_current_span().get_span_context().trace_id == server_trace_id
        finally:
            logger.removeHandler(handler)

        assert len(results) == 1
        assert results[0].get("error") is not None
        assert seen_trace_ids == [server_trace_id]

        eval_spans = eval_exporter.get_finished_spans()
        assert eval_spans
        eval_trace_ids = {span.context.trace_id for span in eval_spans}
        assert len(eval_trace_ids) == 1
        assert next(iter(eval_trace_ids)) != server_trace_id

    @pytest.mark.asyncio
    async def test_builtin_evaluator_child_spans_stay_parented_under_evaluator_root(self) -> None:
        server_tracer, _ = _make_tracer()
        eval_tracer, eval_exporter = _make_tracer()

        evaluator = ContainsEvaluator()
        with server_tracer.start_as_current_span("server.request") as request_span:
            server_trace_id = request_span.get_span_context().trace_id
            results = await evaluator.evaluate(
                context={"text": "hello world"},
                input_mapping=InputMapping(
                    path_mapping={"text": "text"},
                    literal_mapping={"words": "world"},
                ),
                name="contains",
                output_configs=[_contains_output_config()],
                tracer=eval_tracer,
            )
            assert trace.get_current_span().get_span_context().trace_id == server_trace_id

        assert len(results) == 1
        assert results[0].get("error") is None
        assert results[0].get("label") == "true"

        spans = eval_exporter.get_finished_spans()
        by_name = {span.name: span for span in spans}
        root = by_name["Evaluator: contains"]
        assert root.parent is None
        assert root.context.trace_id != server_trace_id

        for child_name in ("Input Mapping", "contains", "Parse Eval Result"):
            child = by_name[child_name]
            assert child.context.trace_id == root.context.trace_id
            assert child.parent is not None
            assert child.parent.span_id == root.context.span_id

    @pytest.mark.asyncio
    async def test_isolated_tracer_respects_exception_flags_and_concurrency(self) -> None:
        server_tracer, _ = _make_tracer()
        eval_tracer, eval_exporter = _make_tracer()

        isolated = isolate_evaluator_tracer(eval_tracer)

        with server_tracer.start_as_current_span("server.request") as request_span:
            server_trace_id = request_span.get_span_context().trace_id

            with pytest.raises(RuntimeError, match="masked"):
                with isolated.start_as_current_span(
                    "masked-span",
                    record_exception=False,
                    set_status_on_exception=False,
                ):
                    assert trace.get_current_span().get_span_context().trace_id == server_trace_id
                    raise RuntimeError("masked")

            async def _run_task(label: str) -> int:
                t = isolate_evaluator_tracer(eval_tracer)
                with t.start_as_current_span(f"root-{label}") as root:
                    await asyncio.sleep(0)
                    assert trace.get_current_span().get_span_context().trace_id == server_trace_id
                    with t.start_as_current_span(f"child-{label}"):
                        await asyncio.sleep(0)
                        assert (
                            trace.get_current_span().get_span_context().trace_id == server_trace_id
                        )
                    return root.get_span_context().trace_id

            tid_a, tid_b = await asyncio.gather(_run_task("a"), _run_task("b"))
            assert tid_a != tid_b
            assert tid_a != server_trace_id
            assert tid_b != server_trace_id

        spans = {span.name: span for span in eval_exporter.get_finished_spans()}
        masked = spans["masked-span"]
        assert not masked.events
        assert masked.status.status_code != StatusCode.ERROR

        assert spans["child-a"].parent is not None
        assert spans["child-a"].parent.span_id == spans["root-a"].context.span_id
        assert spans["child-b"].parent is not None
        assert spans["child-b"].parent.span_id == spans["root-b"].context.span_id
