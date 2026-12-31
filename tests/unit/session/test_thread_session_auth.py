import contextlib
import io
import os
from pathlib import Path
from types import SimpleNamespace
from typing import Iterator
from unittest.mock import AsyncMock, Mock, patch
from urllib.parse import parse_qs, urlparse

import httpx2
import pytest
from asgi_lifespan import LifespanManager
from sqlalchemy import select

import phoenix.session.session as session_module
from phoenix.auth import DEFAULT_ADMIN_EMAIL, DEFAULT_ADMIN_PASSWORD
from phoenix.config import (
    ENV_PHOENIX_DISABLE_BASIC_AUTH,
    ENV_PHOENIX_ENABLE_AUTH,
    ENV_PHOENIX_LDAP_HOST,
    ENV_PHOENIX_SMTP_HOSTNAME,
    ENV_PHOENIX_SMTP_MAIL_FROM,
    ENV_PHOENIX_SMTP_PASSWORD,
    ENV_PHOENIX_SMTP_PORT,
    ENV_PHOENIX_SMTP_USERNAME,
    ENV_PHOENIX_SMTP_VALIDATE_CERTS,
    ENV_PHOENIX_SQL_DATABASE_URL,
    get_env_access_token_expiry,
    get_env_auth_settings,
    get_env_password_reset_token_expiry,
    get_env_phoenix_secret,
    get_env_refresh_token_expiry,
)
from phoenix.db import get_printable_db_url, models
from phoenix.server.email.sender import SimpleEmailSender, email_sender_from_env
from phoenix.server.telemetry import ServerTelemetry
from phoenix.session.session import ThreadSession, launch_app
from tests.unit.conftest import (
    patch_dml_event_handler,
    patch_grpc_server,
    patch_online_eval_daemons,
)


def _fake_server_generator() -> Iterator[Mock]:
    thread = Mock()
    thread.is_alive.return_value = True
    try:
        yield thread
    finally:
        thread.is_alive.return_value = False


def _clear_login_providers(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_PHOENIX_LDAP_HOST, raising=False)
    for key in [key for key in os.environ if key.startswith("PHOENIX_OAUTH2_")]:
        monkeypatch.delenv(key, raising=False)


@pytest.mark.parametrize(
    "host, expected, grpc_host",
    [
        pytest.param("0.0.0.0", True, "0.0.0.0", id="non_loopback"),
        pytest.param("127.0.0.1", False, "127.0.0.1", id="loopback"),
        pytest.param("127.1", False, "127.0.0.1", id="abbreviated_loopback"),
    ],
)
def test_thread_session_auth_follows_host(
    monkeypatch: pytest.MonkeyPatch, host: str, expected: bool, grpc_host: str
) -> None:
    monkeypatch.delenv(ENV_PHOENIX_ENABLE_AUTH, raising=False)
    monkeypatch.delenv(ENV_PHOENIX_DISABLE_BASIC_AUTH, raising=False)
    _clear_login_providers(monkeypatch)
    engine = SimpleNamespace(dialect=SimpleNamespace(name="sqlite"), dispose=AsyncMock())
    session: ThreadSession | None = None
    try:
        with (
            patch.object(session_module, "_session", None),
            patch("phoenix.session.session.create_engine", return_value=engine),
            patch("phoenix.session.session.create_app") as mock_create_app,
        ):
            mock_create_app.return_value = Mock()
            with patch("phoenix.session.session.ThreadServer") as mock_server:
                mock_server.return_value.run_in_thread.return_value = _fake_server_generator()
                session = ThreadSession(database_url="sqlite://", host=host)
    finally:
        if session is not None:
            session.end()
    assert mock_create_app.call_args is not None
    kwargs = mock_create_app.call_args.kwargs
    assert kwargs["authentication_enabled"] is expected
    assert kwargs["grpc_host"] == grpc_host
    assert kwargs["secret"] == get_env_phoenix_secret()
    assert kwargs["access_token_expiry"] == get_env_access_token_expiry()
    assert kwargs["refresh_token_expiry"] == get_env_refresh_token_expiry()
    assert kwargs["password_reset_token_expiry"] == get_env_password_reset_token_expiry()
    assert isinstance(kwargs["server_telemetry"], ServerTelemetry)


async def test_thread_session_login_with_auth(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv(ENV_PHOENIX_ENABLE_AUTH, "true")
    monkeypatch.setenv("PHOENIX_DISABLE_RATE_LIMIT", "true")
    monkeypatch.delenv("PHOENIX_DISABLE_BASIC_AUTH", raising=False)
    monkeypatch.delenv("PHOENIX_DEFAULT_ADMIN_INITIAL_PASSWORD", raising=False)
    database = tmp_path / "phoenix.db"
    with patch("phoenix.session.session.ThreadServer") as mock_server:
        mock_server.return_value.run_in_thread.return_value = _fake_server_generator()
        session = ThreadSession(
            database_url=f"sqlite:///{database}",
            host="127.0.0.1",
        )
    try:
        async with contextlib.AsyncExitStack() as stack:
            await stack.enter_async_context(patch_grpc_server())
            await stack.enter_async_context(patch_dml_event_handler())
            await stack.enter_async_context(patch_online_eval_daemons())
            await stack.enter_async_context(LifespanManager(session.app))
            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=session.app),
                base_url="http://test",
            ) as client:
                response = await client.post(
                    "/auth/login",
                    json={"email": DEFAULT_ADMIN_EMAIL, "password": DEFAULT_ADMIN_PASSWORD},
                )
    finally:
        session.end()
    assert response.status_code == 403
    body = response.json()
    assert isinstance(body.get("password_reset_token"), str)
    assert body["password_reset_token"]


def test_explicit_non_loopback_host_without_a_login_method_matches_the_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(ENV_PHOENIX_ENABLE_AUTH, raising=False)
    monkeypatch.delenv("PHOENIX_SECRET", raising=False)
    monkeypatch.delenv("PHOENIX_ADMIN_SECRET", raising=False)
    monkeypatch.setenv(ENV_PHOENIX_DISABLE_BASIC_AUTH, "true")
    _clear_login_providers(monkeypatch)
    monkeypatch.setenv("PHOENIX_HOST", "0.0.0.0")
    with pytest.raises(ValueError) as environment_error:
        get_env_auth_settings()
    monkeypatch.delenv("PHOENIX_HOST", raising=False)
    with pytest.raises(ValueError) as session_error:
        ThreadSession(database_url="sqlite://", host="0.0.0.0")
    try:
        with (
            patch.object(session_module, "_session", None),
            pytest.raises(ValueError) as launch_error,
        ):
            launch_app(host="0.0.0.0")
    finally:
        if (working_dir := session_module._session_working_dir) is not None:
            session_module._session_working_dir = None
            working_dir.cleanup()
    assert str(session_error.value) == str(environment_error.value)
    assert str(launch_error.value) == str(environment_error.value)


async def test_thread_session_password_reset_uses_configured_smtp(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    smtp_hostname = "smtp.thread-session.test"
    smtp_port = 24681
    smtp_username = "thread-session-smtp-user"
    smtp_password = "thread-session-smtp-secret"
    smtp_mail_from = "phoenix-thread-session@example.com"
    user_email = "local-reset@thread-session.test"
    monkeypatch.setenv(ENV_PHOENIX_ENABLE_AUTH, "true")
    monkeypatch.setenv("PHOENIX_DISABLE_RATE_LIMIT", "true")
    monkeypatch.delenv(ENV_PHOENIX_DISABLE_BASIC_AUTH, raising=False)
    monkeypatch.setenv(ENV_PHOENIX_SMTP_HOSTNAME, smtp_hostname)
    monkeypatch.setenv(ENV_PHOENIX_SMTP_PORT, str(smtp_port))
    monkeypatch.setenv(ENV_PHOENIX_SMTP_USERNAME, smtp_username)
    monkeypatch.setenv(ENV_PHOENIX_SMTP_PASSWORD, smtp_password)
    monkeypatch.setenv(ENV_PHOENIX_SMTP_MAIL_FROM, smtp_mail_from)
    monkeypatch.setenv(ENV_PHOENIX_SMTP_VALIDATE_CERTS, "false")
    with patch("phoenix.session.session.ThreadServer") as mock_server:
        mock_server.return_value.run_in_thread.return_value = _fake_server_generator()
        session = ThreadSession(
            database_url=f"sqlite:///{tmp_path / 'phoenix.db'}",
            host="127.0.0.1",
        )
    try:
        sender = session.app.state.email_sender
        assert isinstance(sender, SimpleEmailSender)
        assert sender.smtp_server == smtp_hostname
        assert sender.smtp_port == smtp_port
        assert sender.username == smtp_username
        assert sender.password == smtp_password
        assert sender.sender_email == smtp_mail_from
        async with contextlib.AsyncExitStack() as stack:
            await stack.enter_async_context(patch_grpc_server())
            await stack.enter_async_context(patch_dml_event_handler())
            await stack.enter_async_context(patch_online_eval_daemons())
            await stack.enter_async_context(LifespanManager(session.app))
            async with session.app.state.db() as db_session:
                role_id = await db_session.scalar(select(models.UserRole.id).limit(1))
                assert role_id is not None
                db_session.add(
                    models.User(
                        email=user_email,
                        username="local-reset",
                        user_role_id=role_id,
                        reset_password=False,
                        auth_method="LOCAL",
                        password_hash=b"hash",
                        password_salt=b"salt",
                    )
                )
            async with httpx2.AsyncClient(
                transport=httpx2.ASGITransport(app=session.app),
                base_url="http://test",
            ) as client:
                with patch.object(
                    sender, "send_password_reset_email", new_callable=AsyncMock
                ) as send_password_reset_email:
                    response = await client.post(
                        "/auth/password-reset-email",
                        json={"email": user_email},
                    )
    finally:
        session.end()
    assert response.status_code == 204
    assert response.text != "SMTP server not configured"
    send_password_reset_email.assert_awaited_once()
    await_args = send_password_reset_email.await_args
    assert await_args is not None
    (sent_email, reset_url), _kwargs = await_args
    assert sent_email == user_email
    reset = urlparse(reset_url)
    assert reset.scheme
    assert reset.netloc
    assert reset.path == "/reset-password-with-token"
    token = parse_qs(reset.query).get("token")
    assert token and token[0]


@pytest.mark.parametrize(
    "host, env_value, expected",
    [
        pytest.param("0.0.0.0", None, True, id="non_loopback"),
        pytest.param("127.0.0.1", None, False, id="loopback"),
        pytest.param("0.0.0.0", "false", False, id="explicit_off"),
        pytest.param("127.0.0.1", "true", True, id="explicit_on"),
    ],
)
def test_launch_app_prints_auth_notice(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    host: str,
    env_value: str | None,
    expected: bool,
) -> None:
    if env_value is None:
        monkeypatch.delenv(ENV_PHOENIX_ENABLE_AUTH, raising=False)
    else:
        monkeypatch.setenv(ENV_PHOENIX_ENABLE_AUTH, env_value)
    monkeypatch.setenv("PHOENIX_HOST", host)
    monkeypatch.delenv(ENV_PHOENIX_DISABLE_BASIC_AUTH, raising=False)
    _clear_login_providers(monkeypatch)
    try:
        with (
            patch("phoenix.session.session.ThreadServer") as mock_server,
            patch.object(session_module, "_session", None),
        ):
            mock_server.return_value.run_in_thread.return_value = _fake_server_generator()
            session = launch_app()
            assert session is not None
            session.end()
    finally:
        if (working_dir := session_module._session_working_dir) is not None:
            session_module._session_working_dir = None
            working_dir.cleanup()
    assert ("Authentication is enabled" in capsys.readouterr().out) is expected


def test_launch_app_prints_to_a_windows_stdout_that_cannot_encode_emoji(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    database_dir = tmp_path / "données"
    database_dir.mkdir()
    database_url = f"sqlite:///{database_dir.as_posix()}/phoenix.db"
    monkeypatch.setenv(ENV_PHOENIX_SQL_DATABASE_URL, database_url)
    monkeypatch.setenv(ENV_PHOENIX_ENABLE_AUTH, "true")
    monkeypatch.delenv(ENV_PHOENIX_DISABLE_BASIC_AUTH, raising=False)
    _clear_login_providers(monkeypatch)
    # A Windows script whose output goes to a file or a pipe writes stdout as cp1252.
    stdout = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    with (
        monkeypatch.context() as windows,
        contextlib.redirect_stdout(stdout),
        patch("phoenix.session.session.ThreadServer") as mock_server,
        patch.object(session_module, "_session", None),
        pytest.warns(DeprecationWarning),
    ):
        windows.setattr("phoenix.utilities.sys.platform", "win32")
        mock_server.return_value.run_in_thread.return_value = _fake_server_generator()
        session = launch_app(host="127.0.0.1", port=6006, use_temp_dir=False)
        assert session is not None
        session.view()
        session.end()

    stdout.seek(0)
    printed = stdout.read()
    assert "The launch_app `port` parameter is deprecated" in printed
    assert "The launch_app `host` parameter is deprecated" in printed
    assert f"To view the Phoenix app in your browser, visit {session.url}" in printed
    assert "Authentication is enabled" in printed
    assert f"Your data is being persisted to {get_printable_db_url(database_url)}" in printed
    assert "For more information on how to use Phoenix" in printed
    assert f"Opening a view to the Phoenix app. The app is running at {session.url}" in printed


def test_email_sender_from_env_validates_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(ENV_PHOENIX_SMTP_HOSTNAME, "smtp.example.com")
    monkeypatch.delenv(ENV_PHOENIX_SMTP_USERNAME, raising=False)
    monkeypatch.setenv(ENV_PHOENIX_SMTP_PASSWORD, "secret")
    with pytest.raises(ValueError, match="SMTP username is required"):
        email_sender_from_env()

    monkeypatch.setenv(ENV_PHOENIX_SMTP_USERNAME, "user")
    monkeypatch.delenv(ENV_PHOENIX_SMTP_PASSWORD, raising=False)
    with pytest.raises(ValueError, match="SMTP password is required"):
        email_sender_from_env()
