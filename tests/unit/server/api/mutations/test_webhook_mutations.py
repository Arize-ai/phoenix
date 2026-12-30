import json
import re
import socket
from base64 import b64decode
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from functools import partial
from typing import Any, Optional
from uuid import uuid4

import httpx2
import pytest
from fastapi import FastAPI
from sqlalchemy import event, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID

from phoenix.config import ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS
from phoenix.db import models
from phoenix.db.helpers import SupportedSQLDialect
from phoenix.server.api.auth import (
    MSG_ADMIN_ONLY,
    IsAdminIfAuthEnabled,
    IsLocked,
    IsNotReadOnly,
    IsNotViewer,
    IsWebhooksEnabled,
)
from phoenix.server.api.mutations import Mutation, webhook_mutations
from phoenix.server.deliveries.senders.webhook import WebhookSender
from phoenix.server.deliveries.signing import sign_webhook
from phoenix.server.deliveries.url_guard import check_url
from phoenix.server.deliveries.worker import DeliveryWorker
from phoenix.server.encryption import EncryptionService
from phoenix.server.types import ApiKeyAttributes, ApiKeyClaims, DbSessionFactory, UserId
from tests.unit._helpers import _add_tag, _admin_secret_actor, _get_user
from tests.unit.graphql import AsyncGraphQLClient

_PUBLIC_ADDRESS = "93.184.215.14"
_RECEIVER_URL = "https://receiver.example.com/webhooks"
_SEND_TIME = datetime(2100, 1, 1, tzinfo=timezone.utc)
_WEBHOOKS_NOT_ENABLED = "Webhooks are not enabled on this server"
_VIEWERS_CANNOT = "Viewers cannot perform this action"

_WEBHOOK_FIELDS = "id name url enabled eventTypes createdAt updatedAt"
_ATTEMPT_FIELDS = "id startedAt durationMs statusCode errorType"
_DELIVERY_FIELDS = f"""
    id eventId eventType status numAttempts nextAttemptAt createdAt payload
    attempts {{ {_ATTEMPT_FIELDS} }}
"""
_CREATE = f"""
    mutation($input: CreateWebhookInput!) {{
      createWebhook(input: $input) {{ signingSecret webhook {{ {_WEBHOOK_FIELDS} }} }}
    }}
"""
_PATCH = f"""
    mutation($input: PatchWebhookInput!) {{
      patchWebhook(input: $input) {{ webhook {{ {_WEBHOOK_FIELDS} }} }}
    }}
"""
_DELETE = "mutation($input: DeleteWebhookInput!) { deleteWebhook(input: $input) { id } }"
_SEND_TEST_EVENT = f"""
    mutation($input: SendWebhookTestEventInput!) {{
      sendWebhookTestEvent(input: $input) {{ delivery {{ {_DELIVERY_FIELDS} }} }}
    }}
"""
_LIST = f"query {{ webhooks {{ {_WEBHOOK_FIELDS} }} }}"
_LIST_WITH_DELIVERIES = f"""
    query {{
      webhooks {{
        {_WEBHOOK_FIELDS} deliveries(first: 10) {{ edges {{ node {{ {_DELIVERY_FIELDS} }} }} }}
      }}
    }}
"""
_EVENT_TYPES = "query { webhookEventTypes }"
_NODE = f"""
    query($id: ID!) {{
      node(id: $id) {{
        __typename
        ... on Webhook {{ {_WEBHOOK_FIELDS} }}
        ... on WebhookDelivery {{ {_DELIVERY_FIELDS} }}
        ... on WebhookDeliveryAttempt {{ {_ATTEMPT_FIELDS} }}
      }}
    }}
"""
_DELIVERIES = f"""
    query($id: ID!, $first: Int!, $after: String) {{
      node(id: $id) {{
        ... on Webhook {{
          deliveries(first: $first, after: $after) {{
            edges {{ node {{ {_DELIVERY_FIELDS} }} }}
            pageInfo {{ hasNextPage endCursor }}
          }}
        }}
      }}
    }}
"""
_SET_TAG = """
    mutation($input: SetPromptVersionTagInput!) {
      setPromptVersionTag(input: $input) { promptVersionTag { id } }
    }
"""


class _FakeDns:
    def __init__(self) -> None:
        self.addresses_by_host: dict[str, list[str]] = {
            "receiver.example.com": [_PUBLIC_ADDRESS],
            "other.example.com": [_PUBLIC_ADDRESS],
        }

    async def __call__(self, *, host: str, port: int) -> Sequence[str]:
        if host not in self.addresses_by_host:
            raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")
        return self.addresses_by_host[host]


@pytest.fixture(autouse=True)
def dns(monkeypatch: pytest.MonkeyPatch) -> _FakeDns:
    """Answers the URL check of every mutation, so no test resolves a real host name."""
    fake_dns = _FakeDns()
    monkeypatch.setattr(webhook_mutations, "check_url", partial(check_url, resolve_host=fake_dns))
    return fake_dns


@pytest.fixture
def allowed_receiver_host(monkeypatch: pytest.MonkeyPatch, dns: _FakeDns) -> None:
    """Lists a host on a private address in PHOENIX_WEBHOOKS_ALLOWED_HOSTS of an app built after
    it, so request it with `usefixtures`."""
    monkeypatch.setenv(ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS, "receiver.internal")
    dns.addresses_by_host["receiver.internal"] = ["10.0.0.5"]


async def _execute(
    gql_client: AsyncGraphQLClient, query: str, variables: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    result = await gql_client.execute(query, variables)
    assert result.data and not result.errors, result.errors
    data: dict[str, Any] = result.data
    return data


async def _refused_message(
    gql_client: AsyncGraphQLClient, query: str, variables: Optional[dict[str, Any]] = None
) -> str:
    result = await gql_client.execute(query, variables)
    assert result.errors, result.data
    return result.errors[0].message


def _create_variables(
    *,
    name: str = "receiver",
    url: str = _RECEIVER_URL,
    event_types: Sequence[str] = ("prompt_version_tag.created", "prompt_version_tag.updated"),
) -> dict[str, Any]:
    return {"input": {"name": name, "url": url, "eventTypes": list(event_types)}}


async def _create_webhook(gql_client: AsyncGraphQLClient, **kwargs: Any) -> dict[str, Any]:
    """The payload of `createWebhook`."""
    data = await _execute(gql_client, _CREATE, _create_variables(**kwargs))
    payload: dict[str, Any] = data["createWebhook"]
    return payload


async def _patch_webhook(gql_client: AsyncGraphQLClient, **input: Any) -> dict[str, Any]:
    webhook: dict[str, Any] = (await _execute(gql_client, _PATCH, {"input": input}))[
        "patchWebhook"
    ]["webhook"]
    return webhook


async def _send_test_event(gql_client: AsyncGraphQLClient, webhook_id: str) -> dict[str, Any]:
    delivery: dict[str, Any] = (
        await _execute(gql_client, _SEND_TEST_EVENT, {"input": {"id": webhook_id}})
    )["sendWebhookTestEvent"]["delivery"]
    return delivery


def _row_id(global_id: str) -> int:
    return int(GlobalID.from_id(global_id).node_id)


async def _add_delivery(
    db: DbSessionFactory, *, webhook_id: str, status: models.DeliveryStatus, num_attempts: int = 0
) -> int:
    async with db() as session:
        event_row = models.Event(
            event_type="prompt_version_tag.updated", payload={"id": str(uuid4())}
        )
        session.add(event_row)
        await session.flush()
        delivery = models.Delivery(
            event_id=event_row.id,
            destination_id=_row_id(webhook_id),
            status=status,
            num_attempts=num_attempts,
        )
        session.add(delivery)
        await session.flush()
        session.add_all(
            models.DeliveryAttempt(
                delivery_id=delivery.id,
                started_at=datetime(2026, 12, 23, tzinfo=timezone.utc),
                duration_ms=12,
                status_code=500 + attempt_index,
                error_type="http_error",
            )
            for attempt_index in range(num_attempts)
        )
    return delivery.id


async def _list_delivery_statuses(db: DbSessionFactory, *, webhook_id: str) -> list[str]:
    async with db() as session:
        return sorted(
            await session.scalars(
                select(models.Delivery.status).where(
                    models.Delivery.destination_id == _row_id(webhook_id)
                )
            )
        )


async def _count_rows(db: DbSessionFactory, table: type[models.Base]) -> int:
    async with db() as session:
        num_rows = await session.scalar(select(func.count()).select_from(table))
    assert num_rows is not None
    return num_rows


async def _send_due_deliveries(
    db: DbSessionFactory,
    *,
    decrypt: Callable[[bytes], bytes],
    dns: _FakeDns,
    status_code: int,
) -> list[httpx2.Request]:
    """Runs one pass of the worker against a receiver that answers with the status code, and
    returns the requests the receiver got."""
    requests: list[httpx2.Request] = []

    def receive(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(status_code)

    async def get_send_time(session: AsyncSession, dialect: SupportedSQLDialect) -> datetime:
        return _SEND_TIME

    worker = DeliveryWorker(
        db,
        decrypt=decrypt,
        sender=WebhookSender(
            allowed_hosts=(), transport=httpx2.MockTransport(receive), resolve_host=dns
        ),
        database_time=get_send_time,
    )
    for task in await worker.claim_due_deliveries():
        await task
    return requests


@pytest.mark.usefixtures("webhooks_enabled")
async def test_admin_creates_reads_patches_and_deletes_a_webhook(
    db: DbSessionFactory, admin_secret_client: httpx2.AsyncClient
) -> None:
    gql_client = AsyncGraphQLClient(admin_secret_client)
    created = await _create_webhook(
        gql_client,
        event_types=[
            "prompt_version_tag.updated",
            "prompt_version_tag.created",
            "prompt_version_tag.updated",
        ],
    )
    signing_secret = created["signingSecret"]
    assert signing_secret.startswith("whsec_")
    assert len(b64decode(signing_secret.removeprefix("whsec_"))) == 32
    webhook = created["webhook"]
    assert webhook["name"] == "receiver"
    assert webhook["url"] == _RECEIVER_URL
    assert webhook["enabled"] is True
    assert webhook["eventTypes"] == ["prompt_version_tag.updated", "prompt_version_tag.created"]

    listed = await _execute(gql_client, _LIST)
    assert listed == {"webhooks": [webhook]}
    read = await _execute(gql_client, _NODE, {"id": webhook["id"]})
    assert read == {"node": {"__typename": "Webhook", **webhook}}

    async with db() as session:
        await session.execute(
            update(models.EventDestination).values(
                updated_at=datetime(2020, 1, 1, tzinfo=timezone.utc)
            )
        )
    retyped = await _patch_webhook(
        gql_client, id=webhook["id"], eventTypes=["prompt_version_tag.deleted"]
    )
    assert datetime.fromisoformat(retyped["updatedAt"]).year > 2020
    assert retyped == {
        **webhook,
        "eventTypes": ["prompt_version_tag.deleted"],
        "updatedAt": retyped["updatedAt"],
    }
    renamed = await _patch_webhook(
        gql_client, id=webhook["id"], name="renamed", url="https://other.example.com/hooks"
    )
    assert renamed == {
        **retyped,
        "name": "renamed",
        "url": "https://other.example.com/hooks",
        "updatedAt": renamed["updatedAt"],
    }

    await _add_delivery(db, webhook_id=webhook["id"], status="failed", num_attempts=1)
    deleted = await _execute(gql_client, _DELETE, {"input": {"id": webhook["id"]}})
    assert deleted == {"deleteWebhook": {"id": webhook["id"]}}
    assert await _execute(gql_client, _LIST) == {"webhooks": []}
    for table in (models.DestinationEventType, models.Delivery, models.DeliveryAttempt):
        assert await _count_rows(db, table) == 0
    for query, variables in [
        (_NODE, {"id": webhook["id"]}),
        (_PATCH, {"input": {"id": webhook["id"], "url": _RECEIVER_URL}}),
        (_PATCH, {"input": {"id": webhook["id"], "enabled": False}}),
        (_DELETE, {"input": {"id": webhook["id"]}}),
        (_SEND_TEST_EVENT, {"input": {"id": webhook["id"]}}),
    ]:
        assert await _refused_message(gql_client, query, variables) == (
            f"Unknown webhook: {webhook['id']}"
        )


@pytest.mark.usefixtures("webhooks_enabled")
async def test_moving_a_tag_sends_a_request_signed_with_the_returned_secret(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient, dns: _FakeDns
) -> None:
    created = await _create_webhook(gql_client, event_types=["prompt_version_tag.updated"])
    async with db() as session:
        encrypted_secret = await session.scalar(select(models.EventDestination.secret))
    assert encrypted_secret is not None
    decrypt = EncryptionService().decrypt
    assert decrypt(encrypted_secret).decode() == created["signingSecret"]
    tag = await _add_tag(db)
    prompt_version_id = str(GlobalID("PromptVersion", str(tag.prompt.prompt_versions[1].id)))
    await _execute(
        gql_client,
        _SET_TAG,
        {"input": {"promptVersionId": prompt_version_id, "name": tag.name.root}},
    )

    (request,) = await _send_due_deliveries(db, decrypt=decrypt, dns=dns, status_code=200)

    payload = json.loads(request.content)
    assert payload["type"] == "prompt_version_tag.updated"
    assert payload["data"]["prompt_version"]["id"] == prompt_version_id
    assert request.headers["webhook-signature"] == sign_webhook(
        secret=created["signingSecret"],
        event_id=payload["id"],
        timestamp=request.headers["webhook-timestamp"],
        body=request.content,
    )
    page = await _execute(gql_client, _DELIVERIES, {"id": created["webhook"]["id"], "first": 10})
    (edge,) = page["node"]["deliveries"]["edges"]
    delivery = edge["node"]
    assert delivery["eventId"] == request.headers["webhook-id"] == payload["id"]
    assert delivery["eventType"] == "prompt_version_tag.updated"
    assert delivery["payload"] == payload
    assert delivery["status"] == "DELIVERED"
    assert delivery["numAttempts"] == 1
    assert delivery["nextAttemptAt"] is None
    (attempt,) = delivery["attempts"]
    assert datetime.fromisoformat(attempt["startedAt"]) == _SEND_TIME
    assert attempt["statusCode"] == 200
    assert attempt["errorType"] is None
    assert await _execute(gql_client, _NODE, {"id": delivery["id"]}) == {
        "node": {"__typename": "WebhookDelivery", **delivery}
    }
    assert await _execute(gql_client, _NODE, {"id": attempt["id"]}) == {
        "node": {"__typename": "WebhookDeliveryAttempt", **attempt}
    }


@pytest.mark.usefixtures("webhooks_enabled")
async def test_deliveries_are_listed_newest_first_with_their_attempts(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    webhook_id, other_webhook_id = [
        (await _create_webhook(gql_client, name=name))["webhook"]["id"]
        for name in ("receiver", "other")
    ]
    delivery_ids = [
        await _add_delivery(db, webhook_id=webhook_id, status="failed", num_attempts=num_attempts)
        for num_attempts in (0, 1, 2)
    ]
    await _add_delivery(db, webhook_id=other_webhook_id, status="failed", num_attempts=1)

    first_page = (await _execute(gql_client, _DELIVERIES, {"id": webhook_id, "first": 2}))["node"][
        "deliveries"
    ]
    assert [_row_id(edge["node"]["id"]) for edge in first_page["edges"]] == delivery_ids[:0:-1]
    assert [
        [attempt["statusCode"] for attempt in edge["node"]["attempts"]]
        for edge in first_page["edges"]
    ] == [[500, 501], [500]]
    assert first_page["pageInfo"]["hasNextPage"] is True
    second_page = (
        await _execute(
            gql_client,
            _DELIVERIES,
            {"id": webhook_id, "first": 2, "after": first_page["pageInfo"]["endCursor"]},
        )
    )["node"]["deliveries"]
    assert [_row_id(edge["node"]["id"]) for edge in second_page["edges"]] == delivery_ids[:1]
    assert second_page["edges"][0]["node"]["attempts"] == []
    assert second_page["pageInfo"]["hasNextPage"] is False


@pytest.mark.usefixtures("webhooks_enabled")
async def test_listing_more_webhooks_and_deliveries_runs_no_more_queries(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    statements: list[str] = []

    def record_statement(
        connection: object,
        cursor: object,
        statement: str,
        parameters: object,
        context: object,
        executemany: bool,
    ) -> None:
        if re.search(
            r"FROM \(?(SELECT|event_destinations|destination_event_types|events|deliver)", statement
        ):
            statements.append(statement)

    async def count_queries() -> int:
        statements.clear()
        event.listen(Engine, "before_cursor_execute", record_statement)
        try:
            await _execute(gql_client, _LIST_WITH_DELIVERIES)
        finally:
            event.remove(Engine, "before_cursor_execute", record_statement)
        return len(statements)

    async def add_webhook(*, num_deliveries: int) -> None:
        webhook_id = (await _create_webhook(gql_client, name=str(uuid4())))["webhook"]["id"]
        for _ in range(num_deliveries):
            await _add_delivery(db, webhook_id=webhook_id, status="failed", num_attempts=2)

    await add_webhook(num_deliveries=1)
    num_queries = await count_queries()
    for _ in range(2):
        await add_webhook(num_deliveries=3)

    assert num_queries == 5
    assert await count_queries() == num_queries, statements


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize("enabled", [pytest.param(False, id="off"), pytest.param(True, id="on")])
async def test_turning_a_webhook_off_or_on_deletes_its_pending_deliveries(
    enabled: bool, db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    turned_id, other_id = [
        (await _create_webhook(gql_client, name=name))["webhook"]["id"]
        for name in ("turned", "other")
    ]
    async with db() as session:
        await session.execute(update(models.EventDestination).values(enabled=not enabled))
    statuses: tuple[models.DeliveryStatus, ...] = ("delivered", "failed", "pending")
    for webhook_id in (turned_id, other_id):
        for status in statuses:
            await _add_delivery(db, webhook_id=webhook_id, status=status)

    unchanged = await _patch_webhook(gql_client, id=turned_id, enabled=not enabled)
    assert unchanged["enabled"] is not enabled
    assert await _list_delivery_statuses(db, webhook_id=turned_id) == list(statuses)

    turned = await _patch_webhook(gql_client, id=turned_id, enabled=enabled)
    assert turned["enabled"] is enabled
    assert await _list_delivery_statuses(db, webhook_id=turned_id) == ["delivered", "failed"]
    assert await _list_delivery_statuses(db, webhook_id=other_id) == list(statuses)


@pytest.mark.usefixtures("webhooks_enabled")
async def test_test_event_is_sent_once_to_its_webhook_only(
    db: DbSessionFactory, auth_app: FastAPI, admin_secret_client: httpx2.AsyncClient, dns: _FakeDns
) -> None:
    gql_client = AsyncGraphQLClient(admin_secret_client)
    webhook_id = (await _create_webhook(gql_client))["webhook"]["id"]
    await _create_webhook(gql_client, name="other", url="https://other.example.com/webhooks")

    delivery = await _send_test_event(gql_client, webhook_id)

    assert delivery["eventType"] == "webhook.test"
    assert delivery["status"] == "PENDING"
    assert delivery["numAttempts"] == 0
    assert delivery["nextAttemptAt"] is not None
    assert delivery["attempts"] == []
    timestamp = delivery["payload"]["timestamp"]
    assert delivery["payload"] == {
        "id": delivery["eventId"],
        "type": "webhook.test",
        "resource_type": "webhook",
        "action": "test",
        "timestamp": timestamp,
        "actor": _admin_secret_actor(),
        "data": {},
    }
    (request,) = await _send_due_deliveries(
        db, decrypt=auth_app.state.decrypt, dns=dns, status_code=503
    )
    assert request.headers["host"] == "receiver.example.com"
    assert json.loads(request.content) == delivery["payload"]
    sent = (await _execute(gql_client, _NODE, {"id": delivery["id"]}))["node"]
    assert (sent["status"], sent["numAttempts"], sent["nextAttemptAt"]) == ("FAILED", 1, None)
    assert [(attempt["statusCode"], attempt["errorType"]) for attempt in sent["attempts"]] == [
        (503, "HTTP_ERROR")
    ]


@pytest.mark.usefixtures("webhooks_enabled")
async def test_test_event_is_refused_for_a_webhook_that_is_turned_off(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    webhook_id = (await _create_webhook(gql_client))["webhook"]["id"]
    await _patch_webhook(gql_client, id=webhook_id, enabled=False)
    assert await _refused_message(gql_client, _SEND_TEST_EVENT, {"input": {"id": webhook_id}}) == (
        "The webhook is turned off. Turn it on to send a test event."
    )
    assert await _count_rows(db, models.Event) == 0


async def test_operations_that_send_to_or_check_a_url_are_admin_only_mutations(
    gql_client: AsyncGraphQLClient,
) -> None:
    """Security regression: Phoenix resolves or sends to the URL of these operations, so they
    must not be reachable as query fields or without their permission classes."""
    schema = await _execute(
        gql_client,
        """
          query {
            queryType: __type(name: "Query") { fields { name } }
            mutationType: __type(name: "Mutation") { fields { name } }
          }
        """,
    )
    query_fields = {field["name"] for field in schema["queryType"]["fields"]}
    mutation_fields = {field["name"] for field in schema["mutationType"]["fields"]}
    operations = {"createWebhook", "patchWebhook", "deleteWebhook", "sendWebhookTestEvent"}
    assert operations <= mutation_fields
    assert not operations & query_fields

    definition = getattr(Mutation, "__strawberry_definition__")
    permission_classes = {
        field.python_name: set(field.permission_classes)
        for field in definition.fields
        if "webhook" in field.python_name
    }
    expected_permission_classes = {
        IsNotReadOnly,
        IsNotViewer,
        IsAdminIfAuthEnabled,
        IsLocked,
        IsWebhooksEnabled,
    }
    assert permission_classes == {
        "create_webhook": expected_permission_classes,
        "patch_webhook": expected_permission_classes,
        "delete_webhook": expected_permission_classes,
        "send_webhook_test_event": expected_permission_classes,
    }


async def test_only_the_create_payload_has_the_signing_secret(
    gql_client: AsyncGraphQLClient,
) -> None:
    schema = await _execute(gql_client, "query { __schema { types { name fields { name } } } }")
    field_names_by_type = {
        type_["name"]: {field["name"] for field in type_["fields"] or ()}
        for type_ in schema["__schema"]["types"]
    }
    assert [
        type_name
        for type_name, field_names in field_names_by_type.items()
        if "signingSecret" in field_names
    ] == ["CreateWebhookMutationPayload"]
    assert field_names_by_type["Webhook"] == {
        "id",
        "name",
        "url",
        "enabled",
        "eventTypes",
        "createdAt",
        "updatedAt",
        "deliveries",
    }


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "role, write_message", [("MEMBER", MSG_ADMIN_ONLY), ("VIEWER", _VIEWERS_CANNOT)]
)
async def test_member_or_viewer_is_refused_on_every_webhook_operation(
    role: models.UserRoleName,
    write_message: str,
    db: DbSessionFactory,
    auth_app: FastAPI,
    admin_secret_client: httpx2.AsyncClient,
) -> None:
    webhook = (await _create_webhook(AsyncGraphQLClient(admin_secret_client)))["webhook"]
    delivery_row_id = await _add_delivery(
        db, webhook_id=webhook["id"], status="failed", num_attempts=1
    )
    async with db() as session:
        attempt_row_id = await session.scalar(select(models.DeliveryAttempt.id))
    user = await _get_user(db, role=role)
    token, _ = await auth_app.state.get_token_store().create_api_key(
        ApiKeyClaims(
            subject=UserId(user.id),
            issued_at=datetime.now(timezone.utc),
            attributes=ApiKeyAttributes(user_role=role, name="ci"),
        )
    )
    admin_secret_client.headers["Authorization"] = f"Bearer {token}"
    user_client = AsyncGraphQLClient(admin_secret_client)
    for query, variables, message in [
        (_CREATE, _create_variables(name="other"), write_message),
        (_PATCH, {"input": {"id": webhook["id"], "enabled": False}}, write_message),
        (_DELETE, {"input": {"id": webhook["id"]}}, write_message),
        (_SEND_TEST_EVENT, {"input": {"id": webhook["id"]}}, write_message),
        (_LIST, None, MSG_ADMIN_ONLY),
        (_EVENT_TYPES, None, MSG_ADMIN_ONLY),
        (_NODE, {"id": webhook["id"]}, MSG_ADMIN_ONLY),
        (_NODE, {"id": str(GlobalID("WebhookDelivery", str(delivery_row_id)))}, MSG_ADMIN_ONLY),
        (
            _NODE,
            {"id": str(GlobalID("WebhookDeliveryAttempt", str(attempt_row_id)))},
            MSG_ADMIN_ONLY,
        ),
    ]:
        assert await _refused_message(user_client, query, variables) == message
    async with db() as session:
        assert list(await session.scalars(select(models.EventDestination.enabled))) == [True]
    assert await _count_rows(db, models.Delivery) == 1


async def test_every_webhook_operation_is_refused_while_webhooks_are_not_enabled(
    gql_client: AsyncGraphQLClient,
) -> None:
    webhook_id = str(GlobalID("Webhook", "1"))
    for query, variables in [
        (_CREATE, _create_variables()),
        (_PATCH, {"input": {"id": webhook_id, "enabled": False}}),
        (_DELETE, {"input": {"id": webhook_id}}),
        (_SEND_TEST_EVENT, {"input": {"id": webhook_id}}),
        (_LIST, None),
        (_EVENT_TYPES, None),
        (_NODE, {"id": webhook_id}),
        (_NODE, {"id": str(GlobalID("WebhookDelivery", "1"))}),
        (_NODE, {"id": str(GlobalID("WebhookDeliveryAttempt", "1"))}),
    ]:
        assert await _refused_message(gql_client, query, variables) == _WEBHOOKS_NOT_ENABLED


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "url, addresses, message",
    [
        pytest.param(
            "http://receiver.example.com/webhooks",
            [_PUBLIC_ADDRESS],
            "The URL must start with https://.",
            id="not-https",
        ),
        pytest.param(
            "https://user:password@receiver.example.com/webhooks",
            [_PUBLIC_ADDRESS],
            "The URL must not include a username or password.",
            id="credentials",
        ),
        pytest.param(
            "https://private.example.com/webhooks",
            ["10.0.0.7"],
            "The URL's host resolves to a private or reserved address.",
            id="private-address",
        ),
        pytest.param(
            "https://metadata.example.com/latest",
            ["169.254.169.254"],
            "The URL's host resolves to a link-local or cloud metadata address. These addresses "
            "are never allowed.",
            id="metadata-address",
        ),
        pytest.param(
            "https://missing.example.com/webhooks",
            None,
            "The URL's host cannot be found.",
            id="does-not-resolve",
        ),
    ],
)
async def test_url_that_webhooks_may_not_send_to_is_refused(
    url: str,
    addresses: Optional[list[str]],
    message: str,
    gql_client: AsyncGraphQLClient,
    dns: _FakeDns,
) -> None:
    if addresses is not None:
        dns.addresses_by_host[httpx2.URL(url).host] = addresses
    webhook = (await _create_webhook(gql_client))["webhook"]
    assert (
        await _refused_message(gql_client, _CREATE, _create_variables(name="other", url=url))
        == message
    )
    assert (
        await _refused_message(gql_client, _PATCH, {"input": {"id": webhook["id"], "url": url}})
        == message
    )
    assert await _execute(gql_client, _LIST) == {"webhooks": [webhook]}


@pytest.mark.usefixtures("webhooks_enabled", "allowed_receiver_host")
async def test_allowed_host_is_accepted_on_a_private_address(
    gql_client: AsyncGraphQLClient,
) -> None:
    url = "http://receiver.internal:8080/webhooks"
    assert (await _create_webhook(gql_client, url=url))["webhook"]["url"] == url
    webhook_id = (await _create_webhook(gql_client, name="other"))["webhook"]["id"]
    assert (await _patch_webhook(gql_client, id=webhook_id, url=url))["url"] == url


@pytest.mark.usefixtures("webhooks_enabled")
async def test_patch_that_keeps_the_url_does_not_check_it_again(
    gql_client: AsyncGraphQLClient, dns: _FakeDns
) -> None:
    webhook_id = (await _create_webhook(gql_client))["webhook"]["id"]
    dns.addresses_by_host.clear()
    patched = await _patch_webhook(gql_client, id=webhook_id, name="renamed", url=_RECEIVER_URL)
    assert (patched["name"], patched["url"]) == ("renamed", _RECEIVER_URL)


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "field_name, value, message",
    [
        pytest.param("name", " \t", "The name must not be empty.", id="empty-name"),
        pytest.param(
            "name", "receiver", "A webhook named 'receiver' already exists.", id="taken-name"
        ),
        pytest.param("eventTypes", [], "Choose at least one event type.", id="no-event-types"),
        *(
            pytest.param(
                "eventTypes",
                ["prompt_version_tag.created", event_type],
                f"Webhooks cannot receive {event_type}. Choose from prompt_version_tag.created, "
                "prompt_version_tag.updated, prompt_version_tag.deleted.",
                id=event_type,
            )
            for event_type in ("prompt.created", "webhook.test", "prompt_version_tag.renamed")
        ),
    ],
)
async def test_invalid_name_or_event_types_are_refused(
    field_name: str, value: Any, message: str, gql_client: AsyncGraphQLClient
) -> None:
    webhooks = [
        (await _create_webhook(gql_client, name=name))["webhook"] for name in ("receiver", "other")
    ]
    variables = _create_variables(name="new")
    variables["input"][field_name] = value
    assert await _refused_message(gql_client, _CREATE, variables) == message
    assert (
        await _refused_message(
            gql_client, _PATCH, {"input": {"id": webhooks[1]["id"], field_name: value}}
        )
        == message
    )
    assert await _execute(gql_client, _LIST) == {"webhooks": webhooks}


@pytest.mark.usefixtures("webhooks_enabled")
async def test_webhook_may_receive_every_listed_event_type(
    gql_client: AsyncGraphQLClient,
) -> None:
    event_types = (await _execute(gql_client, _EVENT_TYPES))["webhookEventTypes"]
    assert event_types == [
        "prompt_version_tag.created",
        "prompt_version_tag.updated",
        "prompt_version_tag.deleted",
    ]
    created = await _create_webhook(gql_client, event_types=event_types)
    assert created["webhook"]["eventTypes"] == event_types
