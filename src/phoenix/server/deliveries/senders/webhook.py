"""Sends deliveries to webhooks as signed HTTP POST requests."""

import json
import socket
import ssl
from asyncio import timeout
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Optional, Union

import httpx2

from phoenix.server.deliveries.senders.base import ClaimedDelivery, DeliveryAttemptResult
from phoenix.server.deliveries.signing import sign_webhook
from phoenix.server.deliveries.url_guard import (
    AllowedHost,
    BlockedUrlError,
    ResolveHost,
    check_url,
    resolve_host,
)
from phoenix.version import __version__ as phoenix_version

REQUEST_TIMEOUT_SECONDS = 15.0
"""The longest a request may take, from resolving the host to receiving the status line."""

WebhookSendError = Literal["timeout", "connection_error", "tls_error", "blocked_address"]


@dataclass(frozen=True)
class WebhookRequest:
    url: str
    headers: dict[str, str]
    body: bytes


class WebhookSender:
    def __init__(
        self,
        *,
        allowed_hosts: Sequence[AllowedHost],
        transport: Optional[httpx2.AsyncBaseTransport] = None,
        resolve_host: ResolveHost = resolve_host,
    ) -> None:
        self._allowed_hosts = allowed_hosts
        self._transport = transport
        self._resolve_host = resolve_host
        self._ssl_context = httpx2.create_ssl_context()

    def build_request(self, *, delivery: ClaimedDelivery) -> WebhookRequest:
        event_id = delivery.payload["id"]
        body = json.dumps(delivery.payload, separators=(",", ":")).encode()
        timestamp = str(int(delivery.claimed_at.timestamp()))
        return WebhookRequest(
            url=delivery.destination_config.url,
            headers={
                "content-type": "application/json",
                "user-agent": f"Phoenix-Webhooks/{phoenix_version}",
                "webhook-id": event_id,
                "webhook-timestamp": timestamp,
                "webhook-signature": sign_webhook(
                    secret=delivery.destination_secret,
                    event_id=event_id,
                    timestamp=timestamp,
                    body=body,
                ),
            },
            body=body,
        )

    async def send_request(self, *, request: WebhookRequest) -> Union[int, WebhookSendError]:
        """Returns the response's status code, or the error that kept a response from
        arriving."""
        try:
            async with timeout(REQUEST_TIMEOUT_SECONDS):
                return await self._post(request)
        except BlockedUrlError:
            return "blocked_address"
        except (TimeoutError, httpx2.TimeoutException):
            return "timeout"
        except socket.gaierror:
            return "connection_error"
        except httpx2.TransportError as error:
            return "tls_error" if _is_caused_by_tls(error) else "connection_error"

    def classify_result(self, *, response: Union[int, WebhookSendError]) -> DeliveryAttemptResult:
        if isinstance(response, int):
            if 200 <= response < 300:
                return DeliveryAttemptResult(
                    status="delivered", status_code=response, error_type=None
                )
            return DeliveryAttemptResult(
                status="failed" if response == 410 else "pending",
                status_code=response,
                error_type="http_error",
            )
        return DeliveryAttemptResult(
            status="failed" if response == "blocked_address" else "pending",
            status_code=None,
            error_type=response,
        )

    async def _post(self, request: WebhookRequest) -> int:
        """Connects to the address that passed the check, so a later DNS answer cannot
        redirect the request, while TLS still verifies the certificate against the host."""
        checked_url = await check_url(
            url=request.url, allowed_hosts=self._allowed_hosts, resolve_host=self._resolve_host
        )
        url = checked_url.url
        async with httpx2.AsyncClient(
            transport=self._transport,
            verify=self._ssl_context,
            timeout=REQUEST_TIMEOUT_SECONDS,
            follow_redirects=False,
        ) as client:
            async with client.stream(
                "POST",
                url.copy_with(host=str(checked_url.address)),
                content=request.body,
                headers={**request.headers, "host": url.netloc.decode("ascii")},
                extensions={"sni_hostname": url.raw_host.decode("ascii")},
            ) as response:
                return response.status_code


def _is_caused_by_tls(error: BaseException) -> bool:
    cause: Optional[BaseException] = error
    while cause is not None:
        if isinstance(cause, ssl.SSLError):
            return True
        cause = cause.__cause__ or cause.__context__
    return False
