from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone
from typing import Optional

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.types.model_provider import ModelProvider
from phoenix.server.automations.runner import (
    AutomationAlreadyRunningError,
    AutomationNotFoundError,
    AutomationRunner,
)
from phoenix.server.automations.schedule import parse_cron_schedule
from phoenix.server.automations.turn import TurnError, TurnResult
from phoenix.server.automations.webhook import RunReport, WebhookSender
from phoenix.server.settings.registry import AgentAssistantEnabledSetting
from phoenix.server.types import DbSessionFactory
from tests.unit.server.automations._helpers import (
    _StubTurn,
    _wait_for_runs_to_finish,
    _wait_for_turn_to_start,
)

_EVERY_FIFTEEN_MINUTES = "*/15 * * * *"
_INSTRUCTIONS = "Summarize the errors in {{project_name}}."


@pytest.fixture
def stub_turn(monkeypatch: pytest.MonkeyPatch) -> _StubTurn:
    stub_turn = _StubTurn()
    monkeypatch.setattr("phoenix.server.automations.runner.run_unattended_turn", stub_turn)
    return stub_turn


@pytest.fixture
async def runner(app: FastAPI, stub_turn: _StubTurn) -> AsyncIterator[AutomationRunner]:
    """The app's runner with its polling loop not started: tests call its methods directly."""
    runner = app.state.automation_runner
    assert isinstance(runner, AutomationRunner)
    yield runner
    await runner.stop()


async def _add_automation(
    db: DbSessionFactory,
    *,
    name: str = "Morning error digest",
    enabled: bool = True,
    next_run_at: Optional[datetime] = None,
    timeout_seconds: int = 600,
    reuse_session: bool = False,
    webhook_url: Optional[str] = None,
    project_name: Optional[str] = None,
) -> int:
    async with db() as session:
        project_id: Optional[int] = None
        if project_name is not None:
            project = models.Project(name=project_name)
            session.add(project)
            await session.flush()
            project_id = project.id
        automation = models.Automation(
            name=name,
            agent=models.Agent(
                name=name,
                type="PIXIE",
                instructions=_INSTRUCTIONS,
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-test",
                effort_level="HIGH",
                read_only=True,
            ),
            project_id=project_id,
            cron_expression=_EVERY_FIFTEEN_MINUTES,
            timezone="America/New_York",
            enabled=enabled,
            reuse_session=reuse_session,
            webhook_url=webhook_url,
            timeout_seconds=timeout_seconds,
            next_run_at=next_run_at,
        )
        session.add(automation)
        await session.flush()
        return automation.id


async def _add_running_run(
    db: DbSessionFactory,
    *,
    automation_id: int,
    started_at: Optional[datetime] = None,
) -> int:
    """A run that some server claimed and that this test's runner is not executing."""
    async with db() as session:
        run = models.AutomationRun(
            automation_id=automation_id,
            status="RUNNING",
            triggered_by="SCHEDULE",
            started_at=started_at or datetime.now(timezone.utc),
        )
        session.add(run)
        await session.flush()
        return run.id


async def _get_run(db: DbSessionFactory, run_id: int) -> models.AutomationRun:
    async with db() as session:
        run = await session.get(models.AutomationRun, run_id)
    assert run is not None
    return run


async def _list_runs(db: DbSessionFactory, automation_id: int) -> list[models.AutomationRun]:
    async with db() as session:
        return list(
            await session.scalars(
                sa.select(models.AutomationRun)
                .where(models.AutomationRun.automation_id == automation_id)
                .order_by(models.AutomationRun.id)
            )
        )


async def _get_next_run_at(db: DbSessionFactory, automation_id: int) -> Optional[datetime]:
    async with db() as session:
        return await session.scalar(
            sa.select(models.Automation.next_run_at).where(models.Automation.id == automation_id)
        )


class TestDispatchDueAutomations:
    async def test_dispatches_a_due_automation_once_and_advances_its_next_run(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        # Several occurrences were missed; they collapse into a single run.
        automation_id = await _add_automation(
            db,
            next_run_at=datetime.now(timezone.utc) - timedelta(days=3),
        )
        schedule = parse_cron_schedule(
            cron_expression=_EVERY_FIFTEEN_MINUTES,
            time_zone="America/New_York",
        )
        earliest_dispatch_time = datetime.now(timezone.utc)

        await runner._dispatch_due_automations()
        await _wait_for_runs_to_finish(runner)

        latest_dispatch_time = datetime.now(timezone.utc)
        (run,) = await _list_runs(db, automation_id)
        assert run.triggered_by == "SCHEDULE"
        assert run.status == "SUCCEEDED"
        assert len(stub_turn.calls) == 1
        assert await _get_next_run_at(db, automation_id) in {
            schedule.get_next_occurrence(after=earliest_dispatch_time),
            schedule.get_next_occurrence(after=latest_dispatch_time),
        }

        await runner._dispatch_due_automations()
        await _wait_for_runs_to_finish(runner)

        assert len(await _list_runs(db, automation_id)) == 1
        assert len(stub_turn.calls) == 1

    @pytest.mark.parametrize(
        "enabled, next_run_at_offset",
        [
            pytest.param(False, timedelta(minutes=-5), id="disabled-and-overdue"),
            pytest.param(True, timedelta(minutes=5), id="enabled-and-not-yet-due"),
        ],
    )
    async def test_does_not_dispatch_an_automation_that_is_disabled_or_not_due(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
        enabled: bool,
        next_run_at_offset: timedelta,
    ) -> None:
        automation_id = await _add_automation(
            db,
            enabled=enabled,
            next_run_at=datetime.now(timezone.utc) + next_run_at_offset,
        )
        next_run_at_before_dispatch = await _get_next_run_at(db, automation_id)

        await runner._dispatch_due_automations()
        await _wait_for_runs_to_finish(runner)

        assert await _list_runs(db, automation_id) == []
        assert stub_turn.calls == []
        assert await _get_next_run_at(db, automation_id) == next_run_at_before_dispatch

    async def test_dispatches_only_the_automations_that_are_due(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
    ) -> None:
        now = datetime.now(timezone.utc)
        due_automation_id = await _add_automation(db, next_run_at=now - timedelta(minutes=1))
        disabled_automation_id = await _add_automation(
            db,
            enabled=False,
            next_run_at=now - timedelta(minutes=1),
        )
        upcoming_automation_id = await _add_automation(db, next_run_at=now + timedelta(hours=1))

        await runner._dispatch_due_automations()
        await _wait_for_runs_to_finish(runner)

        assert len(await _list_runs(db, due_automation_id)) == 1
        assert await _list_runs(db, disabled_automation_id) == []
        assert await _list_runs(db, upcoming_automation_id) == []

    async def test_skips_an_occurrence_while_the_previous_run_is_still_running(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        now = datetime.now(timezone.utc)
        automation_id = await _add_automation(db, next_run_at=now - timedelta(minutes=1))
        running_run_id = await _add_running_run(db, automation_id=automation_id)

        await runner._dispatch_due_automations()
        await _wait_for_runs_to_finish(runner)

        assert [run.id for run in await _list_runs(db, automation_id)] == [running_run_id]
        assert stub_turn.calls == []
        next_run_at = await _get_next_run_at(db, automation_id)
        assert next_run_at is not None and next_run_at > now

    async def test_does_not_dispatch_while_the_assistant_is_turned_off(
        self,
        app: FastAPI,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        due_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        automation_id = await _add_automation(db, next_run_at=due_at)
        next_run_at_before_dispatch = await _get_next_run_at(db, automation_id)
        await app.state.system_settings.update_agent_assistant_enabled(
            AgentAssistantEnabledSetting(enabled=False)
        )

        await runner._dispatch_due_automations()
        await _wait_for_runs_to_finish(runner)

        assert await _list_runs(db, automation_id) == []
        assert stub_turn.calls == []
        # The occurrence is kept, so the run starts once the assistant is back on.
        assert await _get_next_run_at(db, automation_id) == next_run_at_before_dispatch


class TestStartRun:
    async def test_claims_a_running_run_before_the_agent_starts(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db)
        stub_turn.block()

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_turn_to_start(stub_turn)

        run = await _get_run(db, run_id)
        assert run.automation_id == automation_id
        assert run.status == "RUNNING"
        assert run.triggered_by == "MANUAL"
        assert run.finished_at is None

        stub_turn.unblock()
        await _wait_for_runs_to_finish(runner)
        assert (await _get_run(db, run_id)).status == "SUCCEEDED"

    async def test_refuses_a_second_run_while_one_is_running(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db)
        running_run_id = await _add_running_run(db, automation_id=automation_id)

        with pytest.raises(AutomationAlreadyRunningError):
            await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        assert [run.id for run in await _list_runs(db, automation_id)] == [running_run_id]
        assert stub_turn.calls == []

    async def test_a_running_run_of_one_automation_does_not_block_another_automation(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
    ) -> None:
        busy_automation_id = await _add_automation(db, name="Busy")
        idle_automation_id = await _add_automation(db, name="Idle")
        await _add_running_run(db, automation_id=busy_automation_id)

        run_id = await runner.start_run(automation_id=idle_automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        assert (await _get_run(db, run_id)).status == "SUCCEEDED"

    async def test_starts_a_new_run_once_the_previous_run_has_finished(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
    ) -> None:
        automation_id = await _add_automation(db)
        first_run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        second_run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        assert second_run_id != first_run_id
        assert [run.status for run in await _list_runs(db, automation_id)] == [
            "SUCCEEDED",
            "SUCCEEDED",
        ]

    async def test_rejects_an_automation_that_does_not_exist(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
    ) -> None:
        with pytest.raises(AutomationNotFoundError):
            await runner.start_run(automation_id=999_999, triggered_by="MANUAL")

        async with db() as session:
            assert await session.scalar(sa.select(sa.func.count(models.AutomationRun.id))) == 0


class TestRunOutcome:
    async def test_a_turn_that_reports_marks_the_run_succeeded_with_its_summary(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db, project_name="checkout-service")
        stub_turn.outcome = TurnResult(
            output_text="## Error rate doubled overnight\nTimeouts in the payment step.",
            error=None,
            trace_id=None,
        )
        stub_turn.trace_id = "0af7651916cd43dd8448eb211c80319c"

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        run = await _get_run(db, run_id)
        assert run.status == "SUCCEEDED"
        assert run.summary == "## Error rate doubled overnight\nTimeouts in the payment step."
        assert run.error is None
        assert run.trace_id == "0af7651916cd43dd8448eb211c80319c"
        assert run.finished_at is not None and run.finished_at >= run.started_at

    async def test_runs_the_turn_on_a_session_with_the_agent_model_and_instructions(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db, project_name="checkout-service")

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        (turn_call,) = stub_turn.calls
        assert turn_call.prompt.endswith("\n\nSummarize the errors in checkout-service.")
        assert 'Scope: the project "checkout-service"' in turn_call.prompt
        assert "started manually" in turn_call.prompt
        assert turn_call.time_zone == "America/New_York"
        assert turn_call.read_only is True
        assert turn_call.effort_level == "HIGH"
        run = await _get_run(db, run_id)
        assert run.agent_session_id == turn_call.agent_session_rowid
        async with db() as session:
            agent_session = await session.get(models.AgentSession, run.agent_session_id)
        assert agent_session is not None
        assert agent_session.model_provider is ModelProvider.OPENAI
        assert agent_session.model_name == "gpt-test"
        assert agent_session.is_ephemeral is False
        assert agent_session.title.startswith("Morning error digest")

    @pytest.mark.parametrize(
        "outcome, expected_summary, expected_error",
        [
            pytest.param(
                TurnResult(output_text=None, error="The model returned an error.", trace_id=None),
                None,
                "The model returned an error.",
                id="turn-returns-an-error",
            ),
            pytest.param(
                TurnResult(
                    output_text="## Partial findings",
                    error="The model returned an error.",
                    trace_id=None,
                ),
                "## Partial findings",
                "The model returned an error.",
                id="turn-returns-an-error-after-a-partial-report",
            ),
            pytest.param(
                TurnResult(output_text=None, error=None, trace_id=None),
                None,
                "The agent finished without a report.",
                id="turn-returns-no-report",
            ),
            pytest.param(
                TurnError("Another turn is in progress on this run's agent session."),
                None,
                "Another turn is in progress on this run's agent session.",
                id="turn-cannot-start",
            ),
            pytest.param(
                RuntimeError("connection to 10.0.0.5:5432 refused"),
                None,
                "The run failed unexpectedly. Check the server logs.",
                id="turn-raises-an-unexpected-error-whose-details-stay-in-the-logs",
            ),
        ],
    )
    async def test_a_turn_that_fails_marks_the_run_failed_with_the_error(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
        outcome: TurnResult | Exception,
        expected_summary: Optional[str],
        expected_error: str,
    ) -> None:
        automation_id = await _add_automation(db)
        stub_turn.outcome = outcome

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        run = await _get_run(db, run_id)
        assert run.status == "FAILED"
        assert run.summary == expected_summary
        assert run.error == expected_error
        assert run.finished_at is not None

    async def test_a_turn_that_fails_unexpectedly_keeps_the_trace_it_started(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db)
        stub_turn.trace_id = "0af7651916cd43dd8448eb211c80319c"
        stub_turn.outcome = RuntimeError("connection reset")

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        run = await _get_run(db, run_id)
        assert run.status == "FAILED"
        assert run.trace_id == "0af7651916cd43dd8448eb211c80319c"

    async def test_a_run_that_another_server_already_closed_keeps_that_outcome(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db)
        stub_turn.block()
        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await stub_turn.entered.wait()
        async with db() as session:
            await session.execute(
                sa.update(models.AutomationRun)
                .where(models.AutomationRun.id == run_id)
                .values(status="FAILED", error="The server stopped before this run finished.")
            )

        stub_turn.unblock()
        await _wait_for_runs_to_finish(runner)

        run = await _get_run(db, run_id)
        assert run.status == "FAILED"
        assert run.error == "The server stopped before this run finished."
        assert run.summary is None

    async def test_a_turn_that_outlasts_the_time_limit_is_stopped_and_marks_the_run_timed_out(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db, timeout_seconds=1)
        stub_turn.trace_id = "0af7651916cd43dd8448eb211c80319c"
        stub_turn.block()

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        assert stub_turn.was_cancelled
        run = await _get_run(db, run_id)
        assert run.status == "TIMED_OUT"
        assert run.summary is None
        assert run.error == "The run reached its time limit before the agent finished."
        assert run.trace_id == "0af7651916cd43dd8448eb211c80319c"
        assert run.finished_at is not None
        assert run.finished_at - run.started_at >= timedelta(seconds=1)

    async def test_a_manual_run_fails_while_the_assistant_is_turned_off(
        self,
        app: FastAPI,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db)
        await app.state.system_settings.update_agent_assistant_enabled(
            AgentAssistantEnabledSetting(enabled=False)
        )

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        run = await _get_run(db, run_id)
        assert run.status == "FAILED"
        assert run.error == "Agents are disabled on this server."
        assert stub_turn.calls == []

    async def test_stopping_the_runner_cancels_a_run_in_flight_and_marks_it_failed(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db)
        stub_turn.block()
        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_turn_to_start(stub_turn)

        await runner.stop()

        assert stub_turn.was_cancelled
        run = await _get_run(db, run_id)
        assert run.status == "FAILED"
        assert run.error == "The server stopped before this run finished."
        assert run.finished_at is not None


class TestAgentSessions:
    @pytest.mark.parametrize("reuse_session", [True, False])
    async def test_consecutive_runs_share_a_session_only_when_the_automation_reuses_it(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
        reuse_session: bool,
    ) -> None:
        automation_id = await _add_automation(db, reuse_session=reuse_session)
        for _ in range(2):
            await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
            await _wait_for_runs_to_finish(runner)

        first_turn_call, second_turn_call = stub_turn.calls
        is_session_shared = (
            first_turn_call.agent_session_rowid == second_turn_call.agent_session_rowid
        )
        assert is_session_shared is reuse_session

    async def test_tells_the_agent_when_the_previous_run_finished(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db)
        first_run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)
        await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        first_run_finished_at = (await _get_run(db, first_run_id)).finished_at
        assert first_run_finished_at is not None
        first_turn_call, second_turn_call = stub_turn.calls
        assert "Previous run: never" in first_turn_call.prompt
        assert f"Previous run: {first_run_finished_at.isoformat()}" in second_turn_call.prompt


class TestFailAbandonedRuns:
    async def test_fails_a_run_left_running_past_its_time_limit(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
    ) -> None:
        now = datetime.now(timezone.utc)
        abandoned_automation_id = await _add_automation(db, name="Abandoned", timeout_seconds=600)
        abandoned_run_id = await _add_running_run(
            db,
            automation_id=abandoned_automation_id,
            started_at=now - timedelta(hours=1),
        )
        active_automation_id = await _add_automation(db, name="Active", timeout_seconds=600)
        active_run_id = await _add_running_run(
            db,
            automation_id=active_automation_id,
            started_at=now - timedelta(minutes=5),
        )

        await runner._fail_abandoned_runs()

        abandoned_run = await _get_run(db, abandoned_run_id)
        assert abandoned_run.status == "FAILED"
        assert abandoned_run.error == "The server stopped before this run finished."
        assert abandoned_run.finished_at is not None and abandoned_run.finished_at >= now
        active_run = await _get_run(db, active_run_id)
        assert active_run.status == "RUNNING"
        assert active_run.finished_at is None

    async def test_an_automation_can_run_again_after_its_abandoned_run_is_failed(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
    ) -> None:
        automation_id = await _add_automation(db, timeout_seconds=600)
        await _add_running_run(
            db,
            automation_id=automation_id,
            started_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )

        await runner._fail_abandoned_runs()
        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        assert (await _get_run(db, run_id)).status == "SUCCEEDED"

    async def test_leaves_a_run_this_runner_is_still_executing(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
    ) -> None:
        automation_id = await _add_automation(db, timeout_seconds=600)
        stub_turn.block()
        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_turn_to_start(stub_turn)
        async with db() as session:
            await session.execute(
                sa.update(models.AutomationRun)
                .where(models.AutomationRun.id == run_id)
                .values(started_at=datetime.now(timezone.utc) - timedelta(hours=1))
            )

        await runner._fail_abandoned_runs()

        assert (await _get_run(db, run_id)).status == "RUNNING"
        stub_turn.unblock()
        await _wait_for_runs_to_finish(runner)
        assert (await _get_run(db, run_id)).status == "SUCCEEDED"


class TestWebhookDelivery:
    @pytest.fixture
    def webhook_deliveries(self, monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, RunReport]]:
        """The reports the runner hands to its webhook sender, in place of sending them."""
        deliveries: list[tuple[str, RunReport]] = []

        async def record_delivery(
            _: WebhookSender,
            *,
            webhook_url: str,
            report: RunReport,
        ) -> None:
            deliveries.append((webhook_url, report))

        monkeypatch.setattr(WebhookSender, "send", record_delivery)
        return deliveries

    async def test_reports_a_finished_run_to_the_webhook_destination(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
        webhook_deliveries: list[tuple[str, RunReport]],
    ) -> None:
        automation_id = await _add_automation(
            db,
            webhook_url="https://hooks.example.com/run",
            project_name="checkout-service",
        )
        stub_turn.outcome = TurnResult(output_text="## No new errors", error=None, trace_id=None)

        run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        run = await _get_run(db, run_id)
        ((webhook_url, report),) = webhook_deliveries
        assert webhook_url == "https://hooks.example.com/run"
        assert report.automation_gid == str(GlobalID("Automation", str(automation_id)))
        assert report.automation_name == "Morning error digest"
        assert report.project_name == "checkout-service"
        assert report.run_gid == str(GlobalID("AutomationRun", str(run_id)))
        assert report.status == "SUCCEEDED"
        assert report.triggered_by == "MANUAL"
        assert report.summary == "## No new errors"
        assert report.error is None
        assert report.started_at == run.started_at
        assert report.finished_at == run.finished_at
        assert report.agent_session_gid == str(GlobalID("AgentSession", str(run.agent_session_id)))

    async def test_reports_a_failed_run_to_the_webhook_destination(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        stub_turn: _StubTurn,
        webhook_deliveries: list[tuple[str, RunReport]],
    ) -> None:
        automation_id = await _add_automation(db, webhook_url="https://hooks.example.com/run")
        stub_turn.outcome = TurnError("The agent session for this run no longer exists.")

        await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        ((_, report),) = webhook_deliveries
        assert report.status == "FAILED"
        assert report.summary is None
        assert report.error == "The agent session for this run no longer exists."
        assert report.project_gid is None

    async def test_reports_nothing_for_an_automation_without_a_webhook(
        self,
        db: DbSessionFactory,
        runner: AutomationRunner,
        webhook_deliveries: list[tuple[str, RunReport]],
    ) -> None:
        automation_id = await _add_automation(db, webhook_url=None)

        await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        await _wait_for_runs_to_finish(runner)

        assert webhook_deliveries == []
