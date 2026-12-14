"""Webhook declarations for the `webhooks` section of the OpenAPI schema."""

import inspect
from typing import Callable, get_args

from fastapi import APIRouter, Response

from phoenix.server.api.events.event_payloads import EVENT_PAYLOAD_MODELS, EventEnvelope


def list_event_types(payload_model: type[EventEnvelope]) -> tuple[str, ...]:
    """Return the event types a payload model carries, such as ``project.created``."""
    return get_args(payload_model.model_fields["type"].annotation)


def create_webhooks_router() -> APIRouter:
    """Return a router with one webhook per event type, to pass to `get_openapi(webhooks=...)`.

    The router only declares the requests Phoenix sends. It is never mounted on the app.
    """
    router = APIRouter(tags=["webhooks"])
    for payload_model in EVENT_PAYLOAD_MODELS:
        for event_type in list_event_types(payload_model):
            resource, action = event_type.split(".")
            router.add_api_route(
                path=event_type,
                endpoint=_create_receiver_endpoint(payload_model),
                methods=["POST"],
                operation_id=_convert_to_camel_case(f"{resource}_{action}"),
                summary=f"{resource.replace('_', ' ').capitalize()} {action}",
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


def _convert_to_camel_case(snake_case: str) -> str:
    first_word, *other_words = snake_case.split("_")
    return first_word + "".join(word.capitalize() for word in other_words)
