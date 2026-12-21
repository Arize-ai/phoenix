import hashlib
import hmac
import json
from base64 import b64decode, b64encode
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx2
import pytest
from asgi_lifespan import LifespanManager
from fastapi import FastAPI
from strawberry.relay import GlobalID

from phoenix.config import ENV_PHOENIX_WEBHOOKS_ENABLED
from phoenix.server.api.events.event_bus import EventBus
from phoenix.server.api.events.event_payloads import PromptVersionTagEvent
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.events.webhook_records import WebhookDelivery
from phoenix.server.app import create_app
from phoenix.server.daemons.webhook_sender import ResolveHost, WebhookSender, sign_webhook
from phoenix.server.types import DbSessionFactory
from tests.unit._helpers import _add_webhook, _get_event_bus
from tests.unit.conftest import (
    TestBulkInserter,
    patch_dml_event_handler,
    patch_grpc_server,
    patch_online_eval_daemons,
)
from tests.unit.graphql import AsyncGraphQLClient

_PUBLIC_ADDRESS = "93.184.215.14"

# The signing test vector of the Standard Webhooks reference libraries.
_VECTOR_SECRET = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"
_VECTOR_ID = "msg_p5jXN8AQM9LWM0D4loKWxJek"
_VECTOR_TIMESTAMP = "1614265330"
_VECTOR_BODY = '{"test": 2432232314}'
_VECTOR_SIGNATURE = "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE="


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 21, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.now


def _resolve_to(addresses: Sequence[str]) -> ResolveHost:
    async def resolve_host(*, host: str, port: int) -> Sequence[str]:
        return addresses

    return resolve_host


def _prompt_version_tag_event() -> PromptVersionTagEvent:
    prompt_version_id = str(GlobalID("PromptVersion", "2"))
    return PromptVersionTagEvent.model_validate(
        {
            "id": str(uuid4()),
            "type": "prompt_version_tag.updated",
            "resource_type": "prompt_version_tag",
            "action": "updated",
            "timestamp": "2026-12-21T00:00:00+00:00",
            "data": {
                "prompt_version_tag": {
                    "id": str(GlobalID("PromptVersionTag", "1")),
                    "name": "production",
                    "prompt_version_id": prompt_version_id,
                },
                "prompt_version": {"id": prompt_version_id},
                "prompt": {"id": str(GlobalID("Prompt", "1")), "name": "qa"},
            },
        }
    )


def _standard_webhooks_signature(*, secret: str, event_id: str, timestamp: str, body: bytes) -> str:
    """The signature a receiver computes as the Standard Webhooks spec describes."""
    key = b64decode(secret.removeprefix("whsec_"))
    signed_content = f"{event_id}.{timestamp}.".encode() + body
    return "v1," + b64encode(hmac.new(key, signed_content, hashlib.sha256).digest()).decode()


class _Receiver:
    def __init__(self, *responses: httpx2.Response | type[httpx2.TransportError]) -> None:
        self.requests: list[httpx2.Request] = []
        self._responses = responses

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        response = self._responses[min(len(self.requests), len(self._responses)) - 1]
        if isinstance(response, httpx2.Response):
            return response
        raise response("no response", request=request)


def _sender(
    event_bus: EventBus,
    *,
    receiver: _Receiver,
    clock: _Clock,
    resolve_host: ResolveHost = _resolve_to([_PUBLIC_ADDRESS]),
) -> WebhookSender:
    return WebhookSender(
        event_bus=event_bus,
        transport=httpx2.MockTransport(receiver),
        resolve_host=resolve_host,
        now=clock,
    )


def _add_delivery(event_bus: EventBus) -> WebhookDelivery:
    webhook = _add_webhook(event_bus)
    (delivery,) = event_bus.add_event(event=_prompt_version_tag_event(), webhook_ids=[webhook.id])
    return delivery


async def test_receiver_gets_the_stored_body_with_a_standard_webhooks_signature() -> None:
    assert (
        _standard_webhooks_signature(
            secret=_VECTOR_SECRET,
            event_id=_VECTOR_ID,
            timestamp=_VECTOR_TIMESTAMP,
            body=_VECTOR_BODY.encode(),
        )
        == _VECTOR_SIGNATURE
    )
    assert (
        sign_webhook(
            secret=_VECTOR_SECRET,
            event_id=_VECTOR_ID,
            timestamp=_VECTOR_TIMESTAMP,
            body=_VECTOR_BODY,
        )
        == _VECTOR_SIGNATURE
    )
    clock = _Clock()
    event_bus = EventBus(enabled=True, now=clock)
    delivery = _add_delivery(event_bus)
    receiver = _Receiver(httpx2.Response(204))
    await _sender(event_bus, receiver=receiver, clock=clock).send_due_deliveries()

    (request,) = receiver.requests
    event = event_bus.get_event(event_id=delivery.event_id)
    webhook = event_bus.get_webhook(webhook_id=delivery.webhook_id)
    assert webhook is not None
    assert request.method == "POST"
    assert request.content == event.payload.encode()
    assert json.loads(request.content)["id"] == event.event_id
    assert request.headers["content-type"] == "application/json"
    assert request.headers["webhook-id"] == event.event_id
    assert request.headers["webhook-timestamp"] == str(int(clock.now.timestamp()))
    assert request.headers["webhook-signature"] == _standard_webhooks_signature(
        secret=webhook.secret,
        event_id=request.headers["webhook-id"],
        timestamp=request.headers["webhook-timestamp"],
        body=request.content,
    )
    assert delivery.status == "DONE"


@pytest.mark.parametrize(
    "failure",
    [httpx2.Response(500), httpx2.ReadTimeout, httpx2.Response(302, headers={"location": "/"})],
    ids=["500", "timeout", "redirect"],
)
async def test_failed_delivery_is_retried_with_the_same_webhook_id(
    failure: httpx2.Response | type[httpx2.TransportError],
) -> None:
    clock = _Clock()
    event_bus = EventBus(enabled=True, now=clock)
    delivery = _add_delivery(event_bus)
    receiver = _Receiver(failure, httpx2.Response(200))
    sender = _sender(event_bus, receiver=receiver, clock=clock)

    await sender.send_due_deliveries()
    assert (delivery.status, delivery.cooldown_until) == (
        "ERROR",
        clock.now + timedelta(seconds=5),
    )
    clock.now += timedelta(seconds=4)
    await sender.send_due_deliveries()
    assert len(receiver.requests) == 1
    clock.now += timedelta(seconds=1)
    await sender.send_due_deliveries()

    first, second = receiver.requests
    assert second.headers["webhook-id"] == first.headers["webhook-id"]
    assert second.content == first.content
    assert delivery.status == "DONE"
    attempts = event_bus.list_attempts(delivery_id=delivery.id)
    assert sorted(attempt.attempt_number for attempt in attempts) == [1, 2]


async def test_410_turns_the_webhook_off() -> None:
    clock = _Clock()
    event_bus = EventBus(enabled=True, now=clock)
    delivery = _add_delivery(event_bus)
    receiver = _Receiver(httpx2.Response(410))
    sender = _sender(event_bus, receiver=receiver, clock=clock)
    await sender.send_due_deliveries()
    clock.now += timedelta(days=1)
    await sender.send_due_deliveries()

    assert len(receiver.requests) == 1
    assert delivery.status == "FAILED"
    webhook = event_bus.get_webhook(webhook_id=delivery.webhook_id)
    assert webhook is not None and not webhook.enabled
    assert webhook.disabled_reason == "The endpoint returned 410 Gone."


async def test_failed_last_retry_turns_the_webhook_off() -> None:
    clock = _Clock()
    event_bus = EventBus(enabled=True, now=clock)
    delivery = _add_delivery(event_bus)
    receiver = _Receiver(httpx2.Response(503))
    sender = _sender(event_bus, receiver=receiver, clock=clock)
    waits: list[timedelta] = []
    while True:
        started_at = clock.now
        await sender.send_due_deliveries()
        if delivery.cooldown_until is None:
            break
        waits.append(delivery.cooldown_until - started_at)
        clock.now = delivery.cooldown_until

    assert waits == [
        timedelta(seconds=5),
        timedelta(minutes=5),
        timedelta(minutes=30),
        timedelta(hours=2),
        timedelta(hours=5),
        timedelta(hours=10),
        timedelta(hours=14),
        timedelta(hours=14),
        timedelta(hours=14),
        timedelta(hours=14),
    ]
    assert len(receiver.requests) == 11
    assert delivery.status == "FAILED"
    webhook = event_bus.get_webhook(webhook_id=delivery.webhook_id)
    assert webhook is not None and not webhook.enabled
    assert webhook.disabled_reason == "A delivery failed after its last retry."


@pytest.mark.parametrize(
    "addresses",
    [
        ["127.0.0.1"],
        ["10.0.0.5"],
        ["172.16.0.1"],
        ["192.168.1.1"],
        ["169.254.169.254"],
        ["100.100.100.200"],
        ["0.0.0.0"],
        ["224.0.0.1"],
        ["::1"],
        ["fd00:ec2::254"],
        ["fe80::1"],
        ["::"],
        ["ff02::1"],
        ["::ffff:127.0.0.1"],
        [_PUBLIC_ADDRESS, "10.0.0.5"],
    ],
)
async def test_private_and_metadata_addresses_are_refused_without_connecting(
    addresses: list[str],
) -> None:
    clock = _Clock()
    event_bus = EventBus(enabled=True, now=clock)
    delivery = _add_delivery(event_bus)
    receiver = _Receiver(httpx2.Response(200))
    sender = _sender(event_bus, receiver=receiver, clock=clock, resolve_host=_resolve_to(addresses))
    await sender.send_due_deliveries()

    assert receiver.requests == []
    assert delivery.status == "ERROR"
    (attempt,) = event_bus.list_attempts(delivery_id=delivery.id)
    assert attempt.status_code is None
    assert attempt.error == (
        "The endpoint's host resolves to a private or reserved address, which Phoenix does "
        "not send to."
    )


async def test_connection_goes_to_the_address_that_passed_the_check() -> None:
    lookups: list[tuple[str, int]] = []

    async def resolve_host(*, host: str, port: int) -> Sequence[str]:
        lookups.append((host, port))
        return [_PUBLIC_ADDRESS] if len(lookups) == 1 else ["10.0.0.5"]

    clock = _Clock()
    event_bus = EventBus(enabled=True, now=clock)
    _add_delivery(event_bus)
    receiver = _Receiver(httpx2.Response(200))
    sender = _sender(event_bus, receiver=receiver, clock=clock, resolve_host=resolve_host)
    await sender.send_due_deliveries()

    (request,) = receiver.requests
    assert lookups == [("receiver.example.com", 443)]
    assert request.url.host == _PUBLIC_ADDRESS
    assert request.url.path == "/webhooks"
    assert request.headers["host"] == "receiver.example.com"
    assert request.extensions["sni_hostname"] == "receiver.example.com"


@pytest.mark.usefixtures("webhooks_enabled")
async def test_test_event_gets_one_attempt_and_no_retry(
    app: FastAPI, gql_client: AsyncGraphQLClient
) -> None:
    event_bus = _get_event_bus(app)
    webhook = _add_webhook(event_bus, event_types=[])
    result = await gql_client.execute(
        """
          mutation($input: SendWebhookTestEventInput!) {
            sendWebhookTestEvent(input: $input) { delivery { eventType payload status } }
          }
        """,
        {"input": {"webhookId": str(GlobalID("Webhook", str(webhook.id)))}},
    )
    assert result.data and not result.errors, result.errors
    delivery = result.data["sendWebhookTestEvent"]["delivery"]
    assert delivery["eventType"] == EventType.WEBHOOK_TEST
    assert delivery["status"] == "PENDING"
    assert json.loads(delivery["payload"])["data"] == {}

    clock = _Clock()
    receiver = _Receiver(httpx2.Response(500))
    sender = _sender(event_bus, receiver=receiver, clock=clock)
    await sender.send_due_deliveries()
    clock.now += timedelta(days=1)
    await sender.send_due_deliveries()

    assert len(receiver.requests) == 1
    (stored_delivery,) = event_bus.list_deliveries(webhook_id=webhook.id)
    assert stored_delivery.status == "FAILED"
    assert len(event_bus.list_attempts(delivery_id=stored_delivery.id)) == 1
    assert webhook.enabled


@pytest.mark.parametrize(
    "webhooks_enabled, read_only, starts",
    [(True, False, True), (True, True, False), (False, False, False)],
)
async def test_sender_starts_only_on_a_writable_server_with_webhooks_enabled(
    webhooks_enabled: bool,
    read_only: bool,
    starts: bool,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if webhooks_enabled:
        monkeypatch.setenv(ENV_PHOENIX_WEBHOOKS_ENABLED, "true")
    started: list[WebhookSender] = []

    async def record_start(sender: WebhookSender) -> None:
        started.append(sender)

    async def do_nothing(sender: WebhookSender, *args: object) -> None:
        return None

    monkeypatch.setattr(WebhookSender, "__aenter__", record_start)
    monkeypatch.setattr(WebhookSender, "__aexit__", do_nothing)
    async with patch_dml_event_handler(), patch_online_eval_daemons(), patch_grpc_server():
        app = create_app(
            db=db,
            authentication_enabled=False,
            serve_ui=False,
            read_only=read_only,
            bulk_inserter_factory=TestBulkInserter,
        )
        async with LifespanManager(app):
            pass
    assert bool(started) is starts
