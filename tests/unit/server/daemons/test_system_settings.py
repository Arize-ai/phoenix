"""Tests for system-wide settings store and agent trace recording policy."""

from __future__ import annotations

import logging

import pytest
import sqlalchemy as sa

from phoenix.db import models
from phoenix.server.daemons.system_settings import SystemSettings
from phoenix.server.settings.registry import (
    DEFAULT_AGENT_SESSION_MAX_COUNT_PER_USER,
    DEFAULT_AGENT_SESSION_MAX_IDLE_DAYS,
    SETTINGS_REGISTRY,
    AgentSessionRetentionSetting,
    AgentTraceRecordingSetting,
)
from phoenix.server.types import DbSessionFactory


@pytest.mark.asyncio
async def test_update_agent_trace_recording_persists_and_updates_cache(
    db: DbSessionFactory,
) -> None:
    settings = SystemSettings(db=db, registry=SETTINGS_REGISTRY)
    await settings.bootstrap()
    default = AgentTraceRecordingSetting()

    # Flip the flags to test the update
    allow_local = not default.allow_local_traces
    allow_remote = not default.allow_remote_export
    await settings.update_agent_trace_recording(
        AgentTraceRecordingSetting(
            allow_local_traces=allow_local, allow_remote_export=allow_remote
        ),
        user_id=None,
    )
    assert settings.agent_trace_recording.allow_local_traces is allow_local
    assert settings.agent_trace_recording.allow_remote_export is allow_remote

    expected = {
        "allow_local_traces": allow_local,
        "allow_remote_export": allow_remote,
    }
    async with db() as session:
        row = await session.get(models.SystemSetting, "agent.assistant.trace_recording")
        assert row is not None
        assert row.value == expected


@pytest.mark.asyncio
async def test_agent_session_retention_defaults_when_unset(
    db: DbSessionFactory,
) -> None:
    """Both retention rules are on by default, so a workspace that never opens
    the admin settings still bounds how much chat history it keeps."""
    settings = SystemSettings(db=db, registry=SETTINGS_REGISTRY)
    await settings.bootstrap()
    retention = settings.agent_session_retention
    assert retention.max_idle_days == DEFAULT_AGENT_SESSION_MAX_IDLE_DAYS == 30
    assert retention.max_count_per_user == DEFAULT_AGENT_SESSION_MAX_COUNT_PER_USER == 30


@pytest.mark.asyncio
async def test_update_agent_session_retention_persists_and_updates_cache(
    db: DbSessionFactory,
) -> None:
    settings = SystemSettings(db=db, registry=SETTINGS_REGISTRY)
    await settings.bootstrap()

    await settings.update_agent_session_retention(
        AgentSessionRetentionSetting(max_idle_days=7, max_count_per_user=200),
        user_id=None,
    )
    assert settings.agent_session_retention.max_idle_days == 7
    assert settings.agent_session_retention.max_count_per_user == 200

    async with db() as session:
        row = await session.get(models.SystemSetting, "agent.assistant.session_retention")
        assert row is not None
        assert row.value == {"max_idle_days": 7, "max_count_per_user": 200}


@pytest.mark.asyncio
async def test_bootstrap_skips_unknown_setting_key(
    db: DbSessionFactory,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A key this build doesn't know (written by a newer version, or left behind by
    a removed setting) is logged and skipped instead of failing the load, and the
    known keys next to it still load."""
    async with db() as session:
        await session.execute(
            sa.text("INSERT INTO system_settings (key, value) VALUES (:key, :value)"),
            [
                {"key": "bogus.key", "value": "{}"},
                {"key": "agent.assistant.session_retention", "value": '{"max_idle_days": 7}'},
            ],
        )
    settings = SystemSettings(db=db, registry=SETTINGS_REGISTRY)
    with caplog.at_level(logging.WARNING, logger="phoenix.server.daemons.system_settings"):
        await settings.bootstrap()
    assert settings.agent_session_retention.max_idle_days == 7
    assert "Unknown setting key in DB: bogus.key" in caplog.text


def test_agent_session_retention_setting_rejects_negative_values() -> None:
    with pytest.raises(ValueError):
        AgentSessionRetentionSetting(max_idle_days=-1)
    with pytest.raises(ValueError):
        AgentSessionRetentionSetting(max_count_per_user=-1)
