"""Mutations for automations: schedules that dispatch an agent."""

from datetime import datetime, timezone
from typing import Optional

import strawberry
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload
from strawberry import UNSET
from strawberry.relay import GlobalID
from strawberry.types import Info

from phoenix.db import models
from phoenix.server.agents.exceptions import ProviderNotFoundError, ProviderUnsupportedError
from phoenix.server.agents.model_selection import (
    AgentModelSelection as AgentModelSelectionModel,
)
from phoenix.server.agents.model_selection import (
    BuiltInProviderModelSelection,
    CustomProviderModelSelection,
)
from phoenix.server.api.auth import (
    IsAgentAssistantEnabled,
    IsLocked,
    IsNotReadOnly,
    IsNotViewer,
)
from phoenix.server.api.context import Context
from phoenix.server.api.exceptions import BadRequest, Conflict, NotFound
from phoenix.server.api.helpers.agent_sessions import AgentModelRouting, resolve_model_routing
from phoenix.server.api.input_types.AgentModelSelectionInput import AgentModelSelectionInput
from phoenix.server.api.queries import Query
from phoenix.server.api.types.Automation import (
    AgentEffortLevel,
    Automation,
    AutomationRun,
    load_gql_automation,
    to_gql_automation_run,
)
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.automations.instructions import (
    UnknownInstructionVariableError,
    validate_instructions,
)
from phoenix.server.automations.runner import (
    AutomationAlreadyRunningError,
    AutomationNotFoundError,
    AutomationRunner,
)
from phoenix.server.automations.schedule import InvalidScheduleError, parse_cron_schedule
from phoenix.server.automations.webhook import InvalidWebhookUrlError, validate_webhook_url

_MIN_TIMEOUT_SECONDS = 60
_MAX_TIMEOUT_SECONDS = 60 * 60
_DEFAULT_TIMEOUT_SECONDS = 10 * 60
_MAX_NAME_CHARS = 100
_MAX_INSTRUCTIONS_CHARS = 20_000


@strawberry.input
class CreateAutomationInput:
    name: str
    instructions: str = strawberry.field(
        description=(
            "What the agent is asked to do on each run. May reference "
            "{{project_name}}, {{last_run_at}} and {{now}}."
        ),
    )
    model: AgentModelSelectionInput
    cron_expression: str = strawberry.field(
        description="A five-field cron expression, evaluated in timeZone.",
    )
    time_zone: str = strawberry.field(
        default="UTC",
        description="The IANA time zone the schedule is evaluated in.",
    )
    description: Optional[str] = UNSET
    effort_level: Optional[AgentEffortLevel] = strawberry.field(
        default=UNSET,
        description="The reasoning effort to run the model at; omit for the model's default.",
    )
    read_only: bool = strawberry.field(
        default=True,
        description="Whether the agent is barred from creating or changing Phoenix data.",
    )
    project_id: Optional[GlobalID] = strawberry.field(
        default=UNSET,
        description="The project to scope the automation to; omit for all projects.",
    )
    enabled: bool = True
    reuse_session: bool = strawberry.field(
        default=False,
        description="Whether every run continues one agent session instead of starting anew.",
    )
    webhook_url: Optional[str] = strawberry.field(
        default=UNSET,
        description="A URL each finished run is posted to.",
    )
    timeout_seconds: int = strawberry.field(
        default=_DEFAULT_TIMEOUT_SECONDS,
        description="The time limit of a single run.",
    )


@strawberry.input
class PatchAutomationInput:
    id: GlobalID
    name: Optional[str] = UNSET
    instructions: Optional[str] = UNSET
    model: Optional[AgentModelSelectionInput] = UNSET
    cron_expression: Optional[str] = UNSET
    time_zone: Optional[str] = UNSET
    description: Optional[str] = strawberry.field(
        default=UNSET,
        description="Null clears the description.",
    )
    effort_level: Optional[AgentEffortLevel] = strawberry.field(
        default=UNSET,
        description="Null restores the model's default effort.",
    )
    read_only: Optional[bool] = UNSET
    project_id: Optional[GlobalID] = strawberry.field(
        default=UNSET,
        description="Null scopes the automation to all projects.",
    )
    enabled: Optional[bool] = UNSET
    reuse_session: Optional[bool] = UNSET
    webhook_url: Optional[str] = strawberry.field(
        default=UNSET,
        description="Null removes the webhook destination.",
    )
    timeout_seconds: Optional[int] = UNSET


@strawberry.input
class DeleteAutomationInput:
    id: GlobalID


@strawberry.input
class CreateAutomationRunInput:
    automation_id: GlobalID


@strawberry.type
class AutomationMutationPayload:
    automation: Automation
    query: Query


@strawberry.type
class DeleteAutomationMutationPayload:
    deleted_automation_id: GlobalID
    query: Query


@strawberry.type
class CreateAutomationRunMutationPayload:
    run: AutomationRun
    automation: Automation
    query: Query


@strawberry.type
class AutomationMutationMixin:
    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAgentAssistantEnabled, IsLocked],
    )  # type: ignore
    async def create_automation(
        self,
        info: Info[Context, None],
        input: CreateAutomationInput,
    ) -> AutomationMutationPayload:
        """Create an automation together with the agent it dispatches."""
        name = _validate_name(input.name)
        instructions = _validate_instructions(input.instructions)
        timeout_seconds = _validate_timeout_seconds(input.timeout_seconds)
        webhook_url = _validate_webhook_url(input.webhook_url or None)
        time_zone = input.time_zone
        next_run_at = _get_next_run_at(cron_expression=input.cron_expression, time_zone=time_zone)
        async with info.context.db() as session:
            routing = await _resolve_model_routing(session, input.model)
            project_id = await _resolve_project_id(session, input.project_id or None)
            agent = models.Agent(
                name=name,
                description=(input.description or "").strip() or None,
                type="PIXIE",
                instructions=instructions,
                model_provider=routing.model_provider,
                model_name=routing.model_name,
                custom_provider_id=routing.custom_provider_id,
                effort_level=input.effort_level.value if input.effort_level else None,
                read_only=input.read_only,
            )
            automation = models.Automation(
                name=name,
                agent=agent,
                project_id=project_id,
                user_id=info.context.user_id,
                cron_expression=input.cron_expression.strip(),
                timezone=time_zone,
                enabled=input.enabled,
                reuse_session=input.reuse_session,
                webhook_url=webhook_url,
                timeout_seconds=timeout_seconds,
                next_run_at=next_run_at,
            )
            session.add(automation)
            await session.flush()
            gql_automation = await load_gql_automation(session, automation.id)
        assert gql_automation is not None
        return AutomationMutationPayload(automation=gql_automation, query=Query())

    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAgentAssistantEnabled, IsLocked],
    )  # type: ignore
    async def patch_automation(
        self,
        info: Info[Context, None],
        input: PatchAutomationInput,
    ) -> AutomationMutationPayload:
        """Partially update an automation and its agent; omitted fields are unchanged.

        Changing what the agent does or may do makes the viewer the automation's
        owner, because runs execute with the owner's permissions.
        """
        automation_id = _parse_automation_id(input.id)
        async with info.context.db() as session:
            automation = await session.scalar(
                select(models.Automation)
                .where(models.Automation.id == automation_id)
                .options(joinedload(models.Automation.agent))
            )
            if automation is None:
                raise NotFound(f"Unknown automation: {input.id}")
            agent = automation.agent
            changes_agent_behavior = False
            if input.name is not UNSET and input.name is not None:
                automation.name = agent.name = _validate_name(input.name)
            if input.description is not UNSET:
                agent.description = (input.description or "").strip() or None
            if input.instructions is not UNSET and input.instructions is not None:
                instructions = _validate_instructions(input.instructions)
                changes_agent_behavior |= instructions != agent.instructions
                agent.instructions = instructions
            if input.model is not UNSET and input.model is not None:
                routing = await _resolve_model_routing(session, input.model)
                agent.model_provider = routing.model_provider
                agent.model_name = routing.model_name
                agent.custom_provider_id = routing.custom_provider_id
            if input.effort_level is not UNSET:
                agent.effort_level = input.effort_level.value if input.effort_level else None
            if input.read_only is not UNSET and input.read_only is not None:
                changes_agent_behavior |= input.read_only != agent.read_only
                agent.read_only = input.read_only
            if input.project_id is not UNSET:
                project_id = await _resolve_project_id(session, input.project_id)
                changes_agent_behavior |= project_id != automation.project_id
                automation.project_id = project_id
            if input.reuse_session is not UNSET and input.reuse_session is not None:
                automation.reuse_session = input.reuse_session
            if input.webhook_url is not UNSET:
                webhook_url = _validate_webhook_url(input.webhook_url or None)
                changes_agent_behavior |= webhook_url != automation.webhook_url
                automation.webhook_url = webhook_url
            if input.timeout_seconds is not UNSET and input.timeout_seconds is not None:
                automation.timeout_seconds = _validate_timeout_seconds(input.timeout_seconds)
            was_enabled = automation.enabled
            if input.enabled is not UNSET and input.enabled is not None:
                automation.enabled = input.enabled
            changes_schedule = False
            if input.cron_expression is not UNSET and input.cron_expression is not None:
                changes_schedule |= input.cron_expression.strip() != automation.cron_expression
                automation.cron_expression = input.cron_expression.strip()
            if input.time_zone is not UNSET and input.time_zone is not None:
                changes_schedule |= input.time_zone != automation.timezone
                automation.timezone = input.time_zone
            if changes_schedule or (automation.enabled and not was_enabled):
                # Re-enabling schedules from now, so an automation that was off
                # over several occurrences does not fire the moment it is turned on.
                automation.next_run_at = _get_next_run_at(
                    cron_expression=automation.cron_expression,
                    time_zone=automation.timezone,
                )
            if changes_agent_behavior:
                automation.user_id = info.context.user_id
            await session.flush()
            gql_automation = await load_gql_automation(session, automation_id)
        assert gql_automation is not None
        return AutomationMutationPayload(automation=gql_automation, query=Query())

    @strawberry.mutation(permission_classes=[IsNotReadOnly, IsNotViewer])  # type: ignore
    async def delete_automation(
        self,
        info: Info[Context, None],
        input: DeleteAutomationInput,
    ) -> DeleteAutomationMutationPayload:
        """Delete an automation, its run history and its agent.

        The agent sessions of past runs are kept; they belong to the owner's chat history.
        """
        automation_id = _parse_automation_id(input.id)
        async with info.context.db() as session:
            automation = await session.scalar(
                select(models.Automation)
                .where(models.Automation.id == automation_id)
                .options(joinedload(models.Automation.agent))
            )
            if automation is None:
                raise NotFound(f"Unknown automation: {input.id}")
            # Deleting the agent cascades to the automation and its runs.
            await session.delete(automation.agent)
        return DeleteAutomationMutationPayload(deleted_automation_id=input.id, query=Query())

    @strawberry.mutation(
        permission_classes=[IsNotReadOnly, IsNotViewer, IsAgentAssistantEnabled, IsLocked],
    )  # type: ignore
    async def create_automation_run(
        self,
        info: Info[Context, None],
        input: CreateAutomationRunInput,
    ) -> CreateAutomationRunMutationPayload:
        """Start a run of an automation now, outside its schedule."""
        automation_id = _parse_automation_id(input.automation_id)
        runner: Optional[AutomationRunner] = info.context.get_request().app.state.automation_runner
        if runner is None:
            raise BadRequest("Automations cannot run on this server.")
        try:
            run_id = await runner.start_run(automation_id=automation_id, triggered_by="MANUAL")
        except AutomationNotFoundError as exc:
            raise NotFound(f"Unknown automation: {input.automation_id}") from exc
        except AutomationAlreadyRunningError as exc:
            raise Conflict("This automation is already running.") from exc
        async with info.context.db.read() as session:
            gql_automation = await load_gql_automation(session, automation_id)
            run = await session.get(models.AutomationRun, run_id)
        assert gql_automation is not None and run is not None
        return CreateAutomationRunMutationPayload(
            run=to_gql_automation_run(run, owner_user_id=gql_automation.db_record.user_id),
            automation=gql_automation,
            query=Query(),
        )


def _parse_automation_id(automation_gid: GlobalID) -> int:
    try:
        return from_global_id_with_expected_type(automation_gid, models.Automation.__name__)
    except ValueError as exc:
        raise BadRequest(str(exc)) from exc


def _validate_name(name: str) -> str:
    trimmed_name = name.strip()
    if not trimmed_name:
        raise BadRequest("An automation needs a name.")
    if len(trimmed_name) > _MAX_NAME_CHARS:
        raise BadRequest(f"An automation name is at most {_MAX_NAME_CHARS} characters.")
    return trimmed_name


def _validate_instructions(instructions: str) -> str:
    trimmed_instructions = instructions.strip()
    if not trimmed_instructions:
        raise BadRequest("An automation needs instructions.")
    if len(trimmed_instructions) > _MAX_INSTRUCTIONS_CHARS:
        raise BadRequest(f"Instructions are at most {_MAX_INSTRUCTIONS_CHARS} characters.")
    try:
        validate_instructions(trimmed_instructions)
    except UnknownInstructionVariableError as exc:
        raise BadRequest(str(exc)) from exc
    return trimmed_instructions


def _validate_timeout_seconds(timeout_seconds: int) -> int:
    if not _MIN_TIMEOUT_SECONDS <= timeout_seconds <= _MAX_TIMEOUT_SECONDS:
        raise BadRequest(
            f"A run's time limit is between {_MIN_TIMEOUT_SECONDS} and "
            f"{_MAX_TIMEOUT_SECONDS} seconds."
        )
    return timeout_seconds


def _validate_webhook_url(webhook_url: Optional[str]) -> Optional[str]:
    if webhook_url is None or not webhook_url.strip():
        return None
    try:
        return validate_webhook_url(webhook_url)
    except InvalidWebhookUrlError as exc:
        raise BadRequest(str(exc)) from exc


def _get_next_run_at(*, cron_expression: str, time_zone: str) -> datetime:
    try:
        schedule = parse_cron_schedule(cron_expression=cron_expression, time_zone=time_zone)
    except InvalidScheduleError as exc:
        raise BadRequest(str(exc)) from exc
    return schedule.get_next_occurrence(after=datetime.now(timezone.utc))


async def _resolve_model_routing(
    session: AsyncSession,
    model: AgentModelSelectionInput,
) -> AgentModelRouting:
    selection: AgentModelSelectionModel
    if model.custom is not UNSET and model.custom is not None:
        selection = CustomProviderModelSelection(
            provider_type="custom",
            provider_id=str(model.custom.provider_id),
            model_name=model.custom.model_name,
        )
    elif model.builtin is not UNSET and model.builtin is not None:
        selection = BuiltInProviderModelSelection(
            provider_type="builtin",
            provider=model.builtin.provider,
            model_name=model.builtin.model_name,
        )
    else:
        raise BadRequest("Exactly one model selection must be provided.")
    try:
        return await resolve_model_routing(session, selection)
    except ProviderNotFoundError as exc:
        raise NotFound(str(exc)) from exc
    except ProviderUnsupportedError as exc:
        raise BadRequest(str(exc)) from exc


async def _resolve_project_id(
    session: AsyncSession,
    project_gid: Optional[GlobalID],
) -> Optional[int]:
    if project_gid is None:
        return None
    try:
        project_id = from_global_id_with_expected_type(project_gid, models.Project.__name__)
    except ValueError as exc:
        raise BadRequest(str(exc)) from exc
    project_exists = await session.scalar(
        select(models.Project.id).where(
            models.Project.id == project_id,
            models.Project.deleted_at.is_(None),
        )
    )
    if project_exists is None:
        raise NotFound(f"Unknown project: {project_gid}")
    return project_id
