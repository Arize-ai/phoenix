import logging
from asyncio import Event, Task, create_task, wait, wait_for
from collections import Counter
from collections.abc import Awaitable, Callable
from contextlib import suppress
from datetime import datetime, timedelta
from functools import partial
from time import monotonic
from typing import Any, Optional

from sqlalchemy import func, insert, select, tuple_, type_coerce, update
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlean.dbapi2 import Error as SQLiteError  # type: ignore[import-untyped]
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError

from phoenix.config import get_env_enable_prometheus
from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect, current_database_time
from phoenix.db.types.destinations import DestinationConfig
from phoenix.server.deliveries.backoff import MAX_ATTEMPTS, compute_retry_delay
from phoenix.server.deliveries.senders.base import (
    ClaimedDelivery,
    DeliveryAttemptResult,
    DestinationSender,
)
from phoenix.server.deliveries.senders.webhook import REQUEST_TIMEOUT_SECONDS
from phoenix.server.deliveries.signing import decode_signing_secret
from phoenix.server.prometheus import WEBHOOK_DELIVERY_ATTEMPTS, WEBHOOK_PENDING_DELIVERIES
from phoenix.server.types import DaemonTask, DbSessionFactory

logger = logging.getLogger(__name__)

MAX_REQUESTS_IN_FLIGHT = 32
MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION = 4

LEASE = timedelta(seconds=4 * REQUEST_TIMEOUT_SECONDS)

_POLL_SECONDS = 1.0
_METRICS_INTERVAL_SECONDS = 5.0

DatabaseTime = Callable[[AsyncSession, SupportedSQLDialect], Awaitable[datetime]]


class DeliveryWorker(DaemonTask):
    """Sends due deliveries. Every replica runs one, and the database decides which worker
    sends each delivery."""

    def __init__(
        self,
        db: DbSessionFactory,
        *,
        decrypt: Callable[[bytes], bytes],
        sender: DestinationSender[Any, Any],
        database_time: DatabaseTime = current_database_time,
    ) -> None:
        super().__init__()
        self._db = db
        self._decrypt = decrypt
        self._sender = sender
        self._database_time = database_time
        self._num_in_flight_by_destination: Counter[int] = Counter()
        self._unreadable_destination_ids: set[int] = set()
        self._sending: set[Task[None]] = set()
        self._slot_freed = Event()
        self._publish_metrics = get_env_enable_prometheus()

    async def _run(self) -> None:
        next_metrics_at = monotonic()
        while self._running:
            self._slot_freed.clear()
            try:
                await self.claim_due_deliveries()
            except (SQLAlchemyError, SQLiteError, OSError):
                logger.exception("Failed to claim due deliveries")
            if self._publish_metrics and monotonic() >= next_metrics_at:
                next_metrics_at = monotonic() + _METRICS_INTERVAL_SECONDS
                with suppress(SQLAlchemyError, SQLiteError, OSError):
                    await self._publish_pending_deliveries()
            with suppress(TimeoutError):
                await wait_for(self._slot_freed.wait(), timeout=_POLL_SECONDS)

    async def _publish_pending_deliveries(self) -> None:
        async with self._db.read() as session:
            num_pending = await session.scalar(
                select(func.count(models.Delivery.id)).where(models.Delivery.status == "pending")
            )
        WEBHOOK_PENDING_DELIVERIES.set(num_pending or 0)

    async def stop(self) -> None:
        await super().stop()
        sending = list(self._sending)
        for task in sending:
            task.cancel()
        if sending:
            await wait(sending)

    async def claim_due_deliveries(self) -> list[Task[None]]:
        """Claims due deliveries while there is capacity for them, and starts sending each one
        without waiting for it."""
        await self._fail_exhausted_deliveries()
        tasks: list[Task[None]] = []
        while deliveries := await self._claim():
            tasks.extend(self._start(delivery) for delivery in deliveries)
        return tasks

    async def _fail_exhausted_deliveries(self) -> None:
        """Fails each due delivery that has used all its attempts. It is still pending because
        its last claim never recorded a result."""
        async with self._db() as session:
            now = await self._database_time(session, self._db.dialect)
            exhausted = select(models.Delivery.id).where(
                models.Delivery.status == "pending",
                models.Delivery.next_attempt_at <= now,
                models.Delivery.num_attempts >= MAX_ATTEMPTS,
            )
            if self._db.dialect is SupportedSQLDialect.POSTGRESQL:
                exhausted = exhausted.with_for_update(skip_locked=True)
            failed_ids = list(
                await session.scalars(
                    update(models.Delivery)
                    .where(models.Delivery.id.in_(exhausted))
                    .values(status="failed", next_attempt_at=None)
                    .returning(models.Delivery.id)
                )
            )
            if not failed_ids:
                return
            failed_deliveries = (
                await session.execute(
                    select(
                        models.Event.payload,
                        models.Event.event_type,
                        models.EventDestination.id,
                        models.EventDestination.name,
                    )
                    .join(models.Delivery, models.Delivery.event_id == models.Event.id)
                    .join(
                        models.EventDestination,
                        models.EventDestination.id == models.Delivery.destination_id,
                    )
                    .where(models.Delivery.id.in_(failed_ids))
                )
            ).all()
        for payload, event_type, destination_id, destination_name in failed_deliveries:
            _log_failed_delivery(
                event_id=payload["id"],
                event_type=event_type,
                destination_id=destination_id,
                destination_name=destination_name,
                last_attempt="no result recorded",
            )

    async def _claim(self) -> list[ClaimedDelivery]:
        num_free = MAX_REQUESTS_IN_FLIGHT - self._num_in_flight_by_destination.total()
        if num_free <= 0:
            return []
        num_in_flight_by_destination = Counter(self._num_in_flight_by_destination)
        busy_destination_ids = [
            destination_id
            for destination_id, num_in_flight in num_in_flight_by_destination.items()
            if num_in_flight >= MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION
        ]
        async with self._db() as session:
            now = await self._database_time(session, self._db.dialect)
            is_due = (
                (models.Delivery.status == "pending")
                & (models.Delivery.next_attempt_at <= now)
                & (models.Delivery.num_attempts < MAX_ATTEMPTS)
            )
            due = (
                select(
                    models.Delivery.id,
                    models.Delivery.destination_id,
                    models.Delivery.num_attempts,
                )
                .where(
                    is_due,
                    models.Delivery.destination_id.in_(
                        select(models.EventDestination.id).where(models.EventDestination.enabled)
                    ),
                    models.Delivery.destination_id.not_in(busy_destination_ids),
                )
                .order_by(models.Delivery.next_attempt_at, models.Delivery.id)
                .limit(num_free)
            )
            if self._db.dialect is SupportedSQLDialect.POSTGRESQL:
                due = due.with_for_update(skip_locked=True)
            chosen: list[tuple[int, int]] = []
            for delivery_id, destination_id, num_attempts in await session.execute(due):
                if num_in_flight_by_destination[destination_id] < (
                    MAX_REQUESTS_IN_FLIGHT_PER_DESTINATION
                ):
                    num_in_flight_by_destination[destination_id] += 1
                    chosen.append((delivery_id, num_attempts))
            if not chosen:
                return []
            claimed_ids = list(
                await session.scalars(
                    update(models.Delivery)
                    .where(
                        tuple_(models.Delivery.id, models.Delivery.num_attempts).in_(chosen),
                        is_due,
                    )
                    .values(
                        num_attempts=models.Delivery.num_attempts + 1,
                        next_attempt_at=now + LEASE,
                    )
                    .returning(models.Delivery.id)
                )
            )
            if not claimed_ids:
                return []
            claimed = await session.execute(
                select(
                    models.Delivery.id,
                    models.Delivery.destination_id,
                    models.EventDestination.name,
                    models.Delivery.num_attempts,
                    models.Event.event_type,
                    models.Event.payload,
                    type_coerce(models.EventDestination.config, models.JSON_),
                    models.EventDestination.secret,
                )
                .join(models.Event, models.Event.id == models.Delivery.event_id)
                .join(
                    models.EventDestination,
                    models.EventDestination.id == models.Delivery.destination_id,
                )
                .where(models.Delivery.id.in_(claimed_ids))
            )
            deliveries: list[ClaimedDelivery] = []
            unreadable_delivery_ids: list[int] = []
            for (
                delivery_id,
                destination_id,
                destination_name,
                num_attempts,
                event_type,
                payload,
                config,
                encrypted_secret,
            ) in claimed:
                try:
                    destination_config = DestinationConfig.model_validate(config).root
                    destination_secret = self._decrypt(encrypted_secret).decode()
                    decode_signing_secret(destination_secret)
                except ValueError:
                    # The error can quote the secret, so it stays out of the log.
                    unreadable_delivery_ids.append(delivery_id)
                    if destination_id not in self._unreadable_destination_ids:
                        self._unreadable_destination_ids.add(destination_id)
                        logger.error(
                            "Failed to read the config or the secret of destination %s; its "
                            "deliveries wait until both can be read",
                            destination_id,
                        )
                    continue
                deliveries.append(
                    ClaimedDelivery(
                        delivery_id=delivery_id,
                        destination_id=destination_id,
                        destination_name=destination_name,
                        num_attempts=num_attempts,
                        claimed_at=now,
                        event_type=event_type,
                        payload=payload,
                        destination_config=destination_config,
                        destination_secret=destination_secret,
                    )
                )
            if unreadable_delivery_ids:
                await session.execute(
                    update(models.Delivery)
                    .where(models.Delivery.id.in_(unreadable_delivery_ids))
                    .values(num_attempts=models.Delivery.num_attempts - 1)
                )
            return deliveries

    def _start(self, delivery: ClaimedDelivery) -> Task[None]:
        self._num_in_flight_by_destination[delivery.destination_id] += 1
        task = create_task(self._send(delivery))
        self._sending.add(task)
        task.add_done_callback(partial(self._finish, destination_id=delivery.destination_id))
        return task

    def _finish(self, task: Task[None], *, destination_id: int) -> None:
        self._sending.discard(task)
        self._num_in_flight_by_destination[destination_id] -= 1
        if not self._num_in_flight_by_destination[destination_id]:
            del self._num_in_flight_by_destination[destination_id]
        self._slot_freed.set()
        if not task.cancelled() and (error := task.exception()) is not None:
            logger.error("Failed to send a delivery", exc_info=error)

    async def _send(self, delivery: ClaimedDelivery) -> None:
        request = self._sender.build_request(delivery=delivery)
        started_at = monotonic()
        response = await self._sender.send_request(request=request)
        duration_ms = round((monotonic() - started_at) * 1000)
        result = self._sender.classify_result(response=response)
        with suppress(IntegrityError, SQLiteIntegrityError):
            await self._record(delivery=delivery, result=result, duration_ms=duration_ms)

    async def _record(
        self, *, delivery: ClaimedDelivery, result: DeliveryAttemptResult, duration_ms: int
    ) -> None:
        """Records the attempt, and writes its result to the delivery unless a later claim has
        taken the delivery over. A delivery deleted meanwhile fails the insert with an integrity
        error."""
        async with self._db() as session:
            await session.execute(
                insert(models.DeliveryAttempt).values(
                    delivery_id=delivery.delivery_id,
                    started_at=delivery.claimed_at,
                    duration_ms=duration_ms,
                    status_code=result.status_code,
                    error_type=result.error_type,
                )
            )
            next_state: dict[str, Any]
            if result.status != "pending":
                next_state = {"status": result.status, "next_attempt_at": None}
            elif (retry_delay := compute_retry_delay(num_attempts=delivery.num_attempts)) is None:
                next_state = {"status": "failed", "next_attempt_at": None}
            else:
                now = await self._database_time(session, self._db.dialect)
                next_state = {"next_attempt_at": now + retry_delay}
            updated_delivery_id = await session.scalar(
                update(models.Delivery)
                .where(
                    models.Delivery.id == delivery.delivery_id,
                    models.Delivery.num_attempts == delivery.num_attempts,
                )
                .values(**next_state)
                .returning(models.Delivery.id)
            )
        WEBHOOK_DELIVERY_ATTEMPTS.labels(result=result.error_type or "delivered").inc()
        if updated_delivery_id is not None and next_state.get("status") == "failed":
            _log_failed_delivery(
                event_id=delivery.payload["id"],
                event_type=delivery.event_type,
                destination_id=delivery.destination_id,
                destination_name=delivery.destination_name,
                last_attempt=f"status code {result.status_code}"
                if result.status_code is not None
                else result.error_type,
            )


def _log_failed_delivery(
    *,
    event_id: str,
    event_type: str,
    destination_id: int,
    destination_name: str,
    last_attempt: Optional[str],
) -> None:
    logger.warning(
        "Failed to deliver event %s (%s) to destination %s (%r), and it will not be "
        "retried. Last attempt: %s",
        event_id,
        event_type,
        destination_id,
        destination_name,
        last_attempt,
    )
