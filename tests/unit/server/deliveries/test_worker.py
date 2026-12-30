import asyncio
import hashlib
import hmac
import json
import logging
import ssl
from base64 import b64decode, b64encode
from collections.abc import Callable, Coroutine, Sequence
from datetime import datetime, timedelta, timezone
from secrets import token_bytes, token_hex
from typing import Any, Optional, get_args

import httpx2
import pytest
import sqlalchemy as sa
from asgi_lifespan import LifespanManager
from cryptography.fernet import Fernet
from prometheus_client import REGISTRY
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.config import (
    ENV_PHOENIX_ENABLE_PROMETHEUS,
    ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS,
    ENV_PHOENIX_WEBHOOKS_ENABLED,
)
from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.server.api.events.event_types import EventType
from phoenix.server.app import create_app
from phoenix.server.deliveries.senders.webhook import WebhookSender
from phoenix.server.deliveries.signing import sign_webhook
from phoenix.server.deliveries.url_guard import AllowedHost, ResolveHost
from phoenix.server.deliveries.worker import (
    LEASE,
    MAX_REQUESTS_IN_FLIGHT,
    MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION,
    DeliveryWorker,
)
from phoenix.server.encryption import EncryptionService
from phoenix.server.types import DbSessionFactory
from phoenix.version import __version__ as phoenix_version
from tests.unit._helpers import _add_destination
from tests.unit.conftest import (
    TestBulkInserter,
    patch_dml_event_handler,
    patch_grpc_server,
    patch_online_eval_daemons,
)
from tests.unit.graphql import AsyncGraphQLClient

_PUBLIC_ADDRESS = "93.184.215.14"
_ENCRYPTION_SERVICE = EncryptionService()

# The signing test vector of the Standard Webhooks reference libraries.
_VECTOR_SECRET = "whsec_MfKQ9r8GKYqrTwjUPD8ILPZIo2LaLaSw"
_VECTOR_ID = "msg_p5jXN8AQM9LWM0D4loKWxJek"
_VECTOR_TIMESTAMP = "1614265330"
_VECTOR_BODY = '{"test": 2432232314}'
_VECTOR_SIGNATURE = "v1,g0hM9SsE+OTPJTGt/tmIKtSyZlE3uFJELVlNIOLJ1OE="

_RETRY_SCHEDULE = [
    timedelta(seconds=5),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=5),
]


class _DatabaseClock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 23, tzinfo=timezone.utc)

    async def __call__(self, session: AsyncSession, dialect: SupportedSQLDialect) -> datetime:
        return self.now


Respond = Callable[[httpx2.Request], httpx2.Response]


def _respond(status_code: int, *, location: Optional[str] = None) -> Respond:
    headers = {"location": location} if location else {}
    return lambda request: httpx2.Response(status_code, headers=headers)


def _raise(error_type: type[httpx2.TransportError]) -> Respond:
    def respond(request: httpx2.Request) -> httpx2.Response:
        raise error_type("no response", request=request)

    return respond


def _raise_tls_error(request: httpx2.Request) -> httpx2.Response:
    raise httpx2.ConnectError("no response", request=request) from ssl.SSLCertVerificationError(
        "certificate verify failed"
    )


class _Receiver:
    """Answers each request with the next response, repeating the last one."""

    def __init__(self, *responses: Respond) -> None:
        self.requests: list[httpx2.Request] = []
        self._responses = responses

    async def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        return self._responses[min(len(self.requests), len(self._responses)) - 1](request)


class _HeldReceiver:
    """Holds every request until released, then answers 200."""

    def __init__(self) -> None:
        self.requests: list[httpx2.Request] = []
        self.release = asyncio.Event()
        self._arrived = asyncio.Event()

    async def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        self._arrived.set()
        await self.release.wait()
        return httpx2.Response(200)

    async def wait_for_requests(self, num_requests: int) -> None:
        async with asyncio.timeout(5):
            while len(self.requests) < num_requests:
                self._arrived.clear()
                await self._arrived.wait()


def _resolve_to(addresses: Sequence[str]) -> ResolveHost:
    async def resolve_host(*, host: str, port: int) -> Sequence[str]:
        return addresses

    return resolve_host


def _worker(
    db: DbSessionFactory,
    *,
    clock: _DatabaseClock,
    receiver: Callable[[httpx2.Request], Coroutine[None, None, httpx2.Response]],
    resolve_host: ResolveHost = _resolve_to([_PUBLIC_ADDRESS]),
    allowed_hosts: Sequence[AllowedHost] = (),
) -> DeliveryWorker:
    return DeliveryWorker(
        db,
        decrypt=_ENCRYPTION_SERVICE.decrypt,
        sender=WebhookSender(
            allowed_hosts=allowed_hosts,
            transport=httpx2.MockTransport(receiver),
            resolve_host=resolve_host,
        ),
        database_time=clock,
    )


async def _send_due_deliveries(worker: DeliveryWorker) -> None:
    await asyncio.gather(*await worker.claim_due_deliveries())


async def _add_deliveries(
    db: DbSessionFactory,
    *,
    destination_id: int,
    next_attempt_at: datetime,
    num_deliveries: int = 1,
) -> list[int]:
    async with db() as session:
        deliveries: list[models.Delivery] = []
        for _ in range(num_deliveries):
            event = models.Event(
                event_type=EventType.PROMPT_VERSION_TAG_UPDATED,
                payload={"type": "a", "id": token_hex(8), "data": {"prompt": {"name": "café"}}},
            )
            session.add(event)
            await session.flush()
            deliveries.append(
                models.Delivery(
                    event_id=event.id,
                    destination_id=destination_id,
                    next_attempt_at=next_attempt_at,
                )
            )
        session.add_all(deliveries)
    return [delivery.id for delivery in deliveries]


async def _get_delivery(
    db: DbSessionFactory, delivery_id: int
) -> tuple[str, int, Optional[datetime]]:
    async with db() as session:
        row = (
            await session.execute(
                sa.select(
                    models.Delivery.status,
                    models.Delivery.num_attempts,
                    models.Delivery.next_attempt_at,
                ).where(models.Delivery.id == delivery_id)
            )
        ).one()
    return row.status, row.num_attempts, row.next_attempt_at


async def _list_attempts(
    db: DbSessionFactory, delivery_id: int
) -> list[tuple[Optional[int], Optional[str]]]:
    async with db() as session:
        rows = await session.execute(
            sa.select(models.DeliveryAttempt.status_code, models.DeliveryAttempt.error_type)
            .where(models.DeliveryAttempt.delivery_id == delivery_id)
            .order_by(models.DeliveryAttempt.id)
        )
        return [(row.status_code, row.error_type) for row in rows]


def _standard_webhooks_signature(*, secret: str, event_id: str, timestamp: str, body: bytes) -> str:
    """The signature a receiver computes as the Standard Webhooks specification describes."""
    key = b64decode(secret.removeprefix("whsec_"))
    signed_content = f"{event_id}.{timestamp}.".encode() + body
    return "v1," + b64encode(hmac.new(key, signed_content, hashlib.sha256).digest()).decode()


async def test_receiver_gets_the_stored_payload_with_a_standard_webhooks_signature(
    db: DbSessionFactory,
) -> None:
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
            body=_VECTOR_BODY.encode(),
        )
        == _VECTOR_SIGNATURE
    )
    clock = _DatabaseClock()
    destination_id = await _add_destination(db, secret=_VECTOR_SECRET)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(204))
    await _send_due_deliveries(_worker(db, clock=clock, receiver=receiver))

    (request,) = receiver.requests
    async with db() as session:
        payload = await session.scalar(
            sa.select(models.Event.payload)
            .join(models.Delivery, models.Delivery.event_id == models.Event.id)
            .where(models.Delivery.id == delivery_id)
        )
    assert payload is not None
    assert request.method == "POST"
    assert json.dumps(json.loads(request.content)) == json.dumps(payload)
    assert request.headers["content-type"] == "application/json"
    assert request.headers["user-agent"] == f"Phoenix-Webhooks/{phoenix_version}"
    assert request.headers["webhook-id"] == payload["id"]
    assert request.headers["webhook-timestamp"] == str(int(clock.now.timestamp()))
    assert request.headers["webhook-signature"] == _standard_webhooks_signature(
        secret=_VECTOR_SECRET,
        event_id=request.headers["webhook-id"],
        timestamp=request.headers["webhook-timestamp"],
        body=request.content,
    )
    assert await _get_delivery(db, delivery_id) == ("delivered", 1, None)
    assert await _list_attempts(db, delivery_id) == [(204, None)]


@pytest.mark.usefixtures("webhooks_enabled")
async def test_moving_a_tag_sends_its_event_to_the_receiver(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    secret = f"whsec_{b64encode(token_bytes(24)).decode()}"
    await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED], secret=secret)

    async def execute(mutation: str, input_type: str, input: dict[str, Any]) -> dict[str, Any]:
        result = await gql_client.execute(
            f"mutation($input: {input_type}!) {{ {mutation} }}", {"input": input}
        )
        assert result.data and not result.errors, result.errors
        payload: dict[str, Any] = next(iter(result.data.values()))
        return payload

    prompt_version = {
        "templateFormat": "MUSTACHE",
        "template": {"messages": [{"role": "USER", "content": [{"text": {"text": "{{q}}"}}]}]},
        "invocationParameters": {"openai": {}},
        "modelProvider": "OPENAI",
        "modelName": "gpt-4o",
    }
    prompt = await execute(
        "createChatPrompt(input: $input) { id }",
        "CreateChatPromptInput",
        {"name": "qa", "promptVersion": prompt_version, "tags": [{"name": "production"}]},
    )
    prompt = await execute(
        "createChatPromptVersion(input: $input) { version { id } }",
        "CreateChatPromptVersionInput",
        {"promptId": prompt["id"], "promptVersion": prompt_version},
    )
    second_version_id = prompt["version"]["id"]
    await execute(
        "setPromptVersionTag(input: $input) { promptVersionTag { id } }",
        "SetPromptVersionTagInput",
        {"promptVersionId": second_version_id, "name": "production"},
    )
    async with db() as session:
        (delivery,) = await session.scalars(sa.select(models.Delivery))
    assert delivery.next_attempt_at is not None
    clock = _DatabaseClock()
    clock.now = delivery.next_attempt_at
    receiver = _Receiver(_respond(200))
    await _send_due_deliveries(_worker(db, clock=clock, receiver=receiver))

    (request,) = receiver.requests
    payload = json.loads(request.content)
    assert payload["type"] == "prompt_version_tag.updated"
    assert payload["data"]["prompt_version"]["id"] == second_version_id
    assert request.headers["webhook-id"] == payload["id"]
    assert request.headers["webhook-signature"] == _standard_webhooks_signature(
        secret=secret,
        event_id=request.headers["webhook-id"],
        timestamp=request.headers["webhook-timestamp"],
        body=request.content,
    )
    assert await _get_delivery(db, delivery.id) == ("delivered", 1, None)
    assert await _list_attempts(db, delivery.id) == [(200, None)]


_RETRIED_FAILURES = [
    pytest.param(_respond(500), 500, "http_error", id="500"),
    pytest.param(_raise(httpx2.ReadTimeout), None, "timeout", id="timeout"),
    pytest.param(
        _respond(302, location="https://elsewhere.example.com/"),
        302,
        "http_error",
        id="redirect-not-followed",
    ),
    pytest.param(_raise(httpx2.ConnectError), None, "connection_error", id="connection"),
    pytest.param(_raise_tls_error, None, "tls_error", id="tls"),
]


@pytest.mark.parametrize("failure, status_code, error_type", _RETRIED_FAILURES)
async def test_failed_attempt_is_retried_with_the_same_body_and_webhook_id(
    db: DbSessionFactory, failure: Respond, status_code: Optional[int], error_type: str
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(failure, _respond(200))
    worker = _worker(db, clock=clock, receiver=receiver)

    await _send_due_deliveries(worker)
    status, num_attempts, next_attempt_at = await _get_delivery(db, delivery_id)
    assert (status, num_attempts) == ("pending", 1)
    assert next_attempt_at is not None
    assert _RETRY_SCHEDULE[0] * 0.9 <= next_attempt_at - clock.now <= _RETRY_SCHEDULE[0] * 1.1
    clock.now += _RETRY_SCHEDULE[0] * 0.8
    await _send_due_deliveries(worker)
    assert len(receiver.requests) == 1
    clock.now = next_attempt_at
    await _send_due_deliveries(worker)

    first, second = receiver.requests
    assert second.headers["webhook-id"] == first.headers["webhook-id"]
    assert second.content == first.content
    assert await _get_delivery(db, delivery_id) == ("delivered", 2, None)
    assert await _list_attempts(db, delivery_id) == [(status_code, error_type), (200, None)]


@pytest.mark.parametrize(
    "unreadable_values",
    [
        pytest.param(
            {"secret": Fernet(Fernet.generate_key()).encrypt(_VECTOR_SECRET.encode())},
            id="secret-encrypted-with-another-key",
        ),
        pytest.param(
            {"secret": _ENCRYPTION_SERVICE.encrypt(b"whsec_abc")}, id="secret-not-valid-base64"
        ),
        pytest.param(
            {"secret": _ENCRYPTION_SERVICE.encrypt(b"whsec_" + b64encode(bytes(23)))},
            id="secret-too-short",
        ),
        pytest.param(
            {"secret": _ENCRYPTION_SERVICE.encrypt(_VECTOR_SECRET.removeprefix("whsec_").encode())},
            id="secret-without-its-prefix",
        ),
        pytest.param(
            {"config": sa.type_coerce({"type": "webhook"}, models.JSON_)}, id="invalid-config"
        ),
    ],
)
async def test_unreadable_destination_uses_up_no_attempts_and_is_logged_once(
    db: DbSessionFactory, unreadable_values: dict[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )

    async def update_destination(values: dict[str, Any]) -> None:
        async with db() as session:
            await session.execute(
                sa.update(models.EventDestination)
                .where(models.EventDestination.id == destination_id)
                .values(values)
            )

    async with db() as session:
        destination = await session.get_one(models.EventDestination, destination_id)
        readable_values = {"config": destination.config, "secret": destination.secret}
    await update_destination(unreadable_values)
    receiver = _Receiver(_respond(200))
    worker = _worker(db, clock=clock, receiver=receiver)
    with caplog.at_level(logging.ERROR):
        for _ in range(3):
            await _send_due_deliveries(worker)
            clock.now += LEASE
    unreadable_state = await _get_delivery(db, delivery_id)
    await update_destination(readable_values)
    await _send_due_deliveries(worker)

    assert unreadable_state == ("pending", 0, clock.now)
    assert len(receiver.requests) == 1
    assert await _get_delivery(db, delivery_id) == ("delivered", 1, None)
    assert await _list_attempts(db, delivery_id) == [(200, None)]
    assert [
        (record.levelno, record.getMessage(), record.exc_info)
        for record in caplog.records
        if record.name == DeliveryWorker.__module__
    ] == [
        (
            logging.ERROR,
            f"Failed to read the config or the secret of destination {destination_id}; its "
            "deliveries wait until both can be read",
            None,
        )
    ]


@pytest.mark.parametrize(
    "responses, addresses, last_error",
    [
        pytest.param(
            [_respond(500), _respond(410)], [_PUBLIC_ADDRESS], "status code 410", id="status-code"
        ),
        pytest.param([_respond(200)], ["10.0.0.5"], "blocked_address", id="error-type"),
        pytest.param(
            [_respond(503)] * (len(_RETRY_SCHEDULE) + 1),
            [_PUBLIC_ADDRESS],
            "status code 503",
            id="last-retry",
        ),
    ],
)
async def test_failed_delivery_logs_one_warning_without_its_url_or_secret(
    db: DbSessionFactory,
    responses: list[Respond],
    addresses: list[str],
    last_error: str,
    caplog: pytest.LogCaptureFixture,
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    worker = _worker(
        db, clock=clock, receiver=_Receiver(*responses), resolve_host=_resolve_to(addresses)
    )
    with caplog.at_level(logging.WARNING):
        for _ in responses:
            await _send_due_deliveries(worker)
            clock.now += timedelta(days=1)
    async with db() as session:
        destination_name, payload = (
            await session.execute(
                sa.select(models.EventDestination.name, models.Event.payload)
                .join(models.Delivery, models.Delivery.destination_id == models.EventDestination.id)
                .join(models.Event, models.Event.id == models.Delivery.event_id)
                .where(models.Delivery.id == delivery_id)
            )
        ).one()

    assert await _get_delivery(db, delivery_id) == ("failed", len(responses), None)
    assert [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.name == DeliveryWorker.__module__
    ] == [
        (
            logging.WARNING,
            f"Failed to deliver event {payload['id']} ({EventType.PROMPT_VERSION_TAG_UPDATED}) to "
            f"destination {destination_id} ({destination_name!r}), and it will not be retried. "
            f"Last attempt: {last_error}",
        )
    ]


async def test_delivery_fails_after_its_last_retry(db: DbSessionFactory) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(503))
    worker = _worker(db, clock=clock, receiver=receiver)
    waits: list[timedelta] = []
    for _ in range(6):
        await _send_due_deliveries(worker)
        status, _, next_attempt_at = await _get_delivery(db, delivery_id)
        if next_attempt_at is not None:
            waits.append(next_attempt_at - clock.now)
            clock.now = next_attempt_at
    clock.now += timedelta(days=30)
    await _send_due_deliveries(worker)

    assert status == "failed"
    assert len(waits) == len(_RETRY_SCHEDULE)
    for wait, scheduled_wait in zip(waits, _RETRY_SCHEDULE):
        assert scheduled_wait * 0.9 <= wait <= scheduled_wait * 1.1
    assert len(receiver.requests) == 6
    assert await _list_attempts(db, delivery_id) == [(503, "http_error")] * 6


async def test_delivery_whose_sends_never_record_a_result_fails_after_its_last_attempt(
    db: DbSessionFactory, caplog: pytest.LogCaptureFixture
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )

    def raise_unmapped_error(request: httpx2.Request) -> httpx2.Response:
        raise RuntimeError("unmapped")

    receiver = _Receiver(raise_unmapped_error)
    worker = _worker(db, clock=clock, receiver=receiver)
    with caplog.at_level(logging.WARNING):
        for _ in range(15):
            await asyncio.gather(*await worker.claim_due_deliveries(), return_exceptions=True)
            clock.now += LEASE

    assert len(receiver.requests) == 6
    assert await _get_delivery(db, delivery_id) == ("failed", 6, None)
    assert await _list_attempts(db, delivery_id) == []
    records = [record for record in caplog.records if record.name == DeliveryWorker.__module__]
    assert [record.levelno for record in records] == [logging.ERROR] * 6 + [logging.WARNING]
    assert all(record.exc_info for record in records[:6])
    message = records[-1].getMessage()
    assert message.startswith(
        f"Failed to deliver event {receiver.requests[0].headers['webhook-id']} "
    )
    assert message.endswith("it will not be retried. Last attempt: no result recorded")


async def test_host_name_that_cannot_be_encoded_is_retried_as_a_connection_error(
    db: DbSessionFactory,
) -> None:
    async def resolve_host(*, host: str, port: int) -> Sequence[str]:
        host.encode("idna")
        return [_PUBLIC_ADDRESS]

    clock = _DatabaseClock()
    destination_id = await _add_destination(db, url=f"https://{'a' * 64}.example.com/webhooks")
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(200))
    worker = _worker(db, clock=clock, receiver=receiver, resolve_host=resolve_host)
    for scheduled_wait in _RETRY_SCHEDULE:
        await _send_due_deliveries(worker)
        status, _, next_attempt_at = await _get_delivery(db, delivery_id)
        assert status == "pending"
        assert next_attempt_at is not None
        assert scheduled_wait * 0.9 <= next_attempt_at - clock.now <= scheduled_wait * 1.1
        clock.now = next_attempt_at
    await _send_due_deliveries(worker)

    assert receiver.requests == []
    assert await _get_delivery(db, delivery_id) == ("failed", 6, None)
    assert await _list_attempts(db, delivery_id) == [(None, "connection_error")] * 6


async def test_delivery_fails_at_once_on_410(db: DbSessionFactory) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(410))
    worker = _worker(db, clock=clock, receiver=receiver)
    await _send_due_deliveries(worker)
    clock.now += timedelta(days=1)
    await _send_due_deliveries(worker)

    assert len(receiver.requests) == 1
    assert await _get_delivery(db, delivery_id) == ("failed", 1, None)
    assert await _list_attempts(db, delivery_id) == [(410, "http_error")]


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
async def test_private_and_metadata_addresses_fail_at_once_without_connecting(
    db: DbSessionFactory, addresses: list[str]
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(200))
    worker = _worker(db, clock=clock, receiver=receiver, resolve_host=_resolve_to(addresses))
    await _send_due_deliveries(worker)
    clock.now += timedelta(days=1)
    await _send_due_deliveries(worker)

    assert receiver.requests == []
    assert await _get_delivery(db, delivery_id) == ("failed", 1, None)
    assert await _list_attempts(db, delivery_id) == [(None, "blocked_address")]


async def test_connection_goes_to_the_address_that_passed_the_check(db: DbSessionFactory) -> None:
    lookups: list[tuple[str, int]] = []

    async def resolve_host(*, host: str, port: int) -> Sequence[str]:
        lookups.append((host, port))
        return [_PUBLIC_ADDRESS] if len(lookups) == 1 else ["10.0.0.5"]

    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    await _add_deliveries(db, destination_id=destination_id, next_attempt_at=clock.now)
    receiver = _Receiver(_respond(200))
    worker = _worker(db, clock=clock, receiver=receiver, resolve_host=resolve_host)
    await _send_due_deliveries(worker)

    (request,) = receiver.requests
    assert lookups == [("receiver.example.com", 443)]
    assert request.url.host == _PUBLIC_ADDRESS
    assert request.url.path == "/webhooks"
    assert request.headers["host"] == "receiver.example.com"
    assert request.extensions["sni_hostname"] == "receiver.example.com"


async def test_listed_host_gets_plain_http_deliveries_on_a_private_address(
    db: DbSessionFactory,
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db, url="http://receiver.internal:8080/webhooks")
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(200))
    worker = _worker(
        db,
        clock=clock,
        receiver=receiver,
        resolve_host=_resolve_to(["10.0.0.5"]),
        allowed_hosts=["receiver.internal"],
    )
    await _send_due_deliveries(worker)

    (request,) = receiver.requests
    assert str(request.url) == "http://10.0.0.5:8080/webhooks"
    assert request.headers["host"] == "receiver.internal:8080"
    assert await _get_delivery(db, delivery_id) == ("delivered", 1, None)


async def test_stale_worker_does_not_overwrite_a_newer_attempt(db: DbSessionFactory) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    held_receiver = _HeldReceiver()
    stale_worker = _worker(db, clock=clock, receiver=held_receiver)
    (stale_send,) = await stale_worker.claim_due_deliveries()
    await held_receiver.wait_for_requests(1)
    clock.now += LEASE
    await _send_due_deliveries(_worker(db, clock=clock, receiver=_Receiver(_respond(500))))
    newer_state = await _get_delivery(db, delivery_id)
    held_receiver.release.set()
    await stale_send

    assert newer_state[:2] == ("pending", 2)
    assert await _get_delivery(db, delivery_id) == newer_state
    assert await _list_attempts(db, delivery_id) == [(500, "http_error"), (200, None)]


async def test_lapsed_lease_makes_the_delivery_due_again(db: DbSessionFactory) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    held_receiver = _HeldReceiver()
    (stopped_send,) = await _worker(db, clock=clock, receiver=held_receiver).claim_due_deliveries()
    await held_receiver.wait_for_requests(1)
    stopped_send.cancel()
    await asyncio.wait([stopped_send])
    receiver = _Receiver(_respond(200))
    worker = _worker(db, clock=clock, receiver=receiver)
    clock.now += LEASE - timedelta(seconds=1)
    await _send_due_deliveries(worker)
    assert receiver.requests == []
    clock.now += timedelta(seconds=1)
    await _send_due_deliveries(worker)

    (request,) = receiver.requests
    assert request.headers["webhook-id"] == held_receiver.requests[0].headers["webhook-id"]
    assert await _get_delivery(db, delivery_id) == ("delivered", 2, None)
    assert await _list_attempts(db, delivery_id) == [(200, None)]


async def test_per_destination_limit_holds_while_another_destination_keeps_sending(
    db: DbSessionFactory,
) -> None:
    clock = _DatabaseClock()
    slow_destination_id = await _add_destination(db, url="https://slow.example.com/webhooks")
    await _add_deliveries(
        db,
        destination_id=slow_destination_id,
        next_attempt_at=clock.now - timedelta(minutes=1),
        num_deliveries=MAX_REQUESTS_IN_FLIGHT + 1,
    )
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    slow_receiver = _HeldReceiver()
    receiver = _Receiver(_respond(200))

    async def route(request: httpx2.Request) -> httpx2.Response:
        if request.headers["host"] == "slow.example.com":
            return await slow_receiver(request)
        return await receiver(request)

    worker = _worker(db, clock=clock, receiver=route)
    sends = await worker.claim_due_deliveries()
    await slow_receiver.wait_for_requests(MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION)
    (finished_send,), _ = await asyncio.wait(sends, return_when=asyncio.FIRST_COMPLETED)
    await finished_send
    assert await worker.claim_due_deliveries() == []

    assert len(slow_receiver.requests) == MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION
    assert len(receiver.requests) == 1
    assert await _get_delivery(db, delivery_id) == ("delivered", 1, None)
    slow_receiver.release.set()
    await asyncio.gather(*sends)
    await _send_due_deliveries(worker)
    assert len(slow_receiver.requests) == 2 * MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION


async def test_delivery_of_a_turned_off_destination_waits_until_it_is_turned_on(
    db: DbSessionFactory,
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db, enabled=False)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(200))
    worker = _worker(db, clock=clock, receiver=receiver)
    await _send_due_deliveries(worker)
    assert receiver.requests == []
    assert await _get_delivery(db, delivery_id) == ("pending", 0, clock.now)

    async with db() as session:
        await session.execute(
            sa.update(models.EventDestination)
            .where(models.EventDestination.id == destination_id)
            .values(enabled=True)
        )
    await _send_due_deliveries(worker)
    assert len(receiver.requests) == 1
    assert await _get_delivery(db, delivery_id) == ("delivered", 1, None)


async def test_delivery_deleted_while_sending_is_dropped(db: DbSessionFactory) -> None:
    clock = _DatabaseClock()
    num_attempts_by_result = _count_attempts_by_result()
    destination_id = await _add_destination(db)
    await _add_deliveries(db, destination_id=destination_id, next_attempt_at=clock.now)
    held_receiver = _HeldReceiver()
    (send,) = await _worker(db, clock=clock, receiver=held_receiver).claim_due_deliveries()
    await held_receiver.wait_for_requests(1)
    async with db() as session:
        await session.execute(
            sa.delete(models.EventDestination).where(models.EventDestination.id == destination_id)
        )
    held_receiver.release.set()
    await send

    async with db() as session:
        assert await session.scalar(sa.select(sa.func.count(models.DeliveryAttempt.id))) == 0
    assert _count_attempts_by_result() == num_attempts_by_result


def _count_attempts_by_result() -> dict[str, float]:
    return {
        result: REGISTRY.get_sample_value(
            "phoenix_webhook_delivery_attempts_total", {"result": result}
        )
        or 0.0
        for result in ("delivered", *get_args(models.DeliveryAttemptErrorType))
    }


@pytest.mark.parametrize(
    "respond, address, result",
    [
        pytest.param(_respond(204), _PUBLIC_ADDRESS, "delivered", id="2xx"),
        pytest.param(_respond(500), _PUBLIC_ADDRESS, "http_error", id="500"),
        pytest.param(_raise(httpx2.ReadTimeout), _PUBLIC_ADDRESS, "timeout", id="timeout"),
        pytest.param(
            _raise(httpx2.ConnectError), _PUBLIC_ADDRESS, "connection_error", id="refused"
        ),
        pytest.param(_raise_tls_error, _PUBLIC_ADDRESS, "tls_error", id="tls"),
        pytest.param(_respond(200), "10.0.0.5", "blocked_address", id="blocked"),
    ],
)
async def test_recorded_attempt_is_counted_once_by_its_result(
    db: DbSessionFactory, respond: Respond, address: str, result: str
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    await _add_deliveries(db, destination_id=destination_id, next_attempt_at=clock.now)
    worker = _worker(
        db, clock=clock, receiver=_Receiver(respond), resolve_host=_resolve_to([address])
    )
    expected = _count_attempts_by_result()
    expected[result] += 1
    await _send_due_deliveries(worker)

    assert _count_attempts_by_result() == expected


class _PollController:
    """Stands in for the worker's wait between polls, and for the clock that spaces out its
    counts of pending deliveries."""

    def __init__(self) -> None:
        self.now = 0.0
        self._release = asyncio.Event()
        self._parked = asyncio.Event()

    def monotonic(self) -> float:
        return self.now

    async def park(self, slot_freed: Coroutine[Any, Any, bool], *, timeout: float) -> None:
        slot_freed.close()
        self._parked.set()
        await self._release.wait()
        self._release.clear()

    async def wait_until_parked(self) -> None:
        async with asyncio.timeout(30):
            await self._parked.wait()

    async def poll(self) -> None:
        await self.wait_until_parked()
        self._parked.clear()
        self._release.set()
        await self.wait_until_parked()


@pytest.fixture
def poll_controller(monkeypatch: pytest.MonkeyPatch) -> _PollController:
    controller = _PollController()
    monkeypatch.setattr("phoenix.server.deliveries.worker.wait_for", controller.park)
    monkeypatch.setattr("phoenix.server.deliveries.worker.monotonic", controller.monotonic)
    return controller


def _get_pending_deliveries_metric() -> Optional[float]:
    return REGISTRY.get_sample_value("phoenix_webhook_pending_deliveries")


async def test_pending_deliveries_are_counted_every_five_seconds(
    db: DbSessionFactory, poll_controller: _PollController, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ENV_PHOENIX_ENABLE_PROMETHEUS, "true")
    clock = _DatabaseClock()
    other_replica_clock = _DatabaseClock()
    other_replica_clock.now += timedelta(minutes=1)
    destination_id = await _add_destination(db)
    await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=other_replica_clock.now
    )
    await _add_deliveries(
        db,
        destination_id=destination_id,
        next_attempt_at=other_replica_clock.now + timedelta(minutes=1),
        num_deliveries=2,
    )
    receiver = _Receiver(_respond(200))

    async with _worker(db, clock=clock, receiver=receiver):
        await poll_controller.wait_until_parked()
        assert _get_pending_deliveries_metric() == 3

        await _send_due_deliveries(_worker(db, clock=other_replica_clock, receiver=receiver))
        assert len(receiver.requests) == 1
        poll_controller.now += 4.9
        await poll_controller.poll()
        assert _get_pending_deliveries_metric() == 3

        poll_controller.now += 0.1
        await poll_controller.poll()
        assert _get_pending_deliveries_metric() == 2


async def test_pending_deliveries_are_not_counted_with_prometheus_off(
    db: DbSessionFactory, poll_controller: _PollController, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(ENV_PHOENIX_ENABLE_PROMETHEUS, raising=False)
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    pending_deliveries_metric = _get_pending_deliveries_metric()
    assert pending_deliveries_metric is not None
    await _add_deliveries(
        db,
        destination_id=destination_id,
        next_attempt_at=clock.now + timedelta(minutes=1),
        num_deliveries=int(pending_deliveries_metric) + 1,
    )

    async with _worker(db, clock=clock, receiver=_Receiver(_respond(200))):
        await poll_controller.wait_until_parked()

    assert _get_pending_deliveries_metric() == pending_deliveries_metric


@pytest.mark.parametrize(
    "webhooks_enabled, read_only, starts",
    [(True, False, True), (True, True, False), (False, False, False)],
)
async def test_worker_starts_only_on_a_writable_server_with_webhooks_enabled(
    webhooks_enabled: bool,
    read_only: bool,
    starts: bool,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    if webhooks_enabled:
        monkeypatch.setenv(ENV_PHOENIX_WEBHOOKS_ENABLED, "true")
    started: list[DeliveryWorker] = []

    async def record_start(worker: DeliveryWorker) -> None:
        started.append(worker)

    async def do_nothing(worker: DeliveryWorker, *args: object) -> None:
        return None

    monkeypatch.setattr(DeliveryWorker, "__aenter__", record_start)
    monkeypatch.setattr(DeliveryWorker, "__aexit__", do_nothing)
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


class _ClockThatRefusesOnce(_DatabaseClock):
    def __init__(self) -> None:
        super().__init__()
        self._has_refused = False

    async def __call__(self, session: AsyncSession, dialect: SupportedSQLDialect) -> datetime:
        if not self._has_refused:
            self._has_refused = True
            raise ConnectionRefusedError
        return self.now


async def test_worker_keeps_polling_after_the_database_refuses_a_connection(
    db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("phoenix.server.deliveries.worker._POLL_SECONDS", 0.01)
    clock = _ClockThatRefusesOnce()
    destination_id = await _add_destination(db)
    await _add_deliveries(db, destination_id=destination_id, next_attempt_at=clock.now)
    receiver = _HeldReceiver()
    receiver.release.set()

    async with _worker(db, clock=clock, receiver=receiver):
        await receiver.wait_for_requests(1)

    assert len(receiver.requests) == 1


@pytest.mark.parametrize(
    "allowed_hosts, num_warnings",
    [
        pytest.param("0.0.0.0/0", 1, id="every-ipv4-address"),
        pytest.param("::/0", 1, id="every-ipv6-address"),
        pytest.param("0.0.0.0/0,::/0", 1, id="every-address"),
        pytest.param("10.0.0.0/8,receiver.internal", 0, id="private-range-and-host-name"),
    ],
)
async def test_allowing_every_address_logs_one_warning_at_startup(
    allowed_hosts: str,
    num_warnings: int,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv(ENV_PHOENIX_WEBHOOKS_ENABLED, "true")
    monkeypatch.setenv(ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS, allowed_hosts)
    async with patch_dml_event_handler(), patch_online_eval_daemons(), patch_grpc_server():
        with caplog.at_level(logging.WARNING):
            create_app(
                db=db,
                authentication_enabled=False,
                serve_ui=False,
                bulk_inserter_factory=TestBulkInserter,
            )

    assert [
        record.levelno
        for record in caplog.records
        if ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS in record.getMessage()
    ] == [logging.WARNING] * num_warnings
