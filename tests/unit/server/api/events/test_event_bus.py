from datetime import datetime, timedelta, timezone
from secrets import token_hex
from typing import Any, Literal

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import select
from strawberry.relay import GlobalID

from phoenix.db import models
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
from phoenix.server.api.events.event_bus import EventBus
from phoenix.server.api.events.event_types import EventType
from phoenix.server.bearer_auth import create_access_and_refresh_tokens
from phoenix.server.types import ApiKeyAttributes, ApiKeyClaims, DbSessionFactory, UserId
from tests.unit._helpers import (
    _add_webhook,
    _admin_secret_actor,
    _get_delivered_payloads,
    _get_event_bus,
    _get_user,
    _unordered,
)
from tests.unit.graphql import AsyncGraphQLClient

_SET_TAG = """
    mutation($input: SetPromptVersionTagInput!) {
      setPromptVersionTag(input: $input) { promptVersionTag { id } }
    }
"""


@pytest.fixture
async def tag(db: DbSessionFactory) -> models.PromptVersionTag:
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


def _set_tag_variables(tag: models.PromptVersionTag, *, version_index: int) -> dict[str, Any]:
    prompt_version = tag.prompt.prompt_versions[version_index]
    return {
        "input": {
            "promptVersionId": str(GlobalID("PromptVersion", str(prompt_version.id))),
            "name": tag.name.root,
        }
    }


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
    event_bus = _get_event_bus(auth_app)
    webhook = _add_webhook(event_bus)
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

    assert _get_delivered_payloads(event_bus, webhook_id=webhook.id) == _unordered(
        [expected_event(1), expected_event(0)]
    )


@pytest.mark.usefixtures("webhooks_enabled")
async def test_event_has_no_actor_when_authentication_is_disabled(
    app: FastAPI,
    gql_client: AsyncGraphQLClient,
    tag: models.PromptVersionTag,
) -> None:
    event_bus = _get_event_bus(app)
    webhook = _add_webhook(event_bus)
    result = await gql_client.execute(_SET_TAG, _set_tag_variables(tag, version_index=1))
    assert not result.errors
    (payload,) = _get_delivered_payloads(event_bus, webhook_id=webhook.id)
    assert "actor" not in payload


async def _set_description(
    db: DbSessionFactory,
    event_bus: EventBus,
    *,
    tag: models.PromptVersionTag,
    description: str,
    releases_savepoint: bool = False,
) -> None:
    async with db() as session:
        row = await session.get_one(models.PromptVersionTag, tag.id)
        row.description = description
        await event_bus.record(
            session,
            event_type=EventType.PROMPT_VERSION_TAG_UPDATED,
            row=row,
            principal=None,
        )
        if releases_savepoint:
            async with session.begin_nested():
                await session.execute(select(1))
        if description == "rolled back":
            raise RuntimeError(description)


@pytest.mark.parametrize("releases_savepoint", [False, True])
async def test_change_that_rolls_back_makes_no_delivery(
    releases_savepoint: bool,
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    event_bus = EventBus(enabled=True)
    webhook = _add_webhook(event_bus)
    with pytest.raises(RuntimeError, match="rolled back"):
        await _set_description(
            db, event_bus, tag=tag, description="rolled back", releases_savepoint=releases_savepoint
        )
    assert event_bus.list_deliveries(webhook_id=webhook.id) == []
    await _set_description(
        db, event_bus, tag=tag, description="committed", releases_savepoint=releases_savepoint
    )
    descriptions = [
        payload["data"]["prompt_version_tag"]["description"]
        for payload in _get_delivered_payloads(event_bus, webhook_id=webhook.id)
    ]
    assert descriptions == ["committed"]


async def test_only_enabled_webhooks_that_subscribe_to_the_type_get_a_delivery(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    event_bus = EventBus(enabled=True)
    subscribed = _add_webhook(event_bus, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED])
    turned_off = _add_webhook(event_bus, event_types=[EventType.PROMPT_VERSION_TAG_UPDATED])
    event_bus.disable_webhook(webhook_id=turned_off.id, reason="The endpoint returned 410 Gone.")
    other_type = _add_webhook(event_bus, event_types=[EventType.PROMPT_VERSION_TAG_CREATED])
    await _set_description(db, event_bus, tag=tag, description="committed")
    assert len(event_bus.list_deliveries(webhook_id=subscribed.id)) == 1
    assert event_bus.list_deliveries(webhook_id=turned_off.id) == []
    assert event_bus.list_deliveries(webhook_id=other_type.id) == []


async def test_nothing_is_recorded_while_webhooks_are_not_enabled(
    db: DbSessionFactory,
    tag: models.PromptVersionTag,
) -> None:
    event_bus = EventBus(enabled=False)
    webhook = _add_webhook(event_bus)
    await _set_description(db, event_bus, tag=tag, description="committed")
    assert event_bus.list_deliveries(webhook_id=webhook.id) == []
