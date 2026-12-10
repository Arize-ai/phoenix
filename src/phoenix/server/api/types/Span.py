import json
from asyncio import gather
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Iterable, Optional, cast

import numpy as np
import pandas as pd
import strawberry
from openinference.semconv.trace import SpanAttributes
from strawberry import ID, UNSET
from strawberry.relay import Connection, Node, NodeID
from strawberry.scalars import JSON
from strawberry.types import Info
from typing_extensions import Annotated, TypeAlias

import phoenix.trace.schemas as trace_schema
from phoenix.db import models
from phoenix.server.api.context import Context
from phoenix.server.api.helpers.dataset_helpers import (
    get_dataset_example_input,
    get_dataset_example_output,
)
from phoenix.server.api.input_types.AnnotationFilter import (
    AnnotationFilter,
    satisfies_filter,
)
from phoenix.server.api.input_types.SpanAnnotationSort import (
    SpanAnnotationColumn,
    SpanAnnotationSort,
)
from phoenix.server.api.types.AnnotationSummary import AnnotationSummary
from phoenix.server.api.types.CostBreakdown import CostBreakdown
from phoenix.server.api.types.DocumentAnnotation import DocumentAnnotation
from phoenix.server.api.types.DocumentRetrievalMetrics import DocumentRetrievalMetrics
from phoenix.server.api.types.ExampleRevisionInterface import ExampleRevision
from phoenix.server.api.types.MimeType import MimeType
from phoenix.server.api.types.pagination import ConnectionArgs, CursorString, connection_from_list
from phoenix.server.api.types.SortDir import SortDir
from phoenix.server.api.types.SpanAnnotation import SpanAnnotation
from phoenix.server.api.types.SpanCostDetailSummaryEntry import SpanCostDetailSummaryEntry
from phoenix.server.api.types.SpanCostSummary import SpanCostSummary
from phoenix.server.api.types.SpanIOValue import SpanIOValue, truncate_value
from phoenix.trace.attributes import get_attribute_value

from .TokenCountPromptDetails import TokenCountPromptDetails

if TYPE_CHECKING:
    from phoenix.server.api.types.Project import Project
    from phoenix.server.api.types.Trace import Trace


# Appended to the descriptions of the `cumulativeTokenCount*` fields. They are not marked
# deprecated yet because the app still reads them.
_CUMULATIVE_TOKEN_COUNT_CAVEAT = (
    " Counts LLM spans only, and counts an LLM span that wraps another LLM span twice. "
    "Prefer the tokens of `Trace.costSummary` for a whole trace and "
    "`Span.cumulativeCostDetailSummaryEntries` for a span's subtree."
)


@strawberry.enum
class SpanKind(Enum):
    """
    The type of work that a Span encapsulates.

    NB: this is actively under construction
    """

    chain = "CHAIN"
    tool = "TOOL"
    llm = "LLM"
    prompt = "PROMPT"
    retriever = "RETRIEVER"
    embedding = "EMBEDDING"
    agent = "AGENT"
    reranker = "RERANKER"
    evaluator = "EVALUATOR"
    guardrail = "GUARDRAIL"
    decision = "DECISION"
    unknown = "UNKNOWN"

    @classmethod
    def _missing_(cls, v: Any) -> Optional["SpanKind"]:
        if v and isinstance(v, str) and v.isascii() and not v.isupper():
            return cls(v.upper())
        return cls.unknown


@strawberry.type
class SpanContext:
    trace_id: ID
    span_id: ID


@strawberry.enum
class SpanStatusCode(Enum):
    OK = "OK"
    ERROR = "ERROR"
    UNSET = "UNSET"

    @classmethod
    def _missing_(cls, v: Any) -> Optional["SpanStatusCode"]:
        return None if v else cls.UNSET


@strawberry.type
class SpanEvent:
    name: str
    message: str
    timestamp: datetime
    attributes: JSON

    @staticmethod
    def from_dict(
        event: Mapping[str, Any],
    ) -> "SpanEvent":
        return SpanEvent(
            name=event["name"],
            message=cast(str, event["attributes"].get(trace_schema.EXCEPTION_MESSAGE) or ""),
            timestamp=datetime.fromisoformat(event["timestamp"]),
            attributes=cast(JSON, event["attributes"]),
        )


@strawberry.type
class SpanAsExampleRevision(ExampleRevision): ...


SpanRowId: TypeAlias = int


@strawberry.type
class Span(Node):
    id: NodeID[SpanRowId]
    db_record: strawberry.Private[Optional[models.Span]] = None

    def __post_init__(self) -> None:
        if self.db_record and self.id != self.db_record.id:
            raise ValueError("Span ID mismatch")

    @strawberry.field
    async def name(
        self,
        info: Info[Context, None],
    ) -> str:
        if self.db_record:
            return self.db_record.name
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.name),
        )
        return str(value)

    @strawberry.field
    async def status_code(
        self,
        info: Info[Context, None],
    ) -> SpanStatusCode:
        if self.db_record:
            value = self.db_record.status_code
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.status_code),
            )
        return SpanStatusCode(value)

    @strawberry.field
    async def status_message(
        self,
        info: Info[Context, None],
    ) -> str:
        if self.db_record:
            return self.db_record.status_message
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.status_message),
        )
        return str(value)

    @strawberry.field
    async def start_time(
        self,
        info: Info[Context, None],
    ) -> datetime:
        if self.db_record:
            return self.db_record.start_time
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.start_time),
        )
        return cast(datetime, value)

    @strawberry.field
    async def end_time(
        self,
        info: Info[Context, None],
    ) -> Optional[datetime]:
        if self.db_record:
            return self.db_record.end_time
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.end_time),
        )
        return cast(datetime, value)

    @strawberry.field
    async def latency_ms(
        self,
        info: Info[Context, None],
    ) -> Optional[float]:
        if self.db_record:
            return self.db_record.latency_ms
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.latency_ms),
        )
        return cast(float, value)

    @strawberry.field(
        description="the parent span ID. If null, it is a root span",
    )  # type: ignore
    async def parent_id(
        self,
        info: Info[Context, None],
    ) -> Optional[ID]:
        if self.db_record:
            value = self.db_record.parent_id
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.parent_id),
            )
        return None if value is None else ID(value)

    @strawberry.field
    async def span_kind(
        self,
        info: Info[Context, None],
    ) -> SpanKind:
        if self.db_record:
            value = self.db_record.span_kind
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.span_kind),
            )
        return SpanKind(value)

    @strawberry.field
    async def span_id(
        self,
        info: Info[Context, None],
    ) -> ID:
        if self.db_record:
            span_id = self.db_record.span_id
        else:
            span_id = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.span_id),
            )
        return ID(span_id)

    @strawberry.field
    async def trace(
        self,
        info: Info[Context, None],
    ) -> Annotated["Trace", strawberry.lazy(".Trace")]:
        if self.db_record:
            trace_rowid = self.db_record.trace_rowid
        else:
            trace_rowid = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.trace_rowid),
            )
        from phoenix.server.api.types.Trace import Trace

        return Trace(id=trace_rowid)

    @strawberry.field
    async def context(
        self,
        info: Info[Context, None],
    ) -> SpanContext:
        if self.db_record:
            trace_id = self.db_record.trace.trace_id
            span_id = self.db_record.span_id
        else:
            span_id, trace_id = await gather(
                info.context.data_loaders.span_fields.load(
                    (self.id, models.Span.span_id),
                ),
                info.context.data_loaders.span_fields.load(
                    (self.id, models.Trace.trace_id),
                ),
            )
        return SpanContext(trace_id=ID(trace_id), span_id=ID(span_id))

    @strawberry.field(
        description="Span attributes as a JSON string",
    )  # type: ignore
    async def attributes(
        self,
        info: Info[Context, None],
    ) -> str:
        if self.db_record:
            value = self.db_record.attributes
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.attributes),
            )
        return json.dumps(_hide_embedding_vectors(value), cls=_JSONEncoder)

    @strawberry.field(
        description="Metadata as a JSON string",
    )  # type: ignore
    async def metadata(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        if self.db_record:
            value = self.db_record.metadata_
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.metadata_),
            )
        return _convert_metadata_to_string(value)

    @strawberry.field(
        description='The "user.id" attribute of the span, identifying the end user '
        "of the traced application.",
    )  # type: ignore
    async def user_id(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        if self.db_record:
            value = self.db_record.user_id
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.user_id),
            )
        if value is None or isinstance(value, str):
            return value
        return json.dumps(value)

    @strawberry.field(
        description='The "llm.model_name" attribute of the span, identifying the model '
        "invoked. Typically populated on LLM spans.",
    )  # type: ignore
    async def model_name(
        self,
        info: Info[Context, None],
    ) -> Optional[str]:
        if self.db_record:
            value = self.db_record.llm_model_name
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.llm_model_name),
            )
        if value is None or isinstance(value, str):
            return value
        return json.dumps(value)

    @strawberry.field
    async def num_documents(
        self,
        info: Info[Context, None],
    ) -> Optional[int]:
        if self.db_record:
            return self.db_record.num_documents
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.num_documents),
        )
        return cast(int, value)

    async def _token_count(
        self,
        info: Info[Context, None],
        span_cost_attr: str,
        span_attr: str,
    ) -> Optional[int]:
        """
        The span's own token count: the value on its `span_costs` row when it has a row with
        that value, otherwise the `spans` column, which is all a span ingested before
        `span_costs` held token counts has. `SpanColumn` sorts by the same coalesced value.
        The row is read as it is, including for a span that wraps a span of its own kind.
        """
        span_cost = await info.context.data_loaders.span_cost_by_span.load(self.id)
        if span_cost is not None:
            tokens: Optional[float] = getattr(span_cost, span_cost_attr)
            if tokens is not None:
                return int(tokens)
        if self.db_record:
            return cast(Optional[int], getattr(self.db_record, span_attr))
        value = await info.context.data_loaders.span_fields.load(
            (self.id, getattr(models.Span, span_attr)),
        )
        return cast(Optional[int], value)

    @strawberry.field(
        description="Total token count for this span only (prompt plus completion). "
        "Populated on LLM, DECISION and EMBEDDING spans that report token counts."
    )  # type: ignore
    async def token_count_total(
        self,
        info: Info[Context, None],
    ) -> Optional[int]:
        return await self._token_count(info, "total_tokens", "llm_token_count_total")

    @strawberry.field(
        description="Prompt (input) token count for this span only. Populated on LLM, "
        "DECISION and EMBEDDING spans that report token counts."
    )  # type: ignore
    async def token_count_prompt(
        self,
        info: Info[Context, None],
    ) -> Optional[int]:
        return await self._token_count(info, "prompt_tokens", "llm_token_count_prompt")

    @strawberry.field(
        description="Completion (output) token count for this span only. Populated on LLM "
        "and DECISION spans that report token counts; null on EMBEDDING spans, which have "
        "no completion tokens."
    )  # type: ignore
    async def token_count_completion(
        self,
        info: Info[Context, None],
    ) -> Optional[int]:
        return await self._token_count(info, "completion_tokens", "llm_token_count_completion")

    @strawberry.field(
        description="Breakdown of this span's prompt tokens by kind (e.g., cache reads, "
        "cache writes, audio). These counts are a decomposition of `tokenCountPrompt`, "
        "not additive on top of it, and are typically used for cost analysis.",
    )  # type: ignore
    async def token_prompt_details(
        self,
        info: Info[Context, None],
    ) -> TokenCountPromptDetails:
        if self.db_record:
            attributes = self.db_record.attributes
        else:
            attributes = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.attributes),
            )

        cache_read: Optional[int] = None
        raw_cache_read = get_attribute_value(
            attributes=attributes,
            key=LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ,
        )
        if isinstance(raw_cache_read, int):
            cache_read = raw_cache_read

        cache_write: Optional[int] = None
        raw_cache_write = get_attribute_value(
            attributes=attributes,
            key=LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE,
        )
        if isinstance(raw_cache_write, int):
            cache_write = raw_cache_write

        audio: Optional[int] = None
        raw_audio = get_attribute_value(
            attributes=attributes,
            key=LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO,
        )
        if isinstance(raw_audio, int):
            audio = raw_audio

        return TokenCountPromptDetails(
            cache_read=cache_read,
            cache_write=cache_write,
            audio=audio,
        )

    @strawberry.field
    async def input(
        self,
        info: Info[Context, None],
    ) -> Optional[SpanIOValue]:
        if self.db_record:
            input_value = self.db_record.input_value
            if input_value is None or input_value == "":
                return None
            input_value = str(input_value)
            mime_type = self.db_record.input_mime_type
            return SpanIOValue(
                cached_value=input_value,
                mime_type=MimeType(mime_type),
            )
        mime_type, input_value_first_101_chars = await gather(
            info.context.data_loaders.span_fields.load(
                (self.id, models.Span.input_mime_type),
            ),
            info.context.data_loaders.span_fields.load(
                (self.id, models.Span.input_value_first_101_chars),
            ),
        )
        if not input_value_first_101_chars:
            return None
        return SpanIOValue(
            span_rowid=self.id,
            attr=models.Span.input_value,
            truncated_value=truncate_value(input_value_first_101_chars),
            mime_type=MimeType(mime_type),
        )

    @strawberry.field
    async def output(
        self,
        info: Info[Context, None],
    ) -> Optional[SpanIOValue]:
        if self.db_record:
            output_value = self.db_record.output_value
            if output_value is None or output_value == "":
                return None
            output_value = str(output_value)
            mime_type = self.db_record.output_mime_type
            return SpanIOValue(
                cached_value=output_value,
                mime_type=MimeType(mime_type),
            )
        mime_type, output_value_first_101_chars = await gather(
            info.context.data_loaders.span_fields.load(
                (self.id, models.Span.output_mime_type),
            ),
            info.context.data_loaders.span_fields.load(
                (self.id, models.Span.output_value_first_101_chars),
            ),
        )
        if not output_value_first_101_chars:
            return None
        return SpanIOValue(
            span_rowid=self.id,
            attr=models.Span.output_value,
            truncated_value=truncate_value(output_value_first_101_chars),
            mime_type=MimeType(mime_type),
        )

    @strawberry.field
    async def events(
        self,
        info: Info[Context, None],
    ) -> list[SpanEvent]:
        if self.db_record:
            return [SpanEvent.from_dict(event) for event in self.db_record.events]
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.events),
        )
        return [SpanEvent.from_dict(event) for event in value]

    @strawberry.field(
        description="Cumulative (prompt plus completion) token count from self "
        "and all descendant spans (children, grandchildren, etc.)."
        + _CUMULATIVE_TOKEN_COUNT_CAVEAT,
    )  # type: ignore
    async def cumulative_token_count_total(
        self,
        info: Info[Context, None],
    ) -> Optional[float]:
        if self.db_record:
            return float(self.db_record.cumulative_llm_token_count_total)
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.cumulative_llm_token_count_total),
        )
        return float(value) if value is not None else None

    @strawberry.field(
        description="Cumulative prompt token count from self and all descendant "
        "spans (children, grandchildren, etc.)." + _CUMULATIVE_TOKEN_COUNT_CAVEAT,
    )  # type: ignore
    async def cumulative_token_count_prompt(
        self,
        info: Info[Context, None],
    ) -> Optional[float]:
        if self.db_record:
            return float(self.db_record.cumulative_llm_token_count_prompt)
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.cumulative_llm_token_count_prompt),
        )
        return float(value) if value is not None else None

    @strawberry.field(
        description="Cumulative completion token count from self and all descendant "
        "spans (children, grandchildren, etc.)." + _CUMULATIVE_TOKEN_COUNT_CAVEAT,
    )  # type: ignore
    async def cumulative_token_count_completion(
        self,
        info: Info[Context, None],
    ) -> Optional[float]:
        if self.db_record:
            return float(self.db_record.cumulative_llm_token_count_completion)
        value = await info.context.data_loaders.span_fields.load(
            (self.id, models.Span.cumulative_llm_token_count_completion),
        )
        return float(value) if value is not None else None

    @strawberry.field(
        description="Propagated status code that percolates up error status codes from "
        "descendant spans (children, grandchildren, etc.)",
    )  # type: ignore
    async def propagated_status_code(
        self,
        info: Info[Context, None],
    ) -> SpanStatusCode:
        if self.db_record:
            value = self.db_record.cumulative_error_count
        else:
            value = await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.cumulative_error_count),
            )
        return SpanStatusCode.ERROR if value else SpanStatusCode.OK

    @strawberry.field(
        description=(
            "Annotations associated with the span. This encompasses both LLM and human annotations."
        )
    )  # type: ignore
    async def span_annotations(
        self,
        info: Info[Context, None],
        sort: Optional[SpanAnnotationSort] = UNSET,
        filter: Optional[AnnotationFilter] = None,
    ) -> list[SpanAnnotation]:
        span_id = self.id
        annotations = await info.context.data_loaders.span_annotations.load(span_id)
        sort_key = SpanAnnotationColumn.name.value
        sort_descending = False
        if filter:
            annotations = [
                annotation for annotation in annotations if satisfies_filter(annotation, filter)
            ]
        if sort:
            sort_key = sort.col.value
            sort_descending = sort.dir is SortDir.desc
        annotations.sort(
            key=lambda annotation: getattr(annotation, sort_key), reverse=sort_descending
        )
        return [
            SpanAnnotation(id=annotation.id, db_record=annotation) for annotation in annotations
        ]

    @strawberry.field(description=("Notes associated with the span."))  # type: ignore
    async def span_notes(
        self,
        info: Info[Context, None],
    ) -> list[SpanAnnotation]:
        span_id = self.id
        annotations = await info.context.data_loaders.span_annotations.load(span_id)
        annotations = [annotation for annotation in annotations if annotation.name == "note"]
        annotations.sort(key=lambda annotation: getattr(annotation, "created_at"), reverse=False)
        return [
            SpanAnnotation(id=annotation.id, db_record=annotation) for annotation in annotations
        ]

    @strawberry.field(description="Summarizes each annotation (by name) associated with the span")  # type: ignore
    async def span_annotation_summaries(
        self,
        info: Info[Context, None],
        filter: Optional[AnnotationFilter] = None,
    ) -> list[AnnotationSummary]:
        """
        Retrieves and summarizes annotations associated with this span.

        This method aggregates annotation data by name and label, calculating metrics
        such as count of occurrences and sum of scores. The results are organized
        into a structured format that can be easily converted to a DataFrame.

        Args:
            info: GraphQL context information
            filter: Optional filter to apply to annotations before processing

        Returns:
            A list of AnnotationSummary objects, each containing:
            - name: The name of the annotation
            - data: A list of dictionaries with label statistics
        """
        # Load all annotations for this span from the data loader
        annotations = await info.context.data_loaders.span_annotations.load(self.id)

        # Apply filter if provided to narrow down the annotations
        if filter:
            annotations = [
                annotation for annotation in annotations if satisfies_filter(annotation, filter)
            ]

        @dataclass
        class Metrics:
            record_count: int = 0
            label_count: int = 0
            score_sum: float = 0
            score_count: int = 0

        summaries: defaultdict[str, defaultdict[Optional[str], Metrics]] = defaultdict(
            lambda: defaultdict(Metrics)
        )
        for annotation in annotations:
            metrics = summaries[annotation.name][annotation.label]
            metrics.record_count += 1
            metrics.label_count += int(annotation.label is not None)
            metrics.score_sum += annotation.score or 0
            metrics.score_count += int(annotation.score is not None)

        # Summaries have no id, so clients cache them by position; a stable
        # order keeps fields from different queries on the same summary.
        result: list[AnnotationSummary] = []
        for name, label_metrics in sorted(summaries.items()):
            rows = [{"label": label, **asdict(metrics)} for label, metrics in label_metrics.items()]
            result.append(AnnotationSummary(name=name, df=pd.DataFrame(rows), simple_avg=True))
        return result

    @strawberry.field(
        description="Evaluations of the documents associated with the span, e.g. "
        "if the span is a RETRIEVER with a list of documents in its RETRIEVAL_DOCUMENTS "
        "attribute, an evaluation for each document may assess its relevance "
        "respect to the input query of the span. Note that RETRIEVAL_DOCUMENTS is "
        "a list, and each evaluation is identified by its document's (zero-based) "
        "index in that list."
    )  # type: ignore
    async def document_evaluations(
        self,
        info: Info[Context, None],
    ) -> list[DocumentAnnotation]:
        return [
            DocumentAnnotation(id=anno.id, db_record=anno)
            for anno in await info.context.data_loaders.document_evaluations.load(self.id)
        ]

    @strawberry.field(
        description="Retrieval metrics: NDCG@K, Precision@K, Reciprocal Rank, etc.",
    )  # type: ignore
    async def document_retrieval_metrics(
        self,
        info: Info[Context, None],
        evaluation_name: Optional[str] = UNSET,
    ) -> list[DocumentRetrievalMetrics]:
        num_documents = (
            self.db_record.num_documents
            if self.db_record
            else await info.context.data_loaders.span_fields.load(
                (self.id, models.Span.num_documents),
            )
        )
        if not num_documents:
            return []
        return await info.context.data_loaders.document_retrieval_metrics.load(
            (self.id, evaluation_name or None, num_documents),
        )

    @strawberry.field
    async def num_child_spans(self, info: Info[Context, None]) -> int:
        return await info.context.data_loaders.num_child_spans.load(self.id)

    @strawberry.field(
        description="All descendant spans (children, grandchildren, etc.)",
    )  # type: ignore
    async def descendants(
        self,
        info: Info[Context, None],
        max_depth: Annotated[
            Optional[int],
            strawberry.argument(
                description="Maximum depth of breadth first search. For example, "
                "maxDepth=1 searches for only the immediate child spans (if any); "
                "maxDepth=2 searches for the immediate child spans plus their children. "
                "maxDepth=0 (or None) means no limit."
            ),
        ] = 3,
        first: Optional[int] = 50,
        last: Optional[int] = UNSET,
        after: Optional[CursorString] = UNSET,
        before: Optional[CursorString] = UNSET,
    ) -> Connection["Span"]:
        args = ConnectionArgs(
            first=first,
            after=after if isinstance(after, CursorString) else None,
            last=last,
            before=before if isinstance(before, CursorString) else None,
        )
        span_rowids: Iterable[int] = await info.context.data_loaders.span_descendants.load(
            (self.id, max_depth or None),
        )
        data = [Span(id=span_rowid) for span_rowid in span_rowids]
        return connection_from_list(data=data, args=args)

    @strawberry.field(
        description="The span's attributes translated into an example revision for a dataset",
    )  # type: ignore
    async def as_example_revision(
        self,
        info: Info[Context, None],
    ) -> SpanAsExampleRevision:
        span = (
            self.db_record
            if self.db_record
            else await info.context.data_loaders.span_by_id.load(self.id)
        )

        # Fetch annotations associated with this span using the dataloader
        # which returns ORM objects directly
        span_annotations = await info.context.data_loaders.span_annotations.load(self.id)
        annotations: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for annotation in span_annotations:
            annotations[annotation.name].append(
                {
                    "label": annotation.label,
                    "score": annotation.score,
                    "explanation": annotation.explanation,
                    "metadata": annotation.metadata_,
                    "annotator_kind": annotation.annotator_kind,
                }
            )
        # Merge annotations into the metadata
        metadata = {
            "span_kind": span.span_kind,
            **({"annotations": annotations} if annotations else {}),
        }

        return SpanAsExampleRevision(
            input=JSON(get_dataset_example_input(span)),
            output=JSON(get_dataset_example_output(span)),
            metadata=JSON(metadata),
        )

    @strawberry.field(description="The project that this span belongs to.")  # type: ignore
    async def project(
        self,
        info: Info[Context, None],
    ) -> Annotated[
        "Project", strawberry.lazy("phoenix.server.api.types.Project")
    ]:  # use lazy types to avoid circular import: https://strawberry.rocks/docs/types/lazy
        from phoenix.server.api.types.Project import Project

        span_id = self.id
        project = await info.context.data_loaders.span_projects.load(span_id)
        return Project(id=project.id, db_record=project)

    @strawberry.field(description="Indicates if the span is contained in any dataset")  # type: ignore
    async def contained_in_dataset(
        self,
        info: Info[Context, None],
    ) -> bool:
        examples = await info.context.data_loaders.span_dataset_examples.load(self.id)
        return bool(examples)

    @strawberry.field
    async def cost_summary(self, info: Info[Context, None]) -> Optional[SpanCostSummary]:
        span_cost = await info.context.data_loaders.span_cost_by_span.load(self.id)
        if span_cost is None:
            return None
        return SpanCostSummary(
            prompt=CostBreakdown(
                tokens=span_cost.prompt_tokens,
                cost=span_cost.prompt_cost,
            ),
            completion=CostBreakdown(
                tokens=span_cost.completion_tokens,
                cost=span_cost.completion_cost,
            ),
            total=CostBreakdown(
                tokens=span_cost.total_tokens,
                cost=span_cost.total_cost,
            ),
        )

    @strawberry.field
    async def cost_detail_summary_entries(
        self, info: Info[Context, None]
    ) -> list[SpanCostDetailSummaryEntry]:
        loader = info.context.data_loaders.span_cost_detail_summary_entries_by_span
        entries = await loader.load(self.id)
        return [
            SpanCostDetailSummaryEntry(
                token_type=entry.token_type,
                is_prompt=entry.is_prompt,
                value=CostBreakdown(tokens=entry.value.tokens, cost=entry.value.cost),
            )
            for entry in entries
        ]

    @strawberry.field(
        description="Cost details aggregated from this span and all descendant spans",
    )  # type: ignore
    async def cumulative_cost_detail_summary_entries(
        self, info: Info[Context, None]
    ) -> list[SpanCostDetailSummaryEntry]:
        loader = info.context.data_loaders.span_cost_detail_summary_entries_by_span_cumulative
        entries = await loader.load(self.id)
        return [
            SpanCostDetailSummaryEntry(
                token_type=entry.token_type,
                is_prompt=entry.is_prompt,
                value=CostBreakdown(tokens=entry.value.tokens, cost=entry.value.cost),
            )
            for entry in entries
        ]


def _hide_embedding_vectors(attributes: Mapping[str, Any]) -> Mapping[str, Any]:
    if not (
        isinstance(em := attributes.get("embedding"), dict)
        and isinstance(embeddings := em.get("embeddings"), list)
        and embeddings
    ):
        return attributes
    embeddings = embeddings.copy()
    for i, embedding in enumerate(embeddings):
        if not (
            isinstance(embedding, dict)
            and isinstance(emb := embedding.get("embedding"), dict)
            and isinstance(vector := emb.get("vector"), list)
            and vector
        ):
            continue
        embeddings[i] = {
            **embedding,
            "embedding": {**emb, "vector": f"<{len(vector)} dimensional vector>"},
        }
    return {**attributes, "embedding": {**em, "embeddings": embeddings}}


class _JSONEncoder(json.JSONEncoder):
    def default(self, obj: Any) -> Any:
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, Enum):
            return obj.value
        if isinstance(obj, np.ndarray):
            return list(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        return super().default(obj)


def _convert_metadata_to_string(metadata: Any) -> Optional[str]:
    """
    Converts metadata to a string representation.
    """

    if metadata is None or isinstance(metadata, str):
        return metadata
    try:
        return json.dumps(metadata)
    except Exception:
        return str(metadata)


INPUT_MIME_TYPE = SpanAttributes.INPUT_MIME_TYPE
INPUT_VALUE = SpanAttributes.INPUT_VALUE
LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO = SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO
LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ = SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ
LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE = (
    SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_WRITE
)
METADATA = SpanAttributes.METADATA
OUTPUT_MIME_TYPE = SpanAttributes.OUTPUT_MIME_TYPE
OUTPUT_VALUE = SpanAttributes.OUTPUT_VALUE
RETRIEVAL_DOCUMENTS = SpanAttributes.RETRIEVAL_DOCUMENTS
