import base64
import binascii
import gzip
import json
import zlib
from collections import defaultdict
from datetime import datetime, timezone
from typing import Annotated, Any, Literal, Optional, cast

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Path, Query
from google.protobuf import json_format
from google.protobuf.message import DecodeError
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
    ExportTraceServiceResponse,
)
from pydantic import BeforeValidator, Field
from sqlalchemy import Select, and_, exists, insert, or_, select, tuple_, update
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import State
from starlette.requests import Request
from starlette.responses import Response
from strawberry.relay import GlobalID

from phoenix.datetime_utils import normalize_datetime
from phoenix.db import models
from phoenix.db.helpers import (
    SupportedSQLDialect,
    delete_traces,
    token_counts_by_trace,
)
from phoenix.db.insertion.helpers import as_kv, insert_on_conflict
from phoenix.db.trace_aggregates import error_count_by_trace
from phoenix.server.api.exceptions import Conflict, NotFound
from phoenix.server.api.helpers.annotations import get_note_identifier
from phoenix.server.api.routers.v1.annotations import TraceAnnotationData
from phoenix.server.api.routers.v1.models import IsoDatetime
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.pagination import (
    Cursor,
    CursorSortColumn,
    CursorSortColumnDataType,
)
from phoenix.server.api.types.Project import Project as ProjectNodeType
from phoenix.server.api.types.ProjectSession import ProjectSession as ProjectSessionNodeType
from phoenix.server.api.types.Span import Span as SpanNodeType
from phoenix.server.api.types.Trace import Trace as TraceNodeType
from phoenix.server.authorization import (
    is_not_locked,
    prevent_access_in_read_only_mode,
    restrict_access_by_viewers,
)
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.cleanup.lifecycle import clear_project_traces_in_batches
from phoenix.server.dml_event import SpanDeleteEvent, TraceAnnotationInsertEvent
from phoenix.server.trace_filters import TraceFilterConditionError, apply_trace_filter_to_page
from phoenix.trace.otel import decode_otlp_span
from phoenix.utilities.project import get_project_name

from .models import V1RoutesBaseModel
from .utils import (
    PaginatedResponseBody,
    RequestBody,
    ResponseBody,
    add_errors_to_responses,
    get_project_by_identifier,
    is_not_at_capacity,
)

router = APIRouter(tags=["traces"])

_PROJECT_SESSION_NODE_TYPE_NAME = ProjectSessionNodeType.__name__


class TraceSpanData(V1RoutesBaseModel):
    id: str
    span_id: str
    parent_id: Optional[str]
    name: str
    span_kind: str
    status_code: str
    start_time: IsoDatetime
    end_time: IsoDatetime


class TraceData(V1RoutesBaseModel):
    id: str
    trace_id: str
    project_id: str
    start_time: IsoDatetime
    end_time: IsoDatetime
    token_count_prompt: int = Field(
        default=0,
        description="Cumulative prompt token count across all spans in the trace.",
    )
    token_count_completion: int = Field(
        default=0,
        description="Cumulative completion token count across all spans in the trace.",
    )
    token_count_total: int = Field(
        default=0,
        description=(
            "Cumulative total token count across all spans in the trace (prompt + completion)."
        ),
    )
    spans: Optional[list[TraceSpanData]] = None


class GetTracesResponseBody(PaginatedResponseBody[TraceData]):
    pass


def _to_trace_data(
    trace: models.Trace,
    project_id: int,
    token_counts: Optional[tuple[int, int]] = None,
    spans: Optional[list[TraceSpanData]] = None,
) -> TraceData:
    prompt = token_counts[0] if token_counts is not None else 0
    completion = token_counts[1] if token_counts is not None else 0
    return TraceData(
        id=str(GlobalID(TraceNodeType.__name__, str(trace.id))),
        trace_id=trace.trace_id,
        project_id=str(GlobalID(ProjectNodeType.__name__, str(project_id))),
        start_time=trace.start_time,
        end_time=trace.end_time,
        token_count_prompt=prompt,
        token_count_completion=completion,
        token_count_total=prompt + completion,
        spans=spans,
    )


_CURSOR_SORT_TYPES: dict[str, CursorSortColumnDataType] = {
    "start_time": CursorSortColumnDataType.DATETIME,
    "latency_ms": CursorSortColumnDataType.FLOAT,
}


def _parse_trace_cursor(cursor: str, sort: str) -> Cursor:
    try:
        parsed = Cursor.from_string(cursor)
    except (binascii.Error, KeyError, UnicodeDecodeError, ValueError) as error:
        raise HTTPException(status_code=422, detail="Invalid cursor") from error
    if parsed.sort_column is None or parsed.sort_column.type is not _CURSOR_SORT_TYPES[sort]:
        raise HTTPException(status_code=422, detail="Invalid cursor")
    return parsed


@router.get(
    "/projects/{project_identifier}/traces",
    operation_id="listProjectTraces",
    summary="List traces for a project",
    responses=add_errors_to_responses([400, 404, 422]),
)
async def list_project_traces(
    request: Request,
    project_identifier: str = Path(
        description="The project identifier: either project ID or project name.",
    ),
    start_time: Optional[datetime] = Query(
        default=None, description="Inclusive lower bound on trace start time (ISO 8601)"
    ),
    end_time: Optional[datetime] = Query(
        default=None, description="Exclusive upper bound on trace start time (ISO 8601)"
    ),
    sort: Literal["start_time", "latency_ms"] = Query(
        default="start_time", description="Sort field"
    ),
    order: Literal["asc", "desc"] = Query(default="desc", description="Sort direction"),
    limit: int = Query(
        default=100, gt=0, le=1000, description="Maximum number of traces to return"
    ),
    cursor: Optional[str] = Query(
        default=None,
        description="Pagination cursor returned by a previous request",
    ),
    include_spans: bool = Query(
        default=False,
        description=(
            "If true, include full span details for each trace. "
            "This significantly increases response size and query latency, "
            "especially with large page sizes. Prefer fetching spans lazily "
            "for individual traces when possible."
        ),
    ),
    session_identifier: Optional[list[str]] = Query(
        default=None,
        description=(
            "List of session identifiers to filter traces by. Each value can be "
            "either a session_id string or a session GlobalID. Only traces belonging "
            "to the specified sessions will be returned."
        ),
    ),
    error: Optional[bool] = Query(
        default=None,
        deprecated=True,
        description=(
            "Deprecated: use `filter=error_count > 0` or `filter=error_count == 0`. "
            "Filter by trace error status. If true, only return traces that contain "
            "at least one span with `status_code == ERROR`. If false, only return "
            "traces with no errored spans. If omitted, traces are not filtered by "
            "error status."
        ),
    ),
    min_latency_ms: Optional[float] = Query(
        default=None,
        ge=0,
        deprecated=True,
        description=(
            "Inclusive lower bound on trace latency in milliseconds. "
            "Deprecated: use `filter=latency_ms >= N`."
        ),
    ),
    max_latency_ms: Optional[float] = Query(
        default=None,
        ge=0,
        deprecated=True,
        description=(
            "Inclusive upper bound on trace latency in milliseconds. "
            "Deprecated: use `filter=latency_ms <= N`."
        ),
    ),
    filter: Optional[str] = Query(
        default=None,
        description=(
            "Trace filter expression, as documented at "
            "https://arize.com/docs/phoenix/tracing/how-to-tracing/filter-expressions. "
            "Combined with other filters using AND. Empty expressions do not filter. "
            "Invalid expressions return 400."
        ),
    ),
) -> GetTracesResponseBody:
    async with request.app.state.db.read() as session:
        project = await get_project_by_identifier(session, project_identifier)
        project_rowid = project.id

        sort_col = models.Trace.latency_ms if sort == "latency_ms" else models.Trace.start_time
        # Select the database value because latency is rounded in SQL but not in Python.
        stmt: Select[*tuple[Any, ...]] = select(models.Trace, sort_col.label("sort_value")).filter(
            models.Trace.project_rowid == project_rowid
        )
        if order == "asc":
            stmt = stmt.order_by(sort_col.asc(), models.Trace.id.asc())
        else:
            stmt = stmt.order_by(sort_col.desc(), models.Trace.id.desc())

        if session_identifier:
            session_rowids_from_global_ids = []
            session_id_strings = []
            for sid in session_identifier:
                try:
                    row_id = from_global_id_with_expected_type(
                        GlobalID.from_id(sid), _PROJECT_SESSION_NODE_TYPE_NAME
                    )
                    session_rowids_from_global_ids.append(row_id)
                except Exception:
                    session_id_strings.append(sid)

            conditions = []
            if session_rowids_from_global_ids:
                conditions.append(
                    models.Trace.project_session_rowid.in_(session_rowids_from_global_ids)
                )
            if session_id_strings:
                session_subq = (
                    select(models.ProjectSession.id)
                    .where(models.ProjectSession.session_id.in_(session_id_strings))
                    .where(models.ProjectSession.project_id == project_rowid)
                )
                conditions.append(models.Trace.project_session_rowid.in_(session_subq))

            if conditions:
                stmt = stmt.where(or_(*conditions))
            else:
                return GetTracesResponseBody(next_cursor=None, data=[])

        if start_time:
            stmt = stmt.where(
                models.Trace.start_time >= normalize_datetime(start_time, timezone.utc)
            )
        if end_time:
            stmt = stmt.where(models.Trace.start_time < normalize_datetime(end_time, timezone.utc))

        if error is not None:
            # A trace "has an error" if any of its spans has status_code == ERROR,
            # matching the error indicator shown in the UI (see Trace.error_count).
            # Correlated on the trace rowid so the predicate is a per-candidate index
            # probe on `ix_spans_trace_rowid` rather than a scan of every span row in
            # the database, and so the outer query keeps its ordering index.
            errored = error_count_by_trace().as_correlated_scalar(models.Trace.id) > 0
            stmt = stmt.where(errored if error else ~errored)

        if min_latency_ms is not None:
            stmt = stmt.where(models.Trace.latency_ms >= min_latency_ms)
        if max_latency_ms is not None:
            stmt = stmt.where(models.Trace.latency_ms <= max_latency_ms)

        if filter:
            try:
                stmt = apply_trace_filter_to_page(
                    stmt,
                    filter,
                    project_rowids=[project_rowid],
                    start_time=normalize_datetime(start_time, timezone.utc),
                    end_time=normalize_datetime(end_time, timezone.utc),
                )
            except TraceFilterConditionError as filter_error:
                raise HTTPException(status_code=400, detail=str(filter_error)) from filter_error

        if cursor:
            parsed_cursor = _parse_trace_cursor(cursor, sort)
            assert parsed_cursor.sort_column is not None
            key = tuple_(sort_col, models.Trace.id)
            bound = (parsed_cursor.sort_column.value, parsed_cursor.rowid)
            stmt = stmt.where(key < bound if order == "desc" else key > bound)

        stmt = stmt.limit(limit + 1)
        rows = (await session.execute(stmt)).all()

        if not rows:
            return GetTracesResponseBody(next_cursor=None, data=[])

        next_cursor: Optional[str] = None
        if len(rows) == limit + 1:
            last_trace, last_sort_value = rows[-2]
            next_cursor = str(
                Cursor(
                    rowid=last_trace.id,
                    sort_column=CursorSortColumn(
                        type=_CURSOR_SORT_TYPES[sort],
                        value=last_sort_value,
                    ),
                )
            )
            rows = rows[:-1]

        traces = [trace for trace, _ in rows]
        trace_rowids = [t.id for t in traces]

        # Batch-fetch leaf-LLM token counts (one query per page, not per row)
        tokens_by_trace: dict[int, tuple[int, int]] = {}
        for row in (await session.execute(token_counts_by_trace(trace_rowids))).all():
            tokens_by_trace[row.id_] = (row.prompt, row.completion)

        # Optionally batch-fetch full span details (column projection to avoid
        # loading heavy attributes/events JSON blobs that aren't in the response)
        spans_by_trace: Optional[dict[int, list[TraceSpanData]]] = None
        if include_spans:
            spans_by_trace = defaultdict(list)
            spans_stmt = (
                select(
                    models.Span.id,
                    models.Span.trace_rowid,
                    models.Span.span_id,
                    models.Span.parent_id,
                    models.Span.name,
                    models.Span.span_kind,
                    models.Span.status_code,
                    models.Span.start_time,
                    models.Span.end_time,
                )
                .filter(models.Span.trace_rowid.in_(trace_rowids))
                .order_by(models.Span.start_time.asc())
            )
            for row in (await session.execute(spans_stmt)).all():
                spans_by_trace[row.trace_rowid].append(
                    TraceSpanData(
                        id=str(GlobalID(SpanNodeType.__name__, str(row.id))),
                        span_id=row.span_id,
                        parent_id=row.parent_id,
                        name=row.name,
                        span_kind=row.span_kind,
                        status_code=row.status_code,
                        start_time=row.start_time,
                        end_time=row.end_time,
                    )
                )

        data = [
            _to_trace_data(
                t,
                project_rowid,
                token_counts=tokens_by_trace.get(t.id),
                spans=spans_by_trace.get(t.id, []) if spans_by_trace is not None else None,
            )
            for t in traces
        ]
    return GetTracesResponseBody(next_cursor=next_cursor, data=data)


@router.delete(
    "/projects/{project_identifier}/traces",
    operation_id="deleteProjectTraces",
    summary="Delete traces from a project",
    description=(
        "Delete traces from a project without deleting the project or its configuration. "
        "Only traces whose start time is within the required `[start_time, end_time)` interval "
        "are deleted. Associated spans are cascade deleted, and project sessions left with no "
        "remaining traces are also deleted. Naive datetimes are interpreted as UTC. "
        "Traces are deleted in batches, each committed on its own. Returns 409 when some "
        "traces stay in use by another operation; part of the clear may already be done, and "
        "the same request can be run again to finish it."
    ),
    response_description="No content returned after the matching traces are deleted",
    status_code=204,
    responses=add_errors_to_responses(
        [
            404,
            {
                "status_code": 409,
                "description": "Some traces are in use by another operation; retry the request",
            },
            422,
        ]
    ),
)
async def delete_project_traces(
    request: Request,
    project_identifier: str = Path(
        description="The project identifier: either project ID or project name.",
    ),
    start_time: datetime = Query(
        description="Required inclusive lower bound on trace start time (ISO 8601).",
    ),
    end_time: datetime = Query(
        description="Required exclusive upper bound on trace start time (ISO 8601).",
    ),
) -> None:
    normalized_start_time = cast(datetime, normalize_datetime(start_time, timezone.utc))
    normalized_end_time = cast(datetime, normalize_datetime(end_time, timezone.utc))
    if normalized_start_time >= normalized_end_time:
        raise HTTPException(
            status_code=422,
            detail="`start_time` must be strictly earlier than `end_time`.",
        )
    db = request.app.state.db
    try:
        async with db() as session:
            project = await get_project_by_identifier(session, project_identifier)
            project_rowid = project.id
        async for _ in clear_project_traces_in_batches(
            db,
            project_id=project_rowid,
            start_time=normalized_start_time,
            end_time=normalized_end_time,
            event_queue=request.state.event_queue,
        ):
            pass
    except NotFound as error:
        raise HTTPException(
            status_code=404, detail=f"Project {project_identifier} not found"
        ) from error
    except Conflict as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    return None


@router.post(
    "/traces",
    dependencies=[Depends(is_not_locked), Depends(is_not_at_capacity)],
    operation_id="addTraces",
    summary="Send traces",
    responses=add_errors_to_responses(
        [
            {
                "status_code": 415,
                "description": (
                    "Unsupported content type (only `application/x-protobuf` and "
                    "`application/json` are supported)"
                ),
            },
            {"status_code": 422, "description": "Invalid request body"},
            {
                "status_code": 503,
                "description": "Server is at capacity and cannot process more requests",
            },
        ]
    ),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/x-protobuf": {"schema": {"type": "string", "format": "binary"}},
                "application/json": {"schema": {"type": "object"}},
            },
        }
    },
    include_in_schema=False,
)
async def post_traces(
    request: Request,
    background_tasks: BackgroundTasks,
    content_type: Optional[str] = Header(default=None),
    content_encoding: Optional[str] = Header(default=None),
    x_project_name: Optional[str] = Header(default=None),
) -> Response:
    if content_type not in ("application/x-protobuf", "application/json"):
        raise HTTPException(
            detail=f"Unsupported content type: {content_type}",
            status_code=415,
        )
    if content_encoding and content_encoding not in ("gzip", "deflate"):
        raise HTTPException(
            detail=f"Unsupported content encoding: {content_encoding}",
            status_code=415,
        )
    body = await request.body()
    if content_encoding == "gzip":
        body = await run_in_threadpool(gzip.decompress, body)
    elif content_encoding == "deflate":
        body = await run_in_threadpool(zlib.decompress, body)
    try:
        if content_type == "application/json":
            req = await run_in_threadpool(_parse_otlp_json, body)
        else:
            req = ExportTraceServiceRequest()
            await run_in_threadpool(req.ParseFromString, body)
    except (DecodeError, json_format.ParseError, ValueError, RecursionError):
        raise HTTPException(
            detail="Request body is invalid ExportTraceServiceRequest",
            status_code=422,
        )
    background_tasks.add_task(_add_spans, req, request.state, x_project_name)

    # "The server MUST use the same Content-Type in the response as it received in the request"
    response_message = ExportTraceServiceResponse()
    if content_type == "application/json":
        response_content = json_format.MessageToJson(response_message).encode()
    else:
        response_content = response_message.SerializeToString()
    return Response(
        content=response_content,
        media_type=content_type,
        status_code=200,
    )


class AnnotateTracesRequestBody(RequestBody[list[TraceAnnotationData]]):
    data: list[TraceAnnotationData] = Field(description="The trace annotations to be upserted")


class InsertedTraceAnnotation(V1RoutesBaseModel):
    id: str = Field(description="The ID of the inserted trace annotation")


class AnnotateTracesResponseBody(ResponseBody[list[InsertedTraceAnnotation]]):
    pass


@router.post(
    "/trace_annotations",
    dependencies=[Depends(is_not_locked)],
    operation_id="annotateTraces",
    summary="Create trace annotations",
    responses=add_errors_to_responses([{"status_code": 404, "description": "Trace not found"}]),
)
async def annotate_traces(
    request: Request,
    request_body: AnnotateTracesRequestBody,
    sync: bool = Query(default=False, description="If true, fulfill request synchronously."),
) -> AnnotateTracesResponseBody:
    if not request_body.data:
        return AnnotateTracesResponseBody(data=[])
    if any(data.name == "note" for data in request_body.data):
        raise HTTPException(
            status_code=400,
            detail=(
                "The name 'note' is reserved for trace and span notes. "
                "Use POST /v1/trace_notes instead."
            ),
        )

    user_id: Optional[int] = None
    if request.app.state.authentication_enabled and isinstance(request.user, PhoenixUser):
        user_id = int(request.user.identity)

    precursors = [d.as_precursor(user_id=user_id) for d in request_body.data]
    if not sync:
        await request.state.enqueue_annotations(*precursors)
        return AnnotateTracesResponseBody(data=[])

    trace_ids = {p.trace_id for p in precursors}
    async with request.app.state.db() as session:
        existing_traces = {
            trace_id: id_
            async for trace_id, id_ in await session.stream(
                select(models.Trace.trace_id, models.Trace.id).filter(
                    models.Trace.trace_id.in_(trace_ids)
                )
            )
        }

        missing_trace_ids = trace_ids - set(existing_traces.keys())
        if missing_trace_ids:
            raise HTTPException(
                detail=f"Traces with IDs {', '.join(missing_trace_ids)} do not exist.",
                status_code=404,
            )
        inserted_ids = []
        dialect = SupportedSQLDialect(session.get_bind().dialect.name)
        for p in precursors:
            values = dict(as_kv(p.as_insertable(existing_traces[p.trace_id]).row))
            trace_annotation_id = await session.scalar(
                insert_on_conflict(
                    values,
                    dialect=dialect,
                    table=models.TraceAnnotation,
                    unique_by=("name", "trace_rowid", "identifier"),
                ).returning(models.TraceAnnotation.id)
            )
            inserted_ids.append(trace_annotation_id)
    request.state.event_queue.put(TraceAnnotationInsertEvent(tuple(inserted_ids)))
    return AnnotateTracesResponseBody(
        data=[
            InsertedTraceAnnotation(id=str(GlobalID("TraceAnnotation", str(id_))))
            for id_ in inserted_ids
        ]
    )


class TraceNoteData(V1RoutesBaseModel):
    trace_id: Annotated[
        str, BeforeValidator(lambda value: value.strip() if isinstance(value, str) else value)
    ] = Field(
        min_length=1,
        description="OpenTelemetry Trace ID (hex format w/o 0x prefix)",
    )
    note: Annotated[
        str, BeforeValidator(lambda value: value.strip() if isinstance(value, str) else value)
    ] = Field(
        min_length=1,
        description="The note text to add to the trace",
    )
    identifier: str = Field(
        default="",
        description=(
            "Optional caller-supplied identifier. When non-empty, the note is upserted "
            "on (trace_id, name='note', identifier) — repeated calls with the same "
            "identifier overwrite the existing note. When omitted or empty, the server "
            "stamps a unique 'px-trace-note:<uuid>' identifier so each call appends a "
            "new note."
        ),
    )


class CreateTraceNoteRequestBody(RequestBody[TraceNoteData]):
    data: TraceNoteData


class CreateTraceNoteResponseBody(ResponseBody[InsertedTraceAnnotation]):
    pass


@router.post(
    "/trace_notes",
    dependencies=[
        Depends(prevent_access_in_read_only_mode),
        Depends(restrict_access_by_viewers),
        Depends(is_not_locked),
    ],
    operation_id="createTraceNote",
    summary="Create a trace note",
    description=(
        "Add a note annotation to a trace. By default each call appends a new note "
        "with an auto-generated UUIDv4 identifier, so multiple notes accumulate on "
        "the same trace. Callers may supply a non-empty `identifier` to upsert on "
        "(trace_id, name='note', identifier) — repeated calls with the same "
        "identifier overwrite the existing note, matching the semantics of "
        "structured annotations."
    ),
    responses=add_errors_to_responses([{"status_code": 404, "description": "Trace not found"}]),
    response_description="Trace note created successfully",
    status_code=200,
)
async def create_trace_note(
    request: Request,
    request_body: CreateTraceNoteRequestBody,
) -> CreateTraceNoteResponseBody:
    note_data = request_body.data

    user_id: Optional[int] = None
    if request.app.state.authentication_enabled and isinstance(request.user, PhoenixUser):
        user_id = int(request.user.identity)

    async with request.app.state.db() as session:
        trace_rowid = await session.scalar(
            select(models.Trace.id).where(models.Trace.trace_id == note_data.trace_id)
        )

        if trace_rowid is None:
            raise HTTPException(
                status_code=404,
                detail=f"Trace with ID {note_data.trace_id} not found",
            )

        note_identifier = note_data.identifier or get_note_identifier("px-trace-note")
        values = {
            "trace_rowid": trace_rowid,
            "name": "note",
            "label": None,
            "score": None,
            "explanation": note_data.note,
            "annotator_kind": "HUMAN",
            "metadata_": dict(),
            "identifier": note_identifier,
            "source": "API",
            "user_id": user_id,
        }

        if note_data.identifier:
            dialect = SupportedSQLDialect(session.get_bind().dialect.name)
            result = await session.execute(
                insert_on_conflict(
                    values,
                    dialect=dialect,
                    table=models.TraceAnnotation,
                    unique_by=("name", "trace_rowid", "identifier"),
                ).returning(models.TraceAnnotation.id)
            )
        else:
            result = await session.execute(
                insert(models.TraceAnnotation).values(**values).returning(models.TraceAnnotation.id)
            )
        annotation_id = result.scalar_one()

    request.state.event_queue.put(TraceAnnotationInsertEvent((annotation_id,)))
    return CreateTraceNoteResponseBody(
        data=InsertedTraceAnnotation(id=str(GlobalID("TraceAnnotation", str(annotation_id))))
    )


# OTLP/JSON writes these bytes fields as hex strings, where the protobuf JSON mapping expects
# base64. ParseDict also accepts the proto field names, which Phoenix's otlpv1 export writes.
_OTLP_JSON_HEX_ID_KEYS = (
    "traceId",
    "spanId",
    "parentSpanId",
    "trace_id",
    "span_id",
    "parent_span_id",
)


def _parse_otlp_json(body: bytes) -> ExportTraceServiceRequest:
    """Parse an OTLP/JSON request body.

    OTLP/JSON is the protobuf JSON mapping, except that trace and span IDs are hex strings
    instead of base64, and unknown fields must be ignored. See
    https://opentelemetry.io/docs/specs/otlp/#json-protobuf-encoding
    """
    payload = json.loads(body)
    if not isinstance(payload, dict):
        raise json_format.ParseError("OTLP/JSON request body must be a JSON object")
    for resource_spans in _get_json_objects(payload, "resourceSpans", "resource_spans"):
        for scope_spans in _get_json_objects(resource_spans, "scopeSpans", "scope_spans"):
            for span in _get_json_objects(scope_spans, "spans"):
                for span_or_link in (span, *_get_json_objects(span, "links")):
                    for key in _OTLP_JSON_HEX_ID_KEYS:
                        if isinstance(hex_id := span_or_link.get(key), str):
                            span_or_link[key] = base64.b64encode(bytes.fromhex(hex_id)).decode()
    return json_format.ParseDict(payload, ExportTraceServiceRequest(), ignore_unknown_fields=True)


def _get_json_objects(json_object: dict[str, Any], *keys: str) -> list[dict[str, Any]]:
    """Return the objects in the list stored under the first of `keys` that holds a list.

    Anything else is left for ParseDict to reject.
    """
    for key in keys:
        if isinstance(items := json_object.get(key), list):
            return [item for item in items if isinstance(item, dict)]
    return []


async def _add_spans(
    req: ExportTraceServiceRequest,
    state: State,
    project_name_header: Optional[str] = None,
) -> None:
    """Ingest spans from an OTLP ExportTraceServiceRequest.

    The project name is resolved in the following order of precedence:
    1. The ``x-project-name`` HTTP header (if provided).
    2. The ``openinference.project.name`` OTLP resource attribute on each
       ``ResourceSpans`` message.
    3. The server default project (``DEFAULT_PROJECT_NAME``).
    """
    for resource_spans in req.resource_spans:
        project_name = (
            project_name_header
            if project_name_header is not None
            else get_project_name(resource_spans.resource.attributes)
        )
        for scope_span in resource_spans.scope_spans:
            for otlp_span in scope_span.spans:
                span = await run_in_threadpool(decode_otlp_span, otlp_span)
                await state.enqueue_span(span, project_name)


class TransferTracesRequestBody(V1RoutesBaseModel):
    trace_identifiers: list[str] = Field(
        min_length=1,
        description="The traces to transfer. Each identifier is either a trace ID (GlobalID) "
        "or an OpenTelemetry trace_id (hex string). Must be non-empty, and all traces must "
        "currently belong to the same source project.",
    )
    destination_project_identifier: str = Field(
        description="The destination project: either project ID (GlobalID) or project name."
    )


class TransferTracesData(V1RoutesBaseModel):
    transferred_trace_count: int = Field(
        description="The number of traces that were moved to the destination project."
    )
    destination_project_id: str = Field(
        description="The ID (GlobalID) of the project the traces were moved to."
    )


class TransferTracesResponseBody(ResponseBody[TransferTracesData]):
    pass


@router.post(
    "/traces/transfer",
    dependencies=[
        Depends(prevent_access_in_read_only_mode),
        Depends(restrict_access_by_viewers),
        Depends(is_not_locked),
    ],
    operation_id="transferTraces",
    summary="Transfer traces to a project",
    description=(
        "Move traces into a different project. This re-parents the traces rather than copying "
        "them, so they no longer appear under their original project. All traces must currently "
        "belong to the same source project."
    ),
    responses=add_errors_to_responses(
        [
            {"status_code": 404, "description": "Destination project or trace not found"},
            {"status_code": 422, "description": "Invalid request"},
        ]
    ),
)
async def transfer_traces(
    request: Request,
    request_body: TransferTracesRequestBody,
) -> TransferTracesResponseBody:
    # Each identifier may be a Trace GlobalID or an OpenTelemetry trace_id (hex string),
    # mirroring DELETE /traces/{trace_identifier}.
    trace_rowids: set[int] = set()
    otel_trace_ids: set[str] = set()
    for identifier in request_body.trace_identifiers:
        try:
            trace_rowids.add(
                from_global_id_with_expected_type(
                    GlobalID.from_id(identifier), TraceNodeType.__name__
                )
            )
        except ValueError:
            otel_trace_ids.add(identifier)
    dialect = SupportedSQLDialect(request.app.state.db.dialect.value)
    async with request.app.state.db() as session:
        project = await get_project_by_identifier(
            session, request_body.destination_project_identifier
        )
        traces = (
            await session.execute(
                select(
                    models.Trace.id,
                    models.Trace.trace_id,
                    models.Trace.project_rowid,
                    models.Trace.project_session_rowid,
                ).where(
                    or_(
                        models.Trace.id.in_(trace_rowids),
                        models.Trace.trace_id.in_(otel_trace_ids),
                    )
                )
            )
        ).all()
        found_rowids = {trace.id for trace in traces}
        found_otel_trace_ids = {trace.trace_id for trace in traces}
        if not (trace_rowids <= found_rowids and otel_trace_ids <= found_otel_trace_ids):
            raise HTTPException(detail="One or more traces not found", status_code=404)
        source_project_rowids = {trace.project_rowid for trace in traces}
        if await session.scalar(
            select(
                exists().where(
                    models.Project.id.in_(source_project_rowids),
                    models.Project.deleted_at.is_not(None),
                )
            )
        ):
            raise HTTPException(detail="One or more traces not found", status_code=404)
        # Mirrors the transferTracesToProject mutation: a transfer moves traces out of exactly
        # one source project, so a mixed-source request is ambiguous and is rejected.
        if len(source_project_rowids) > 1:
            raise HTTPException(
                detail="Cannot transfer traces from multiple projects",
                status_code=422,
            )
        # Also mirrors the mutation: a moved trace would stay in its source project's session,
        # so deleting the source project would delete the trace from the destination.
        if any(trace.project_session_rowid is not None for trace in traces):
            raise HTTPException(
                detail=(
                    "Cannot transfer traces attached to a session; remove the session "
                    "association before transferring them"
                ),
                status_code=422,
            )

        involved_project_ids = sorted({*source_project_rowids, project.id})
        live_projects_stmt = (
            select(models.Project.id)
            .where(
                models.Project.id.in_(involved_project_ids),
                models.Project.deleted_at.is_(None),
            )
            .order_by(models.Project.id.asc())
        )
        if dialect is SupportedSQLDialect.POSTGRESQL:
            live_projects_stmt = live_projects_stmt.with_for_update(read=True)
        live_project_ids = set(await session.scalars(live_projects_stmt))
        if project.id not in live_project_ids:
            raise HTTPException(detail="Destination project not found", status_code=404)
        if not (source_project_rowids <= live_project_ids):
            raise HTTPException(detail="One or more traces not found", status_code=404)

        result = await session.execute(
            update(models.Trace)
            .where(
                models.Trace.id.in_(found_rowids),
                models.Trace.project_rowid.in_(source_project_rowids),
            )
            .values(project_rowid=project.id)
        )
    # Invalidate per-project cached aggregates (record counts, token counts/costs, latency
    # quantiles, time ranges) for both the source and destination projects.
    request.state.event_queue.put(SpanDeleteEvent(tuple({*source_project_rowids, project.id})))
    return TransferTracesResponseBody(
        data=TransferTracesData(
            transferred_trace_count=result.rowcount,
            destination_project_id=str(GlobalID(ProjectNodeType.__name__, str(project.id))),
        )
    )


@router.delete(
    "/traces/{trace_identifier}",
    operation_id="deleteTrace",
    summary="Delete a trace by identifier",
    description=(
        "Delete an entire trace by its identifier. The identifier can be either:\n"
        "1. A Relay node ID (base64-encoded)\n"
        "2. An OpenTelemetry trace_id (hex string)\n\n"
        "This will permanently remove all spans in the trace and their associated data."
    ),
    responses=add_errors_to_responses([404]),
    status_code=204,  # No Content for successful deletion
)
async def delete_trace(
    request: Request,
    trace_identifier: str = Path(
        description="The trace identifier: either a relay GlobalID or OpenTelemetry trace_id"
    ),
) -> None:
    """
    Delete a trace by identifier (relay GlobalID or OpenTelemetry trace_id).

    This endpoint will:
    1. Delete the trace by identifier (relay GlobalID or OpenTelemetry trace_id)
    2. Get project_id from the deletion for cache invalidation
    3. Trigger cache invalidation events
    4. Return 204 No Content on success

    Note: This deletes the entire trace, including all spans, which maintains data consistency
    and avoids orphaned spans or inconsistent cached cumulative fields.
    """
    async with request.app.state.db() as session:
        # Try to parse as GlobalID first, then fall back to trace_id
        try:
            trace_rowid = from_global_id_with_expected_type(
                GlobalID.from_id(trace_identifier),
                "Trace",
            )
            # Address by database rowid
            trace_filter = models.Trace.id == trace_rowid
            error_detail = f"Trace with relay ID '{trace_identifier}' not found"
        except Exception:
            # Address by OpenTelemetry trace_id
            trace_filter = models.Trace.trace_id == trace_identifier
            error_detail = f"Trace with trace_id '{trace_identifier}' not found"

        project_id = await session.scalar(
            select(models.Trace.project_rowid)
            .join(models.Project, models.Trace.project_rowid == models.Project.id)
            .where(trace_filter, models.Project.deleted_at.is_(None))
        )

        if project_id is None:
            raise HTTPException(
                status_code=404,
                detail=error_detail,
            )

        await delete_traces(
            session,
            and_(
                trace_filter,
                exists().where(
                    models.Project.id == models.Trace.project_rowid,
                    models.Project.deleted_at.is_(None),
                ),
            ),
        )

    # Trigger cache invalidation event
    request.state.event_queue.put(SpanDeleteEvent((project_id,)))

    # Return 204 No Content (successful deletion with no response body)
    return None
