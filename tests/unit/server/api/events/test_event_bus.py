import asyncio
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
from phoenix.server.api.events import event_bus as event_bus_module
from phoenix.server.api.events.event_bus import EventBus
from phoenix.server.api.events.event_types import EventType
from phoenix.server.api.helpers import prompt_version_tags as prompt_version_tags_module
from phoenix.server.api.routers.v1 import prompts as prompts_router_module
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
_DELETE_TAG = """
    mutation($input: DeletePromptVersionTagInput!) {
      deletePromptVersionTag(input: $input) { prompt { id } }
    }
"""
_DELETE_PROMPT = """
    mutation($input: DeletePromptInput!) {
      deletePrompt(input: $input) { __typename }
    }
"""


async def _add_prompt(db: DbSessionFactory) -> models.Prompt:
    """A prompt with two versions."""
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
    return prompt


async def _add_tag(db: DbSessionFactory) -> models.PromptVersionTag:
    """A tag on the first of a prompt's two versions."""
    prompt = await _add_prompt(db)
    async with db() as session:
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
    event_bus: EventBus,
    *,
    tag: models.PromptVersionTag,
    description: str,
) -> None:
    row = await session.get_one(models.PromptVersionTag, tag.id)
    row.description = description
    await event_bus.publish_event(
        session,
        event_type=EventType.PROMPT_VERSION_TAG_UPDATED,
        row=row,
        principal=None,
    )


async def _count_rows(db: DbSessionFactory) -> tuple[int, int]:
    """The number of events in the event log, and of deliveries."""
    async with db() as session:
        num_events = await session.scalar(select(func.count()).select_from(models.Event))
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


async def test_event_holds_the_whole_payload_and_its_delivery_is_due_at_once(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    destination_id = await _add_destination(db)
    async with db() as session:
        await _set_description(session, EventBus(enabled=True), tag=tag, description="live")
    async with db() as session:
        (event,) = await session.scalars(select(models.Event))
        (delivery,) = await session.scalars(select(models.Delivery))
    payload = event.payload
    timestamp = datetime.fromisoformat(payload["timestamp"])
    assert list(payload) == ["id", "type", "resource_type", "action", "timestamp", "data"]
    assert list(payload["data"]) == ["prompt_version_tag", "prompt_version", "prompt"]
    assert UUID(payload["id"]).version == 4
    assert event.event_type == payload["type"] == "prompt_version_tag.updated"
    assert payload["data"]["prompt_version_tag"]["description"] == "live"
    assert event.created_at == timestamp
    assert (
        delivery.event_id,
        delivery.destination_id,
        delivery.status,
        delivery.num_attempts,
        delivery.next_attempt_at,
    ) == (event.id, destination_id, "pending", 0, timestamp)


@pytest.mark.parametrize("in_savepoint", [False, True])
async def test_change_that_rolls_back_leaves_no_rows(
    in_savepoint: bool,
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    event_bus = EventBus(enabled=True)
    destination_id = await _add_destination(db)
    if in_savepoint:
        async with db() as session:
            with pytest.raises(RuntimeError, match="rolled back"):
                async with session.begin_nested():
                    await _set_description(session, event_bus, tag=tag, description="rolled back")
                    raise RuntimeError("rolled back")
    else:
        with pytest.raises(RuntimeError, match="rolled back"):
            async with db() as session:
                await _set_description(session, event_bus, tag=tag, description="rolled back")
                raise RuntimeError("rolled back")
    assert await _count_rows(db) == (0, 0)
    async with db() as session:
        await _set_description(session, event_bus, tag=tag, description="committed")
    descriptions = [
        payload["data"]["prompt_version_tag"]["description"]
        for payload in await _get_delivered_payloads(db, destination_id=destination_id)
    ]
    assert descriptions == ["committed"]


async def test_only_enabled_destinations_that_receive_the_event_type_get_a_delivery(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    receiving = await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED])
    disabled = await _add_destination(
        db, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED], enabled=False
    )
    other_type = await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_CREATED])
    async with db() as session:
        await _set_description(session, EventBus(enabled=True), tag=tag, description="live")
    assert len(await _get_delivered_payloads(db, destination_id=receiving)) == 1
    assert await _get_delivered_payloads(db, destination_id=disabled) == []
    assert await _get_delivered_payloads(db, destination_id=other_type) == []


async def test_event_no_enabled_destination_receives_is_not_stored(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED], enabled=False)
    await _add_destination(db, event_types=[EventType.PROMPT_VERSION_TAG_CREATED])
    async with db() as session:
        await _set_description(session, EventBus(enabled=True), tag=tag, description="live")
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
    db: DbSessionFactory, *, task: "asyncio.Task[Any]", query_pattern: str
) -> None:
    while not task.done():
        async with db() as session:
            if await session.scalar(
                text(
                    "SELECT EXISTS ("
                    "  SELECT 1 FROM pg_stat_activity"
                    "  WHERE datname = current_database()"
                    "    AND wait_event_type = 'Lock'"
                    "    AND query LIKE :query_pattern"
                    ")"
                ),
                {"query_pattern": query_pattern},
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
                delete(models.EventDestination).where(models.EventDestination.id == destination_id)
            )

    async def delete_destination_then_read_the_time(
        session: AsyncSession, dialect: SupportedSQLDialect
    ) -> datetime:
        nonlocal deletion
        deletion = asyncio.create_task(delete_destination())
        await _wait_until_waiting_on_a_lock_or_done(
            db, task=deletion, query_pattern="DELETE FROM event_destinations%"
        )
        return await current_database_time(session, dialect)

    monkeypatch.setattr(
        event_bus_module, "current_database_time", delete_destination_then_read_the_time
    )
    async with db() as session:
        await _set_description(session, EventBus(enabled=True), tag=tag, description="live")
    assert deletion is not None
    await deletion
    async with db() as session:
        row = await session.get_one(models.PromptVersionTag, tag.id)
        assert row.description == "live"
        assert await session.get(models.EventDestination, destination_id) is None


async def _set_tag(
    httpx_client: httpx2.AsyncClient, *, api: Literal["rest", "graphql"], prompt_version_id: str
) -> Optional[int]:
    """Point the tag at a version, and return the status code of a REST response."""
    if api == "rest":
        response = await httpx_client.post(
            f"v1/prompt_versions/{prompt_version_id}/tags", json={"name": "production"}
        )
        assert response.is_success, response.text
        return response.status_code
    result = await AsyncGraphQLClient(httpx_client).execute(
        _SET_TAG, {"input": {"promptVersionId": prompt_version_id, "name": "production"}}
    )
    assert not result.errors, result.errors
    return None


@pytest.mark.parametrize("dialect", ["postgresql"], indirect=True)
@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize("second_write_starts_after", ["read", "write"])
@pytest.mark.parametrize("api", ["rest", "graphql"])
@pytest.mark.parametrize(
    "tagged, first_version_index, second_version_index, expected_events",
    [
        pytest.param(False, 0, 1, [("created", 0), ("updated", 1)], id="both-create-the-tag"),
        pytest.param(
            True, 1, 1, [("created", 0), ("updated", 1)], id="both-move-it-to-one-version"
        ),
        pytest.param(
            True, 1, 0, [("created", 0), ("updated", 1), ("updated", 0)], id="second-moves-it-back"
        ),
    ],
)
async def test_a_tag_write_that_waits_on_another_records_the_change_it_makes(
    second_write_starts_after: Literal["read", "write"],
    api: Literal["rest", "graphql"],
    tagged: bool,
    first_version_index: int,
    second_version_index: int,
    expected_events: list[tuple[Literal["created", "updated"], int]],
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    prompt = await _add_prompt(db)
    prompt_version_ids = [
        str(GlobalID("PromptVersion", str(prompt_version.id)))
        for prompt_version in prompt.prompt_versions
    ]
    await _add_destination(db)

    async def set_tag(version_index: int) -> Optional[int]:
        return await _set_tag(
            httpx_client, api=api, prompt_version_id=prompt_version_ids[version_index]
        )

    if tagged:
        await set_tag(0)
    second_write: Optional["asyncio.Task[Optional[int]]"] = None

    async def start_the_second_write() -> None:
        nonlocal second_write
        if second_write is None:
            second_write = asyncio.create_task(set_tag(second_version_index))
            await _wait_until_waiting_on_a_lock_or_done(
                db, task=second_write, query_pattern="%prompt_version_tags%"
            )

    if second_write_starts_after == "read":
        insert_or_lock = prompt_version_tags_module.insert_or_lock_prompt_version_tag

        async def read_the_tag_then_start_the_second_write(
            session: AsyncSession, **kwargs: Any
        ) -> tuple[models.PromptVersionTag, bool]:
            tag_and_created = await insert_or_lock(session, **kwargs)
            await start_the_second_write()
            return tag_and_created

        for module in (prompt_version_tags_module, prompts_router_module):
            monkeypatch.setattr(
                module,
                "insert_or_lock_prompt_version_tag",
                read_the_tag_then_start_the_second_write,
            )
    else:

        async def start_the_second_write_then_read_the_time(
            session: AsyncSession, dialect: SupportedSQLDialect
        ) -> datetime:
            await start_the_second_write()
            return await current_database_time(session, dialect)

        monkeypatch.setattr(
            event_bus_module, "current_database_time", start_the_second_write_then_read_the_time
        )
    first_status_code = await set_tag(first_version_index)
    assert second_write is not None
    second_status_code = await second_write
    async with db() as session:
        events = [
            (payload["action"], prompt_version_ids.index(payload["data"]["prompt_version"]["id"]))
            for payload in await session.scalars(
                select(models.Event.payload).order_by(models.Event.id)
            )
        ]
        final_prompt_version_id = await session.scalar(
            select(models.PromptVersionTag.prompt_version_id).where(
                models.PromptVersionTag.prompt_id == prompt.id
            )
        )
    assert events == expected_events
    assert final_prompt_version_id == prompt.prompt_versions[second_version_index].id
    if api == "rest":
        assert (first_status_code, second_status_code) == (200 if tagged else 201, 200)


_Deletion = Literal["rest_tag", "graphql_tag", "rest_prompt", "graphql_prompt"]


async def _delete(
    httpx_client: httpx2.AsyncClient, *, tag: models.PromptVersionTag, deletion: _Deletion
) -> bool:
    """Delete the tag, or its prompt, and return whether the request found it."""
    prompt_id = str(GlobalID("Prompt", str(tag.prompt_id)))
    if deletion in ("rest_tag", "rest_prompt"):
        prompt_version_id = str(GlobalID("PromptVersion", str(tag.prompt.prompt_versions[0].id)))
        response = await httpx_client.delete(
            f"v1/prompt_versions/{prompt_version_id}/tags/{tag.name.root}"
            if deletion == "rest_tag"
            else f"v1/prompts/{prompt_id}"
        )
        assert response.status_code in (204, 404), response.text
        return response.status_code == 204
    if deletion == "graphql_tag":
        tag_id = str(GlobalID("PromptVersionTag", str(tag.id)))
        mutation, variables = _DELETE_TAG, {"input": {"promptVersionTagId": tag_id}}
    else:
        mutation, variables = _DELETE_PROMPT, {"input": {"promptId": prompt_id}}
    result = await AsyncGraphQLClient(httpx_client).execute(mutation, variables)
    if result.errors:
        (error,) = result.errors
        assert error.message.endswith("not found")
    return not result.errors


def _delete_after_the_next_event_is_begun(
    monkeypatch: pytest.MonkeyPatch,
    *,
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    tag: models.PromptVersionTag,
    deletion: _Deletion,
) -> list["asyncio.Task[bool]"]:
    """Start a delete while the next request records its event, and let that request go on once
    the delete waits on a lock or is done. The returned list gets the delete's task."""
    deletes: list["asyncio.Task[bool]"] = []

    async def start_the_delete_then_read_the_time(
        session: AsyncSession, dialect: SupportedSQLDialect
    ) -> datetime:
        if not deletes:
            deletes.append(asyncio.create_task(_delete(httpx_client, tag=tag, deletion=deletion)))
            await _wait_until_waiting_on_a_lock_or_done(
                db, task=deletes[0], query_pattern="%prompt%"
            )
        return await current_database_time(session, dialect)

    monkeypatch.setattr(
        event_bus_module, "current_database_time", start_the_delete_then_read_the_time
    )
    return deletes


async def _list_recorded_changes(
    db: DbSessionFactory, *, tag: models.PromptVersionTag
) -> list[tuple[str, int]]:
    """Each event's action, and the index of the version it says the tag points at."""
    prompt_version_ids = [
        str(GlobalID("PromptVersion", str(prompt_version.id)))
        for prompt_version in tag.prompt.prompt_versions
    ]
    async with db() as session:
        payloads = (
            await session.scalars(select(models.Event.payload).order_by(models.Event.id))
        ).all()
    return [
        (payload["action"], prompt_version_ids.index(payload["data"]["prompt_version"]["id"]))
        for payload in payloads
    ]


@pytest.mark.parametrize("dialect", ["postgresql"], indirect=True)
@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize("deletion", ["rest_tag", "graphql_tag", "rest_prompt"])
async def test_two_concurrent_deletes_of_a_tag_record_one_event(
    deletion: _Deletion,
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    tag: models.PromptVersionTag,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _add_destination(db)
    second_deletes = _delete_after_the_next_event_is_begun(
        monkeypatch, db=db, httpx_client=httpx_client, tag=tag, deletion=deletion
    )
    first_found_it = await _delete(httpx_client, tag=tag, deletion=deletion)
    (second_delete,) = second_deletes
    second_found_it = await second_delete

    assert await _list_recorded_changes(db, tag=tag) == [("deleted", 0)]
    assert (first_found_it, second_found_it) == (True, False)


@pytest.mark.parametrize("dialect", ["postgresql"], indirect=True)
@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize("deletion", ["rest_tag", "graphql_tag", "rest_prompt", "graphql_prompt"])
async def test_a_delete_that_waits_on_a_move_reports_the_version_the_tag_moved_to(
    deletion: _Deletion,
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    tag: models.PromptVersionTag,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _add_destination(db)
    deletes = _delete_after_the_next_event_is_begun(
        monkeypatch, db=db, httpx_client=httpx_client, tag=tag, deletion=deletion
    )
    result = await AsyncGraphQLClient(httpx_client).execute(
        _SET_TAG, _set_tag_variables(tag, version_index=1)
    )
    assert not result.errors, result.errors
    (delete_after_the_move,) = deletes

    assert await delete_after_the_move
    assert await _list_recorded_changes(db, tag=tag) == [("updated", 1), ("deleted", 1)]


@pytest.mark.parametrize("dialect", ["postgresql"], indirect=True)
@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize("api, expected_status_code", [("rest", 201), ("graphql", None)])
async def test_a_tag_write_that_waits_on_a_delete_of_the_tag_creates_it_again(
    api: Literal["rest", "graphql"],
    expected_status_code: Optional[int],
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    tag: models.PromptVersionTag,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _add_destination(db)
    second_version_id = tag.prompt.prompt_versions[1].id
    write: Optional["asyncio.Task[Optional[int]]"] = None

    async def start_the_write_then_read_the_time(
        session: AsyncSession, dialect: SupportedSQLDialect
    ) -> datetime:
        nonlocal write
        if write is None:
            write = asyncio.create_task(
                _set_tag(
                    httpx_client,
                    api=api,
                    prompt_version_id=str(GlobalID("PromptVersion", str(second_version_id))),
                )
            )
            await _wait_until_waiting_on_a_lock_or_done(
                db, task=write, query_pattern="%prompt_version_tags%"
            )
        return await current_database_time(session, dialect)

    monkeypatch.setattr(
        event_bus_module, "current_database_time", start_the_write_then_read_the_time
    )
    assert await _delete(httpx_client, tag=tag, deletion="rest_tag")
    assert write is not None
    assert await write == expected_status_code

    assert await _list_recorded_changes(db, tag=tag) == [("deleted", 0), ("created", 1)]
    async with db() as session:
        (row,) = await session.scalars(
            select(models.PromptVersionTag).where(
                models.PromptVersionTag.prompt_id == tag.prompt_id
            )
        )
    assert row.prompt_version_id == second_version_id


@pytest.mark.usefixtures("webhooks_enabled")
async def test_deleting_a_prompt_that_no_longer_exists_records_nothing(
    db: DbSessionFactory,
    httpx_client: httpx2.AsyncClient,
    tag: models.PromptVersionTag,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await _add_destination(db)
    record_deleted_tags = prompt_version_tags_module.publish_deleted_prompt_version_tags

    async def record_deleted_tags_then_remove_the_prompt(
        session: AsyncSession, **kwargs: Any
    ) -> None:
        await record_deleted_tags(session, **kwargs)
        await session.execute(delete(models.Prompt).where(models.Prompt.id == tag.prompt_id))

    monkeypatch.setattr(
        prompts_router_module,
        "publish_deleted_prompt_version_tags",
        record_deleted_tags_then_remove_the_prompt,
    )
    assert not await _delete(httpx_client, tag=tag, deletion="rest_prompt")
    assert await _count_rows(db) == (0, 0)
