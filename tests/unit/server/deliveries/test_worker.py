import asyncio
import hashlib
import hmac
import logging
import ssl
from base64 import b64decode, b64encode
from collections.abc import Callable, Coroutine, Sequence
from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Optional
from uuid import uuid4

import httpx2
import pytest
import sqlalchemy as sa
from asgi_lifespan import LifespanManager
from cryptography.fernet import Fernet
from sqlalchemy.ext.asyncio import AsyncSession

from phoenix.config import ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS, ENV_PHOENIX_WEBHOOKS_ENABLED
from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.db.types.destinations import DestinationConfig, WebhookDestinationConfig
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
from tests.unit.conftest import (
    TestBulkInserter,
    patch_dml_event_handler,
    patch_grpc_server,
    patch_online_eval_daemons,
)

_PUBLIC_ADDRESS = "93.184.215.14"
_RECEIVER_URL = "https://receiver.example.com/webhooks"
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
    timedelta(hours=10),
    timedelta(hours=14),
    timedelta(hours=14),
    timedelta(hours=14),
    timedelta(hours=14),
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


async def _add_destination(
    db: DbSessionFactory, *, url: str = _RECEIVER_URL, signing_secret: str = _VECTOR_SECRET
) -> int:
    config = DestinationConfig(
        root=WebhookDestinationConfig(type="webhook", url=url, signing_secret=signing_secret)
    )
    async with db() as session:
        destination = models.Destination(
            name=f"receiver-{token_hex(4)}",
            type="webhook",
            config=_ENCRYPTION_SERVICE.encrypt(config.model_dump_json().encode()),
        )
        session.add(destination)
        await session.flush()
        return destination.id


async def _add_deliveries(
    db: DbSessionFactory,
    *,
    destination_id: int,
    next_attempt_at: datetime,
    num_deliveries: int = 1,
    event_type: str = EventType.PROMPT_VERSION_TAG_UPDATED,
) -> list[int]:
    delivery_ids: list[int] = []
    async with db() as session:
        for _ in range(num_deliveries):
            event_id = str(uuid4())
            event_log_id = await session.scalar(
                sa.insert(models.EventLog)
                .values(
                    event_id=event_id,
                    type=event_type,
                    payload=f'{{"id": "{event_id}",  "data": {{"prompt": {{"name": "café"}}}}}}',
                )
                .returning(models.EventLog.id)
            )
            delivery_id = await session.scalar(
                sa.insert(models.Delivery)
                .values(
                    event_log_id=event_log_id,
                    destination_id=destination_id,
                    next_attempt_at=next_attempt_at,
                )
                .returning(models.Delivery.id)
            )
            assert delivery_id is not None
            delivery_ids.append(delivery_id)
    return delivery_ids


async def _get_delivery(db: DbSessionFactory, delivery_id: int) -> tuple[str, int, datetime]:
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
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    receiver = _Receiver(_respond(204))
    await _send_due_deliveries(_worker(db, clock=clock, receiver=receiver))

    (request,) = receiver.requests
    async with db() as session:
        event_id, payload = (
            await session.execute(
                sa.select(models.EventLog.event_id, models.EventLog.payload)
                .join(models.Delivery, models.Delivery.event_log_id == models.EventLog.id)
                .where(models.Delivery.id == delivery_id)
            )
        ).one()
    assert request.method == "POST"
    assert request.content == payload.encode()
    assert request.headers["content-type"] == "application/json"
    assert request.headers["user-agent"] == f"Phoenix-Webhooks/{phoenix_version}"
    assert request.headers["webhook-id"] == event_id
    assert request.headers["webhook-timestamp"] == str(int(clock.now.timestamp()))
    assert request.headers["webhook-signature"] == _standard_webhooks_signature(
        secret=_VECTOR_SECRET,
        event_id=request.headers["webhook-id"],
        timestamp=request.headers["webhook-timestamp"],
        body=request.content,
    )
    assert (await _get_delivery(db, delivery_id))[:2] == ("delivered", 1)
    assert await _list_attempts(db, delivery_id) == [(204, None)]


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
async def test_failed_attempt_is_retried_with_the_same_webhook_id(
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
    assert _RETRY_SCHEDULE[0] * 0.9 <= next_attempt_at - clock.now <= _RETRY_SCHEDULE[0] * 1.1
    clock.now += _RETRY_SCHEDULE[0] * 0.8
    await _send_due_deliveries(worker)
    assert len(receiver.requests) == 1
    clock.now = next_attempt_at
    await _send_due_deliveries(worker)

    first, second = receiver.requests
    assert second.headers["webhook-id"] == first.headers["webhook-id"]
    assert second.content == first.content
    assert (await _get_delivery(db, delivery_id))[:2] == ("delivered", 2)
    assert await _list_attempts(db, delivery_id) == [(status_code, error_type), (200, None)]


@pytest.mark.parametrize("failure, status_code, error_type", _RETRIED_FAILURES)
async def test_failed_test_event_is_not_retried(
    db: DbSessionFactory, failure: Respond, status_code: Optional[int], error_type: str
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db,
        destination_id=destination_id,
        next_attempt_at=clock.now,
        event_type=EventType.DESTINATION_TEST,
    )
    receiver = _Receiver(failure, _respond(200))
    worker = _worker(db, clock=clock, receiver=receiver)
    await _send_due_deliveries(worker)
    clock.now += timedelta(days=1)
    await _send_due_deliveries(worker)

    assert len(receiver.requests) == 1
    assert (await _get_delivery(db, delivery_id))[:2] == ("failed", 1)
    assert await _list_attempts(db, delivery_id) == [(status_code, error_type)]


@pytest.mark.parametrize(
    "unreadable_config",
    [
        pytest.param(Fernet(Fernet.generate_key()).encrypt(b"{}"), id="encrypted-with-another-key"),
        pytest.param(_ENCRYPTION_SERVICE.encrypt(b'{"type": "webhook"}'), id="invalid-config"),
    ],
)
async def test_unreadable_destination_uses_up_no_attempts_and_is_logged_once(
    db: DbSessionFactory, unreadable_config: bytes, caplog: pytest.LogCaptureFixture
) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    (delivery_id,) = await _add_deliveries(
        db, destination_id=destination_id, next_attempt_at=clock.now
    )
    async with db() as session:
        readable_config = await session.scalar(
            sa.select(models.Destination.config).where(models.Destination.id == destination_id)
        )
        await session.execute(
            sa.update(models.Destination)
            .where(models.Destination.id == destination_id)
            .values(config=unreadable_config)
        )
    receiver = _Receiver(_respond(200))
    worker = _worker(db, clock=clock, receiver=receiver)
    with caplog.at_level(logging.ERROR):
        for _ in range(3):
            await _send_due_deliveries(worker)
            clock.now += LEASE
    unreadable_state = await _get_delivery(db, delivery_id)
    async with db() as session:
        await session.execute(
            sa.update(models.Destination)
            .where(models.Destination.id == destination_id)
            .values(config=readable_config)
        )
    await _send_due_deliveries(worker)

    assert unreadable_state[:2] == ("pending", 0)
    assert len(receiver.requests) == 1
    assert (await _get_delivery(db, delivery_id))[:2] == ("delivered", 1)
    assert await _list_attempts(db, delivery_id) == [(200, None)]
    assert [
        record.levelno for record in caplog.records if record.name == DeliveryWorker.__module__
    ] == [logging.ERROR]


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
        destination_name, event_id = (
            await session.execute(
                sa.select(models.Destination.name, models.EventLog.event_id)
                .join(models.Delivery, models.Delivery.destination_id == models.Destination.id)
                .join(models.EventLog, models.EventLog.id == models.Delivery.event_log_id)
                .where(models.Delivery.id == delivery_id)
            )
        ).one()

    assert (await _get_delivery(db, delivery_id))[0] == "failed"
    assert [
        (record.levelno, record.getMessage())
        for record in caplog.records
        if record.name == DeliveryWorker.__module__
    ] == [
        (
            logging.WARNING,
            f"Failed to deliver event {event_id} ({EventType.PROMPT_VERSION_TAG_UPDATED}) to "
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
    for _ in range(11):
        await _send_due_deliveries(worker)
        status, _, next_attempt_at = await _get_delivery(db, delivery_id)
        if status == "pending":
            waits.append(next_attempt_at - clock.now)
            clock.now = next_attempt_at
    clock.now += timedelta(days=30)
    await _send_due_deliveries(worker)

    assert status == "failed"
    assert len(waits) == len(_RETRY_SCHEDULE)
    for wait, scheduled_wait in zip(waits, _RETRY_SCHEDULE):
        assert scheduled_wait * 0.9 <= wait <= scheduled_wait * 1.1
    assert len(receiver.requests) == 11
    assert await _list_attempts(db, delivery_id) == [(503, "http_error")] * 11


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
    assert (await _get_delivery(db, delivery_id))[:2] == ("failed", 1)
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
    assert (await _get_delivery(db, delivery_id))[:2] == ("failed", 1)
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
    assert (await _get_delivery(db, delivery_id))[:2] == ("delivered", 1)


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
    assert (await _get_delivery(db, delivery_id))[:2] == ("delivered", 2)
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
    assert (await _get_delivery(db, delivery_id))[:2] == ("delivered", 1)
    slow_receiver.release.set()
    await asyncio.gather(*sends)
    await _send_due_deliveries(worker)
    assert len(slow_receiver.requests) == 2 * MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION


async def test_delivery_deleted_while_sending_is_dropped(db: DbSessionFactory) -> None:
    clock = _DatabaseClock()
    destination_id = await _add_destination(db)
    await _add_deliveries(db, destination_id=destination_id, next_attempt_at=clock.now)
    held_receiver = _HeldReceiver()
    (send,) = await _worker(db, clock=clock, receiver=held_receiver).claim_due_deliveries()
    await held_receiver.wait_for_requests(1)
    async with db() as session:
        await session.execute(
            sa.delete(models.Destination).where(models.Destination.id == destination_id)
        )
    held_receiver.release.set()
    await send

    async with db() as session:
        assert await session.scalar(sa.select(sa.func.count(models.DeliveryAttempt.id))) == 0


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
