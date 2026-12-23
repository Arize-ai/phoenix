import asyncio
import json
from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Any, Literal, Optional
from uuid import UUID

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect, current_database_time
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptChatTemplate,
    PromptMessage,
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
    PromptTemplateFormat,
    PromptTemplateType,
)
from phoenix.server.api.events import recorder as recorder_module
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.events.recorder import EventRecorder
from phoenix.server.app import _db
from phoenix.server.bearer_auth import create_access_and_refresh_tokens
from phoenix.server.types import ApiKeyAttributes, ApiKeyClaims, DbSessionFactory, UserId
from tests.unit._helpers import (
    _add_destination,
    _admin_secret_actor,
    _get_delivered_payloads,
    _get_user,
    _unordered,
)
from tests.unit.graphql import AsyncGraphQLClient

_SET_TAG = """
    mutation($input: SetPromptVersionTagInput!) {
      setPromptVersionTag(input: $input) { promptVersionTag { id } }
    }
"""


async def _add_tag(db: DbSessionFactory) -> models.PromptVersionTag:
    """A tag on the first of a prompt's two versions."""
    prompt = models.Prompt(
        name=Identifier.model_validate(f"prompt-{token_hex(4)}"),
        metadata_={},
        prompt_versions=[
            models.PromptVersion(
                template_type=PromptTemplateType.CHAT,
                template_format=PromptTemplateFormat.MUSTACHE,
                template=PromptChatTemplate(
                    type="chat", messages=[PromptMessage(role="user", content="{{question}}")]
                ),
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai", openai=PromptOpenAIInvocationParametersContent()
                ),
                model_provider=ModelProvider.OPENAI,
                model_name="gpt-4o-mini",
                metadata_={},
            )
            for _ in range(2)
        ],
    )
    async with db() as session:
        session.add(prompt)
        await session.flush()
        tag = models.PromptVersionTag(
            name=Identifier.model_validate("production"),
            prompt=prompt,
            prompt_version=prompt.prompt_versions[0],
        )
        session.add(tag)
    return tag


@pytest.fixture
async def tag(db: DbSessionFactory) -> models.PromptVersionTag:
    return await _add_tag(db)


def _set_tag_variables(tag: models.PromptVersionTag, *, version_index: int) -> dict[str, Any]:
    prompt_version = tag.prompt.prompt_versions[version_index]
    return {
        "input": {
            "promptVersionId": str(GlobalID("PromptVersion", str(prompt_version.id))),
            "name": tag.name.root,
        }
    }


async def _set_description(
    session: AsyncSession,
    recorder: EventRecorder,
    *,
    tag: models.PromptVersionTag,
    description: str,
) -> None:
    row = await session.get_one(models.PromptVersionTag, tag.id)
    row.description = description
    await recorder.record_event(
        session,
        event_type=EventType.PROMPT_VERSION_TAG_UPDATED,
        row=row,
        principal=None,
    )


async def _count_rows(db: DbSessionFactory) -> tuple[int, int]:
    """The number of events in the event log, and of deliveries."""
    async with db() as session:
        num_events = await session.scalar(select(func.count()).select_from(models.EventLog))
        num_deliveries = await session.scalar(select(func.count()).select_from(models.Delivery))
    assert num_events is not None and num_deliveries is not None
    return num_events, num_deliveries


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "credential", ["browser_session", "user_api_key", "system_api_key", "admin_secret"]
)
async def test_moving_a_tag_makes_one_delivery_naming_who_moved_it(
    credential: Literal["browser_session", "user_api_key", "system_api_key", "admin_secret"],
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
    auth_app: FastAPI,
    admin_secret_client: httpx2.AsyncClient,
) -> None:
    destination_id = await _add_destination(db)
    expected_actor = _admin_secret_actor()
    if credential != "admin_secret":
        token_store = auth_app.state.get_token_store()
        user = await _get_user(db, role="SYSTEM" if credential == "system_api_key" else "MEMBER")
        expected_actor = {
            "type": "user",
            "id": str(GlobalID("User", str(user.id))),
            "username": user.username,
        }
        if credential == "browser_session":
            token, _ = await create_access_and_refresh_tokens(
                token_store=token_store,
                user=user,
                access_token_expiry=timedelta(minutes=10),
                refresh_token_expiry=timedelta(days=1),
            )
        else:
            token, api_key_id = await token_store.create_api_key(
                ApiKeyClaims(
                    subject=UserId(user.id),
                    issued_at=datetime.now(timezone.utc),
                    attributes=ApiKeyAttributes(user_role=user.role.name, name="ci"),
                )
            )
            if credential == "system_api_key":
                expected_actor = {
                    "type": "system_api_key",
                    "id": str(GlobalID("SystemApiKey", str(int(api_key_id)))),
                    "name": "ci",
                }
        admin_secret_client.headers["Authorization"] = f"Bearer {token}"
    gql_client = AsyncGraphQLClient(admin_secret_client)
    for version_index in (1, 1, 0):
        result = await gql_client.execute(
            _SET_TAG, _set_tag_variables(tag, version_index=version_index)
        )
        assert not result.errors

    def expected_event(version_index: int) -> dict[str, Any]:
        prompt_version_id = str(
            GlobalID("PromptVersion", str(tag.prompt.prompt_versions[version_index].id))
        )
        return {
            "type": "prompt_version_tag.updated",
            "resource_type": "prompt_version_tag",
            "action": "updated",
            "actor": expected_actor,
            "data": {
                "prompt_version_tag": {
                    "id": str(GlobalID("PromptVersionTag", str(tag.id))),
                    "name": "production",
                    "description": None,
                    "prompt_version_id": prompt_version_id,
                },
                "prompt_version": {"id": prompt_version_id},
                "prompt": {
                    "id": str(GlobalID("Prompt", str(tag.prompt_id))),
                    "name": tag.prompt.name.root,
                },
            },
        }

    assert await _get_delivered_payloads(db, destination_id=destination_id) == _unordered(
        [expected_event(1), expected_event(0)]
    )
    assert await _count_rows(db) == (2, 2)


@pytest.mark.usefixtures("webhooks_enabled")
async def test_event_has_no_actor_when_authentication_is_disabled(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    tag: models.PromptVersionTag,
) -> None:
    destination_id = await _add_destination(db)
    result = await gql_client.execute(_SET_TAG, _set_tag_variables(tag, version_index=1))
    assert not result.errors
    (payload,) = await _get_delivered_payloads(db, destination_id=destination_id)
    assert "actor" not in payload


async def test_event_log_row_holds_the_payload_and_its_delivery_is_due_at_once(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    destination_id = await _add_destination(db)
    async with db() as session:
        await _set_description(session, EventRecorder(enabled=True), tag=tag, description="live")
    async with db() as session:
        (event_log,) = await session.scalars(select(models.EventLog))
        (delivery,) = await session.scalars(select(models.Delivery))
    payload = json.loads(event_log.payload)
    timestamp = datetime.fromisoformat(payload["timestamp"])
    event_id = UUID(event_log.event_id)
    assert payload["id"] == event_log.event_id
    assert event_id.version == 7
    assert event_id.int >> 80 == (timestamp - datetime(1970, 1, 1, tzinfo=timezone.utc)) // (
        timedelta(milliseconds=1)
    )
    assert event_log.type == payload["type"] == "prompt_version_tag.updated"
    assert payload["data"]["prompt_version_tag"]["description"] == "live"
    assert event_log.created_at == timestamp
    assert (
        delivery.event_log_id,
        delivery.destination_id,
        delivery.status,
        delivery.num_attempts,
        delivery.next_attempt_at,
    ) == (event_log.id, destination_id, "pending", 0, timestamp)


@pytest.mark.parametrize("in_savepoint", [False, True])
async def test_change_that_rolls_back_leaves_no_rows(
    in_savepoint: bool,
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    recorder = EventRecorder(enabled=True)
    destination_id = await _add_destination(db)
    if in_savepoint:
        async with db() as session:
            with pytest.raises(RuntimeError, match="rolled back"):
                async with session.begin_nested():
                    await _set_description(session, recorder, tag=tag, description="rolled back")
                    raise RuntimeError("rolled back")
    else:
        with pytest.raises(RuntimeError, match="rolled back"):
            async with db() as session:
                await _set_description(session, recorder, tag=tag, description="rolled back")
                raise RuntimeError("rolled back")
    assert await _count_rows(db) == (0, 0)
    async with db() as session:
        await _set_description(session, recorder, tag=tag, description="committed")
    descriptions = [
        payload["data"]["prompt_version_tag"]["description"]
        for payload in await _get_delivered_payloads(db, destination_id=destination_id)
    ]
    assert descriptions == ["committed"]


async def test_only_enabled_destinations_with_a_route_for_the_type_get_a_delivery(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    routed = await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED])
    disabled = await _add_destination(
        db, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED], enabled=False
    )
    other_type = await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_CREATED])
    async with db() as session:
        await _set_description(session, EventRecorder(enabled=True), tag=tag, description="live")
    assert len(await _get_delivered_payloads(db, destination_id=routed)) == 1
    assert await _get_delivered_payloads(db, destination_id=disabled) == []
    assert await _get_delivered_payloads(db, destination_id=other_type) == []


async def test_event_no_destination_has_a_route_for_is_not_stored(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED], enabled=False)
    await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_CREATED])
    async with db() as session:
        await _set_description(session, EventRecorder(enabled=True), tag=tag, description="live")
    assert await _count_rows(db) == (0, 0)


async def test_nothing_is_written_while_webhooks_are_not_enabled(
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    tag: models.PromptVersionTag,
) -> None:
    await _add_destination(db)
    result = await gql_client.execute(_SET_TAG, _set_tag_variables(tag, version_index=1))
    assert not result.errors
    assert await _count_rows(db) == (0, 0)


async def _wait_until_waiting_on_a_lock_or_done(
    db: DbSessionFactory, *, task: "asyncio.Task[None]"
) -> None:
    while not task.done():
        async with db() as session:
            if await session.scalar(
                text(
                    "SELECT EXISTS ("
                    "  SELECT 1 FROM pg_stat_activity"
                    "  WHERE datname = current_database()"
                    "    AND wait_event_type = 'Lock'"
                    "    AND query LIKE 'DELETE FROM destinations%'"
                    ")"
                )
            ):
                return


@pytest.mark.postgres_only
async def test_destination_deleted_while_a_tag_change_is_open_does_not_fail_the_change(
    postgresql_engine: AsyncEngine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = DbSessionFactory(db=_db(postgresql_engine), dialect="postgresql")
    tag = await _add_tag(db)
    destination_id = await _add_destination(db)
    deletion: Optional["asyncio.Task[None]"] = None

    async def delete_destination() -> None:
        async with db() as session:
            await session.execute(
                delete(models.Destination).where(models.Destination.id == destination_id)
            )

    async def delete_destination_then_read_the_time(
        session: AsyncSession, dialect: SupportedSQLDialect
    ) -> datetime:
        nonlocal deletion
        deletion = asyncio.create_task(delete_destination())
        await _wait_until_waiting_on_a_lock_or_done(db, task=deletion)
        return await current_database_time(session, dialect)

    monkeypatch.setattr(
        recorder_module, "current_database_time", delete_destination_then_read_the_time
    )
    async with db() as session:
        await _set_description(session, EventRecorder(enabled=True), tag=tag, description="live")
    assert deletion is not None
    await deletion
    async with db() as session:
        row = await session.get_one(models.PromptVersionTag, tag.id)
        assert row.description == "live"
        assert await session.get(models.Destination, destination_id) is None
