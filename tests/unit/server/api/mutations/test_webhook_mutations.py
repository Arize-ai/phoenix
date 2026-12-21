from datetime import datetime, timezone
from typing import Any

import httpx2
import pytest
from fastapi import FastAPI
from strawberry.relay import GlobalID

from phoenix.server.api.auth import (
    IsAdminIfAuthEnabled,
    IsNotReadOnly,
    IsNotViewer,
    IsWebhooksEnabled,
)
from phoenix.server.api.mutations import Mutation
from phoenix.server.types import ApiKeyAttributes, ApiKeyClaims, DbSessionFactory, UserId
from tests.unit._helpers import _get_user
from tests.unit.graphql import AsyncGraphQLClient

_WEBHOOK_FIELDS = """
    id name description url eventTypes enabled disabledReason disabledAt createdAt updatedAt
"""
_CREATE_WEBHOOK = f"""
    mutation($input: CreateWebhookInput!) {{
      createWebhook(input: $input) {{ secret webhook {{ {_WEBHOOK_FIELDS} }} }}
    }}
"""
_PATCH_WEBHOOK = f"""
    mutation($input: PatchWebhookInput!) {{
      patchWebhook(input: $input) {{ webhook {{ {_WEBHOOK_FIELDS} }} }}
    }}
"""
_DELETE_WEBHOOK = """
    mutation($input: DeleteWebhookInput!) { deleteWebhook(input: $input) { webhookId } }
"""
_SEND_TEST_EVENT = """
    mutation($input: SendWebhookTestEventInput!) {
      sendWebhookTestEvent(input: $input) { delivery { eventType payload status } }
    }
"""
_LIST_WEBHOOKS = f"query {{ webhooks {{ {_WEBHOOK_FIELDS} }} }}"
_READ_WEBHOOK = f"query($id: ID!) {{ webhook(id: $id) {{ {_WEBHOOK_FIELDS} }} }}"


def _create_webhook_variables(*, url: str = "https://receiver.example.com/webhooks") -> Any:
    return {
        "input": {
            "name": "receiver",
            "url": url,
            "eventTypes": ["prompt_version_tag.created", "prompt_version_tag.updated"],
        }
    }


async def _execute(
    gql_client: AsyncGraphQLClient, query: str, variables: Any = None
) -> dict[str, Any]:
    result = await gql_client.execute(query, variables)
    assert result.data and not result.errors, result.errors
    data: dict[str, Any] = result.data
    return data


@pytest.mark.usefixtures("webhooks_enabled")
async def test_admin_creates_reads_updates_and_deletes_a_webhook(
    auth_app: FastAPI, admin_secret_client: httpx2.AsyncClient
) -> None:
    gql_client = AsyncGraphQLClient(admin_secret_client)
    created = (await _execute(gql_client, _CREATE_WEBHOOK, _create_webhook_variables()))[
        "createWebhook"
    ]
    assert created["secret"].startswith("whsec_")
    webhook_type = await _execute(gql_client, '{ __type(name: "Webhook") { fields { name } } }')
    assert "secret" not in {field["name"] for field in webhook_type["__type"]["fields"]}
    webhook = created["webhook"]
    assert webhook["url"] == "https://receiver.example.com/webhooks"
    assert webhook["eventTypes"] == ["prompt_version_tag.created", "prompt_version_tag.updated"]
    assert webhook["enabled"] is True
    assert (await _execute(gql_client, _LIST_WEBHOOKS))["webhooks"] == [webhook]
    assert (await _execute(gql_client, _READ_WEBHOOK, {"id": webhook["id"]}))["webhook"] == webhook

    turned_off = (
        await _execute(
            gql_client,
            _PATCH_WEBHOOK,
            {
                "input": {
                    "webhookId": webhook["id"],
                    "name": "renamed",
                    "description": "Deploys tagged prompts",
                    "url": "https://other.example.com/hooks",
                    "eventTypes": ["prompt_version_tag.deleted"],
                    "enabled": False,
                }
            },
        )
    )["patchWebhook"]["webhook"]
    assert turned_off["name"] == "renamed"
    assert turned_off["description"] == "Deploys tagged prompts"
    assert turned_off["url"] == "https://other.example.com/hooks"
    assert turned_off["eventTypes"] == ["prompt_version_tag.deleted"]
    assert turned_off["enabled"] is False
    assert turned_off["disabledAt"] is not None
    turned_on = (
        await _execute(
            gql_client, _PATCH_WEBHOOK, {"input": {"webhookId": webhook["id"], "enabled": True}}
        )
    )["patchWebhook"]["webhook"]
    assert turned_on["enabled"] is True
    assert turned_on["disabledAt"] is None
    assert turned_on["name"] == "renamed"

    deleted = await _execute(gql_client, _DELETE_WEBHOOK, {"input": {"webhookId": webhook["id"]}})
    assert deleted["deleteWebhook"]["webhookId"] == webhook["id"]
    assert (await _execute(gql_client, _LIST_WEBHOOKS))["webhooks"] == []
    result = await gql_client.execute(_READ_WEBHOOK, {"id": webhook["id"]})
    assert result.errors and result.errors[0].message == f"Webhook not found: {webhook['id']}"


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "url",
    [
        "http://receiver.example.com/webhooks",
        "https://user:password@receiver.example.com/webhooks",
        "receiver.example.com/webhooks",
        "https:///webhooks",
    ],
)
async def test_endpoint_url_must_be_https_and_well_formed(
    url: str, auth_app: FastAPI, admin_secret_client: httpx2.AsyncClient
) -> None:
    gql_client = AsyncGraphQLClient(admin_secret_client)
    result = await gql_client.execute(_CREATE_WEBHOOK, _create_webhook_variables(url=url))
    assert result.errors and result.errors[0].message.startswith("Enter an HTTPS URL")
    webhook_id = (await _execute(gql_client, _CREATE_WEBHOOK, _create_webhook_variables()))[
        "createWebhook"
    ]["webhook"]["id"]
    result = await gql_client.execute(
        _PATCH_WEBHOOK, {"input": {"webhookId": webhook_id, "url": url}}
    )
    assert result.errors and result.errors[0].message.startswith("Enter an HTTPS URL")


@pytest.mark.usefixtures("webhooks_enabled")
async def test_non_admin_cannot_create_read_or_test_a_webhook(
    db: DbSessionFactory, auth_app: FastAPI, admin_secret_client: httpx2.AsyncClient
) -> None:
    admin_client = AsyncGraphQLClient(admin_secret_client)
    webhook_id = (await _execute(admin_client, _CREATE_WEBHOOK, _create_webhook_variables()))[
        "createWebhook"
    ]["webhook"]["id"]
    user = await _get_user(db, role="MEMBER")
    token, _ = await auth_app.state.get_token_store().create_api_key(
        ApiKeyClaims(
            subject=UserId(user.id),
            issued_at=datetime.now(timezone.utc),
            attributes=ApiKeyAttributes(user_role="MEMBER", name="member"),
        )
    )
    admin_secret_client.headers["Authorization"] = f"Bearer {token}"
    member_client = AsyncGraphQLClient(admin_secret_client)
    for query, variables in [
        (_CREATE_WEBHOOK, _create_webhook_variables()),
        (_LIST_WEBHOOKS, None),
        (_READ_WEBHOOK, {"id": webhook_id}),
        (_SEND_TEST_EVENT, {"input": {"webhookId": webhook_id}}),
    ]:
        result = await member_client.execute(query, variables)
        assert result.errors and result.errors[0].message == "Only admin can perform this action"


async def test_webhook_api_refuses_while_webhooks_are_not_enabled(
    gql_client: AsyncGraphQLClient,
) -> None:
    webhook_id = str(GlobalID("Webhook", "1"))
    for query, variables in [
        (_CREATE_WEBHOOK, _create_webhook_variables()),
        (_LIST_WEBHOOKS, None),
        (_READ_WEBHOOK, {"id": webhook_id}),
        (_PATCH_WEBHOOK, {"input": {"webhookId": webhook_id, "enabled": False}}),
        (_DELETE_WEBHOOK, {"input": {"webhookId": webhook_id}}),
        (_SEND_TEST_EVENT, {"input": {"webhookId": webhook_id}}),
    ]:
        result = await gql_client.execute(query, variables)
        assert result.errors and result.errors[0].message == (
            "Webhooks are not enabled on this server"
        )


async def test_sending_a_test_event_is_a_mutation_not_a_query(
    gql_client: AsyncGraphQLClient,
) -> None:
    """Security regression: sending a test event dials out to a URL an admin chose, so it
    must be a mutation, which only a writer who may manage webhooks can run."""
    result = await gql_client.execute(
        """
          query SchemaShape {
            queryType: __type(name: "Query") { fields { name } }
            mutationType: __type(name: "Mutation") { fields { name } }
          }
        """
    )
    assert result.data is not None
    assert "sendWebhookTestEvent" not in {f["name"] for f in result.data["queryType"]["fields"]}
    assert "sendWebhookTestEvent" in {f["name"] for f in result.data["mutationType"]["fields"]}
    definition = getattr(Mutation, "__strawberry_definition__")
    field = next(f for f in definition.fields if f.python_name == "send_webhook_test_event")
    assert {IsNotReadOnly, IsNotViewer, IsAdminIfAuthEnabled, IsWebhooksEnabled} <= set(
        field.permission_classes
    )
