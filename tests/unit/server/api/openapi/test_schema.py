from datetime import datetime, timezone
from typing import Any

import pytest
from pydantic import ValidationError

from phoenix.server.api.events.event_payloads import (
    EVENT_PAYLOAD_MODELS,
    Event,
    ProjectEvent,
    WebhookTestEvent,
)
from phoenix.server.api.events.event_types import EventAction, EventResource, EventType
from phoenix.server.api.openapi.schema import get_openapi_schema
from phoenix.server.api.openapi.webhook_definitions import list_event_types

_RESOURCE_PAYLOAD_MODELS = tuple(
    payload_model for payload_model in EVENT_PAYLOAD_MODELS if payload_model is not WebhookTestEvent
)

# The REST operation that returns the same resource as the object in each event's `data`.
_REST_OPERATION_ID_BY_RESOURCE = {
    EventResource.PROJECT: "getProject",
    EventResource.DATASET: "listDatasets",
    EventResource.DATASET_VERSION: "listDatasetVersionsByDatasetId",
    EventResource.EXPERIMENT: "getExperiment",
    EventResource.PROMPT: "getPrompts",
    EventResource.PROMPT_VERSION: "getPromptVersionByPromptVersionId",
    EventResource.PROMPT_VERSION_TAG: "getPromptVersionTags",
    EventResource.DECISION: "getDecision",
    EventResource.DECISION_VERSION: "getDecisionVersionByDecisionVersionId",
    EventResource.DECISION_VERSION_TAG: "getDecisionVersionTags",
    EventResource.EVALUATOR: "getEvaluator",
    EventResource.PROJECT_EVALUATOR: "getProjectEvaluator",
    EventResource.DATASET_EVALUATOR: "getDatasetEvaluator",
    EventResource.ANNOTATION_CONFIG: "getAnnotationConfig",
    EventResource.USER: "getUsers",
    EventResource.USER_API_KEY: "getAllUserApiKeys",
    EventResource.SYSTEM_API_KEY: "getSystemApiKeys",
    EventResource.CUSTOM_MODEL_PROVIDER: "getCustomModelProviders",
    EventResource.SANDBOX_CONFIG: "getSandboxConfigs",
}

# The parents beside the object in `data`, as the webhooks spec lists them: `True` for a
# reference with an `id` and a `name`, `False` for one with an `id` only.
_PARENT_NAMED_BY_PARENT_KEY_BY_RESOURCE: dict[EventResource, dict[str, bool]] = {
    EventResource.PROJECT: {},
    EventResource.DATASET: {},
    EventResource.DATASET_VERSION: {"dataset": True},
    EventResource.EXPERIMENT: {"dataset": True},
    EventResource.PROMPT: {},
    EventResource.PROMPT_VERSION: {"prompt": True},
    EventResource.PROMPT_VERSION_TAG: {"prompt_version": False, "prompt": True},
    EventResource.DECISION: {},
    EventResource.DECISION_VERSION: {"decision": True},
    EventResource.DECISION_VERSION_TAG: {"decision_version": False, "decision": True},
    EventResource.EVALUATOR: {},
    EventResource.PROJECT_EVALUATOR: {"project": True, "evaluator": True},
    EventResource.DATASET_EVALUATOR: {"dataset": True, "evaluator": True},
    EventResource.ANNOTATION_CONFIG: {},
    EventResource.USER: {},
    EventResource.USER_API_KEY: {},
    EventResource.SYSTEM_API_KEY: {},
    EventResource.CUSTOM_MODEL_PROVIDER: {},
    EventResource.SANDBOX_CONFIG: {},
}

_SCHEMA_REF_PREFIX = "#/components/schemas/"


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


@pytest.mark.parametrize(
    "payload_model", EVENT_PAYLOAD_MODELS, ids=lambda payload_model: payload_model.__name__
)
def test_event_payload_has_the_event_fields_at_the_top_level(
    openapi_schema: dict[str, Any],
    payload_model: type[Event],
) -> None:
    payload_schema = openapi_schema["components"]["schemas"][payload_model.__name__]
    assert list(payload_schema["properties"]) == [
        "id",
        "type",
        "resource_type",
        "action",
        "timestamp",
        "actor",
        "data",
    ]
    assert payload_schema["required"] == [
        "id",
        "type",
        "resource_type",
        "action",
        "timestamp",
        "data",
    ]


@pytest.mark.parametrize(
    "payload_model", EVENT_PAYLOAD_MODELS, ids=lambda payload_model: payload_model.__name__
)
def test_event_payload_resource_type_and_action_are_the_halves_of_its_types(
    openapi_schema: dict[str, Any],
    payload_model: type[Event],
) -> None:
    properties = openapi_schema["components"]["schemas"][payload_model.__name__]["properties"]
    event_types = list_event_types(payload_model)
    assert _list_allowed_values(properties["type"]) == [
        event_type.value for event_type in event_types
    ]
    assert _list_allowed_values(properties["resource_type"]) == [event_types[0].resource.value]
    assert _list_allowed_values(properties["action"]) == [
        event_type.action.value for event_type in event_types
    ]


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
                    {"$ref": f"{_SCHEMA_REF_PREFIX}{payload_model.__name__}"},
                    {
                        "type": "object",
                        "properties": {
                            "type": {"const": event_type.value},
                            "resource_type": {"const": event_type.resource.value},
                            "action": {"const": event_type.action.value},
                        },
                        "required": ["type", "resource_type", "action"],
                    },
                ]
            }


def test_event_payload_rejects_a_type_that_is_not_its_resource_type_and_action() -> None:
    with pytest.raises(ValidationError, match="joined by a dot"):
        ProjectEvent.model_validate(
            {
                **_build_project_event_fields(),
                "type": EventType.PROJECT_CREATED,
                "action": EventAction.DELETED,
            }
        )


def test_every_webhook_is_described_as_experimental(openapi_schema: dict[str, Any]) -> None:
    for event_type_value, operations in openapi_schema["webhooks"].items():
        description = operations["post"]["description"]
        assert "experimental" in description.lower(), event_type_value
        assert "may change in any release" in description, event_type_value


def test_every_resource_has_a_matching_rest_operation_and_parents() -> None:
    resources = {
        list_event_types(payload_model)[0].resource for payload_model in _RESOURCE_PAYLOAD_MODELS
    }
    assert resources == set(_REST_OPERATION_ID_BY_RESOURCE)
    assert resources == set(_PARENT_NAMED_BY_PARENT_KEY_BY_RESOURCE)


@pytest.mark.parametrize(
    "payload_model", _RESOURCE_PAYLOAD_MODELS, ids=lambda payload_model: payload_model.__name__
)
def test_event_payload_object_is_under_its_resource_type_and_matches_rest_response(
    openapi_schema: dict[str, Any],
    payload_model: type[Event],
) -> None:
    resource = list_event_types(payload_model)[0].resource
    data_schema = _get_payload_data_schema(
        openapi_schema=openapi_schema, payload_model_name=payload_model.__name__
    )
    assert resource.value in data_schema["required"]
    rest_data_schema = _get_rest_response_resource_schema(
        openapi_schema=openapi_schema, operation_id=_REST_OPERATION_ID_BY_RESOURCE[resource]
    )
    assert _without_annotations(data_schema["properties"][resource.value]) == (
        _without_annotations(rest_data_schema)
    )


@pytest.mark.parametrize(
    "payload_model", _RESOURCE_PAYLOAD_MODELS, ids=lambda payload_model: payload_model.__name__
)
def test_event_payload_data_holds_the_parents_of_its_object(
    openapi_schema: dict[str, Any],
    payload_model: type[Event],
) -> None:
    component_schemas = openapi_schema["components"]["schemas"]
    resource = list_event_types(payload_model)[0].resource
    expected_named_by_parent_key = _PARENT_NAMED_BY_PARENT_KEY_BY_RESOURCE[resource]
    data_schema = _get_payload_data_schema(
        openapi_schema=openapi_schema, payload_model_name=payload_model.__name__
    )
    assert set(data_schema["properties"]) == {resource.value, *expected_named_by_parent_key}
    assert set(data_schema["required"]) == set(data_schema["properties"])
    for parent_key, is_named in expected_named_by_parent_key.items():
        parent_schema = component_schemas[_get_ref_name(data_schema["properties"][parent_key])]
        expected_fields = ["id", "name"] if is_named else ["id"]
        assert list(parent_schema["properties"]) == expected_fields, parent_key
        assert parent_schema["required"] == expected_fields, parent_key


@pytest.mark.parametrize(
    "payload_model", EVENT_PAYLOAD_MODELS, ids=lambda payload_model: payload_model.__name__
)
def test_event_payload_actor_is_an_optional_non_nullable_union_on_type(
    openapi_schema: dict[str, Any],
    payload_model: type[Event],
) -> None:
    component_schemas = openapi_schema["components"]["schemas"]
    payload_schema = component_schemas[payload_model.__name__]
    actor_schema = payload_schema["properties"]["actor"]
    assert "actor" not in payload_schema["required"]
    assert "anyOf" not in actor_schema
    assert "default" not in actor_schema
    assert actor_schema["discriminator"]["propertyName"] == "type"
    fields_by_actor_type = {}
    for actor_type, actor_ref in actor_schema["discriminator"]["mapping"].items():
        actor_component = component_schemas[actor_ref.removeprefix(_SCHEMA_REF_PREFIX)]
        assert actor_component["properties"]["type"]["const"] == actor_type
        assert actor_component["required"] == list(actor_component["properties"])
        fields_by_actor_type[actor_type] = list(actor_component["properties"])
    assert fields_by_actor_type == {
        "user": ["type", "id", "username"],
        "system_api_key": ["type", "id", "name"],
        "system": ["type"],
    }
    assert sorted(_get_ref_name(option) for option in actor_schema["oneOf"]) == sorted(
        ref.removeprefix(_SCHEMA_REF_PREFIX)
        for ref in actor_schema["discriminator"]["mapping"].values()
    )


def test_event_payload_omits_actor_when_there_is_none() -> None:
    event = ProjectEvent.model_validate(_build_project_event_fields())
    assert "actor" not in event.model_dump(mode="json")
    assert "actor" not in event.model_dump_json()


def test_event_payload_includes_actor_when_there_is_one() -> None:
    event = ProjectEvent.model_validate(
        {
            **_build_project_event_fields(),
            "actor": {"type": "user", "id": "VXNlcjoz", "username": "ana"},
        }
    )
    assert event.model_dump(mode="json")["actor"] == {
        "type": "user",
        "id": "VXNlcjoz",
        "username": "ana",
    }


def test_webhook_test_event_has_an_empty_data(openapi_schema: dict[str, Any]) -> None:
    assert list_event_types(WebhookTestEvent) == (EventType.WEBHOOK_TEST,)
    assert EventType.WEBHOOK_TEST.resource is EventResource.WEBHOOK
    assert EventType.WEBHOOK_TEST.action is EventAction.TEST
    data_schema = _get_payload_data_schema(
        openapi_schema=openapi_schema, payload_model_name=WebhookTestEvent.__name__
    )
    assert data_schema["properties"] == {}
    assert "required" not in data_schema
    event = WebhookTestEvent.model_validate(
        {
            "id": "msg_test",
            "type": "webhook.test",
            "resource_type": "webhook",
            "action": "test",
            "timestamp": datetime(2026, 12, 15, tzinfo=timezone.utc),
            "data": {},
        }
    )
    assert event.model_dump(mode="json")["data"] == {}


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
    data_schema = _get_payload_data_schema(
        openapi_schema=openapi_schema, payload_model_name=payload_model_name
    )
    for property_schema in data_schema["properties"].values():
        object_schema = component_schemas[_get_ref_name(property_schema)]
        assert secret_property_name not in object_schema["properties"]


def _build_project_event_fields() -> dict[str, Any]:
    return {
        "id": "msg_2qP7xK8vZt4mWc",
        "type": EventType.PROJECT_CREATED,
        "resource_type": EventResource.PROJECT,
        "action": EventAction.CREATED,
        "timestamp": datetime(2026, 12, 15, tzinfo=timezone.utc),
        "data": {"project": {"id": "UHJvamVjdDox", "name": "default"}},
    }


def _list_allowed_values(property_schema: dict[str, Any]) -> list[str]:
    if "const" in property_schema:
        return [property_schema["const"]]
    return list(property_schema["enum"])


def _get_ref_name(property_schema: dict[str, Any]) -> str:
    ref: str = property_schema["$ref"]
    return ref.removeprefix(_SCHEMA_REF_PREFIX)


def _get_payload_data_schema(
    *, openapi_schema: dict[str, Any], payload_model_name: str
) -> dict[str, Any]:
    component_schemas = openapi_schema["components"]["schemas"]
    data_property = component_schemas[payload_model_name]["properties"]["data"]
    data_schema: dict[str, Any] = component_schemas[_get_ref_name(data_property)]
    return data_schema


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
    response_body_name = response_body_ref.removeprefix(_SCHEMA_REF_PREFIX)
    data_schema: dict[str, Any] = openapi_schema["components"]["schemas"][response_body_name][
        "properties"
    ]["data"]
    if data_schema.get("type") == "array":
        return data_schema["items"]  # type: ignore[no-any-return]
    return data_schema


def _without_annotations(schema: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in schema.items() if key not in ("title", "description")}
