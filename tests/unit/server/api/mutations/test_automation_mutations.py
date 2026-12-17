from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from zoneinfo import ZoneInfo

import pytest
import sqlalchemy as sa
from fastapi import FastAPI
from sqlalchemy.orm import joinedload
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.types.model_provider import ModelProvider
from phoenix.server.api.auth import IsAgentAssistantEnabled, IsLocked, IsNotReadOnly, IsNotViewer
from phoenix.server.api.mutations import Mutation
from phoenix.server.settings.registry import AgentAssistantEnabledSetting
from phoenix.server.types import DbSessionFactory
from tests.unit.graphql import AsyncGraphQLClient
from tests.unit.server.automations._helpers import _StubTurn, _wait_for_runs_to_finish

_AUTOMATION_FIELDS = """
  fragment AutomationFields on Automation {
    id
    name
    cronExpression
    timeZone
    enabled
    reuseSession
    webhookUrl
    timeoutSeconds
    nextRunAt
    project { id }
    lastRun { id status }
    agent {
      name
      description
      type
      instructions
      effortLevel
      readOnly
      model {
        __typename
        ... on AgentBuiltinProviderModelSelection { provider modelName }
      }
    }
  }
"""

_CREATE_AUTOMATION = (
    """
  mutation ($input: CreateAutomationInput!) {
    createAutomation(input: $input) {
      automation { ...AutomationFields }
    }
  }
"""
    + _AUTOMATION_FIELDS
)

_PATCH_AUTOMATION = (
    """
  mutation ($input: PatchAutomationInput!) {
    patchAutomation(input: $input) {
      automation { ...AutomationFields }
    }
  }
"""
    + _AUTOMATION_FIELDS
)

_DELETE_AUTOMATION = """
  mutation ($input: DeleteAutomationInput!) {
    deleteAutomation(input: $input) {
      deletedAutomationId
    }
  }
"""

_CREATE_AUTOMATION_RUN = """
  mutation ($input: CreateAutomationRunInput!) {
    createAutomationRun(input: $input) {
      run { id status triggeredBy summary finishedAt }
      automation { id lastRun { id } }
    }
  }
"""

_LIST_AUTOMATIONS = (
    """
  query ($projectId: ID) {
    automations(first: 10, projectId: $projectId) {
      edges { node { ...AutomationFields } }
    }
  }
"""
    + _AUTOMATION_FIELDS
)

_GET_AUTOMATION = (
    """
  query ($id: ID!) {
    node(id: $id) { ...AutomationFields }
  }
"""
    + _AUTOMATION_FIELDS
)

_GET_AUTOMATION_RUN = """
  query ($id: ID!) {
    node(id: $id) {
      ... on AutomationRun { id status triggeredBy summary error finishedAt }
    }
  }
"""

_BUILTIN_MODEL = {"builtin": {"provider": "OPENAI", "modelName": "gpt-test"}}
_UNKNOWN_AUTOMATION_GID = str(GlobalID("Automation", "999999"))


def _minimal_create_input(**overrides: Any) -> dict[str, Any]:
    return {
        "name": "Morning error digest",
        "instructions": "Summarize the errors in {{project_name}} since {{last_run_at}}.",
        "model": _BUILTIN_MODEL,
        "cronExpression": "0 9 * * *",
        **overrides,
    }


async def _create_automation(gql_client: AsyncGraphQLClient, **overrides: Any) -> dict[str, Any]:
    result = await gql_client.execute(
        _CREATE_AUTOMATION,
        variables={"input": _minimal_create_input(**overrides)},
    )
    assert result.data and not result.errors
    automation: dict[str, Any] = result.data["createAutomation"]["automation"]
    return automation


def _to_rowid(gid: str) -> int:
    return int(GlobalID.from_id(gid).node_id)


def _parse_datetime(iso_timestamp: str) -> datetime:
    return datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))


async def _count_rows(db: DbSessionFactory, table: type[models.Base]) -> int:
    async with db() as session:
        return await session.scalar(sa.select(sa.func.count()).select_from(table)) or 0


async def _get_automation(db: DbSessionFactory, automation_gid: str) -> models.Automation:
    async with db() as session:
        automation = await session.scalar(
            sa.select(models.Automation)
            .where(models.Automation.id == _to_rowid(automation_gid))
            .options(joinedload(models.Automation.agent))
        )
    assert automation is not None
    return automation


async def _set_next_run_at(
    db: DbSessionFactory,
    automation_gid: str,
    next_run_at: datetime,
) -> None:
    async with db() as session:
        await session.execute(
            sa.update(models.Automation)
            .where(models.Automation.id == _to_rowid(automation_gid))
            .values(next_run_at=next_run_at)
        )


async def _add_run(
    db: DbSessionFactory,
    automation_gid: str,
    *,
    status: models.AutomationRunStatus,
    agent_session_id: Optional[int] = None,
) -> int:
    now = datetime.now(timezone.utc)
    async with db() as session:
        run = models.AutomationRun(
            automation_id=_to_rowid(automation_gid),
            agent_session_id=agent_session_id,
            status=status,
            triggered_by="SCHEDULE",
            started_at=now,
            finished_at=None if status == "RUNNING" else now,
        )
        session.add(run)
        await session.flush()
        return run.id


@pytest.fixture
async def project_gid(db: DbSessionFactory) -> str:
    async with db() as session:
        project = models.Project(name="checkout-service")
        session.add(project)
        await session.flush()
        return str(GlobalID("Project", str(project.id)))


class TestCreateAutomation:
    async def test_creates_an_automation_that_can_be_queried_back(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        project_gid: str,
    ) -> None:
        result = await gql_client.execute(
            _CREATE_AUTOMATION,
            variables={
                "input": {
                    "name": "  Morning error digest  ",
                    "description": "Posts overnight errors to the on-call channel.",
                    "instructions": "Summarize the errors in {{project_name}}.",
                    "model": _BUILTIN_MODEL,
                    "effortLevel": "HIGH",
                    "readOnly": False,
                    "cronExpression": "0 9 * * 1-5",
                    "timeZone": "America/New_York",
                    "projectId": project_gid,
                    "reuseSession": True,
                    "webhookUrl": "https://hooks.example.com/services/T000",
                    "timeoutSeconds": 300,
                }
            },
        )

        assert result.data and not result.errors
        automation = result.data["createAutomation"]["automation"]
        next_run_at = automation.pop("nextRunAt")
        expected_automation = {
            "id": automation["id"],
            "name": "Morning error digest",
            "cronExpression": "0 9 * * 1-5",
            "timeZone": "America/New_York",
            "enabled": True,
            "reuseSession": True,
            "webhookUrl": "https://hooks.example.com/services/T000",
            "timeoutSeconds": 300,
            "project": {"id": project_gid},
            "lastRun": None,
            "agent": {
                "name": "Morning error digest",
                "description": "Posts overnight errors to the on-call channel.",
                "type": "PIXIE",
                "instructions": "Summarize the errors in {{project_name}}.",
                "effortLevel": "HIGH",
                "readOnly": False,
                "model": {
                    "__typename": "AgentBuiltinProviderModelSelection",
                    "provider": "OPENAI",
                    "modelName": "gpt-test",
                },
            },
        }
        assert automation == expected_automation
        next_run_in_new_york = _parse_datetime(next_run_at).astimezone(ZoneInfo("America/New_York"))
        assert next_run_in_new_york > datetime.now(timezone.utc)
        assert (next_run_in_new_york.hour, next_run_in_new_york.minute) == (9, 0)
        assert next_run_in_new_york.weekday() < 5

        listed = await gql_client.execute(_LIST_AUTOMATIONS)
        assert listed.data and not listed.errors
        assert [edge["node"] for edge in listed.data["automations"]["edges"]] == [
            {**expected_automation, "nextRunAt": next_run_at}
        ]
        fetched = await gql_client.execute(_GET_AUTOMATION, variables={"id": automation["id"]})
        assert fetched.data and not fetched.errors
        assert fetched.data["node"] == {**expected_automation, "nextRunAt": next_run_at}

        db_automation = await _get_automation(db, automation["id"])
        assert db_automation.next_run_at == _parse_datetime(next_run_at)
        assert db_automation.agent.model_provider is ModelProvider.OPENAI
        assert db_automation.agent.custom_provider_id is None

    async def test_applies_defaults_to_omitted_fields(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        automation = await _create_automation(gql_client)

        assert automation["timeZone"] == "UTC"
        assert automation["enabled"] is True
        assert automation["reuseSession"] is False
        assert automation["webhookUrl"] is None
        assert automation["timeoutSeconds"] == 600
        assert automation["project"] is None
        assert automation["agent"]["description"] is None
        assert automation["agent"]["effortLevel"] is None
        assert automation["agent"]["readOnly"] is True
        assert automation["nextRunAt"] is not None

    async def test_lists_only_the_automations_of_the_requested_project(
        self,
        gql_client: AsyncGraphQLClient,
        project_gid: str,
    ) -> None:
        project_automation = await _create_automation(gql_client, projectId=project_gid)
        all_projects_automation = await _create_automation(gql_client, name="All projects")

        scoped = await gql_client.execute(_LIST_AUTOMATIONS, variables={"projectId": project_gid})
        unscoped = await gql_client.execute(_LIST_AUTOMATIONS)

        assert scoped.data and not scoped.errors
        assert [edge["node"]["id"] for edge in scoped.data["automations"]["edges"]] == [
            project_automation["id"]
        ]
        assert unscoped.data and not unscoped.errors
        assert [edge["node"]["id"] for edge in unscoped.data["automations"]["edges"]] == [
            all_projects_automation["id"],
            project_automation["id"],
        ]

    async def test_an_automation_created_disabled_has_no_next_run(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        automation = await _create_automation(gql_client, enabled=False)

        assert automation["enabled"] is False
        assert automation["nextRunAt"] is None

    @pytest.mark.parametrize(
        "overrides, expected_message",
        [
            pytest.param(
                {"cronExpression": "0 25 * * *"},
                "The hour field accepts 0-23; got '25'.",
                id="cron-field-out-of-range",
            ),
            pytest.param(
                {"cronExpression": "0 9 * *"},
                "A cron expression has five fields: "
                "minute, hour, day of month, month, day of week.",
                id="cron-with-four-fields",
            ),
            pytest.param(
                {"cronExpression": "0 0 30 2 *"},
                "The schedule never occurs.",
                id="cron-that-never-occurs",
            ),
            pytest.param(
                {"timeZone": "Mars/Olympus_Mons"},
                "Unknown time zone: 'Mars/Olympus_Mons'.",
                id="unknown-time-zone",
            ),
            pytest.param(
                {"instructions": "Email the summary to {{user_email}}."},
                "Unknown variable {{user_email}}. "
                "Supported variables: {{project_name}}, {{last_run_at}}, {{now}}.",
                id="unknown-instruction-variable",
            ),
            pytest.param(
                {"instructions": "   "},
                "An automation needs instructions.",
                id="blank-instructions",
            ),
            pytest.param({"name": "   "}, "An automation needs a name.", id="blank-name"),
            pytest.param(
                {"name": "n" * 101},
                "An automation name is at most 100 characters.",
                id="name-too-long",
            ),
            pytest.param(
                {"timeoutSeconds": 59},
                "A run's time limit is between 60 and 3600 seconds.",
                id="timeout-below-range",
            ),
            pytest.param(
                {"timeoutSeconds": 3601},
                "A run's time limit is between 60 and 3600 seconds.",
                id="timeout-above-range",
            ),
            pytest.param(
                {"webhookUrl": "ftp://hooks.example.com/run"},
                "A webhook URL must be an http:// or https:// URL.",
                id="webhook-url-not-http",
            ),
            pytest.param(
                {"webhookUrl": "hooks.example.com/run"},
                "A webhook URL must be an http:// or https:// URL.",
                id="webhook-url-without-scheme",
            ),
            pytest.param(
                {"webhookUrl": "https://user:secret@hooks.example.com/run"},
                "A webhook URL must not contain credentials.",
                id="webhook-url-with-credentials",
            ),
            pytest.param(
                {"projectId": str(GlobalID("Project", "999999"))},
                f"Unknown project: {GlobalID('Project', '999999')}",
                id="unknown-project",
            ),
        ],
    )
    async def test_rejects_invalid_input_without_creating_anything(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        overrides: dict[str, Any],
        expected_message: str,
    ) -> None:
        result = await gql_client.execute(
            _CREATE_AUTOMATION,
            variables={"input": _minimal_create_input(**overrides)},
        )

        assert [error.message for error in result.errors] == [expected_message]
        assert await _count_rows(db, models.Automation) == 0
        assert await _count_rows(db, models.Agent) == 0

    @pytest.mark.parametrize("timeout_seconds", [60, 3600])
    async def test_accepts_a_timeout_at_either_end_of_the_range(
        self,
        gql_client: AsyncGraphQLClient,
        timeout_seconds: int,
    ) -> None:
        automation = await _create_automation(gql_client, timeoutSeconds=timeout_seconds)

        assert automation["timeoutSeconds"] == timeout_seconds

    async def test_stores_a_blank_webhook_url_as_no_webhook(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        automation = await _create_automation(gql_client, webhookUrl="   ")

        assert automation["webhookUrl"] is None


class TestPatchAutomation:
    async def _patch_automation(
        self,
        gql_client: AsyncGraphQLClient,
        automation_gid: str,
        **changes: Any,
    ) -> dict[str, Any]:
        result = await gql_client.execute(
            _PATCH_AUTOMATION,
            variables={"input": {"id": automation_gid, **changes}},
        )
        assert result.data and not result.errors
        automation: dict[str, Any] = result.data["patchAutomation"]["automation"]
        return automation

    async def test_disabling_clears_the_next_run(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        automation = await _create_automation(gql_client)
        assert automation["nextRunAt"] is not None

        patched_automation = await self._patch_automation(
            gql_client,
            automation["id"],
            enabled=False,
        )

        assert patched_automation["enabled"] is False
        assert patched_automation["nextRunAt"] is None
        fetched = await gql_client.execute(_GET_AUTOMATION, variables={"id": automation["id"]})
        assert fetched.data and fetched.data["node"]["nextRunAt"] is None

    async def test_enabling_again_schedules_the_next_run_from_now(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        automation = await _create_automation(gql_client, cronExpression="0 9 * * *")
        await self._patch_automation(gql_client, automation["id"], enabled=False)
        # The automation stayed off across several occurrences.
        await _set_next_run_at(
            db,
            automation["id"],
            datetime.now(timezone.utc) - timedelta(days=3),
        )

        patched_automation = await self._patch_automation(
            gql_client,
            automation["id"],
            enabled=True,
        )

        assert patched_automation["enabled"] is True
        next_run_at = _parse_datetime(patched_automation["nextRunAt"])
        assert next_run_at > datetime.now(timezone.utc)
        assert (next_run_at.hour, next_run_at.minute) == (9, 0)
        assert (await _get_automation(db, automation["id"])).next_run_at == next_run_at

    @pytest.mark.parametrize(
        "changes, expected_hour_and_minute_in_utc",
        [
            pytest.param({"cronExpression": "30 17 * * *"}, (17, 30), id="cron-expression"),
            pytest.param({"timeZone": "Asia/Tokyo"}, (0, 0), id="time-zone"),
        ],
    )
    async def test_changing_the_schedule_recomputes_the_next_run(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        changes: dict[str, str],
        expected_hour_and_minute_in_utc: tuple[int, int],
    ) -> None:
        automation = await _create_automation(
            gql_client,
            cronExpression="0 9 * * *",
            timeZone="UTC",
        )

        patched_automation = await self._patch_automation(gql_client, automation["id"], **changes)

        next_run_at = _parse_datetime(patched_automation["nextRunAt"])
        assert next_run_at > datetime.now(timezone.utc)
        assert (next_run_at.hour, next_run_at.minute) == expected_hour_and_minute_in_utc
        assert (await _get_automation(db, automation["id"])).next_run_at == next_run_at

    async def test_a_patch_that_leaves_the_schedule_alone_keeps_the_next_run(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        automation = await _create_automation(gql_client, cronExpression="0 9 * * *")
        claimed_next_run_at = datetime(2031, 5, 4, 9, 0, tzinfo=timezone.utc)
        await _set_next_run_at(db, automation["id"], claimed_next_run_at)

        patched_automation = await self._patch_automation(
            gql_client,
            automation["id"],
            name="Renamed digest",
            cronExpression="0 9 * * *",
            enabled=True,
        )

        assert patched_automation["name"] == "Renamed digest"
        assert _parse_datetime(patched_automation["nextRunAt"]) == claimed_next_run_at

    async def test_updates_the_given_fields_and_leaves_the_rest(
        self,
        gql_client: AsyncGraphQLClient,
        project_gid: str,
    ) -> None:
        automation = await _create_automation(
            gql_client,
            description="Posts overnight errors.",
            effortLevel="HIGH",
            projectId=project_gid,
            webhookUrl="https://hooks.example.com/run",
        )

        patched_automation = await self._patch_automation(
            gql_client,
            automation["id"],
            name="Renamed digest",
            instructions="List the slowest traces since {{last_run_at}}.",
            readOnly=False,
            reuseSession=True,
            timeoutSeconds=120,
        )

        assert patched_automation == {
            **automation,
            "name": "Renamed digest",
            "reuseSession": True,
            "timeoutSeconds": 120,
            "agent": {
                **automation["agent"],
                "name": "Renamed digest",
                "instructions": "List the slowest traces since {{last_run_at}}.",
                "readOnly": False,
            },
        }

    async def test_null_clears_the_optional_fields(
        self,
        gql_client: AsyncGraphQLClient,
        project_gid: str,
    ) -> None:
        automation = await _create_automation(
            gql_client,
            description="Posts overnight errors.",
            effortLevel="HIGH",
            projectId=project_gid,
            webhookUrl="https://hooks.example.com/run",
        )

        patched_automation = await self._patch_automation(
            gql_client,
            automation["id"],
            description=None,
            effortLevel=None,
            projectId=None,
            webhookUrl=None,
        )

        assert patched_automation == {
            **automation,
            "project": None,
            "webhookUrl": None,
            "agent": {**automation["agent"], "description": None, "effortLevel": None},
        }

    @pytest.mark.parametrize(
        "changes, expected_message",
        [
            pytest.param(
                {"cronExpression": "61 * * * *"},
                "The minute field accepts 0-59; got '61'.",
                id="invalid-cron",
            ),
            pytest.param(
                {"timeZone": "Mars/Olympus_Mons"},
                "Unknown time zone: 'Mars/Olympus_Mons'.",
                id="unknown-time-zone",
            ),
            pytest.param(
                {"instructions": "Email the summary to {{user_email}}."},
                "Unknown variable {{user_email}}. "
                "Supported variables: {{project_name}}, {{last_run_at}}, {{now}}.",
                id="unknown-instruction-variable",
            ),
            pytest.param(
                {"timeoutSeconds": 30},
                "A run's time limit is between 60 and 3600 seconds.",
                id="timeout-below-range",
            ),
            pytest.param(
                {"webhookUrl": "file:///etc/passwd"},
                "A webhook URL must be an http:// or https:// URL.",
                id="webhook-url-not-http",
            ),
            pytest.param({"name": "  "}, "An automation needs a name.", id="blank-name"),
        ],
    )
    async def test_rejects_an_invalid_change_and_keeps_the_automation_as_it_was(
        self,
        gql_client: AsyncGraphQLClient,
        changes: dict[str, Any],
        expected_message: str,
    ) -> None:
        automation = await _create_automation(gql_client)

        result = await gql_client.execute(
            _PATCH_AUTOMATION,
            # The valid name change must not be applied when another field is rejected.
            variables={"input": {"id": automation["id"], "name": "Renamed digest", **changes}},
        )

        assert [error.message for error in result.errors] == [expected_message]
        fetched = await gql_client.execute(_GET_AUTOMATION, variables={"id": automation["id"]})
        assert fetched.data and not fetched.errors
        assert fetched.data["node"] == automation

    async def test_rejects_an_automation_that_does_not_exist(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        result = await gql_client.execute(
            _PATCH_AUTOMATION,
            variables={"input": {"id": _UNKNOWN_AUTOMATION_GID, "enabled": False}},
        )

        assert [error.message for error in result.errors] == [
            f"Unknown automation: {_UNKNOWN_AUTOMATION_GID}"
        ]


class TestDeleteAutomation:
    async def test_deletes_the_automation_its_agent_and_its_runs(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        automation = await _create_automation(gql_client)
        kept_automation = await _create_automation(gql_client, name="Kept")
        async with db() as session:
            agent_session = models.AgentSession(
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-test",
                project_name="assistant_agent",
                title="Morning error digest",
                is_ephemeral=False,
            )
            session.add(agent_session)
            await session.flush()
            agent_session_id = agent_session.id
        await _add_run(db, automation["id"], status="SUCCEEDED", agent_session_id=agent_session_id)
        await _add_run(db, automation["id"], status="FAILED")
        kept_run_id = await _add_run(db, kept_automation["id"], status="SUCCEEDED")

        result = await gql_client.execute(
            _DELETE_AUTOMATION,
            variables={"input": {"id": automation["id"]}},
        )

        assert result.data and not result.errors
        assert result.data["deleteAutomation"]["deletedAutomationId"] == automation["id"]
        listed = await gql_client.execute(_LIST_AUTOMATIONS)
        assert listed.data and not listed.errors
        assert [edge["node"]["id"] for edge in listed.data["automations"]["edges"]] == [
            kept_automation["id"]
        ]
        async with db() as session:
            assert list(await session.scalars(sa.select(models.Automation.id))) == [
                _to_rowid(kept_automation["id"])
            ]
            assert list(await session.scalars(sa.select(models.Agent.name))) == ["Kept"]
            assert list(await session.scalars(sa.select(models.AutomationRun.id))) == [kept_run_id]
            # The transcript of a past run stays in its owner's chat history.
            assert await session.get(models.AgentSession, agent_session_id) is not None

    async def test_rejects_an_automation_that_does_not_exist(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        result = await gql_client.execute(
            _DELETE_AUTOMATION,
            variables={"input": {"id": _UNKNOWN_AUTOMATION_GID}},
        )

        assert [error.message for error in result.errors] == [
            f"Unknown automation: {_UNKNOWN_AUTOMATION_GID}"
        ]

    async def test_rejects_an_id_of_another_type(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        project_gid: str,
    ) -> None:
        result = await gql_client.execute(
            _DELETE_AUTOMATION,
            variables={"input": {"id": project_gid}},
        )

        assert result.errors
        assert await _count_rows(db, models.Project) == 1


@pytest.fixture
def stub_turn(monkeypatch: pytest.MonkeyPatch) -> _StubTurn:
    stub_turn = _StubTurn()
    monkeypatch.setattr("phoenix.server.automations.runner.run_unattended_turn", stub_turn)
    return stub_turn


class TestCreateAutomationRun:
    async def test_starts_a_manual_run_that_the_agent_then_finishes(
        self,
        app: FastAPI,
        gql_client: AsyncGraphQLClient,
        stub_turn: _StubTurn,
    ) -> None:
        automation = await _create_automation(gql_client, name="Morning error digest")

        result = await gql_client.execute(
            _CREATE_AUTOMATION_RUN,
            variables={"input": {"automationId": automation["id"]}},
        )

        assert result.data and not result.errors
        payload = result.data["createAutomationRun"]
        run = payload["run"]
        assert run["status"] == "RUNNING"
        assert run["triggeredBy"] == "MANUAL"
        assert run["finishedAt"] is None
        assert payload["automation"] == {"id": automation["id"], "lastRun": {"id": run["id"]}}

        await _wait_for_runs_to_finish(app.state.automation_runner)

        (turn_call,) = stub_turn.calls
        assert 'the automation "Morning error digest"' in turn_call.prompt
        fetched = await gql_client.execute(_GET_AUTOMATION_RUN, variables={"id": run["id"]})
        assert fetched.data and not fetched.errors
        finished_run = fetched.data["node"]
        assert finished_run["status"] == "SUCCEEDED"
        assert finished_run["summary"] == "## No new errors"
        assert finished_run["error"] is None
        assert finished_run["finishedAt"] is not None

    async def test_runs_a_disabled_automation_on_request(
        self,
        app: FastAPI,
        gql_client: AsyncGraphQLClient,
        stub_turn: _StubTurn,
    ) -> None:
        automation = await _create_automation(gql_client, enabled=False)

        result = await gql_client.execute(
            _CREATE_AUTOMATION_RUN,
            variables={"input": {"automationId": automation["id"]}},
        )
        await _wait_for_runs_to_finish(app.state.automation_runner)

        assert result.data and not result.errors
        assert len(stub_turn.calls) == 1

    async def test_returns_a_conflict_while_a_run_is_running(
        self,
        app: FastAPI,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        stub_turn: _StubTurn,
    ) -> None:
        automation = await _create_automation(gql_client)
        running_run_id = await _add_run(db, automation["id"], status="RUNNING")

        result = await gql_client.execute(
            _CREATE_AUTOMATION_RUN,
            variables={"input": {"automationId": automation["id"]}},
        )
        await _wait_for_runs_to_finish(app.state.automation_runner)

        assert [error.message for error in result.errors] == ["This automation is already running."]
        async with db() as session:
            assert list(await session.scalars(sa.select(models.AutomationRun.id))) == [
                running_run_id
            ]
        assert stub_turn.calls == []

    async def test_rejects_an_automation_that_does_not_exist(
        self,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        stub_turn: _StubTurn,
    ) -> None:
        result = await gql_client.execute(
            _CREATE_AUTOMATION_RUN,
            variables={"input": {"automationId": _UNKNOWN_AUTOMATION_GID}},
        )

        assert [error.message for error in result.errors] == [
            f"Unknown automation: {_UNKNOWN_AUTOMATION_GID}"
        ]
        assert await _count_rows(db, models.AutomationRun) == 0


class TestAutomationMutationsAreGated:
    _MUTATION_FIELD_NAMES = (
        "createAutomation",
        "patchAutomation",
        "deleteAutomation",
        "createAutomationRun",
    )

    async def test_automation_writes_are_mutations_not_queries(
        self,
        gql_client: AsyncGraphQLClient,
    ) -> None:
        """Security regression: these resolvers write to the database, take a user-supplied
        webhook URL the server later posts to, and start agent runs. Exposed as Query fields
        they would be outside the mutation permission guard.
        """
        introspection = """
          query SchemaShape {
            queryType: __type(name: "Query") { fields { name } }
            mutationType: __type(name: "Mutation") { fields { name } }
          }
        """
        result = await gql_client.execute(query=introspection)
        assert result.data and not result.errors

        query_field_names = {field["name"] for field in result.data["queryType"]["fields"]}
        mutation_field_names = {field["name"] for field in result.data["mutationType"]["fields"]}

        assert query_field_names.isdisjoint(self._MUTATION_FIELD_NAMES)
        assert mutation_field_names.issuperset(self._MUTATION_FIELD_NAMES)

    @pytest.mark.parametrize(
        "resolver_name, required_permission_classes",
        [
            pytest.param(
                "create_automation",
                {IsNotReadOnly, IsNotViewer, IsAgentAssistantEnabled, IsLocked},
                id="create",
            ),
            pytest.param(
                "patch_automation",
                {IsNotReadOnly, IsNotViewer, IsAgentAssistantEnabled, IsLocked},
                id="patch",
            ),
            pytest.param(
                # Deleting stays possible when storage is full or the assistant is off.
                "delete_automation",
                {IsNotReadOnly, IsNotViewer},
                id="delete",
            ),
            pytest.param(
                "create_automation_run",
                {IsNotReadOnly, IsNotViewer, IsAgentAssistantEnabled, IsLocked},
                id="create-run",
            ),
        ],
    )
    def test_automation_mutations_refuse_read_only_servers_and_viewers(
        self,
        resolver_name: str,
        required_permission_classes: set[type],
    ) -> None:
        """Security regression: only a writer may create, change, delete or run an automation."""
        definition = getattr(Mutation, "__strawberry_definition__")
        field = next(field for field in definition.fields if field.python_name == resolver_name)
        assert required_permission_classes <= set(field.permission_classes)

    @pytest.mark.parametrize(
        "mutation, build_input",
        [
            pytest.param(_CREATE_AUTOMATION, lambda _: _minimal_create_input(), id="create"),
            pytest.param(
                _PATCH_AUTOMATION,
                lambda automation_gid: {"id": automation_gid, "enabled": False},
                id="patch",
            ),
            pytest.param(
                _CREATE_AUTOMATION_RUN,
                lambda automation_gid: {"automationId": automation_gid},
                id="create-run",
            ),
        ],
    )
    async def test_automation_mutations_are_refused_while_the_assistant_is_turned_off(
        self,
        app: FastAPI,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
        stub_turn: _StubTurn,
        mutation: str,
        build_input: Callable[[str], dict[str, Any]],
    ) -> None:
        automation = await _create_automation(gql_client)
        await app.state.system_settings.update_agent_assistant_enabled(
            AgentAssistantEnabledSetting(enabled=False)
        )

        result = await gql_client.execute(
            mutation,
            variables={"input": build_input(automation["id"])},
        )

        assert [error.message for error in result.errors] == ["Agents are disabled"]
        assert await _count_rows(db, models.Automation) == 1
        assert await _count_rows(db, models.AutomationRun) == 0
        assert (await _get_automation(db, automation["id"])).enabled is True

    async def test_an_automation_can_be_deleted_while_the_assistant_is_turned_off(
        self,
        app: FastAPI,
        gql_client: AsyncGraphQLClient,
        db: DbSessionFactory,
    ) -> None:
        automation = await _create_automation(gql_client)
        await app.state.system_settings.update_agent_assistant_enabled(
            AgentAssistantEnabledSetting(enabled=False)
        )

        result = await gql_client.execute(
            _DELETE_AUTOMATION,
            variables={"input": {"id": automation["id"]}},
        )

        assert result.data and not result.errors
        assert await _count_rows(db, models.Automation) == 0
