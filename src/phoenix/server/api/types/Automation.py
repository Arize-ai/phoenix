from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Annotated, Optional

import strawberry
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from strawberry import UNSET
from strawberry.relay import Connection, GlobalID, Node, NodeID
from strawberry.types import Info

from phoenix.db import models
from phoenix.server.api.context import Context
from phoenix.server.api.extensions import RequireForwardPaginationExtension
from phoenix.server.api.helpers.agent_sessions import (
    AgentModelRouting,
    model_selection_from_routing,
)
from phoenix.server.api.types.AgentModelSelection import (
    AgentModelSelection,
    to_gql_agent_model_selection,
)
from phoenix.server.api.types.pagination import (
    Cursor,
    CursorString,
    connection_from_cursors_and_nodes,
)

if TYPE_CHECKING:
    from .Project import Project
    from .User import User


@strawberry.enum
class AgentType(Enum):
    PIXIE = "PIXIE"


@strawberry.enum
class AgentEffortLevel(Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@strawberry.enum
class AutomationRunStatus(Enum):
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    TIMED_OUT = "TIMED_OUT"


@strawberry.enum
class AutomationRunTrigger(Enum):
    SCHEDULE = "SCHEDULE"
    MANUAL = "MANUAL"


@strawberry.type(description="A reusable agent definition that automations dispatch.")
class Agent:
    db_record: strawberry.Private[models.Agent]

    @strawberry.field
    def name(self) -> str:
        return self.db_record.name

    @strawberry.field
    def description(self) -> Optional[str]:
        return self.db_record.description

    @strawberry.field(description="The harness that executes the agent.")  # type: ignore
    def type(self) -> AgentType:
        return AgentType(self.db_record.type)

    @strawberry.field(
        description="What the agent is asked to do on each run. May reference run variables.",
    )  # type: ignore
    def instructions(self) -> str:
        return self.db_record.instructions

    @strawberry.field
    def model(self) -> AgentModelSelection:
        return to_gql_agent_model_selection(
            model_selection_from_routing(
                AgentModelRouting(
                    model_provider=self.db_record.model_provider,
                    model_name=self.db_record.model_name,
                    custom_provider_id=self.db_record.custom_provider_id,
                )
            )
        )

    @strawberry.field(
        description="The reasoning effort the model runs at; null leaves the model's default.",
    )  # type: ignore
    def effort_level(self) -> Optional[AgentEffortLevel]:
        effort_level = self.db_record.effort_level
        return AgentEffortLevel(effort_level) if effort_level is not None else None

    @strawberry.field(
        description="Whether the agent is barred from creating or changing Phoenix data.",
    )  # type: ignore
    def read_only(self) -> bool:
        return self.db_record.read_only


@strawberry.type(description="One execution of an automation.")
class AutomationRun(Node):
    id: NodeID[int]
    db_record: strawberry.Private[models.AutomationRun]
    owner_user_id: strawberry.Private[Optional[int]]

    @strawberry.field
    def status(self) -> AutomationRunStatus:
        return AutomationRunStatus(self.db_record.status)

    @strawberry.field(description="What started the run.")  # type: ignore
    def triggered_by(self) -> AutomationRunTrigger:
        return AutomationRunTrigger(self.db_record.triggered_by)

    @strawberry.field(description="The agent's final report, in markdown.")  # type: ignore
    def summary(self) -> Optional[str]:
        return self.db_record.summary

    @strawberry.field
    def error(self) -> Optional[str]:
        return self.db_record.error

    @strawberry.field(
        description="The OpenTelemetry trace ID of the run, when agent trace recording is on.",
    )  # type: ignore
    def trace_id(self) -> Optional[str]:
        return self.db_record.trace_id

    @strawberry.field
    def started_at(self) -> datetime:
        return self.db_record.started_at

    @strawberry.field
    def finished_at(self) -> Optional[datetime]:
        return self.db_record.finished_at

    @strawberry.field(
        description=(
            "The agent session holding the run's transcript. Null when the session "
            "was deleted or belongs to another user."
        ),
    )  # type: ignore
    def agent_session_id(self, info: Info[Context, None]) -> Optional[GlobalID]:
        agent_session_rowid = self.db_record.agent_session_id
        if agent_session_rowid is None:
            return None
        viewer_id = info.context.user_id
        if (
            viewer_id is not None
            and not info.context.user.is_admin
            and viewer_id != self.owner_user_id
        ):
            return None
        return GlobalID(models.AgentSession.__name__, str(agent_session_rowid))


@strawberry.type(
    description="A schedule that dispatches an agent, scoped to one project or to all of them.",
)
class Automation(Node):
    id: NodeID[int]
    db_record: strawberry.Private[models.Automation]
    last_run_record: strawberry.Private[Optional[models.AutomationRun]]

    @strawberry.field
    def name(self) -> str:
        return self.db_record.name

    @strawberry.field
    def agent(self) -> Agent:
        return Agent(db_record=self.db_record.agent)

    @strawberry.field(
        description="The project the automation is scoped to; null for all projects.",
    )  # type: ignore
    def project(self) -> Optional[Annotated["Project", strawberry.lazy(".Project")]]:
        if self.db_record.project_id is None:
            return None
        from .Project import Project

        return Project(id=self.db_record.project_id)

    @strawberry.field(description="The user whose permissions runs execute with.")  # type: ignore
    def user(self) -> Optional[Annotated["User", strawberry.lazy(".User")]]:
        if self.db_record.user_id is None:
            return None
        from .User import User

        return User(id=self.db_record.user_id)

    @strawberry.field(
        description="A five-field cron expression, evaluated in the automation's time zone.",
    )  # type: ignore
    def cron_expression(self) -> str:
        return self.db_record.cron_expression

    @strawberry.field(description="The IANA time zone the schedule is evaluated in.")  # type: ignore
    def time_zone(self) -> str:
        return self.db_record.timezone

    @strawberry.field
    def enabled(self) -> bool:
        return self.db_record.enabled

    @strawberry.field(
        description=(
            "Whether every run continues one agent session, which carries context "
            "from run to run, rather than starting a new session each time."
        ),
    )  # type: ignore
    def reuse_session(self) -> bool:
        return self.db_record.reuse_session

    @strawberry.field(
        description="Where a finished run is posted, in addition to the run history.",
    )  # type: ignore
    def webhook_url(self) -> Optional[str]:
        return self.db_record.webhook_url

    @strawberry.field(description="The time limit of a single run.")  # type: ignore
    def timeout_seconds(self) -> int:
        return self.db_record.timeout_seconds

    @strawberry.field(
        description="When the next scheduled run starts; null while the automation is disabled.",
    )  # type: ignore
    def next_run_at(self) -> Optional[datetime]:
        return self.db_record.next_run_at if self.db_record.enabled else None

    @strawberry.field
    def created_at(self) -> datetime:
        return self.db_record.created_at

    @strawberry.field
    def updated_at(self) -> datetime:
        return self.db_record.updated_at

    @strawberry.field(description="The most recently started run.")  # type: ignore
    def last_run(self) -> Optional[AutomationRun]:
        if self.last_run_record is None:
            return None
        return to_gql_automation_run(self.last_run_record, owner_user_id=self.db_record.user_id)

    @strawberry.field(
        extensions=[RequireForwardPaginationExtension()],
        description="The automation's runs, most recent first.",
    )  # type: ignore
    async def runs(
        self,
        info: Info[Context, None],
        first: int,
        after: Optional[CursorString] = UNSET,
    ) -> Connection[AutomationRun]:
        page_size = first
        stmt = select(models.AutomationRun).where(models.AutomationRun.automation_id == self.id)
        after_cursor = Cursor.from_string(after) if isinstance(after, CursorString) else None
        if after_cursor is not None:
            stmt = stmt.where(models.AutomationRun.id < after_cursor.rowid)
        stmt = stmt.order_by(models.AutomationRun.id.desc()).limit(page_size + 1)
        async with info.context.db.read() as session:
            runs = list((await session.scalars(stmt)).all())
        has_next_page = len(runs) > page_size
        return connection_from_cursors_and_nodes(
            [
                (
                    Cursor(rowid=run.id),
                    to_gql_automation_run(run, owner_user_id=self.db_record.user_id),
                )
                for run in runs[:page_size]
            ],
            has_previous_page=after_cursor is not None,
            has_next_page=has_next_page,
        )


def to_gql_automation_run(
    run: models.AutomationRun,
    *,
    owner_user_id: Optional[int],
) -> AutomationRun:
    return AutomationRun(id=run.id, db_record=run, owner_user_id=owner_user_id)


async def load_gql_automations(
    session: AsyncSession,
    automations: list[models.Automation],
) -> list[Automation]:
    """Pair automations with their latest runs in one query.

    Each automation must have its ``agent`` relationship loaded.
    """
    if not automations:
        return []
    latest_run_ids = (
        select(func.max(models.AutomationRun.id))
        .where(
            models.AutomationRun.automation_id.in_([automation.id for automation in automations])
        )
        .group_by(models.AutomationRun.automation_id)
    )
    latest_runs = await session.scalars(
        select(models.AutomationRun).where(models.AutomationRun.id.in_(latest_run_ids))
    )
    latest_run_by_automation_id = {run.automation_id: run for run in latest_runs}
    return [
        Automation(
            id=automation.id,
            db_record=automation,
            last_run_record=latest_run_by_automation_id.get(automation.id),
        )
        for automation in automations
    ]


async def load_gql_automation(
    session: AsyncSession,
    automation_id: int,
) -> Optional[Automation]:
    automation = await session.scalar(
        select(models.Automation)
        .where(models.Automation.id == automation_id)
        .options(joinedload(models.Automation.agent))
    )
    if automation is None:
        return None
    (gql_automation,) = await load_gql_automations(session, [automation])
    return gql_automation
