from datetime import datetime
from typing import (
    TYPE_CHECKING,
    Any,
    Iterable,
    Literal,
    Optional,
    Sequence,
    Union,
    cast,
    overload,
)

import httpx

from phoenix.client.__generated__ import v1
from phoenix.client._constants._server_requirements import (
    GET_TRACES_FILTER_EXPRESSION,
    GET_TRACES_FILTERS,
    LIST_PROJECT_TRACES,
)
from phoenix.client.utils._annotation_helpers import (
    _chunk_trace_annotations_dataframe,  # pyright: ignore[reportPrivateUsage]
    _create_trace_annotation,  # pyright: ignore[reportPrivateUsage]
    _validate_trace_annotations_dataframe,  # pyright: ignore[reportPrivateUsage]
)
from phoenix.client.utils._server_requirements import AsyncServerVersionGuard, ServerVersionGuard
from phoenix.client.utils.normalize_datetime import normalize_datetime

if TYPE_CHECKING:
    import pandas as pd

__all__ = [
    "InsertedTraceAnnotation",
    "TraceAnnotationData",
    "Traces",
    "AsyncTraces",
]


DEFAULT_TIMEOUT_IN_SECONDS = 5

# Re-export generated types
InsertedTraceAnnotation = v1.InsertedTraceAnnotation
TraceAnnotationData = v1.TraceAnnotationData
AnnotateTracesRequestBody = v1.AnnotateTracesRequestBody
AnnotateTracesResponseBody = v1.AnnotateTracesResponseBody

_TraceQueryParams = dict[str, Union[int, float, str, bool, Sequence[str]]]


def _validate_latency_bounds(
    min_latency_ms: Optional[float],
    max_latency_ms: Optional[float],
) -> None:
    """Reject latency bounds the server would reject or that select nothing."""
    if min_latency_ms is not None and min_latency_ms < 0:
        raise ValueError(f"min_latency_ms must be non-negative, got {min_latency_ms}")
    if max_latency_ms is not None and max_latency_ms < 0:
        raise ValueError(f"max_latency_ms must be non-negative, got {max_latency_ms}")
    if (
        min_latency_ms is not None
        and max_latency_ms is not None
        and min_latency_ms > max_latency_ms
    ):
        raise ValueError(
            f"min_latency_ms ({min_latency_ms}) must not exceed max_latency_ms ({max_latency_ms})"
        )


def _build_trace_query_params(
    *,
    start_time: Optional[datetime],
    end_time: Optional[datetime],
    sort: Optional[str],
    order: Optional[str],
    include_spans: bool,
    session_id: Optional[Union[str, Sequence[str]]],
    error: Optional[bool],
    min_latency_ms: Optional[float],
    max_latency_ms: Optional[float],
    filter: Optional[str],
) -> _TraceQueryParams:
    """Build the query params shared by every page of a ``get_traces`` request."""
    normalized_start_time = normalize_datetime(start_time)
    normalized_end_time = normalize_datetime(end_time)
    params: _TraceQueryParams = {}
    if filter:
        params["filter"] = filter
    if normalized_start_time is not None:
        params["start_time"] = normalized_start_time.isoformat()
    if normalized_end_time is not None:
        params["end_time"] = normalized_end_time.isoformat()
    if sort:
        params["sort"] = sort
    if order:
        params["order"] = order
    if include_spans:
        params["include_spans"] = True
    if session_id:
        params["session_identifier"] = (
            [session_id] if isinstance(session_id, str) else list(session_id)
        )
    # `error=False` is a meaningful filter (traces with no errored spans), so send
    # the parameter whenever it was set rather than only when truthy.
    if error is not None:
        params["error"] = error
    if min_latency_ms is not None:
        params["min_latency_ms"] = min_latency_ms
    if max_latency_ms is not None:
        params["max_latency_ms"] = max_latency_ms
    return params


class Traces:
    def __init__(
        self,
        client: httpx.Client,
        *,
        _guard: ServerVersionGuard | None = None,
    ) -> None:
        self._client = client
        self._guard = _guard or ServerVersionGuard(client)

    @overload
    def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: Literal[True],
    ) -> InsertedTraceAnnotation: ...

    @overload
    def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: Literal[False] = False,
    ) -> None: ...

    @overload
    def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: bool,
    ) -> Optional[InsertedTraceAnnotation]: ...

    def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: bool = False,
    ) -> Optional[InsertedTraceAnnotation]:
        """Add a single trace annotation.

        Args:
            trace_id (str): The ID of the trace to annotate.
            annotation_name (str): The name of the annotation.
            annotator_kind (Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]): The kind of annotator used for
                the annotation. Must be one of "LLM", "CODE", "HUMAN", "DECISION", or "AGENT". Defaults to "HUMAN".
            label (Optional[str]): The label assigned by the annotation.
            score (Optional[float]): The score assigned by the annotation.
            explanation (Optional[str]): Explanation of the annotation result.
            metadata (Optional[dict[str, Any]]): Additional metadata for the annotation.
            identifier (Optional[str]): An optional identifier for the annotation. Each
                annotation is uniquely identified by the combination of name, trace_id, and
                identifier (where a null identifier is equivalent to an empty string).
                If an annotation with the same name, trace_id, and identifier already exists,
                it will be updated. Using a non-empty identifier allows you to have multiple
                annotations with the same name and trace_id. Most of the time, you can leave
                this as None - it will also update the record with identifier="" if it exists.
            sync (bool): If True, the request will be fulfilled synchronously and the response
                will contain the inserted annotation ID. If False, the request will be
                processed asynchronously. Defaults to False.

        Returns:
            Optional[InsertedTraceAnnotation]: If sync is True, the inserted trace annotation
                containing an ID. If sync is False, None.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if at least one of label, score, or
                explanation is not provided.

        Example::

            from phoenix.client import Client
            client = Client()

            # Add a single annotation with sync response
            annotation = client.traces.add_trace_annotation(
                trace_id="abc123",
                annotation_name="correctness",
                label="correct",
                score=0.9,
                explanation="The trace produces the correct answer.",
                sync=True,
            )
        """  # noqa: E501
        anno = _create_trace_annotation(
            trace_id=trace_id,
            annotation_name=annotation_name,
            annotator_kind=annotator_kind,
            label=label,
            score=score,
            explanation=explanation,
            metadata=metadata,
            identifier=identifier,
        )
        if res := self.log_trace_annotations(trace_annotations=[anno], sync=sync):
            return res[0]
        return None

    @overload
    def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: Literal[True],
    ) -> list[InsertedTraceAnnotation]: ...

    @overload
    def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: Literal[False] = False,
    ) -> None: ...

    @overload
    def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: bool,
    ) -> Optional[list[InsertedTraceAnnotation]]: ...

    def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: bool = False,
    ) -> Optional[list[InsertedTraceAnnotation]]:
        """Log multiple trace annotations.

        Args:
            trace_annotations (Iterable[TraceAnnotationData]): An iterable of trace annotation data to log. Each annotation must include
                at least a trace_id, name, and annotator_kind, and at least one of label, score, or explanation.
            sync (bool): If True, the request will be fulfilled synchronously and the response will contain
                the inserted annotation IDs. If False, the request will be processed asynchronously.
                Defaults to False.

        Returns:
            Optional[list[InsertedTraceAnnotation]]: If sync is True, a list of inserted trace annotations, each containing an ID. If sync is False, None.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if the input is invalid.
        """  # noqa: E501
        # Convert to list and validate input
        annotations_list = list(trace_annotations)
        if not annotations_list:
            raise ValueError("trace_annotations cannot be empty")

        url = "v1/trace_annotations"
        params = {"sync": sync} if sync else {}
        json_ = AnnotateTracesRequestBody(data=annotations_list)
        response = self._client.post(url=url, json=json_, params=params)
        response.raise_for_status()
        if not sync:
            return None
        return list(cast(AnnotateTracesResponseBody, response.json())["data"])

    @overload
    def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: Literal[True],
    ) -> list[InsertedTraceAnnotation]: ...

    @overload
    def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: Literal[False] = False,
    ) -> None: ...

    @overload
    def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: bool,
    ) -> Optional[list[InsertedTraceAnnotation]]: ...

    def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: bool = False,
    ) -> Optional[list[InsertedTraceAnnotation]]:
        """Log multiple trace annotations from a pandas DataFrame.

        This method allows you to create multiple trace annotations at once by providing the data
        in a pandas DataFrame. The DataFrame can either include `name` or `annotation_name` columns
        (but not both) and `annotator_kind` column, or you can specify global values for all rows.
        The data is processed in chunks of 100 rows for efficient batch processing.

        Args:
            dataframe (pd.DataFrame): A pandas DataFrame containing the annotation data. Must include
                either a "name" or "annotation_name" column (but not both) or provide a global
                annotation_name parameter. Similarly, must include an "annotator_kind" column or
                provide a global annotator_kind. The `trace_id` can be either a column in the
                DataFrame or will be taken from the DataFrame index. Optional columns include:
                "label", "score", "explanation", "metadata", and "identifier".
            annotation_name (Optional[str]): The name to use for all annotations. If provided, this
                value will be used for all rows and the DataFrame does not need to include a "name"
                or "annotation_name" column.
            annotator_kind (Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]]): The kind of annotator used
                for all annotations. If provided, this value will be used for all rows and the
                DataFrame does not need to include an "annotator_kind" column. Must be one of
                "LLM", "CODE", "HUMAN", "DECISION", or "AGENT".
            sync (bool): If True, the request will be fulfilled synchronously and the response will
                contain the inserted annotation IDs. If False, the request will be processed
                asynchronously. Defaults to False.

        Returns:
            Optional[list[InsertedTraceAnnotation]]: If sync is True, a list of all inserted trace
                annotations. If sync is False, None.

        Raises:
            ImportError: If pandas is not installed.
            ValueError: If the DataFrame is missing required columns or if no valid annotation data is provided.

        Example::

            import pandas as pd
            from phoenix.client import Client
            client = Client()

            # Using name and annotator_kind from DataFrame with trace_id column
            df1 = pd.DataFrame({
                "name": ["sentiment", "toxicity"],
                "trace_id": ["trace_123", "trace_456"],
                "annotator_kind": ["HUMAN", "LLM"],
                "label": ["positive", "low"],
                "score": [0.9, 0.1]
            })
            client.traces.log_trace_annotations_dataframe(dataframe=df1)

            # Using global name and annotator_kind with trace_id from index
            df2 = pd.DataFrame({
                "label": ["positive", "low"]
            }, index=["trace_345", "trace_678"])
            client.traces.log_trace_annotations_dataframe(
                dataframe=df2,
                annotation_name="sentiment",  # applies to all rows
                annotator_kind="HUMAN"  # applies to all rows
            )
        """  # noqa: E501
        # Validate DataFrame first
        _validate_trace_annotations_dataframe(
            dataframe=dataframe,
            annotation_name_required=annotation_name is None,
            annotator_kind_required=annotator_kind is None,
        )

        # Process DataFrame chunks using iterator
        all_responses: list[InsertedTraceAnnotation] = []
        for chunk in _chunk_trace_annotations_dataframe(
            dataframe=dataframe,
            annotation_name=annotation_name,
            annotator_kind=annotator_kind,
        ):
            # Delegate to log_trace_annotations
            response = self.log_trace_annotations(trace_annotations=chunk, sync=sync)
            if sync and response:
                all_responses.extend(response)

        return all_responses if sync else None

    def get_traces(
        self,
        *,
        project_identifier: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        sort: Optional[Literal["start_time", "latency_ms"]] = None,
        order: Optional[Literal["asc", "desc"]] = None,
        include_spans: bool = False,
        session_id: Optional[Union[str, Sequence[str]]] = None,
        error: Optional[bool] = None,
        min_latency_ms: Optional[float] = None,
        max_latency_ms: Optional[float] = None,
        filter: Optional[str] = None,
        limit: int = 100,
        timeout: Optional[int] = DEFAULT_TIMEOUT_IN_SECONDS,
    ) -> list[v1.TraceData]:
        """Retrieves traces for a project.

        Args:
            project_identifier (str): The project identifier (name or ID).
            start_time (Optional[datetime]): Inclusive lower bound on trace start time.
                Timezone-naive datetimes are interpreted as local time.
            end_time (Optional[datetime]): Exclusive upper bound on trace start time.
                Timezone-naive datetimes are interpreted as local time.
            sort (Optional[Literal["start_time", "latency_ms"]]): Sort field.
                Defaults to "start_time" on the server.
            order (Optional[Literal["asc", "desc"]]): Sort direction.
                Defaults to "desc" on the server.
            include_spans (bool): If True, include full span details for each trace.
                Defaults to False. Caution: including spans can significantly increase
                response payload size and degrade performance for traces with many spans.
                If you experience performance issues, consider fetching spans separately.
            session_id (Optional[Union[str, Sequence[str]]]): Filter by one or more
                session IDs or GlobalIDs. Can be a single string or a sequence of strings.
            error (Optional[bool]): If True, only return traces containing at least one
                errored span. If False, only return traces with no errored spans. If
                None (default), traces are not filtered by error status.
                Deprecated: use ``filter="error_count > 0"`` or ``filter="error_count == 0"``.
                Requires Phoenix server >= 20.8.0.
            min_latency_ms (Optional[float]): Inclusive lower bound on trace latency in
                milliseconds. Requires Phoenix server >= 20.8.0.
                Deprecated: use ``filter="latency_ms >= N"``.
            max_latency_ms (Optional[float]): Inclusive upper bound on trace latency in
                milliseconds. Requires Phoenix server >= 20.8.0.
                Deprecated: use ``filter="latency_ms <= N"``.
            filter: Trace filter expression, as documented at
                https://arize.com/docs/phoenix/tracing/how-to-tracing/filter-expressions.
                Combined with deprecated filters using AND. Empty strings do not filter.
            limit (int): Maximum number of traces to return. Defaults to 100.
            timeout (Optional[int]): Request timeout in seconds.

        Returns:
            list[v1.TraceData]: A list of trace data objects.

        Raises:
            httpx.HTTPStatusError: If the API returns an error response.
            ValueError: If ``min_latency_ms`` or ``max_latency_ms`` is negative, or if
                ``min_latency_ms`` exceeds ``max_latency_ms``.

        Example::

            from phoenix.client import Client
            client = Client()

            traces = client.traces.get_traces(
                project_identifier="my-project",
                limit=50,
            )

            # Only slow traces that errored
            slow_failures = client.traces.get_traces(
                project_identifier="my-project",
                filter="error_count > 0 and latency_ms >= 1000",
            )
        """
        _validate_latency_bounds(min_latency_ms, max_latency_ms)
        self._guard.require(LIST_PROJECT_TRACES)
        if filter:
            self._guard.require(GET_TRACES_FILTER_EXPRESSION)
        if error is not None or min_latency_ms is not None or max_latency_ms is not None:
            self._guard.require(GET_TRACES_FILTERS)
        all_traces: list[v1.TraceData] = []
        cursor: Optional[str] = None
        page_size = min(100, limit)

        base_params = _build_trace_query_params(
            start_time=start_time,
            end_time=end_time,
            sort=sort,
            order=order,
            include_spans=include_spans,
            session_id=session_id,
            error=error,
            min_latency_ms=min_latency_ms,
            max_latency_ms=max_latency_ms,
            filter=filter,
        )

        while len(all_traces) < limit:
            remaining = limit - len(all_traces)
            params = {**base_params, "limit": min(page_size, remaining)}
            if cursor:
                params["cursor"] = cursor

            response = self._client.get(
                url=f"v1/projects/{project_identifier}/traces",
                params=params,
                headers={"accept": "application/json"},
                timeout=timeout,
            )
            response.raise_for_status()
            payload = cast(v1.GetTracesResponseBody, response.json())

            traces = payload["data"]
            all_traces.extend(traces)

            cursor = payload.get("next_cursor")
            if not cursor or not traces:
                break

        return all_traces[:limit]


class AsyncTraces:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        _guard: AsyncServerVersionGuard | None = None,
    ) -> None:
        self._client = client
        self._guard = _guard or AsyncServerVersionGuard(client)

    @overload
    async def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: Literal[True],
    ) -> InsertedTraceAnnotation: ...

    @overload
    async def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: Literal[False] = False,
    ) -> None: ...

    @overload
    async def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: bool,
    ) -> Optional[InsertedTraceAnnotation]: ...

    async def add_trace_annotation(
        self,
        *,
        trace_id: str,
        annotation_name: str,
        annotator_kind: Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"] = "HUMAN",
        label: Optional[str] = None,
        score: Optional[float] = None,
        explanation: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        identifier: Optional[str] = None,
        sync: bool = False,
    ) -> Optional[InsertedTraceAnnotation]:
        """Add a single trace annotation asynchronously.

        Args:
            trace_id (str): The ID of the trace to annotate.
            annotation_name (str): The name of the annotation.
            annotator_kind (Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]): The kind of annotator used for
                the annotation. Must be one of "LLM", "CODE", "HUMAN", "DECISION", or "AGENT". Defaults to "HUMAN".
            label (Optional[str]): The label assigned by the annotation.
            score (Optional[float]): The score assigned by the annotation.
            explanation (Optional[str]): Explanation of the annotation result.
            metadata (Optional[dict[str, Any]]): Additional metadata for the annotation.
            identifier (Optional[str]): An optional identifier for the annotation. Each
                annotation is uniquely identified by the combination of name, trace_id, and
                identifier (where a null identifier is equivalent to an empty string).
                If an annotation with the same name, trace_id, and identifier already exists,
                it will be updated. Using a non-empty identifier allows you to have multiple
                annotations with the same name and trace_id. Most of the time, you can leave
                this as None - it will also update the record with identifier="" if it exists.
            sync (bool): If True, the request will be fulfilled synchronously and the response
                will contain the inserted annotation ID. If False, the request will be
                processed asynchronously. Defaults to False.

        Returns:
            Optional[InsertedTraceAnnotation]: If sync is True, the inserted trace annotation
                containing an ID. If sync is False, None.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if at least one of label, score, or
                explanation is not provided.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            # Add a single annotation with sync response
            annotation = await async_client.traces.add_trace_annotation(
                trace_id="abc123",
                annotation_name="correctness",
                label="correct",
                score=0.9,
                explanation="The trace produces the correct answer.",
                sync=True,
            )
        """  # noqa: E501
        anno = _create_trace_annotation(
            trace_id=trace_id,
            annotation_name=annotation_name,
            annotator_kind=annotator_kind,
            label=label,
            score=score,
            explanation=explanation,
            metadata=metadata,
            identifier=identifier,
        )
        if res := await self.log_trace_annotations(trace_annotations=[anno], sync=sync):
            return res[0]
        return None

    @overload
    async def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: Literal[True],
    ) -> list[InsertedTraceAnnotation]: ...

    @overload
    async def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: Literal[False] = False,
    ) -> None: ...

    @overload
    async def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: bool,
    ) -> Optional[list[InsertedTraceAnnotation]]: ...

    async def log_trace_annotations(
        self,
        *,
        trace_annotations: Iterable[TraceAnnotationData],
        sync: bool = False,
    ) -> Optional[list[InsertedTraceAnnotation]]:
        """Log multiple trace annotations asynchronously.

        Args:
            trace_annotations (Iterable[TraceAnnotationData]): An iterable of trace annotation data to log. Each annotation must include
                at least a trace_id, name, and annotator_kind, and at least one of label, score, or explanation.
            sync (bool): If True, the request will be fulfilled synchronously and the response will contain
                the inserted annotation IDs. If False, the request will be processed asynchronously.
                Defaults to False.

        Returns:
            Optional[list[InsertedTraceAnnotation]]: If sync is True, a list of inserted trace annotations, each containing an ID. If sync is False, None.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if the input is invalid.
        """  # noqa: E501
        # Convert to list and validate input
        annotations_list = list(trace_annotations)
        if not annotations_list:
            raise ValueError("trace_annotations cannot be empty")

        url = "v1/trace_annotations"
        params = {"sync": sync} if sync else {}
        json_ = AnnotateTracesRequestBody(data=annotations_list)
        response = await self._client.post(url=url, json=json_, params=params)
        response.raise_for_status()
        if not sync:
            return None
        return list(cast(AnnotateTracesResponseBody, response.json())["data"])

    @overload
    async def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: Literal[True],
    ) -> list[InsertedTraceAnnotation]: ...

    @overload
    async def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: Literal[False] = False,
    ) -> None: ...

    @overload
    async def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: bool,
    ) -> Optional[list[InsertedTraceAnnotation]]: ...

    async def log_trace_annotations_dataframe(
        self,
        *,
        dataframe: "pd.DataFrame",
        annotation_name: Optional[str] = None,
        annotator_kind: Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]] = None,
        sync: bool = False,
    ) -> Optional[list[InsertedTraceAnnotation]]:
        """Log multiple trace annotations from a pandas DataFrame asynchronously.

        This method allows you to create multiple trace annotations at once by providing the data
        in a pandas DataFrame. The DataFrame can either include `name` or `annotation_name` columns
        (but not both) and `annotator_kind` column, or you can specify global values for all rows.
        The data is processed in chunks of 100 rows for efficient batch processing.

        Args:
            dataframe (pd.DataFrame): A pandas DataFrame containing the annotation data. Must include
                either a "name" or "annotation_name" column (but not both) or provide a global
                annotation_name parameter. Similarly, must include an "annotator_kind" column or
                provide a global annotator_kind. The `trace_id` can be either a column in the
                DataFrame or will be taken from the DataFrame index. Optional columns include:
                "label", "score", "explanation", "metadata", and "identifier".
            annotation_name (Optional[str]): The name to use for all annotations. If provided, this
                value will be used for all rows and the DataFrame does not need to include a "name"
                or "annotation_name" column.
            annotator_kind (Optional[Literal["LLM", "CODE", "HUMAN", "DECISION", "AGENT"]]): The kind of annotator used
                for all annotations. If provided, this value will be used for all rows and the
                DataFrame does not need to include an "annotator_kind" column. Must be one of
                "LLM", "CODE", "HUMAN", "DECISION", or "AGENT".
            sync (bool): If True, the request will be fulfilled synchronously and the response will
                contain the inserted annotation IDs. If False, the request will be processed
                asynchronously. Defaults to False.

        Returns:
            Optional[list[InsertedTraceAnnotation]]: If sync is True, a list of all inserted trace
                annotations. If sync is False, None.

        Raises:
            ImportError: If pandas is not installed.
            ValueError: If the DataFrame is missing required columns or if no valid annotation data is provided.

        Example::

            import pandas as pd
            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            # Using name and annotator_kind from DataFrame with trace_id column
            df1 = pd.DataFrame({
                "name": ["sentiment", "toxicity"],
                "trace_id": ["trace_123", "trace_456"],
                "annotator_kind": ["HUMAN", "LLM"],
                "label": ["positive", "low"],
                "score": [0.9, 0.1]
            })
            await async_client.traces.log_trace_annotations_dataframe(dataframe=df1)

            # Using global name and annotator_kind with trace_id from index
            df2 = pd.DataFrame({
                "label": ["positive", "low"]
            }, index=["trace_345", "trace_678"])
            await async_client.traces.log_trace_annotations_dataframe(
                dataframe=df2,
                annotation_name="sentiment",  # applies to all rows
                annotator_kind="HUMAN"  # applies to all rows
            )
        """  # noqa: E501
        # Validate DataFrame first
        _validate_trace_annotations_dataframe(
            dataframe=dataframe,
            annotation_name_required=annotation_name is None,
            annotator_kind_required=annotator_kind is None,
        )

        # Process DataFrame chunks using iterator
        all_responses: list[InsertedTraceAnnotation] = []
        for chunk in _chunk_trace_annotations_dataframe(
            dataframe=dataframe,
            annotation_name=annotation_name,
            annotator_kind=annotator_kind,
        ):
            # Delegate to log_trace_annotations
            response = await self.log_trace_annotations(trace_annotations=chunk, sync=sync)
            if sync and response:
                all_responses.extend(response)

        return all_responses if sync else None

    async def get_traces(
        self,
        *,
        project_identifier: str,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        sort: Optional[Literal["start_time", "latency_ms"]] = None,
        order: Optional[Literal["asc", "desc"]] = None,
        include_spans: bool = False,
        session_id: Optional[Union[str, Sequence[str]]] = None,
        error: Optional[bool] = None,
        min_latency_ms: Optional[float] = None,
        max_latency_ms: Optional[float] = None,
        filter: Optional[str] = None,
        limit: int = 100,
        timeout: Optional[int] = DEFAULT_TIMEOUT_IN_SECONDS,
    ) -> list[v1.TraceData]:
        """Retrieves traces for a project asynchronously.

        Args:
            project_identifier (str): The project identifier (name or ID).
            start_time (Optional[datetime]): Inclusive lower bound on trace start time.
                Timezone-naive datetimes are interpreted as local time.
            end_time (Optional[datetime]): Exclusive upper bound on trace start time.
                Timezone-naive datetimes are interpreted as local time.
            sort (Optional[Literal["start_time", "latency_ms"]]): Sort field.
                Defaults to "start_time" on the server.
            order (Optional[Literal["asc", "desc"]]): Sort direction.
                Defaults to "desc" on the server.
            include_spans (bool): If True, include full span details for each trace.
                Defaults to False. Caution: including spans can significantly increase
                response payload size and degrade performance for traces with many spans.
                If you experience performance issues, consider fetching spans separately.
            session_id (Optional[Union[str, Sequence[str]]]): Filter by one or more
                session IDs or GlobalIDs. Can be a single string or a sequence of strings.
            error (Optional[bool]): If True, only return traces containing at least one
                errored span. If False, only return traces with no errored spans. If
                None (default), traces are not filtered by error status.
                Deprecated: use ``filter="error_count > 0"`` or ``filter="error_count == 0"``.
                Requires Phoenix server >= 20.8.0.
            min_latency_ms (Optional[float]): Inclusive lower bound on trace latency in
                milliseconds. Requires Phoenix server >= 20.8.0.
                Deprecated: use ``filter="latency_ms >= N"``.
            max_latency_ms (Optional[float]): Inclusive upper bound on trace latency in
                milliseconds. Requires Phoenix server >= 20.8.0.
                Deprecated: use ``filter="latency_ms <= N"``.
            filter: Trace filter expression, as documented at
                https://arize.com/docs/phoenix/tracing/how-to-tracing/filter-expressions.
                Combined with other filters using AND. Empty strings do not filter.
                Requires Phoenix server >= 20.12.0.
            limit (int): Maximum number of traces to return. Defaults to 100.
            timeout (Optional[int]): Request timeout in seconds.

        Returns:
            list[v1.TraceData]: A list of trace data objects.

        Raises:
            httpx.HTTPStatusError: If the API returns an error response.
            ValueError: If ``min_latency_ms`` or ``max_latency_ms`` is negative, or if
                ``min_latency_ms`` exceeds ``max_latency_ms``.

        Example::

            from phoenix.client import AsyncClient
            client = AsyncClient()

            traces = await client.traces.get_traces(
                project_identifier="my-project",
                limit=50,
            )

            # Only slow traces that errored
            slow_failures = await client.traces.get_traces(
                project_identifier="my-project",
                filter="error_count > 0 and latency_ms >= 1000",
            )
        """
        _validate_latency_bounds(min_latency_ms, max_latency_ms)
        await self._guard.require(LIST_PROJECT_TRACES)
        if filter:
            await self._guard.require(GET_TRACES_FILTER_EXPRESSION)
        if error is not None or min_latency_ms is not None or max_latency_ms is not None:
            await self._guard.require(GET_TRACES_FILTERS)
        all_traces: list[v1.TraceData] = []
        cursor: Optional[str] = None
        page_size = min(100, limit)

        base_params = _build_trace_query_params(
            start_time=start_time,
            end_time=end_time,
            sort=sort,
            order=order,
            include_spans=include_spans,
            session_id=session_id,
            error=error,
            min_latency_ms=min_latency_ms,
            max_latency_ms=max_latency_ms,
            filter=filter,
        )

        while len(all_traces) < limit:
            remaining = limit - len(all_traces)
            params = {**base_params, "limit": min(page_size, remaining)}
            if cursor:
                params["cursor"] = cursor

            response = await self._client.get(
                url=f"v1/projects/{project_identifier}/traces",
                params=params,
                headers={"accept": "application/json"},
                timeout=timeout,
            )
            response.raise_for_status()
            payload = cast(v1.GetTracesResponseBody, response.json())

            traces = payload["data"]
            all_traces.extend(traces)

            cursor = payload.get("next_cursor")
            if not cursor or not traces:
                break

        return all_traces[:limit]
