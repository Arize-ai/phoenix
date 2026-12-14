import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from phoenix.server.api.events.event_payloads import EVENT_PAYLOAD_MODELS, EventEnvelope
from phoenix.server.api.openapi.schema import get_openapi_schema
from phoenix.server.api.openapi.webhook_definitions import list_event_types

_CONVERT_WEBHOOKS_SCRIPT_PATH = (
    Path(__file__).parents[5] / "scripts" / "ci" / "convert_webhooks_to_paths.py"
)

# The REST operation that returns the same resource as each event payload's `data`.
_REST_OPERATION_ID_BY_PAYLOAD_MODEL_NAME = {
    "ProjectEvent": "getProject",
    "DatasetEvent": "listDatasets",
    "DatasetVersionEvent": "listDatasetVersionsByDatasetId",
    "ExperimentEvent": "getExperiment",
    "PromptEvent": "getPrompts",
    "PromptVersionEvent": "getPromptVersionByPromptVersionId",
    "PromptVersionTagEvent": "getPromptVersionTags",
    "DecisionEvent": "getDecision",
    "DecisionVersionEvent": "getDecisionVersionByDecisionVersionId",
    "DecisionVersionTagEvent": "getDecisionVersionTags",
    "EvaluatorEvent": "getEvaluator",
    "ProjectEvaluatorEvent": "getProjectEvaluator",
    "DatasetEvaluatorEvent": "getDatasetEvaluator",
    "AnnotationConfigEvent": "getAnnotationConfig",
    "UserEvent": "getUsers",
    "UserApiKeyEvent": "getAllUserApiKeys",
    "SystemApiKeyEvent": "getSystemApiKeys",
    "CustomModelProviderEvent": "getCustomModelProviders",
    "SandboxConfigEvent": "getSandboxConfigs",
}


@pytest.fixture(scope="module")
def openapi_schema() -> dict[str, Any]:
    return get_openapi_schema()


def test_get_openapi_schema() -> None:
    # ensures schema can be generated on both pydantic v1 and v2
    assert isinstance(get_openapi_schema(), dict)


def test_webhooks_declare_every_event_type(openapi_schema: dict[str, Any]) -> None:
    expected_event_types = {
        event_type
        for payload_model in EVENT_PAYLOAD_MODELS
        for event_type in list_event_types(payload_model)
    }
    assert set(openapi_schema["webhooks"]) == expected_event_types
    for payload_model in EVENT_PAYLOAD_MODELS:
        for event_type in list_event_types(payload_model):
            request_schema = openapi_schema["webhooks"][event_type]["post"]["requestBody"][
                "content"
            ]["application/json"]["schema"]
            assert request_schema == {"$ref": f"#/components/schemas/{payload_model.__name__}"}


def test_every_event_payload_has_a_matching_rest_operation() -> None:
    assert {payload_model.__name__ for payload_model in EVENT_PAYLOAD_MODELS} == set(
        _REST_OPERATION_ID_BY_PAYLOAD_MODEL_NAME
    )


@pytest.mark.parametrize(
    "payload_model", EVENT_PAYLOAD_MODELS, ids=lambda payload_model: payload_model.__name__
)
def test_event_payload_data_matches_rest_response_data(
    openapi_schema: dict[str, Any],
    payload_model: type[EventEnvelope],
) -> None:
    component_schemas = openapi_schema["components"]["schemas"]
    payload_data_schema = component_schemas[payload_model.__name__]["properties"]["data"]
    rest_operation_id = _REST_OPERATION_ID_BY_PAYLOAD_MODEL_NAME[payload_model.__name__]
    rest_data_schema = _get_rest_response_resource_schema(
        openapi_schema=openapi_schema, operation_id=rest_operation_id
    )
    assert _without_annotations(payload_data_schema) == _without_annotations(rest_data_schema)


def test_convert_webhooks_to_paths_returns_each_payload_as_a_response(
    openapi_schema: dict[str, Any],
) -> None:
    convert_webhooks_script = _load_convert_webhooks_script()
    converted_schema = convert_webhooks_script.convert_webhooks_to_paths(openapi_schema)
    assert "webhooks" not in converted_schema
    assert converted_schema["components"] == openapi_schema["components"]
    assert set(converted_schema["paths"]) == {
        f"/webhooks/{webhook_name}" for webhook_name in openapi_schema["webhooks"]
    }
    for webhook_name, operations in openapi_schema["webhooks"].items():
        converted_operation = converted_schema["paths"][f"/webhooks/{webhook_name}"]["get"]
        assert "requestBody" not in converted_operation
        assert (
            converted_operation["responses"]["200"]["content"]
            == operations["post"]["requestBody"]["content"]
        )


def _get_rest_response_resource_schema(
    *, openapi_schema: dict[str, Any], operation_id: str
) -> dict[str, Any]:
    operations = [
        operation
        for path_operations in openapi_schema["paths"].values()
        for operation in path_operations.values()
        if operation.get("operationId") == operation_id
    ]
    assert len(operations) == 1, f"expected one REST operation named {operation_id}"
    response_body_ref = operations[0]["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ]
    response_body_name = response_body_ref.removeprefix("#/components/schemas/")
    data_schema: dict[str, Any] = openapi_schema["components"]["schemas"][response_body_name][
        "properties"
    ]["data"]
    if data_schema.get("type") == "array":
        return data_schema["items"]  # type: ignore[no-any-return]
    return data_schema


def _without_annotations(schema: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in schema.items() if key not in ("title", "description")}


def _load_convert_webhooks_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "convert_webhooks_to_paths", _CONVERT_WEBHOOKS_SCRIPT_PATH
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
