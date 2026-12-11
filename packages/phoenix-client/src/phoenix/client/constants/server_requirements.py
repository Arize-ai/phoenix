from __future__ import annotations

from phoenix.client.utils.server_requirements import (
    ParameterRequirement,
    RouteRequirement,
    Version,
)

GET_SESSION = RouteRequirement(
    method="GET",
    path="/v1/sessions/{session_id}",
    min_server_version=Version(13, 5, 0),
)

DELETE_SESSION = RouteRequirement(
    method="DELETE",
    path="/v1/sessions/{session_id}",
    min_server_version=Version(13, 13, 0),
)

DELETE_SESSIONS = RouteRequirement(
    method="POST",
    path="/v1/sessions/delete",
    min_server_version=Version(13, 13, 0),
)

LIST_PROJECT_SESSIONS = RouteRequirement(
    method="GET",
    path="/v1/projects/{project_id}/sessions",
    min_server_version=Version(13, 5, 0),
)

LIST_SESSIONS_FILTER_EXPRESSION = ParameterRequirement(
    parameter_name="filter",
    parameter_location="query",
    route="GET /v1/projects/{id}/sessions",
    min_server_version=Version(20, 12, 0),
)

ANNOTATE_SESSIONS = RouteRequirement(
    method="POST",
    path="/v1/session_annotations",
    min_server_version=Version(12, 0, 0),
)

GET_SPANS_TRACE_IDS = ParameterRequirement(
    parameter_name="trace_id",
    parameter_location="query",
    route="GET /v1/projects/{id}/spans",
    min_server_version=Version(13, 9, 0),
)

GET_SPANS_SPAN_IDS = ParameterRequirement(
    parameter_name="span_id",
    parameter_location="query",
    route="GET /v1/projects/{id}/spans",
    min_server_version=Version(19, 6, 0),
)

GET_SPANS_FILTERS = ParameterRequirement(
    parameter_name="span_kind",
    parameter_location="query",
    route="GET /v1/projects/{id}/spans",
    min_server_version=Version(13, 15, 0),
)

GET_SPANS_BY_ATTRIBUTE = ParameterRequirement(
    parameter_name="attribute",
    parameter_location="query",
    route="GET /v1/projects/{id}/spans",
    min_server_version=Version(14, 9, 0),
)

LIST_PROJECT_TRACES = RouteRequirement(
    method="GET",
    path="/v1/projects/{project_identifier}/traces",
    min_server_version=Version(13, 15, 0),
)

GET_TRACES_FILTERS = ParameterRequirement(
    parameter_name="error",
    parameter_location="query",
    route="GET /v1/projects/{id}/traces",
    min_server_version=Version(20, 8, 0),
    description=(
        "The 'error', 'min_latency_ms', and 'max_latency_ms' query parameters "
        "on GET /v1/projects/{id}/traces"
    ),
)

GET_TRACES_FILTER_EXPRESSION = ParameterRequirement(
    parameter_name="filter",
    parameter_location="query",
    route="GET /v1/projects/{id}/traces",
    min_server_version=Version(20, 12, 0),
)

DATASET_UPLOAD_EXAMPLE_IDS = ParameterRequirement(
    parameter_name="example_ids",
    parameter_location="body",
    route="POST /v1/datasets/upload",
    min_server_version=Version(15, 0, 0),
)

DATASET_UPLOAD_EXAMPLE_ID_KEY = ParameterRequirement(
    parameter_name="example_id_key",
    parameter_location="form",
    route="POST /v1/datasets/upload",
    min_server_version=Version(15, 0, 0),
)

DATASET_UPLOAD_SPLIT_KEY = ParameterRequirement(
    parameter_name="split_key",
    parameter_location="form",
    route="POST /v1/datasets/upload",
    min_server_version=Version(15, 0, 0),
)

CREATE_DATASET_SPLIT = RouteRequirement(
    method="POST",
    path="/v1/datasets/{dataset_identifier}/splits",
    min_server_version=Version(19, 20, 0),
)

UPDATE_DATASET_SPLIT = RouteRequirement(
    method="PATCH",
    path="/v1/datasets/{dataset_identifier}/splits/{split_id}",
    min_server_version=Version(19, 20, 0),
)

DELETE_DATASET_SPLIT = RouteRequirement(
    method="DELETE",
    path="/v1/datasets/{dataset_identifier}/splits/{split_id}",
    min_server_version=Version(19, 20, 0),
)

CREATE_PROMPT_VERSION_METADATA = ParameterRequirement(
    parameter_name="metadata",
    parameter_location="body",
    route="POST /v1/prompts",
    min_server_version=Version(20, 10, 0),
    description="Prompt version metadata on POST /v1/prompts",
)

CREATE_PROMPT_TAGS = ParameterRequirement(
    parameter_name="tags",
    parameter_location="body",
    route="POST /v1/prompts",
    min_server_version=Version(22, 2, 0),
)

PATCH_PROMPT = RouteRequirement(
    method="PATCH",
    path="/v1/prompts/{prompt_identifier}",
    min_server_version=Version(19, 18, 0),
)

CREATE_PROMPT_CUSTOM_PROVIDER = ParameterRequirement(
    parameter_name="custom_provider_id",
    parameter_location="body",
    route="POST /v1/prompts",
    min_server_version=Version(23, 0, 0),
    description="Prompt versions that target a custom model provider",
)

DELETE_PROMPT = RouteRequirement(
    method="DELETE",
    path="/v1/prompts/{prompt_identifier}",
    min_server_version=Version(13, 20, 0),
)

GET_SPANS_SORT = ParameterRequirement(
    parameter_name="sort",
    parameter_location="query",
    route="GET /v1/projects/{id}/spans",
    min_server_version=Version(20, 16, 0),
)

GET_SPANS_ORDER = ParameterRequirement(
    parameter_name="order",
    parameter_location="query",
    route="GET /v1/projects/{id}/spans",
    min_server_version=Version(20, 16, 0),
)

UPSERT_OR_DELETE_SECRETS = RouteRequirement(
    method="PUT",
    path="/v1/secrets",
    min_server_version=Version(13, 21, 0),
)

GET_EVALUATOR = RouteRequirement(
    method="GET",
    path="/v1/evaluators/{evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

PATCH_EVALUATOR = RouteRequirement(
    method="PATCH",
    path="/v1/evaluators/{evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

CREATE_EVALUATOR_VERSION = RouteRequirement(
    method="POST",
    path="/v1/evaluators/{evaluator_id}/versions",
    min_server_version=Version(23, 0, 0),
)

LIST_EVALUATORS = RouteRequirement(
    method="GET",
    path="/v1/evaluators",
    min_server_version=Version(23, 0, 0),
)

LIST_EVALUATOR_VERSIONS = RouteRequirement(
    method="GET",
    path="/v1/evaluators/{evaluator_id}/versions",
    min_server_version=Version(23, 0, 0),
)

CREATE_EVALUATOR = RouteRequirement(
    method="POST",
    path="/v1/evaluators",
    min_server_version=Version(23, 0, 0),
)

LIST_SANDBOX_CONFIGS = RouteRequirement(
    method="GET",
    path="/v1/sandbox_configs",
    min_server_version=Version(23, 0, 0),
)

DELETE_EVALUATOR = RouteRequirement(
    method="DELETE",
    path="/v1/evaluators/{evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

CREATE_DATASET_EVALUATOR = RouteRequirement(
    method="POST",
    path="/v1/datasets/{dataset_identifier}/evaluators",
    min_server_version=Version(23, 0, 0),
)

LIST_DATASET_EVALUATORS = RouteRequirement(
    method="GET",
    path="/v1/datasets/{dataset_identifier}/evaluators",
    min_server_version=Version(23, 0, 0),
)

GET_DATASET_EVALUATOR = RouteRequirement(
    method="GET",
    path="/v1/dataset_evaluators/{dataset_evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

PATCH_DATASET_EVALUATOR = RouteRequirement(
    method="PATCH",
    path="/v1/dataset_evaluators/{dataset_evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

DELETE_DATASET_EVALUATOR = RouteRequirement(
    method="DELETE",
    path="/v1/dataset_evaluators/{dataset_evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

DELETE_DATASET_EVALUATORS = RouteRequirement(
    method="DELETE",
    path="/v1/datasets/{dataset_id}/evaluators",
    min_server_version=Version(23, 0, 0),
)

CREATE_PROJECT_EVALUATOR = RouteRequirement(
    method="POST",
    path="/v1/projects/{project_identifier}/evaluators",
    min_server_version=Version(23, 0, 0),
)

LIST_PROJECT_EVALUATORS = RouteRequirement(
    method="GET",
    path="/v1/projects/{project_identifier}/evaluators",
    min_server_version=Version(23, 0, 0),
)

GET_PROJECT_EVALUATOR = RouteRequirement(
    method="GET",
    path="/v1/project_evaluators/{project_evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

PATCH_PROJECT_EVALUATOR = RouteRequirement(
    method="PATCH",
    path="/v1/project_evaluators/{project_evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

DELETE_PROJECT_EVALUATOR = RouteRequirement(
    method="DELETE",
    path="/v1/project_evaluators/{project_evaluator_id}",
    min_server_version=Version(23, 0, 0),
)

DELETE_PROJECT_EVALUATORS = RouteRequirement(
    method="DELETE",
    path="/v1/projects/{project_identifier}/evaluators",
    min_server_version=Version(23, 0, 0),
)
