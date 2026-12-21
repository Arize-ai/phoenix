"""Sends webhook deliveries, signed as Standard Webhooks specifies."""

import hashlib
import hmac
import socket
from asyncio import gather, get_running_loop, sleep
from base64 import b64decode, b64encode
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta, timezone
from ipaddress import IPv4Address, IPv6Address, ip_address
from secrets import token_hex
from typing import Optional, Protocol, Union

import httpx2

from phoenix.server.api.events.event_bus import WEBHOOK_SECRET_PREFIX, EventBus
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.events.webhook_records import ClaimedDelivery
from phoenix.server.types import DaemonTask

RETRY_DELAYS: tuple[timedelta, ...] = (
    timedelta(seconds=5),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=5),
    timedelta(hours=10),
    *(timedelta(hours=14),) * 4,
)
"""The wait before each retry of a failed delivery. When the last retry fails, the webhook
turns off."""

POLL_SECONDS = 1.0
CLAIM_LIMIT = 20
TIMEOUT_SECONDS = 15.0
RESPONSE_BODY_LIMIT = 4096
"""The bytes of a response body an attempt keeps."""

IPAddress = Union[IPv4Address, IPv6Address]


class ResolveHost(Protocol):
    async def __call__(self, *, host: str, port: int) -> Sequence[str]: ...


class _RefusedAddressError(Exception):
    """The endpoint's host resolves to an address Phoenix does not send to."""


async def _resolve_host(*, host: str, port: int) -> Sequence[str]:
    address_infos = await get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    return [str(address_info[4][0]) for address_info in address_infos]


def _is_public_address(address: IPAddress) -> bool:
    """Whether the address is publicly routable: not loopback, private, link-local,
    unique-local, unspecified, multicast or a cloud metadata address."""
    return address.is_global and not address.is_multicast


def sign_webhook(*, secret: str, event_id: str, timestamp: str, body: str) -> str:
    """The `webhook-signature` header value for a request."""
    key = b64decode(secret.removeprefix(WEBHOOK_SECRET_PREFIX))
    digest = hmac.new(key, f"{event_id}.{timestamp}.{body}".encode(), hashlib.sha256).digest()
    return f"v1,{b64encode(digest).decode('ascii')}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


class WebhookSender(DaemonTask):
    """Claims due deliveries and sends each one, retrying a failure on `RETRY_DELAYS`."""

    def __init__(
        self,
        *,
        event_bus: EventBus,
        transport: Optional[httpx2.AsyncBaseTransport] = None,
        resolve_host: ResolveHost = _resolve_host,
        now: Callable[[], datetime] = _now,
    ) -> None:
        super().__init__()
        self._event_bus = event_bus
        self._transport = transport
        self._resolve_host = resolve_host
        self._now = now

    async def _run(self) -> None:
        while self._running:
            await self.send_due_deliveries()
            await sleep(POLL_SECONDS)

    async def send_due_deliveries(self) -> None:
        deliveries = self._event_bus.claim(claimed_by=token_hex(8), limit=CLAIM_LIMIT)
        if not deliveries:
            return
        async with httpx2.AsyncClient(
            transport=self._transport, timeout=TIMEOUT_SECONDS, follow_redirects=False
        ) as client:
            await gather(*(self._send(client, delivery=delivery) for delivery in deliveries))

    async def _send(self, client: httpx2.AsyncClient, *, delivery: ClaimedDelivery) -> None:
        started_at = self._now()
        timestamp = str(int(started_at.timestamp()))
        headers = {
            "content-type": "application/json",
            "webhook-id": delivery.event_id,
            "webhook-timestamp": timestamp,
            "webhook-signature": sign_webhook(
                secret=delivery.secret,
                event_id=delivery.event_id,
                timestamp=timestamp,
                body=delivery.payload,
            ),
        }
        status_code: Optional[int] = None
        response_body: Optional[str] = None
        error: Optional[str] = None
        try:
            status_code, response_body = await self._post(
                client, url=delivery.url, headers=headers, body=delivery.payload
            )
        except socket.gaierror:
            error = "Phoenix could not find the endpoint's host."
        except _RefusedAddressError as refused:
            error = str(refused)
        except httpx2.TimeoutException:
            error = f"The endpoint did not respond within {TIMEOUT_SECONDS:g} seconds."
        except httpx2.HTTPError:
            error = "Phoenix could not connect to the endpoint."
        else:
            if not 200 <= status_code < 300:
                error = f"The endpoint returned {status_code}."
        self._event_bus.add_attempt(
            delivery_id=delivery.delivery_id,
            claimed_by=delivery.claimed_by,
            started_at=started_at,
            status_code=status_code,
            request_headers=headers,
            request_body=delivery.payload,
            response_body=response_body,
            error=error,
        )
        if error is None:
            assert status_code is not None
            self._event_bus.succeed(
                delivery_id=delivery.delivery_id,
                claimed_by=delivery.claimed_by,
                status_code=status_code,
            )
            return
        num_attempts = delivery.attempts + 1
        retries = delivery.event_type != EventType.WEBHOOK_TEST and status_code != 410
        cooldown_until = (
            started_at + RETRY_DELAYS[num_attempts - 1]
            if retries and num_attempts <= len(RETRY_DELAYS)
            else None
        )
        if not self._event_bus.fail(
            delivery_id=delivery.delivery_id,
            claimed_by=delivery.claimed_by,
            status_code=status_code,
            error=error,
            cooldown_until=cooldown_until,
        ):
            return
        if delivery.event_type == EventType.WEBHOOK_TEST or cooldown_until is not None:
            return
        self._event_bus.disable_webhook(
            webhook_id=delivery.webhook_id,
            reason=(
                "The endpoint returned 410 Gone."
                if status_code == 410
                else "A delivery failed after its last retry."
            ),
        )

    async def _post(
        self, client: httpx2.AsyncClient, *, url: str, headers: dict[str, str], body: str
    ) -> tuple[int, str]:
        """POST to the first address the URL's host resolves to, once every address it
        resolves to is public. The connection goes to that address, so a later DNS answer
        cannot redirect it; TLS still verifies the certificate against the host."""
        endpoint = httpx2.URL(url)
        host = endpoint.raw_host.decode("ascii")
        addresses = [
            ip_address(address)
            for address in await self._resolve_host(host=host, port=endpoint.port or 443)
        ]
        if not addresses or not all(_is_public_address(address) for address in addresses):
            raise _RefusedAddressError(
                "The endpoint's host resolves to a private or reserved address, which Phoenix "
                "does not send to."
            )
        async with client.stream(
            "POST",
            endpoint.copy_with(host=str(addresses[0])),
            content=body,
            headers={**headers, "host": endpoint.netloc.decode("ascii")},
            extensions={"sni_hostname": host},
        ) as response:
            response_body = bytearray()
            async for chunk in response.aiter_bytes():
                response_body += chunk
                if len(response_body) >= RESPONSE_BODY_LIMIT:
                    break
        return response.status_code, response_body[:RESPONSE_BODY_LIMIT].decode(errors="replace")
