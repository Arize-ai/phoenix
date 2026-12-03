"""Evaluator result annotation naming, ORM conversion, and target result queries."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping, NamedTuple, Optional, Protocol, Sequence

from sqlalchemy import Select, func, select
from sqlalchemy.sql.selectable import Subquery

from phoenix.db import models
from phoenix.db.types.annotation_configs import OutputConfigType, as_output_configs
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.evaluators.runtime.base import (
    EvaluationResult,
    result_annotation_names,
)


class TimeWindow(Protocol):
    @property
    def start(self) -> Optional[datetime]: ...

    @property
    def end(self) -> Optional[datetime]: ...


def stored_output_configs(evaluator: Optional[models.Evaluator]) -> list[OutputConfigType]:
    """The output configs a stored evaluator declares; none for a deleted evaluator.

    Built-in evaluators store the registry's configs in their row on startup.
    """
    return list(as_output_configs(getattr(evaluator, "output_configs", None)))


class BindingResultAnnotation(NamedTuple):
    """One annotation an evaluator binding writes, with the output config that describes it."""

    name: str
    output_config: OutputConfigType


def dataset_binding_output_configs(
    *, record: models.DatasetEvaluators, evaluator: Optional[models.Evaluator]
) -> list[OutputConfigType]:
    """The binding's own output configs, or its evaluator's when it stores none."""
    if record.output_configs is not None:
        return list(record.output_configs)
    return stored_output_configs(evaluator)


def dataset_binding_result_annotations(
    *, record: models.DatasetEvaluators, evaluator: Optional[models.Evaluator]
) -> list[BindingResultAnnotation]:
    """The annotations a dataset evaluator binding writes, in output config order.

    The GraphQL and REST APIs both serve this list, so the naming rule lives here once.
    """
    output_configs = dataset_binding_output_configs(record=record, evaluator=evaluator)
    names = stored_annotation_names(
        binding_name=record.name.root, evaluator=evaluator, output_configs=output_configs
    )
    return [
        BindingResultAnnotation(name=name, output_config=output_config)
        for name, output_config in zip(names, output_configs)
    ]


def project_binding_result_annotations(
    *, record: models.ProjectEvaluator, evaluator: Optional[models.Evaluator]
) -> list[BindingResultAnnotation]:
    """The annotations a project evaluator binding writes, in output config order.

    A project binding stores no output configs, so they are always its evaluator's.
    """
    output_configs = stored_output_configs(evaluator)
    names = stored_annotation_names(
        binding_name=record.name.root, evaluator=evaluator, output_configs=output_configs
    )
    return [
        BindingResultAnnotation(name=name, output_config=output_config)
        for name, output_config in zip(names, output_configs)
    ]


def evaluation_result_to_model(
    result: EvaluationResult,
    *,
    experiment_run_id: Optional[int] = None,
) -> models.ExperimentRunAnnotation:
    return models.ExperimentRunAnnotation(
        experiment_run_id=experiment_run_id,
        name=result["name"],
        annotator_kind=result["annotator_kind"],
        label=result["label"],
        score=result["score"],
        explanation=result["explanation"],
        trace_id=result["trace_id"],
        error=result["error"],
        metadata_=result["metadata"],
        start_time=result["start_time"],
        end_time=result["end_time"],
    )


def stored_annotation_names(
    *,
    binding_name: str,
    evaluator: Optional[models.Evaluator],
    output_configs: Optional[Sequence[OutputConfigType]] = None,
) -> list[str]:
    """The annotation names a binding of a stored evaluator writes, in output config order.

    Args:
        binding_name: The name of the dataset or project evaluator binding.
        evaluator: The stored evaluator the binding runs.
        output_configs: The binding's own output configs, when it has any; the evaluator's
            are used otherwise.
    """
    return result_annotation_names(
        binding_name,
        stored_output_configs(evaluator) if output_configs is None else output_configs,
        qualify_single_output=isinstance(evaluator, models.DecisionEvaluator),
    )


def result_annotation(
    project_evaluator: models.ProjectEvaluator,
    evaluator: Optional[models.Evaluator],
    annotation_name: Optional[str] = None,
) -> tuple[str, Optional[OutputConfigType]]:
    """Resolve the annotation name and output config of the named result, or of the primary
    (first output config's) result when no name is given."""
    configs = stored_output_configs(evaluator)
    names = stored_annotation_names(
        binding_name=project_evaluator.name.root, evaluator=evaluator, output_configs=configs
    )
    if annotation_name is None:
        index = 0
    elif annotation_name in names:
        index = names.index(annotation_name)
    else:
        raise BadRequest(
            f"Evaluator {project_evaluator.name.root!r} writes no results under "
            f"{annotation_name!r}; expected one of {names!r}"
        )
    return names[index], configs[index] if configs else None


@dataclass(frozen=True)
class EvaluatorResultLevel:
    """How one evaluation target maps to its annotation and entity tables."""

    annotation: Any
    entity: Any
    entity_id: Any
    annotation_onclause: Any
    joins_trace: bool
    project_col: Any
    time_col: Any


EVALUATOR_RESULT_LEVELS: Mapping[str, EvaluatorResultLevel] = {
    "SPAN": EvaluatorResultLevel(
        annotation=models.SpanAnnotation,
        entity=models.Span,
        entity_id=models.SpanAnnotation.span_rowid,
        annotation_onclause=models.SpanAnnotation.span_rowid == models.Span.id,
        joins_trace=True,
        project_col=models.Trace.project_rowid,
        time_col=models.Trace.start_time,
    ),
    "TRACE": EvaluatorResultLevel(
        annotation=models.TraceAnnotation,
        entity=models.Trace,
        entity_id=models.TraceAnnotation.trace_rowid,
        annotation_onclause=models.TraceAnnotation.trace_rowid == models.Trace.id,
        joins_trace=False,
        project_col=models.Trace.project_rowid,
        time_col=models.Trace.start_time,
    ),
    "SESSION": EvaluatorResultLevel(
        annotation=models.ProjectSessionAnnotation,
        entity=models.ProjectSession,
        entity_id=models.ProjectSessionAnnotation.project_session_id,
        annotation_onclause=models.ProjectSessionAnnotation.project_session_id
        == models.ProjectSession.id,
        joins_trace=False,
        project_col=models.ProjectSession.project_id,
        time_col=models.ProjectSession.start_time,
    ),
}


def evaluator_annotation_rows(
    *columns: Any,
    project_rowid: int,
    evaluation_target: str,
    annotation_names: Sequence[str],
    time_range: TimeWindow,
) -> Select[Any]:
    """Select annotation rows within the evaluated project's target time range."""
    level = EVALUATOR_RESULT_LEVELS.get(evaluation_target)
    if level is None:
        raise BadRequest(f"Unsupported evaluation target: {evaluation_target}")
    if time_range.start is None:
        raise BadRequest("Start time is required")
    stmt = select(*columns).join_from(
        level.annotation, level.entity, onclause=level.annotation_onclause
    )
    if level.joins_trace:
        stmt = stmt.join_from(
            level.entity, models.Trace, onclause=models.Span.trace_rowid == models.Trace.id
        )
    stmt = (
        stmt.where(level.project_col == project_rowid)
        .where(level.annotation.name.in_(annotation_names))
        .where(time_range.start <= level.time_col)
    )
    if time_range.end:
        stmt = stmt.where(level.time_col < time_range.end)
    return stmt


def latest_evaluator_annotations(
    *,
    project_rowid: int,
    evaluation_target: str,
    annotation_names: Sequence[str],
    time_range: TimeWindow,
) -> Subquery:
    """Keep the most recently updated annotation per target and name across identifiers;
    `refused` reads the `metadata.decision.status` that `project_decision_response` writes."""
    level = EVALUATOR_RESULT_LEVELS.get(evaluation_target)
    if level is None:
        raise BadRequest(f"Unsupported evaluation target: {evaluation_target}")
    refused = level.annotation.metadata_[("decision", "status")].as_string() == "refused"
    row_number = (
        func.row_number()
        .over(
            partition_by=[level.entity_id, level.annotation.name],
            order_by=[level.annotation.updated_at.desc(), level.annotation.id.desc()],
        )
        .label("row_number")
    )
    annotated = evaluator_annotation_rows(
        level.entity_id.label("entity_id"),
        level.annotation.name.label("name"),
        level.annotation.label.label("label"),
        level.annotation.score.label("score"),
        refused.label("refused"),
        row_number,
        project_rowid=project_rowid,
        evaluation_target=evaluation_target,
        annotation_names=annotation_names,
        time_range=time_range,
    ).subquery("evaluator_annotations")
    return (
        select(
            annotated.c.entity_id,
            annotated.c.name,
            annotated.c.label,
            annotated.c.score,
            annotated.c.refused,
        )
        .where(annotated.c.row_number == 1)
        .subquery("latest_evaluator_annotations")
    )
