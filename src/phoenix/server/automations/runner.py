"""Schedules automations and executes their runs in-band on the server.

One ``AutomationRunner`` per server process: it polls for due automations,
claims a run for each, and executes runs as background tasks. A run is one
unattended PXI turn on an agent session.
"""

from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Optional

import anyio
import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError as PostgreSQLIntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from sqlean.dbapi2 import IntegrityError as SQLiteIntegrityError  # type: ignore[import-untyped]
from strawberry.relay import GlobalID

from phoenix.config import get_env_phoenix_agents_assistant_project_name
from phoenix.db import models
from phoenix.server.agents.exceptions import AgentError
from phoenix.server.agents.session_titles import truncate_agent_session_title
from phoenix.server.automations.instructions import RunContext, build_run_prompt
from phoenix.server.automations.schedule import InvalidScheduleError, parse_cron_schedule
from phoenix.server.automations.turn import (
    AgentRuntime,
    TurnError,
    TurnResult,
    run_unattended_turn,
)
from phoenix.server.automations.webhook import RunReport, WebhookSender
from phoenix.server.bearer_auth import PhoenixUser
from phoenix.server.types import DaemonTask, DbSessionFactory, UserId

logger = logging.getLogger(__name__)

_POLL_SECONDS = 15
_POLL_JITTER_SECONDS = 2
_MAX_DUE_AUTOMATIONS_PER_POLL = 50
_MAX_CONCURRENT_RUNS = 2
# How long past its time limit a run may stay RUNNING before it is presumed
# abandoned by a server that stopped mid-run.
_ABANDONED_RUN_GRACE = timedelta(minutes=2)
_MAX_SUMMARY_CHARS = 20_000
_MAX_ERROR_CHARS = 2_000


class AutomationAlreadyRunningError(Exception):
    """A run was requested while the automation's previous run is still in flight."""


class AutomationNotFoundError(Exception):
    """A run was requested for an automation that does not exist."""


class _AutomationPrincipal(PhoenixUser):
    """The user an unattended run acts as, built from the user record rather than a token."""

    def __init__(self, *, user_id: UserId, role_name: models.UserRoleName) -> None:
        self._user_id = user_id
        self._is_admin = role_name == "ADMIN"
        self._is_viewer = role_name == "VIEWER"


class AutomationRunner(DaemonTask):
    """Dispatches due automations and executes automation runs.

    Args:
        db: The session factory runs and schedules are read from and written to.
        runtime_factory: Builds the agent runtime on first use. It is a factory
            because the runtime needs components that exist only once the app
            that owns this runner has been assembled.
        webhook_sender: Delivers finished runs to webhook destinations.
    """

    def __init__(
        self,
        *,
        db: DbSessionFactory,
        runtime_factory: Callable[[], AgentRuntime],
        webhook_sender: WebhookSender,
    ) -> None:
        super().__init__()
        self._db = db
        self._runtime_factory = runtime_factory
        self._runtime: Optional[AgentRuntime] = None
        self._webhook_sender = webhook_sender
        self._run_tasks: dict[int, asyncio.Task[None]] = {}
        self._run_slots = asyncio.Semaphore(_MAX_CONCURRENT_RUNS)

    async def start_run(
        self,
        *,
        automation_id: int,
        triggered_by: models.AutomationRunTrigger,
    ) -> int:
        """Claim a run of the automation and begin executing it in the background.

        Returns:
            The row ID of the new run, already in status ``RUNNING``.

        Raises:
            AutomationAlreadyRunningError: If a run of the automation is in flight.
            AutomationNotFoundError: If the automation does not exist.
        """
        try:
            async with self._db() as session:
                if await session.get(models.Automation, automation_id) is None:
                    raise AutomationNotFoundError
                run = models.AutomationRun(
                    automation_id=automation_id,
                    status="RUNNING",
                    triggered_by=triggered_by,
                    started_at=datetime.now(timezone.utc),
                )
                session.add(run)
                await session.flush()
                run_id = run.id
        except (PostgreSQLIntegrityError, SQLiteIntegrityError) as exc:
            raise AutomationAlreadyRunningError from exc
        task = asyncio.create_task(self._execute_run(run_id))
        self._run_tasks[run_id] = task
        task.add_done_callback(lambda _: self._run_tasks.pop(run_id, None))
        return run_id

    async def stop(self) -> None:
        for task in list(self._run_tasks.values()):
            task.cancel()
        if self._run_tasks:
            await asyncio.gather(*self._run_tasks.values(), return_exceptions=True)
        await super().stop()

    async def _run(self) -> None:
        while self._running:
            try:
                await self._fail_abandoned_runs()
                await self._dispatch_due_automations()
            except Exception:
                logger.exception("Failed to dispatch due automations")
            await asyncio.sleep(
                _POLL_SECONDS + random.uniform(-_POLL_JITTER_SECONDS, _POLL_JITTER_SECONDS)
            )

    async def _dispatch_due_automations(self) -> None:
        if not self._get_runtime().system_settings.agent_assistant_enabled.enabled:
            return
        now = datetime.now(timezone.utc)
        async with self._db() as session:
            due_automations = (
                await session.execute(
                    sa.select(
                        models.Automation.id,
                        models.Automation.next_run_at,
                        models.Automation.cron_expression,
                        models.Automation.timezone,
                    )
                    .where(models.Automation.enabled.is_(True))
                    .where(models.Automation.next_run_at <= now)
                    .order_by(models.Automation.next_run_at)
                    .limit(_MAX_DUE_AUTOMATIONS_PER_POLL)
                )
            ).all()
        for automation_id, due_at, cron_expression, time_zone in due_automations:
            try:
                next_run_at: Optional[datetime] = parse_cron_schedule(
                    cron_expression=cron_expression,
                    time_zone=time_zone,
                ).get_next_occurrence(after=now)
            except InvalidScheduleError:
                logger.warning("Automation %s has a schedule that never occurs", automation_id)
                next_run_at = None
            # Advancing next_run_at is the claim on this occurrence: of several
            # servers polling the same database, only the one whose UPDATE still
            # sees the due time starts the run. Occurrences missed while no
            # server was running collapse into this single run.
            async with self._db() as session:
                claimed_automation_id = await session.scalar(
                    sa.update(models.Automation)
                    .where(models.Automation.id == automation_id)
                    .where(models.Automation.next_run_at == due_at)
                    .where(models.Automation.enabled.is_(True))
                    .values(next_run_at=next_run_at, updated_at=models.Automation.updated_at)
                    .returning(models.Automation.id)
                )
            if claimed_automation_id is None:
                continue
            try:
                await self.start_run(automation_id=automation_id, triggered_by="SCHEDULE")
            except AutomationAlreadyRunningError:
                logger.info(
                    "Skipped a scheduled run of automation %s: its previous run is still going",
                    automation_id,
                )
            except AutomationNotFoundError:
                continue

    async def _fail_abandoned_runs(self) -> None:
        """Fail runs left RUNNING by a server that stopped before finishing them."""
        now = datetime.now(timezone.utc)
        async with self._db() as session:
            running_runs = (
                await session.execute(
                    sa.select(
                        models.AutomationRun.id,
                        models.AutomationRun.started_at,
                        models.Automation.timeout_seconds,
                    )
                    .join(models.Automation)
                    .where(models.AutomationRun.status == "RUNNING")
                )
            ).all()
            abandoned_run_ids = [
                run_id
                for run_id, started_at, timeout_seconds in running_runs
                if run_id not in self._run_tasks
                and started_at + timedelta(seconds=timeout_seconds) + _ABANDONED_RUN_GRACE < now
            ]
            if not abandoned_run_ids:
                return
            await session.execute(
                sa.update(models.AutomationRun)
                .where(models.AutomationRun.id.in_(abandoned_run_ids))
                .where(models.AutomationRun.status == "RUNNING")
                .values(
                    status="FAILED",
                    error="The server stopped before this run finished.",
                    finished_at=now,
                )
            )

    async def _execute_run(self, run_id: int) -> None:
        status: models.AutomationRunStatus = "FAILED"
        summary: Optional[str] = None
        error: Optional[str] = None
        trace_id: Optional[str] = None
        try:
            async with self._run_slots:
                result, trace_id = await self._run_agent(run_id)
            summary = result.output_text
            error = result.error
            if error is None and summary is None:
                error = "The agent finished without a report."
            status = "SUCCEEDED" if error is None else "FAILED"
        except asyncio.TimeoutError:
            status = "TIMED_OUT"
            error = "The run reached its time limit before the agent finished."
        except asyncio.CancelledError:
            error = "The server stopped before this run finished."
            raise
        except (TurnError, AgentError) as exc:
            error = str(exc)
        except Exception:
            logger.exception("Automation run %s failed", run_id)
            error = "The run failed unexpectedly. Check the server logs."
        finally:
            with anyio.CancelScope(shield=True):
                await self._finish_run(
                    run_id,
                    status=status,
                    summary=summary,
                    error=error,
                    trace_id=trace_id,
                )

    async def _run_agent(self, run_id: int) -> tuple[TurnResult, Optional[str]]:
        runtime = self._get_runtime()
        if not runtime.system_settings.agent_assistant_enabled.enabled:
            raise TurnError("Agents are disabled on this server.")
        now = datetime.now(timezone.utc)
        async with self._db() as session:
            run = await session.scalar(
                sa.select(models.AutomationRun)
                .where(models.AutomationRun.id == run_id)
                .options(
                    joinedload(models.AutomationRun.automation).options(
                        joinedload(models.Automation.agent),
                        joinedload(models.Automation.project),
                        joinedload(models.Automation.user).joinedload(models.User.role),
                    )
                )
            )
            if run is None:
                raise TurnError("The run no longer exists.")
            automation = run.automation
            agent = automation.agent
            if runtime.authentication_enabled and automation.user is None:
                raise TurnError(
                    "This automation has no owner to run as. Save it again to take ownership."
                )
            principal = (
                _AutomationPrincipal(
                    user_id=UserId(automation.user.id),
                    role_name=automation.user.role.name,
                )
                if automation.user is not None and runtime.authentication_enabled
                else None
            )
            last_run_at = await session.scalar(
                sa.select(sa.func.max(models.AutomationRun.finished_at)).where(
                    models.AutomationRun.automation_id == automation.id,
                    models.AutomationRun.id != run_id,
                )
            )
            agent_session_id = (
                await _find_reusable_agent_session_id(session, automation_id=automation.id)
                if automation.reuse_session
                else None
            )
            if agent_session_id is None:
                agent_session = models.AgentSession(
                    user_id=automation.user_id,
                    title=truncate_agent_session_title(
                        automation.name
                        if automation.reuse_session
                        else f"{automation.name} · {now:%b} {now.day}, {now:%H:%M} UTC"
                    ),
                    project_name=get_env_phoenix_agents_assistant_project_name(),
                    is_ephemeral=False,
                    model_provider=agent.model_provider,
                    model_name=agent.model_name,
                    custom_provider_id=agent.custom_provider_id,
                )
                session.add(agent_session)
                await session.flush()
                agent_session_id = agent_session.id
            else:
                await session.execute(
                    sa.update(models.AgentSession)
                    .where(models.AgentSession.id == agent_session_id)
                    .values(
                        model_provider=agent.model_provider,
                        model_name=agent.model_name,
                        custom_provider_id=agent.custom_provider_id,
                    )
                )
            run.agent_session_id = agent_session_id
            prompt = build_run_prompt(
                agent.instructions,
                context=RunContext(
                    automation_name=automation.name,
                    triggered_by=run.triggered_by,
                    project_name=automation.project.name if automation.project else None,
                    project_gid=(
                        str(GlobalID(models.Project.__name__, str(automation.project_id)))
                        if automation.project_id is not None
                        else None
                    ),
                    now=now,
                    last_run_at=last_run_at,
                    read_only=agent.read_only,
                ),
            )
            timeout_seconds = automation.timeout_seconds
            time_zone = automation.timezone
            read_only = agent.read_only
            effort_level = agent.effort_level
        trace_ids: list[str] = []
        try:
            result = await asyncio.wait_for(
                run_unattended_turn(
                    runtime,
                    agent_session_rowid=agent_session_id,
                    principal=principal,
                    prompt=prompt,
                    time_zone=time_zone,
                    read_only=read_only,
                    effort_level=effort_level,
                    on_trace_started=trace_ids.append,
                ),
                timeout=timeout_seconds,
            )
        except Exception:
            if trace_ids:
                await self._record_trace_id(run_id, trace_id=trace_ids[0])
            raise
        return result, (trace_ids[0] if trace_ids else None)

    async def _record_trace_id(self, run_id: int, *, trace_id: str) -> None:
        async with self._db() as session:
            await session.execute(
                sa.update(models.AutomationRun)
                .where(models.AutomationRun.id == run_id)
                .values(trace_id=trace_id)
            )

    async def _finish_run(
        self,
        run_id: int,
        *,
        status: models.AutomationRunStatus,
        summary: Optional[str],
        error: Optional[str],
        trace_id: Optional[str],
    ) -> None:
        finished_at = datetime.now(timezone.utc)
        values: dict[str, object] = dict(
            status=status,
            summary=summary[:_MAX_SUMMARY_CHARS] if summary else None,
            error=error[:_MAX_ERROR_CHARS] if error else None,
            finished_at=finished_at,
        )
        if trace_id is not None:
            values["trace_id"] = trace_id
        report: Optional[RunReport] = None
        webhook_url: Optional[str] = None
        try:
            async with self._db() as session:
                claimed_run_id = await session.scalar(
                    sa.update(models.AutomationRun)
                    .where(models.AutomationRun.id == run_id)
                    .where(models.AutomationRun.status == "RUNNING")
                    .values(**values)
                    .returning(models.AutomationRun.id)
                )
                if claimed_run_id is None:
                    # Another server already closed this run; its outcome stands.
                    return
                run = await session.scalar(
                    sa.select(models.AutomationRun)
                    .where(models.AutomationRun.id == run_id)
                    .options(
                        joinedload(models.AutomationRun.automation).joinedload(
                            models.Automation.project
                        )
                    )
                )
                if run is not None and run.automation.webhook_url:
                    webhook_url = run.automation.webhook_url
                    report = _to_run_report(run)
        except Exception:
            logger.exception("Failed to record the outcome of automation run %s", run_id)
            return
        if report is not None and webhook_url is not None:
            await self._webhook_sender.send(webhook_url=webhook_url, report=report)

    def _get_runtime(self) -> AgentRuntime:
        if self._runtime is None:
            self._runtime = self._runtime_factory()
        return self._runtime


async def _find_reusable_agent_session_id(
    session: AsyncSession,
    *,
    automation_id: int,
) -> Optional[int]:
    """The session of the automation's latest run that still has one."""
    return await session.scalar(
        sa.select(models.AutomationRun.agent_session_id)
        .where(models.AutomationRun.automation_id == automation_id)
        .where(models.AutomationRun.agent_session_id.is_not(None))
        .order_by(models.AutomationRun.id.desc())
        .limit(1)
    )


def _to_run_report(run: models.AutomationRun) -> RunReport:
    automation = run.automation
    assert run.finished_at is not None
    return RunReport(
        automation_gid=str(GlobalID(models.Automation.__name__, str(automation.id))),
        automation_name=automation.name,
        project_gid=(
            str(GlobalID(models.Project.__name__, str(automation.project_id)))
            if automation.project_id is not None
            else None
        ),
        project_name=automation.project.name if automation.project is not None else None,
        run_gid=str(GlobalID(models.AutomationRun.__name__, str(run.id))),
        status=run.status,
        triggered_by=run.triggered_by,
        started_at=run.started_at,
        finished_at=run.finished_at,
        summary=run.summary,
        error=run.error,
        agent_session_gid=(
            str(GlobalID(models.AgentSession.__name__, str(run.agent_session_id)))
            if run.agent_session_id is not None
            else None
        ),
        trace_id=run.trace_id,
    )
