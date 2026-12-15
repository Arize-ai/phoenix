from typing import Any

import pytest

from phoenix.server.api.events.event_payloads import EVENT_PAYLOAD_MODELS, EventEnvelope
from phoenix.server.api.events.event_types import EventResource, EventType
from phoenix.server.api.openapi.schema import get_openapi_schema
from phoenix.server.api.openapi.webhook_definitions import list_event_types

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


@pytest.mark.parametrize("event_type", EventType, ids=lambda event_type: event_type.value)
def test_event_type_is_a_resource_and_an_action(event_type: EventType) -> None:
    assert event_type.value == f"{event_type.resource.value}.{event_type.action.value}"
    assert event_type.name == event_type.value.replace(".", "_").upper()


def test_every_event_type_belongs_to_exactly_one_payload_model() -> None:
    event_types = [
        event_type
        for payload_model in EVENT_PAYLOAD_MODELS
        for event_type in list_event_types(payload_model)
    ]
    assert sorted(event_types) == sorted(EventType)


def test_every_payload_model_covers_exactly_one_resource() -> None:
    resources: list[EventResource] = []
    for payload_model in EVENT_PAYLOAD_MODELS:
        payload_resources = {event_type.resource for event_type in list_event_types(payload_model)}
        assert len(payload_resources) == 1, payload_model.__name__
        resources.extend(payload_resources)
    assert sorted(resources) == sorted(EventResource)


def test_each_webhook_payload_allows_only_its_own_event_type(
    openapi_schema: dict[str, Any],
) -> None:
    assert set(openapi_schema["webhooks"]) == {event_type.value for event_type in EventType}
    for payload_model in EVENT_PAYLOAD_MODELS:
        for event_type in list_event_types(payload_model):
            request_schema = openapi_schema["webhooks"][event_type.value]["post"]["requestBody"][
                "content"
            ]["application/json"]["schema"]
            assert request_schema == {
                "allOf": [
                    {"$ref": f"#/components/schemas/{payload_model.__name__}"},
                    {
                        "type": "object",
                        "properties": {"type": {"const": event_type.value}},
                        "required": ["type"],
                    },
                ]
            }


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


@pytest.mark.parametrize(
    "payload_model_name, secret_property_name",
    [
        ("UserApiKeyEvent", "key"),
        ("SystemApiKeyEvent", "key"),
        ("CustomModelProviderEvent", "config"),
    ],
)
def test_event_payload_data_never_contains_secrets(
    openapi_schema: dict[str, Any],
    payload_model_name: str,
    secret_property_name: str,
) -> None:
    component_schemas = openapi_schema["components"]["schemas"]
    data_schema_ref = component_schemas[payload_model_name]["properties"]["data"]["$ref"]
    data_schema = component_schemas[data_schema_ref.removeprefix("#/components/schemas/")]
    assert secret_property_name not in data_schema["properties"]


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
