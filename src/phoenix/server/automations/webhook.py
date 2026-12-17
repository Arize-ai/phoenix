"""Delivers a finished automation run to the automation's webhook destination."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import socket
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Optional
from urllib.parse import urlsplit

import httpx2

from phoenix.db import models

logger = logging.getLogger(__name__)

_DELIVERY_TIMEOUT_SECONDS = 10.0
_MAX_TEXT_CHARS = 3_500


class InvalidWebhookUrlError(ValueError):
    """A webhook URL that automations will not deliver to."""


@dataclass(frozen=True)
class RunReport:
    """What a webhook destination is told about a finished run."""

    automation_gid: str
    automation_name: str
    project_gid: Optional[str]
    project_name: Optional[str]
    run_gid: str
    status: models.AutomationRunStatus
    triggered_by: models.AutomationRunTrigger
    started_at: datetime
    finished_at: datetime
    summary: Optional[str]
    error: Optional[str]
    agent_session_gid: Optional[str]
    trace_id: Optional[str]

    def to_payload(self) -> dict[str, Any]:
        """The JSON body posted to the webhook.

        ``text`` repeats the outcome as one markdown string, the field chat
        tools' incoming webhooks read, so the same URL field serves a custom
        receiver and a channel.
        """
        headline = f"{self.automation_name}: {self.status.replace('_', ' ').lower()}"
        body = self.summary or self.error or ""
        return {
            "event": "automation_run.completed",
            "text": f"*{headline}*\n{body}"[:_MAX_TEXT_CHARS].rstrip(),
            "automation": {
                "id": self.automation_gid,
                "name": self.automation_name,
                "project": (
                    {"id": self.project_gid, "name": self.project_name}
                    if self.project_gid is not None
                    else None
                ),
            },
            "run": {
                "id": self.run_gid,
                "status": self.status,
                "triggered_by": self.triggered_by,
                "started_at": self.started_at.isoformat(),
                "finished_at": self.finished_at.isoformat(),
                "summary": self.summary,
                "error": self.error,
                "agent_session_id": self.agent_session_gid,
                "trace_id": self.trace_id,
            },
        }


def validate_webhook_url(webhook_url: str) -> str:
    """Return the trimmed URL if it is an absolute http(s) URL with a host.

    Raises:
        InvalidWebhookUrlError: Otherwise.
    """
    trimmed_url = webhook_url.strip()
    parts = urlsplit(trimmed_url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise InvalidWebhookUrlError("A webhook URL must be an http:// or https:// URL.")
    if parts.username or parts.password:
        raise InvalidWebhookUrlError("A webhook URL must not contain credentials.")
    return trimmed_url


class WebhookSender:
    """Posts run reports to webhook URLs supplied by users.

    Args:
        allow_private_hosts: Deliver to loopback, private and link-local
            addresses too. Off by default: a webhook URL is user input, and the
            server must not be steered into requests against its own network.
    """

    def __init__(self, *, allow_private_hosts: bool) -> None:
        self._allow_private_hosts = allow_private_hosts

    async def send(self, *, webhook_url: str, report: RunReport) -> None:
        """Deliver ``report``; failures are logged, never raised.

        A destination that is down must not fail the run that reported to it.
        """
        try:
            await self._ensure_deliverable(webhook_url)
            async with httpx2.AsyncClient(
                timeout=_DELIVERY_TIMEOUT_SECONDS,
                follow_redirects=False,
            ) as client:
                response = await client.post(webhook_url, json=report.to_payload())
                response.raise_for_status()
        except (InvalidWebhookUrlError, httpx2.HTTPError, OSError) as exc:
            logger.warning(
                "Webhook delivery failed for automation run %s (%s)",
                report.run_gid,
                type(exc).__name__,
            )

    async def _ensure_deliverable(self, webhook_url: str) -> None:
        hostname = urlsplit(validate_webhook_url(webhook_url)).hostname
        assert hostname is not None
        if self._allow_private_hosts:
            return
        address_infos = await asyncio.get_running_loop().getaddrinfo(
            hostname,
            None,
            type=socket.SOCK_STREAM,
        )
        for address_info in address_infos:
            address = ipaddress.ip_address(address_info[4][0])
            if not address.is_global:
                raise InvalidWebhookUrlError("The webhook host is not a public address.")
