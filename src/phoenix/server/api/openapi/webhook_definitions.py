"""Webhook declarations for the `webhooks` section of the OpenAPI schema."""

import inspect
from copy import deepcopy
from typing import Any, Callable, get_args

from fastapi import APIRouter, Response

from phoenix.server.api.events.event_payloads import EVENT_PAYLOAD_MODELS, EventEnvelope
from phoenix.server.api.events.event_types import EventType


def list_event_types(payload_model: type[EventEnvelope]) -> tuple[EventType, ...]:
    """Return the event types a payload model carries, such as `EventType.PROJECT_CREATED`."""
    return get_args(payload_model.model_fields["type"].annotation)


def create_webhooks_router() -> APIRouter:
    """Return a router with one webhook per event type, to pass to `get_openapi(webhooks=...)`.

    The router only declares the requests Phoenix sends. It is never mounted on the app.
    """
    router = APIRouter(tags=["webhooks"])
    for payload_model in EVENT_PAYLOAD_MODELS:
        for event_type in list_event_types(payload_model):
            router.add_api_route(
                path=event_type.value,
                endpoint=_create_receiver_endpoint(payload_model),
                methods=["POST"],
                operation_id=_convert_to_camel_case(event_type.name),
                summary=(
                    f"{event_type.resource.value.replace('_', ' ').capitalize()} "
                    f"{event_type.action.value}"
                ),
                response_class=Response,
                response_description="Return any 2xx status to acknowledge the event.",
                # Declaring a default response stops FastAPI from adding its own 422
                # validation error, which receivers never return.
                responses={
                    "default": {
                        "description": "Phoenix treats any status other than 2xx as a "
                        "failed delivery."
                    }
                },
            )
    return router


def restrict_webhook_payloads_to_their_event_type(
    *, openapi_schema: dict[str, Any]
) -> dict[str, Any]:
    """Return a copy of the schema in which each webhook's payload allows only its own type.

    A payload model covers every action on its resource, so on its own the `project.created`
    webhook would also accept a `type` of `project.deleted`.
    """
    result = deepcopy(openapi_schema)
    for event_type_value, operations in result.get("webhooks", {}).items():
        content = operations["post"]["requestBody"]["content"]["application/json"]
        content["schema"] = {
            "allOf": [
                content["schema"],
                {
                    "type": "object",
                    "properties": {"type": {"const": event_type_value}},
                    "required": ["type"],
                },
            ]
        }
    return result


def _create_receiver_endpoint(payload_model: type[EventEnvelope]) -> Callable[..., None]:
    def receive_event(payload: EventEnvelope) -> None: ...

    # FastAPI reads the request body schema from the endpoint's signature.
    receive_event.__signature__ = inspect.Signature(  # type: ignore[attr-defined]
        [
            inspect.Parameter(
                "payload",
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
                annotation=payload_model,
            )
        ],
        return_annotation=None,
    )
    return receive_event


def _convert_to_camel_case(screaming_snake_case: str) -> str:
    first_word, *other_words = screaming_snake_case.lower().split("_")
    return first_word + "".join(word.capitalize() for word in other_words)
