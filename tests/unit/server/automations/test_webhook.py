import json
import socket
from dataclasses import replace
from datetime import datetime, timezone
from functools import partial
from typing import Any

import httpx2
import pytest

from phoenix.server.automations.webhook import (
    InvalidWebhookUrlError,
    RunReport,
    WebhookSender,
    validate_webhook_url,
)

_REPORT = RunReport(
    automation_gid="QXV0b21hdGlvbjox",
    automation_name="Morning error digest",
    project_gid="UHJvamVjdDo3",
    project_name="checkout-service",
    run_gid="QXV0b21hdGlvblJ1bjo0",
    status="SUCCEEDED",
    triggered_by="SCHEDULE",
    started_at=datetime(2026, 6, 2, 9, 0, tzinfo=timezone.utc),
    finished_at=datetime(2026, 6, 2, 9, 3, 5, tzinfo=timezone.utc),
    summary="## Error rate doubled overnight\nTimeouts in the payment step.",
    error=None,
    agent_session_gid="QWdlbnRTZXNzaW9uOjk=",
    trace_id="0af7651916cd43dd8448eb211c80319c",
)

_PUBLIC_ADDRESS = "93.184.215.14"


class TestValidateWebhookUrl:
    @pytest.mark.parametrize(
        "webhook_url",
        [
            "https://hooks.example.com/services/T000/B000",
            "http://hooks.example.com:8080/run?source=phoenix",
            "https://[2606:2800:21f:cb07:6820:80da:af6b:8b2c]/hook",
        ],
    )
    def test_accepts_an_absolute_http_url(self, webhook_url: str) -> None:
        assert validate_webhook_url(webhook_url) == webhook_url

    def test_trims_surrounding_whitespace(self) -> None:
        assert (
            validate_webhook_url("  https://hooks.example.com/run\n")
            == "https://hooks.example.com/run"
        )

    @pytest.mark.parametrize(
        "webhook_url",
        [
            pytest.param("", id="empty"),
            pytest.param("hooks.example.com/run", id="no-scheme"),
            pytest.param("/run", id="relative-path"),
            pytest.param("ftp://hooks.example.com/run", id="ftp"),
            pytest.param("file:///etc/passwd", id="file"),
            pytest.param("javascript:alert(1)", id="javascript"),
            pytest.param("gopher://hooks.example.com:70/_run", id="gopher"),
            pytest.param("https://", id="no-host"),
            pytest.param("https:///run", id="empty-host"),
        ],
    )
    def test_rejects_a_url_that_is_not_http_with_a_host(self, webhook_url: str) -> None:
        with pytest.raises(InvalidWebhookUrlError, match="http:// or https://"):
            validate_webhook_url(webhook_url)

    @pytest.mark.parametrize(
        "webhook_url",
        [
            pytest.param("https://user:secret@hooks.example.com/run", id="user-and-password"),
            pytest.param("https://user@hooks.example.com/run", id="user-only"),
        ],
    )
    def test_rejects_a_url_with_credentials(self, webhook_url: str) -> None:
        with pytest.raises(InvalidWebhookUrlError, match="credentials"):
            validate_webhook_url(webhook_url)


class TestRunReportPayload:
    def test_describes_the_automation_and_the_run(self) -> None:
        assert _REPORT.to_payload() == {
            "event": "automation_run.completed",
            "text": (
                "*Morning error digest: succeeded*\n"
                "## Error rate doubled overnight\nTimeouts in the payment step."
            ),
            "automation": {
                "id": "QXV0b21hdGlvbjox",
                "name": "Morning error digest",
                "project": {"id": "UHJvamVjdDo3", "name": "checkout-service"},
            },
            "run": {
                "id": "QXV0b21hdGlvblJ1bjo0",
                "status": "SUCCEEDED",
                "triggered_by": "SCHEDULE",
                "started_at": "2026-06-02T09:00:00+00:00",
                "finished_at": "2026-06-02T09:03:05+00:00",
                "summary": "## Error rate doubled overnight\nTimeouts in the payment step.",
                "error": None,
                "agent_session_id": "QWdlbnRTZXNzaW9uOjk=",
                "trace_id": "0af7651916cd43dd8448eb211c80319c",
            },
        }

    def test_is_json_serializable(self) -> None:
        payload = _REPORT.to_payload()
        assert json.loads(json.dumps(payload)) == payload

    def test_has_no_project_for_an_automation_scoped_to_all_projects(self) -> None:
        report = replace(_REPORT, project_gid=None, project_name=None)
        assert report.to_payload()["automation"]["project"] is None

    def test_text_carries_the_error_of_a_run_without_a_summary(self) -> None:
        report = replace(
            _REPORT,
            status="TIMED_OUT",
            summary=None,
            error="The run reached its time limit before the agent finished.",
        )
        payload = report.to_payload()
        assert payload["text"] == (
            "*Morning error digest: timed out*\n"
            "The run reached its time limit before the agent finished."
        )
        assert payload["run"]["status"] == "TIMED_OUT"
        assert payload["run"]["summary"] is None

    def test_text_is_only_the_headline_when_the_run_has_no_summary_or_error(self) -> None:
        report = replace(_REPORT, status="FAILED", summary=None, error=None)
        assert report.to_payload()["text"] == "*Morning error digest: failed*"

    def test_text_is_capped_while_the_summary_is_sent_whole(self) -> None:
        long_summary = "x" * 10_000
        payload = replace(_REPORT, summary=long_summary).to_payload()
        assert len(payload["text"]) == 3_500
        assert payload["text"].startswith("*Morning error digest: succeeded*\nxxx")
        assert payload["run"]["summary"] == long_summary


class _Destination:
    """A webhook destination served in memory; records what the sender posts to it."""

    def __init__(self, response: httpx2.Response | Exception) -> None:
        self._response = response
        self.requests: list[httpx2.Request] = []

    def handle_request(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if isinstance(self._response, Exception):
            raise self._response
        return self._response


def _serve_webhooks_in_memory(
    monkeypatch: pytest.MonkeyPatch,
    response: httpx2.Response | Exception,
) -> _Destination:
    """Route the sender's HTTP client to an in-memory destination instead of the network."""
    destination = _Destination(response)
    monkeypatch.setattr(
        httpx2,
        "AsyncClient",
        partial(httpx2.AsyncClient, transport=httpx2.MockTransport(destination.handle_request)),
    )
    return destination


def _resolve_hosts_to(monkeypatch: pytest.MonkeyPatch, *addresses: str) -> list[str]:
    """Answer every DNS lookup with ``addresses``; returns the host names that were looked up."""
    hosts_looked_up: list[str] = []

    def getaddrinfo(host: str, *_: Any, **__: Any) -> list[tuple[Any, ...]]:
        hosts_looked_up.append(host)
        return [
            (
                socket.AF_INET6 if ":" in address else socket.AF_INET,
                socket.SOCK_STREAM,
                socket.IPPROTO_TCP,
                "",
                (address, 0, 0, 0) if ":" in address else (address, 0),
            )
            for address in addresses
        ]

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    return hosts_looked_up


class TestWebhookSender:
    async def test_posts_the_report_as_json_to_a_public_destination(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        destination = _serve_webhooks_in_memory(monkeypatch, httpx2.Response(200))
        hosts_looked_up = _resolve_hosts_to(monkeypatch, _PUBLIC_ADDRESS)

        await WebhookSender(allow_private_hosts=False).send(
            webhook_url="https://hooks.example.com/services/T000?source=phoenix",
            report=_REPORT,
        )

        assert hosts_looked_up == ["hooks.example.com"]
        (request,) = destination.requests
        assert request.method == "POST"
        assert str(request.url) == "https://hooks.example.com/services/T000?source=phoenix"
        assert request.headers["content-type"] == "application/json"
        assert json.loads(request.content) == _REPORT.to_payload()

    @pytest.mark.parametrize(
        "webhook_url",
        [
            pytest.param("http://127.0.0.1:6006/v1/projects", id="ipv4-loopback"),
            pytest.param("http://127.8.8.8/", id="ipv4-loopback-range"),
            pytest.param("http://[::1]:6006/", id="ipv6-loopback"),
            pytest.param("http://0.0.0.0:6006/", id="unspecified"),
            pytest.param("http://10.0.0.5/hook", id="private-10"),
            pytest.param("http://172.16.4.1/hook", id="private-172-16"),
            pytest.param("http://192.168.1.10/hook", id="private-192-168"),
            pytest.param("http://[fd12:3456:789a::1]/hook", id="ipv6-unique-local"),
            pytest.param("http://169.254.169.254/latest/meta-data/", id="link-local-metadata"),
            pytest.param("http://[fe80::1]/hook", id="ipv6-link-local"),
            pytest.param("http://[::ffff:127.0.0.1]/hook", id="ipv4-mapped-loopback"),
            pytest.param("http://100.64.0.1/hook", id="carrier-grade-nat"),
        ],
    )
    async def test_refuses_an_address_that_is_not_public(
        self,
        monkeypatch: pytest.MonkeyPatch,
        webhook_url: str,
    ) -> None:
        destination = _serve_webhooks_in_memory(monkeypatch, httpx2.Response(200))

        await WebhookSender(allow_private_hosts=False).send(
            webhook_url=webhook_url,
            report=_REPORT,
        )

        assert destination.requests == []

    @pytest.mark.parametrize(
        "resolved_addresses",
        [
            pytest.param(("127.0.0.1",), id="loopback"),
            pytest.param(("10.0.0.5",), id="private"),
            pytest.param(("169.254.169.254",), id="link-local-metadata"),
            pytest.param(("fd00:ec2::254",), id="ipv6-unique-local-metadata"),
            pytest.param((_PUBLIC_ADDRESS, "10.0.0.5"), id="public-and-private"),
        ],
    )
    async def test_refuses_a_host_name_that_resolves_to_an_address_that_is_not_public(
        self,
        monkeypatch: pytest.MonkeyPatch,
        resolved_addresses: tuple[str, ...],
    ) -> None:
        destination = _serve_webhooks_in_memory(monkeypatch, httpx2.Response(200))
        _resolve_hosts_to(monkeypatch, *resolved_addresses)

        await WebhookSender(allow_private_hosts=False).send(
            webhook_url="https://internal.example.com/hook",
            report=_REPORT,
        )

        assert destination.requests == []

    @pytest.mark.parametrize(
        "webhook_url",
        ["http://127.0.0.1:8080/hook", "http://192.168.1.10/hook"],
    )
    async def test_posts_to_a_private_address_when_private_hosts_are_allowed(
        self,
        monkeypatch: pytest.MonkeyPatch,
        webhook_url: str,
    ) -> None:
        destination = _serve_webhooks_in_memory(monkeypatch, httpx2.Response(200))

        await WebhookSender(allow_private_hosts=True).send(
            webhook_url=webhook_url,
            report=_REPORT,
        )

        (request,) = destination.requests
        assert str(request.url) == webhook_url

    async def test_does_not_follow_a_redirect(self, monkeypatch: pytest.MonkeyPatch) -> None:
        destination = _serve_webhooks_in_memory(
            monkeypatch,
            httpx2.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"}),
        )
        _resolve_hosts_to(monkeypatch, _PUBLIC_ADDRESS)

        await WebhookSender(allow_private_hosts=False).send(
            webhook_url="https://hooks.example.com/run",
            report=_REPORT,
        )

        (request,) = destination.requests
        assert request.url.host == "hooks.example.com"

    @pytest.mark.parametrize(
        "response",
        [
            pytest.param(httpx2.Response(500), id="server-error"),
            pytest.param(httpx2.Response(404), id="not-found"),
            pytest.param(httpx2.ConnectError("connection refused"), id="connection-refused"),
            pytest.param(httpx2.ReadTimeout("timed out"), id="timeout"),
        ],
    )
    async def test_does_not_raise_when_delivery_fails(
        self,
        monkeypatch: pytest.MonkeyPatch,
        response: httpx2.Response | Exception,
    ) -> None:
        destination = _serve_webhooks_in_memory(monkeypatch, response)
        _resolve_hosts_to(monkeypatch, _PUBLIC_ADDRESS)

        await WebhookSender(allow_private_hosts=False).send(
            webhook_url="https://hooks.example.com/run",
            report=_REPORT,
        )

        assert len(destination.requests) == 1

    async def test_does_not_raise_when_the_host_name_does_not_resolve(
        self,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        destination = _serve_webhooks_in_memory(monkeypatch, httpx2.Response(200))

        def fail_to_resolve(*_: Any, **__: Any) -> list[tuple[Any, ...]]:
            raise socket.gaierror(socket.EAI_NONAME, "nodename nor servname provided")

        monkeypatch.setattr(socket, "getaddrinfo", fail_to_resolve)

        await WebhookSender(allow_private_hosts=False).send(
            webhook_url="https://no-such-host.example.com/run",
            report=_REPORT,
        )

        assert destination.requests == []

    @pytest.mark.parametrize("allow_private_hosts", [True, False])
    async def test_does_not_post_to_a_url_that_is_not_http(
        self,
        monkeypatch: pytest.MonkeyPatch,
        allow_private_hosts: bool,
    ) -> None:
        destination = _serve_webhooks_in_memory(monkeypatch, httpx2.Response(200))
        _resolve_hosts_to(monkeypatch, _PUBLIC_ADDRESS)

        await WebhookSender(allow_private_hosts=allow_private_hosts).send(
            webhook_url="ftp://hooks.example.com/run",
            report=_REPORT,
        )

        assert destination.requests == []
