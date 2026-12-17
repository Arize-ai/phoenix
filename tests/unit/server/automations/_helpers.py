import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from typing import Optional

from phoenix.db import models
from phoenix.server.automations.runner import AutomationRunner
from phoenix.server.automations.turn import AgentRuntime, TurnResult
from phoenix.server.bearer_auth import PhoenixUser

_RUN_COMPLETION_TIMEOUT_SECONDS = 30


@dataclass(frozen=True)
class _TurnCall:
    agent_session_rowid: int
    prompt: str
    time_zone: str
    read_only: bool
    effort_level: Optional[models.AgentEffortLevel]


class _StubTurn:
    """Stands in for ``run_unattended_turn``, so that an automation run calls no model.

    Records each call, then returns ``outcome`` or raises it. While blocked, a
    call waits inside the turn until ``unblock`` is called or the call is cancelled.
    Install it with
    ``monkeypatch.setattr("phoenix.server.automations.runner.run_unattended_turn", stub_turn)``.
    """

    def __init__(self) -> None:
        self.outcome: TurnResult | Exception = TurnResult(
            output_text="## No new errors",
            error=None,
            trace_id=None,
        )
        self.trace_id: Optional[str] = None
        self.calls: list[_TurnCall] = []
        self.entered = asyncio.Event()
        self.was_cancelled = False
        self._unblocked = asyncio.Event()
        self._unblocked.set()

    def block(self) -> None:
        self._unblocked.clear()

    def unblock(self) -> None:
        self._unblocked.set()

    async def __call__(
        self,
        runtime: AgentRuntime,
        *,
        agent_session_rowid: int,
        principal: Optional[PhoenixUser],
        prompt: str,
        time_zone: str,
        read_only: bool,
        effort_level: Optional[models.AgentEffortLevel],
        on_trace_started: Optional[Callable[[str], None]] = None,
    ) -> TurnResult:
        self.calls.append(
            _TurnCall(
                agent_session_rowid=agent_session_rowid,
                prompt=prompt,
                time_zone=time_zone,
                read_only=read_only,
                effort_level=effort_level,
            )
        )
        if self.trace_id is not None and on_trace_started is not None:
            on_trace_started(self.trace_id)
        self.entered.set()
        try:
            await self._unblocked.wait()
        except asyncio.CancelledError:
            self.was_cancelled = True
            raise
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


async def _wait_for_runs_to_finish(runner: AutomationRunner) -> None:
    """Await the run tasks the runner has started, instead of sleeping until they are done."""
    await asyncio.wait_for(
        asyncio.gather(*runner._run_tasks.values()),
        timeout=_RUN_COMPLETION_TIMEOUT_SECONDS,
    )


async def _wait_for_turn_to_start(stub_turn: _StubTurn) -> None:
    await asyncio.wait_for(stub_turn.entered.wait(), timeout=_RUN_COMPLETION_TIMEOUT_SECONDS)
