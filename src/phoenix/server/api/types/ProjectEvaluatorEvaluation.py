from datetime import datetime
from typing import Annotated, Optional, Union

import strawberry
from strawberry.relay import Node, NodeID
from strawberry.types import Info
from typing_extensions import assert_never

from phoenix.db import models
from phoenix.db.types.annotation_configs import as_output_configs
from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import NotFound
from phoenix.server.api.types.Annotation import Annotation
from phoenix.server.api.types.ProjectSession import ProjectSession
from phoenix.server.api.types.ProjectSessionAnnotation import ProjectSessionAnnotation
from phoenix.server.api.types.Span import Span
from phoenix.server.api.types.SpanAnnotation import SpanAnnotation
from phoenix.server.api.types.Trace import Trace
from phoenix.server.api.types.TraceAnnotation import TraceAnnotation
from phoenix.server.evaluators.results.evaluations import (
    TargetAnnotation,
    get_evaluated_target,
    get_latest_results,
)
from phoenix.server.evaluators.runtime.base import result_annotation_names
from phoenix.server.online_eval.tracing import EVALUATOR_TRACE_ID_METADATA_KEY

EvaluatedTarget = Annotated[
    Union[Span, Trace, ProjectSession],
    strawberry.union(
        "EvaluatedTarget", description="The span, trace, or session that an evaluation judged."
    ),
]


def to_gql_evaluated_target(
    *, evaluation_target: models.EvaluationTarget, target_rowid: int
) -> Union[Span, Trace, ProjectSession]:
    if evaluation_target == "SPAN":
        return Span(id=target_rowid)
    if evaluation_target == "TRACE":
        return Trace(id=target_rowid)
    if evaluation_target == "SESSION":
        return ProjectSession(id=target_rowid)
    assert_never(evaluation_target)


def to_gql_annotation(annotation: TargetAnnotation) -> Annotation:
    if isinstance(annotation, models.SpanAnnotation):
        return SpanAnnotation(id=annotation.id, db_record=annotation)
    if isinstance(annotation, models.TraceAnnotation):
        return TraceAnnotation(id=annotation.id, db_record=annotation)
    return ProjectSessionAnnotation(id=annotation.id, db_record=annotation)


def format_evaluation_node_id(*, project_evaluator_rowid: int, target_rowid: int) -> str:
    return f"{project_evaluator_rowid}_{target_rowid}"


def parse_evaluation_node_id(node_id: str) -> Optional[tuple[int, int]]:
    project_evaluator_rowid, _, target_rowid = node_id.partition("_")
    try:
        return int(project_evaluator_rowid), int(target_rowid)
    except ValueError:
        return None


async def get_project_evaluator_annotation_names(
    info: Info[Context, None], project_evaluator: models.ProjectEvaluator
) -> list[str]:
    """Get the annotation names a project evaluator writes its results under, in config order."""
    evaluator = (
        await info.context.data_loaders.evaluator_by_id.load(project_evaluator.evaluator_id)
        if project_evaluator.evaluator_id is not None
        else None
    )
    return result_annotation_names(
        project_evaluator.name.root,
        as_output_configs(getattr(evaluator, "output_configs", None)),
    )


@strawberry.type(
    description=(
        "One target that a project evaluator evaluated, with the latest result it wrote under "
        "each of its annotation names."
    )
)
class ProjectEvaluatorEvaluation(Node):
    id: NodeID[str]
    target: EvaluatedTarget = strawberry.field(description="The span, trace, or session judged.")
    start_time: datetime = strawberry.field(
        description=(
            "When the evaluated trace or session started. A span is placed by its trace's "
            "start time. Evaluations are ordered and filtered by this time."
        )
    )
    results: list[Annotation] = strawberry.field(
        description=(
            "The latest result an online evaluation wrote under each of the evaluator's "
            "annotation names, the primary result first. Annotations that people, the API, or "
            "SDKs wrote under the same names are left out."
        )
    )
    evaluator_trace_id: strawberry.Private[Optional[str]]
    evaluator_trace_project_rowid: strawberry.Private[int]

    @classmethod
    def from_results(
        cls,
        *,
        project_evaluator: models.ProjectEvaluator,
        target_rowid: int,
        start_time: datetime,
        results: list[TargetAnnotation],
    ) -> "ProjectEvaluatorEvaluation":
        evaluator_trace_id = next(
            (
                trace_id
                for result in results
                if isinstance(
                    trace_id := (result.metadata_ or {}).get(EVALUATOR_TRACE_ID_METADATA_KEY), str
                )
            ),
            None,
        )
        return cls(
            id=format_evaluation_node_id(
                project_evaluator_rowid=project_evaluator.id, target_rowid=target_rowid
            ),
            target=to_gql_evaluated_target(
                evaluation_target=project_evaluator.evaluation_target,
                target_rowid=target_rowid,
            ),
            start_time=start_time,
            results=[to_gql_annotation(result) for result in results],
            evaluator_trace_id=evaluator_trace_id,
            evaluator_trace_project_rowid=project_evaluator.trace_project_id,
        )

    @strawberry.field(
        description=(
            "The trace the evaluator wrote while it produced these results, in the evaluator's "
            "trace project. Null when tracing was off or the trace has been deleted."
        )
    )  # type: ignore[untyped-decorator]
    async def evaluator_trace(self, info: Info[Context, None]) -> Optional[Trace]:
        if self.evaluator_trace_id is None:
            return None
        trace = await info.context.data_loaders.trace_by_trace_ids.load(self.evaluator_trace_id)
        if trace is None or trace.project_rowid != self.evaluator_trace_project_rowid:
            return None
        return Trace(id=trace.id, db_record=trace)


async def load_project_evaluator_evaluation(
    info: Info[Context, None], node_id: str
) -> ProjectEvaluatorEvaluation:
    """Load the evaluation a node id names.

    Raises:
        NotFound: The id names no project evaluator, or no result of it on the target.
    """
    rowids = parse_evaluation_node_id(node_id)
    if rowids is None:
        raise NotFound(f"Unknown evaluation: {node_id}")
    project_evaluator_rowid, target_rowid = rowids
    project_evaluator = await info.context.data_loaders.project_evaluator_by_id.load(
        project_evaluator_rowid
    )
    if project_evaluator is None:
        raise NotFound(f"Unknown evaluation: {node_id}")
    annotation_names = await get_project_evaluator_annotation_names(info, project_evaluator)
    async with info.context.db.read() as session:
        target = await get_evaluated_target(
            session,
            project_rowid=project_evaluator.project_id,
            evaluation_target=project_evaluator.evaluation_target,
            annotation_names=annotation_names,
            target_rowid=target_rowid,
        )
        if target is None:
            raise NotFound(f"Unknown evaluation: {node_id}")
        results = await get_latest_results(
            session,
            evaluation_target=project_evaluator.evaluation_target,
            annotation_names=annotation_names,
            target_rowids=[target_rowid],
        )
    return ProjectEvaluatorEvaluation.from_results(
        project_evaluator=project_evaluator,
        target_rowid=target_rowid,
        start_time=target.start_time,
        results=results.get(target_rowid, []),
    )
