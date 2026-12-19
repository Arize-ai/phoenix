from collections.abc import Mapping
from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Any, Optional

import strawberry
from strawberry.scalars import JSON
from strawberry.types import Info

from phoenix.server.api.context import Context
from phoenix.server.online_eval.tracing import EVALUATOR_TRACE_ID_METADATA_KEY

from .AnnotationSource import AnnotationSource
from .AnnotatorKind import AnnotatorKind

if TYPE_CHECKING:
    from .DecisionAnnotation import DecisionAnnotation
    from .Trace import Trace
    from .User import User

EVALUATOR_TRACE_FIELD_DESCRIPTION = (
    "The trace of the evaluator run that produced the annotation, when an evaluator "
    "recorded one and it still exists; null otherwise."
)


async def load_evaluator_trace(
    *,
    metadata: Any,
    info: Info[Context, None],
) -> Optional["Trace"]:
    """Load the evaluator trace named in an annotation's metadata.

    Args:
        metadata: The annotation's metadata.
        info: The GraphQL resolver info, for its trace data loader.

    Returns:
        The trace, or None when the metadata names no trace or the trace no longer exists.
    """
    if not isinstance(metadata, Mapping):
        return None
    trace_id = metadata.get(EVALUATOR_TRACE_ID_METADATA_KEY)
    if not isinstance(trace_id, str) or not trace_id:
        return None
    trace = await info.context.data_loaders.trace_by_trace_ids.load(trace_id)
    if trace is None:
        return None
    from .Trace import Trace

    return Trace(id=trace.id, db_record=trace)


@strawberry.interface
class AnnotationMetadataMixin:
    async def _metadata(self, info: Info[Context, None]) -> Any:
        raise NotImplementedError

    @strawberry.field(description="Metadata about the annotation.")  # type: ignore
    async def metadata(
        self,
        info: Info[Context, None],
    ) -> JSON:
        return JSON(await self._metadata(info))

    @strawberry.field(
        description=(
            "The decision judge's result, typed, when the metadata holds one in Phoenix's "
            "decision format; null otherwise."
        )
    )  # type: ignore
    async def decision(
        self,
        info: Info[Context, None],
    ) -> Optional[Annotated["DecisionAnnotation", strawberry.lazy(".DecisionAnnotation")]]:
        # Imported here: the decision clients import the chat clients, which import
        # the annotation types.
        from phoenix.server.api.types.DecisionAnnotation import (
            decision_annotation_from_metadata,
        )

        return decision_annotation_from_metadata(await self._metadata(info))


@strawberry.interface
class Annotation(AnnotationMetadataMixin):
    @strawberry.field(description="Name of the annotation, e.g. 'helpfulness' or 'relevance'.")  # type: ignore
    async def name(
        self,
        info: Info[Context, None],
    ) -> str:
        raise NotImplementedError

    @strawberry.field(description="The kind of annotator that produced the annotation.")  # type: ignore
    async def annotator_kind(
        self,
        info: Info[Context, None],
    ) -> AnnotatorKind:
        raise NotImplementedError

    @strawberry.field(
        description="Value of the annotation in the form of a string, e.g. 'helpful' or 'not helpful'. Note that the label is not necessarily binary."  # noqa: E501
    )  # type: ignore
    async def label(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        raise NotImplementedError

    @strawberry.field(description="Value of the annotation in the form of a numeric score.")  # type: ignore
    async def score(
        self,
        info: Info[Context, None],
    ) -> Optional[float]:
        raise NotImplementedError

    @strawberry.field(
        description="The annotator's explanation for the annotation result (i.e. score or label, or both) given to the subject."  # noqa: E501
    )  # type: ignore
    async def explanation(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        raise NotImplementedError

    @strawberry.field(description="The source of the annotation.")  # type: ignore
    async def source(
        self,
        info: Info[Context, None],
    ) -> AnnotationSource:
        raise NotImplementedError

    @strawberry.field(description="The identifier of the annotation.")  # type: ignore
    async def identifier(
        self,
        info: Info[Context, None],
    ) -> str:
        raise NotImplementedError

    @strawberry.field(description="The date and time the annotation was created.")  # type: ignore
    async def created_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        raise NotImplementedError

    @strawberry.field(description="The date and time the annotation was last updated.")  # type: ignore
    async def updated_at(
        self,
        info: Info[Context, None],
    ) -> datetime:
        raise NotImplementedError

    @strawberry.field(description="The user that produced the annotation.")  # type: ignore
    async def user(
        self,
        info: Info[Context, None],
    ) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        raise NotImplementedError
