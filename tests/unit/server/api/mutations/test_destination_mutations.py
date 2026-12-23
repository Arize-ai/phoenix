import hashlib
import hmac
import json
import socket
from base64 import b64decode, b64encode
from collections.abc import Callable, Sequence
from datetime import datetime, timezone
from functools import partial
from typing import Any, Optional
from uuid import uuid4

import httpx2
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy import func, insert, select, update
from strawberry.relay import GlobalID

from phoenix.config import ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS
from phoenix.db import models
from phoenix.db.models import DeliveryStatus
from phoenix.server.api.auth import (
    MSG_ADMIN_ONLY,
    IsAdminIfAuthEnabled,
    IsNotReadOnly,
    IsNotViewer,
    IsWebhooksEnabled,
)
from phoenix.server.api.mutations import Mutation, destination_mutations
from phoenix.server.api.queries import Query
from phoenix.server.deliveries.senders.webhook import WebhookSender
from phoenix.server.deliveries.url_guard import check_url
from phoenix.server.deliveries.worker import DeliveryWorker
from phoenix.server.encryption import EncryptionService
from phoenix.server.types import ApiKeyAttributes, ApiKeyClaims, DbSessionFactory, UserId
from tests.unit._helpers import _add_tag, _admin_secret_actor, _get_user
from tests.unit.graphql import AsyncGraphQLClient

_PUBLIC_ADDRESS = "93.184.215.14"
_RECEIVER_URL = "https://receiver.example.com/webhooks"
_WEBHOOKS_NOT_ENABLED = "Webhooks are not enabled on this server"
_VIEWERS_CANNOT = "Viewers cannot perform this action"
_UNREADABLE_CONFIG = (
    "The destination's settings cannot be read because the server's secret changed. Delete "
    "the destination and create it again."
)
_ROUTABLE_EVENT_TYPES = (
    "prompt_version_tag.created, prompt_version_tag.deleted, prompt_version_tag.updated"
)

_DESTINATION_FIELDS = """
    id name type enabled eventTypes createdAt updatedAt
    config {
      __typename
      ... on WebhookDestinationConfig { url }
      ... on UnparsableConfig { parseError }
    }
"""
_DELIVERY_FIELDS = """
    id eventId eventType payload status numAttempts nextAttemptAt createdAt
    attempts { id startedAt durationMs statusCode errorType }
"""
_CREATE = f"""
    mutation($input: CreateWebhookDestinationInput!) {{
      createWebhookDestination(input: $input) {{
        signingSecret destination {{ {_DESTINATION_FIELDS} }}
      }}
    }}
"""
_PATCH = f"""
    mutation($input: PatchWebhookDestinationInput!) {{
      patchWebhookDestination(input: $input) {{ destination {{ {_DESTINATION_FIELDS} }} }}
    }}
"""
_DELETE = """
    mutation($input: DeleteDestinationInput!) { deleteDestination(input: $input) { destinationId } }
"""
_SEND_TEST_EVENT = f"""
    mutation($input: SendDestinationTestEventInput!) {{
      sendDestinationTestEvent(input: $input) {{ delivery {{ {_DELIVERY_FIELDS} }} }}
    }}
"""
_LIST = f"query {{ destinations {{ {_DESTINATION_FIELDS} }} }}"
_EVENT_TYPES = "query { destinationEventTypes }"
_NODE = f"""
    query($id: ID!) {{
      node(id: $id) {{
        __typename
        ... on Destination {{ {_DESTINATION_FIELDS} }}
        ... on Delivery {{ {_DELIVERY_FIELDS} }}
        ... on DeliveryAttempt {{ id startedAt durationMs statusCode errorType }}
      }}
    }}
"""
_DELIVERIES = f"""
    query($id: ID!, $first: Int!, $after: String) {{
      node(id: $id) {{
        ... on Destination {{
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
    """Answers the URL check of every save, so no test resolves a real host name."""
    fake_dns = _FakeDns()
    monkeypatch.setattr(
        destination_mutations, "check_url", partial(check_url, resolve_host=fake_dns)
    )
    return fake_dns


def _create_variables(
    *,
    name: str = "receiver",
    url: str = _RECEIVER_URL,
    event_types: Sequence[str] = ("prompt_version_tag.created", "prompt_version_tag.updated"),
) -> dict[str, Any]:
    return {"input": {"name": name, "url": url, "eventTypes": list(event_types)}}


async def _execute(
    gql_client: AsyncGraphQLClient, query: str, variables: Optional[dict[str, Any]] = None
) -> dict[str, Any]:
    result = await gql_client.execute(query, variables)
    assert result.data and not result.errors, result.errors
    data: dict[str, Any] = result.data
    return data


async def _create_destination(gql_client: AsyncGraphQLClient, **kwargs: Any) -> dict[str, Any]:
    created: dict[str, Any] = (await _execute(gql_client, _CREATE, _create_variables(**kwargs)))[
        "createWebhookDestination"
    ]
    return created


async def _refused_message(
    gql_client: AsyncGraphQLClient, query: str, variables: Optional[dict[str, Any]] = None
) -> str:
    result = await gql_client.execute(query, variables)
    assert result.errors, result.data
    return result.errors[0].message


def _row_id(global_id: str) -> int:
    return int(GlobalID.from_id(global_id).node_id)


async def _add_delivery(
    db: DbSessionFactory, *, destination_id: int, status: DeliveryStatus
) -> int:
    async with db() as session:
        event_log_id = await session.scalar(
            insert(models.EventLog)
            .values(event_id=str(uuid4()), type="prompt_version_tag.updated", payload="{}")
            .returning(models.EventLog.id)
        )
        delivery_id: Optional[int] = await session.scalar(
            insert(models.Delivery)
            .values(
                event_log_id=event_log_id,
                destination_id=destination_id,
                status=status,
                next_attempt_at=func.now(),
            )
            .returning(models.Delivery.id)
        )
    assert delivery_id is not None
    return delivery_id


async def _list_delivery_statuses(db: DbSessionFactory, *, destination_id: int) -> list[str]:
    async with db() as session:
        return sorted(
            await session.scalars(
                select(models.Delivery.status).where(
                    models.Delivery.destination_id == destination_id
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
    receive: Callable[[httpx2.Request], httpx2.Response],
) -> None:
    worker = DeliveryWorker(
        db,
        decrypt=decrypt,
        sender=WebhookSender(
            allowed_hosts=(), transport=httpx2.MockTransport(receive), resolve_host=dns
        ),
    )
    for task in await worker.claim_due_deliveries():
        await task


def _sign(*, secret: str, event_id: str, timestamp: str, body: bytes) -> str:
    """The signature a receiver computes as the Standard Webhooks specification describes."""
    key = b64decode(secret.removeprefix("whsec_"))
    signed_content = f"{event_id}.{timestamp}.".encode() + body
    return "v1," + b64encode(hmac.new(key, signed_content, hashlib.sha256).digest()).decode()


@pytest.fixture
def listed_receiver_host(monkeypatch: pytest.MonkeyPatch, dns: _FakeDns) -> None:
    r"""Lists a host on a private address in PHOENIX_WEBHOOKS_ALLOWED_HOSTS of an app built after
    it, so request it with `usefixtures`."""
    monkeypatch.setenv(ENV_PHOENIX_WEBHOOKS_ALLOWED_HOSTS, "receiver.internal")
    dns.addresses_by_host["receiver.internal"] = ["10.0.0.5"]


@pytest.mark.usefixtures("webhooks_enabled")
async def test_admin_creates_reads_patches_and_deletes_a_webhook_destination(
    db: DbSessionFactory, admin_secret_client: httpx2.AsyncClient
) -> None:
    gql_client = AsyncGraphQLClient(admin_secret_client)
    created = await _create_destination(
        gql_client,
        event_types=[
            "prompt_version_tag.created",
            "prompt_version_tag.updated",
            "prompt_version_tag.updated",
        ],
    )
    signing_secret = created["signingSecret"]
    assert signing_secret.startswith("whsec_")
    assert len(b64decode(signing_secret.removeprefix("whsec_"))) == 32
    destination = created["destination"]
    assert destination["name"] == "receiver"
    assert destination["type"] == "WEBHOOK"
    assert destination["enabled"] is True
    assert destination["config"] == {"__typename": "WebhookDestinationConfig", "url": _RECEIVER_URL}
    assert destination["eventTypes"] == ["prompt_version_tag.created", "prompt_version_tag.updated"]
    assert await _refused_message(gql_client, _CREATE, _create_variables()) == (
        "A destination named 'receiver' already exists."
    )
    later_responses: list[dict[str, Any]] = []

    listed = await _execute(gql_client, _LIST)
    later_responses.append(listed)
    assert listed["destinations"] == [destination]
    read = await _execute(gql_client, _NODE, {"id": destination["id"]})
    later_responses.append(read)
    assert read["node"] == {"__typename": "Destination", **destination}

    async with db() as session:
        await session.execute(
            update(models.Destination)
            .where(models.Destination.id == _row_id(destination["id"]))
            .values(updated_at=datetime(2020, 1, 1, tzinfo=timezone.utc))
        )
    patched = await _execute(
        gql_client,
        _PATCH,
        {
            "input": {
                "destinationId": destination["id"],
                "eventTypes": ["prompt_version_tag.deleted"],
            }
        },
    )
    later_responses.append(patched)
    assert patched["patchWebhookDestination"]["destination"]["eventTypes"] == [
        "prompt_version_tag.deleted"
    ]
    assert datetime.fromisoformat(
        patched["patchWebhookDestination"]["destination"]["updatedAt"]
    ) > datetime(2020, 1, 1, tzinfo=timezone.utc)
    patched = await _execute(
        gql_client,
        _PATCH,
        {
            "input": {
                "destinationId": destination["id"],
                "name": "renamed",
                "url": "https://other.example.com/hooks",
                "enabled": False,
            }
        },
    )
    later_responses.append(patched)
    patched_destination = patched["patchWebhookDestination"]["destination"]
    assert patched_destination["name"] == "renamed"
    assert patched_destination["config"]["url"] == "https://other.example.com/hooks"
    assert patched_destination["enabled"] is False
    assert patched_destination["eventTypes"] == ["prompt_version_tag.deleted"]
    patched = await _execute(
        gql_client, _PATCH, {"input": {"destinationId": destination["id"], "enabled": True}}
    )
    later_responses.append(patched)
    assert patched["patchWebhookDestination"]["destination"]["name"] == "renamed"
    assert patched["patchWebhookDestination"]["destination"]["enabled"] is True
    assert all(signing_secret not in json.dumps(response) for response in later_responses)

    test_event = await _execute(
        gql_client, _SEND_TEST_EVENT, {"input": {"destinationId": destination["id"]}}
    )
    async with db() as session:
        await session.execute(
            insert(models.DeliveryAttempt).values(
                delivery_id=_row_id(test_event["sendDestinationTestEvent"]["delivery"]["id"]),
                started_at=datetime(2026, 12, 23, tzinfo=timezone.utc),
                duration_ms=12,
                status_code=500,
                error_type="http_error",
            )
        )
    deleted = await _execute(gql_client, _DELETE, {"input": {"destinationId": destination["id"]}})
    assert deleted["deleteDestination"]["destinationId"] == destination["id"]
    assert (await _execute(gql_client, _LIST))["destinations"] == []
    assert await _refused_message(gql_client, _NODE, {"id": destination["id"]}) == (
        f"Unknown destination: {destination['id']}"
    )
    for table in (models.EventRoute, models.Delivery, models.DeliveryAttempt):
        assert await _count_rows(db, table) == 0


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "encrypt, config",
    [
        pytest.param(
            EncryptionService(secret=SecretStr("another-server-secret-0123456789")).encrypt,
            {"type": "webhook", "url": _RECEIVER_URL, "signing_secret": "whsec_c2VjcmV0"},
            id="other-server-secret",
        ),
        pytest.param(
            EncryptionService().encrypt,
            {"type": "webhook", "signing_secret": "whsec_c2VjcmV0"},
            id="invalid-config",
        ),
    ],
)
async def test_destination_whose_config_cannot_be_read_says_so_without_quoting_it(
    encrypt: Callable[[bytes], bytes],
    config: dict[str, str],
    db: DbSessionFactory,
    gql_client: AsyncGraphQLClient,
    caplog: pytest.LogCaptureFixture,
) -> None:
    readable = (await _create_destination(gql_client))["destination"]
    async with db() as session:
        session.add(
            models.Destination(
                name="unreadable", type="webhook", config=encrypt(json.dumps(config).encode())
            )
        )
    result = await gql_client.execute(_LIST)
    assert result.data and not result.errors, result.errors
    listed_readable, listed_unreadable = result.data["destinations"]
    assert listed_readable == readable
    assert listed_unreadable["name"] == "unreadable"
    assert listed_unreadable["config"] == {
        "__typename": "UnparsableConfig",
        "parseError": _UNREADABLE_CONFIG,
    }
    assert (
        await _refused_message(
            gql_client,
            _PATCH,
            {"input": {"destinationId": listed_unreadable["id"], "url": _RECEIVER_URL}},
        )
        == _UNREADABLE_CONFIG
    )
    assert config["signing_secret"] not in json.dumps(result.data)
    assert config["signing_secret"] not in caplog.text


@pytest.mark.usefixtures("webhooks_enabled")
async def test_signing_secret_signs_the_requests_of_a_tag_change_end_to_end(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient, dns: _FakeDns
) -> None:
    created = await _create_destination(gql_client, event_types=["prompt_version_tag.updated"])
    destination_id = created["destination"]["id"]
    tag = await _add_tag(db)
    await _execute(
        gql_client,
        _SET_TAG,
        {
            "input": {
                "promptVersionId": str(
                    GlobalID("PromptVersion", str(tag.prompt.prompt_versions[1].id))
                ),
                "name": tag.name.root,
            }
        },
    )
    requests: list[httpx2.Request] = []

    def receive(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200)

    await _send_due_deliveries(db, decrypt=EncryptionService().decrypt, dns=dns, receive=receive)

    (request,) = requests
    body = request.read()
    assert json.loads(body)["type"] == "prompt_version_tag.updated"
    assert request.headers["webhook-signature"] == _sign(
        secret=created["signingSecret"],
        event_id=request.headers["webhook-id"],
        timestamp=request.headers["webhook-timestamp"],
        body=body,
    )
    page = await _execute(gql_client, _DELIVERIES, {"id": destination_id, "first": 10})
    (edge,) = page["node"]["deliveries"]["edges"]
    delivery = edge["node"]
    assert delivery["eventId"] == request.headers["webhook-id"]
    assert delivery["eventType"] == "prompt_version_tag.updated"
    assert delivery["payload"] == body.decode()
    assert delivery["status"] == "DELIVERED"
    assert delivery["numAttempts"] == 1
    assert delivery["nextAttemptAt"] is None
    (attempt,) = delivery["attempts"]
    assert attempt["statusCode"] == 200
    assert attempt["errorType"] is None
    assert (await _execute(gql_client, _NODE, {"id": delivery["id"]}))["node"] == {
        "__typename": "Delivery",
        **delivery,
    }
    assert (await _execute(gql_client, _NODE, {"id": attempt["id"]}))["node"] == {
        "__typename": "DeliveryAttempt",
        **attempt,
    }


@pytest.mark.usefixtures("webhooks_enabled")
async def test_deliveries_are_listed_newest_first_a_page_at_a_time(
    gql_client: AsyncGraphQLClient,
) -> None:
    destination_id = (await _create_destination(gql_client))["destination"]["id"]
    delivery_ids = [
        (
            await _execute(
                gql_client, _SEND_TEST_EVENT, {"input": {"destinationId": destination_id}}
            )
        )["sendDestinationTestEvent"]["delivery"]["id"]
        for _ in range(3)
    ]
    first_page = (await _execute(gql_client, _DELIVERIES, {"id": destination_id, "first": 2}))[
        "node"
    ]["deliveries"]
    assert [edge["node"]["id"] for edge in first_page["edges"]] == delivery_ids[:0:-1]
    assert first_page["pageInfo"]["hasNextPage"] is True
    second_page = (
        await _execute(
            gql_client,
            _DELIVERIES,
            {"id": destination_id, "first": 2, "after": first_page["pageInfo"]["endCursor"]},
        )
    )["node"]["deliveries"]
    assert [edge["node"]["id"] for edge in second_page["edges"]] == delivery_ids[:1]
    assert second_page["pageInfo"]["hasNextPage"] is False


async def test_sending_a_test_event_is_a_mutation_not_a_query(
    gql_client: AsyncGraphQLClient,
) -> None:
    """Security regression: a test event is sent to a URL an admin chose, so it must be a
    mutation, which only a writer who may manage webhooks can run."""
    schema = await _execute(
        gql_client,
        """
          query {
            queryType: __type(name: "Query") { fields { name } }
            mutationType: __type(name: "Mutation") { fields { name } }
          }
        """,
    )
    assert "sendDestinationTestEvent" not in {f["name"] for f in schema["queryType"]["fields"]}
    assert "sendDestinationTestEvent" in {f["name"] for f in schema["mutationType"]["fields"]}


@pytest.mark.parametrize(
    "field_name",
    [
        "create_webhook_destination",
        "patch_webhook_destination",
        "delete_destination",
        "send_destination_test_event",
    ],
)
def test_destination_mutation_is_for_admins_on_a_writable_server_with_webhooks_enabled(
    field_name: str,
) -> None:
    definition = getattr(Mutation, "__strawberry_definition__")
    field = next(field for field in definition.fields if field.python_name == field_name)
    assert set(field.permission_classes) == {
        IsNotReadOnly,
        IsNotViewer,
        IsAdminIfAuthEnabled,
        IsWebhooksEnabled,
    }


@pytest.mark.parametrize("field_name", ["destinations", "destination_event_types"])
def test_destination_query_is_for_admins_with_webhooks_enabled(field_name: str) -> None:
    definition = getattr(Query, "__strawberry_definition__")
    field = next(field for field in definition.fields if field.python_name == field_name)
    assert set(field.permission_classes) == {IsAdminIfAuthEnabled, IsWebhooksEnabled}


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "role, write_message",
    [("MEMBER", MSG_ADMIN_ONLY), ("VIEWER", _VIEWERS_CANNOT)],
)
async def test_member_or_viewer_cannot_create_read_or_test_a_destination(
    role: models.UserRoleName,
    write_message: str,
    db: DbSessionFactory,
    auth_app: FastAPI,
    admin_secret_client: httpx2.AsyncClient,
) -> None:
    admin_client = AsyncGraphQLClient(admin_secret_client)
    destination_id = (await _create_destination(admin_client))["destination"]["id"]
    delivery_id = (
        await _execute(admin_client, _SEND_TEST_EVENT, {"input": {"destinationId": destination_id}})
    )["sendDestinationTestEvent"]["delivery"]["id"]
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
        (_PATCH, {"input": {"destinationId": destination_id, "enabled": False}}, write_message),
        (_DELETE, {"input": {"destinationId": destination_id}}, write_message),
        (_SEND_TEST_EVENT, {"input": {"destinationId": destination_id}}, write_message),
        (_LIST, None, MSG_ADMIN_ONLY),
        (_EVENT_TYPES, None, MSG_ADMIN_ONLY),
        (_NODE, {"id": destination_id}, MSG_ADMIN_ONLY),
        (_NODE, {"id": delivery_id}, MSG_ADMIN_ONLY),
    ]:
        assert await _refused_message(user_client, query, variables) == message
    assert await _count_rows(db, models.Delivery) == 1
    assert await _count_rows(db, models.Destination) == 1


async def test_every_destination_field_refuses_while_webhooks_are_not_enabled(
    gql_client: AsyncGraphQLClient,
) -> None:
    destination_id = str(GlobalID("Destination", "1"))
    for query, variables in [
        (_CREATE, _create_variables()),
        (_PATCH, {"input": {"destinationId": destination_id, "enabled": False}}),
        (_DELETE, {"input": {"destinationId": destination_id}}),
        (_SEND_TEST_EVENT, {"input": {"destinationId": destination_id}}),
        (_LIST, None),
        (_EVENT_TYPES, None),
        (_NODE, {"id": destination_id}),
        (_NODE, {"id": str(GlobalID("Delivery", "1"))}),
        (_NODE, {"id": str(GlobalID("DeliveryAttempt", "1"))}),
    ]:
        assert await _refused_message(gql_client, query, variables) == _WEBHOOKS_NOT_ENABLED


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "url, addresses, message",
    [
        pytest.param(
            "http://receiver.example.com/webhooks",
            None,
            "The URL must start with https://. Plain http:// is allowed only for hosts the "
            "server allows.",
            id="not-https",
        ),
        pytest.param(
            "https://user:password@receiver.example.com/webhooks",
            None,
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
async def test_url_that_webhooks_may_not_send_to_is_refused_on_save(
    url: str,
    addresses: Optional[list[str]],
    message: str,
    gql_client: AsyncGraphQLClient,
    dns: _FakeDns,
) -> None:
    if addresses is not None:
        dns.addresses_by_host[httpx2.URL(url).host] = addresses
    destination_id = (await _create_destination(gql_client))["destination"]["id"]
    assert await _refused_message(
        gql_client, _CREATE, _create_variables(name="other", url=url)
    ) == (message)
    assert (
        await _refused_message(
            gql_client, _PATCH, {"input": {"destinationId": destination_id, "url": url}}
        )
        == message
    )


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "field_name, value, message",
    [
        pytest.param("name", "", "The name must not be empty.", id="empty-name"),
        pytest.param("name", " \t", "The name must not be empty.", id="blank-name"),
        pytest.param("name", "n" * 256, "The name must be at most 255 characters.", id="long-name"),
        pytest.param(
            "name", "receiver", "A destination named 'receiver' already exists.", id="taken-name"
        ),
        pytest.param(
            "url",
            _RECEIVER_URL + "/" + "p" * (2048 - len(_RECEIVER_URL)),
            "The URL must be at most 2048 characters.",
            id="long-url",
        ),
        pytest.param("eventTypes", [], "Choose at least one event type.", id="no-event-types"),
    ],
)
async def test_destination_input_out_of_bounds_is_refused_on_save(
    field_name: str, value: Any, message: str, db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    await _create_destination(gql_client)
    destination_id = (await _create_destination(gql_client, name="other"))["destination"]["id"]
    variables = _create_variables(name="new")
    variables["input"][field_name] = value
    assert await _refused_message(gql_client, _CREATE, variables) == message
    assert (
        await _refused_message(
            gql_client, _PATCH, {"input": {"destinationId": destination_id, field_name: value}}
        )
        == message
    )
    assert await _count_rows(db, models.Destination) == 2


@pytest.mark.usefixtures("webhooks_enabled")
async def test_name_and_url_at_their_longest_are_accepted(gql_client: AsyncGraphQLClient) -> None:
    url = _RECEIVER_URL + "/" + "p" * (2047 - len(_RECEIVER_URL))
    created = await _create_destination(gql_client, name="n" * 255, url=url)
    assert created["destination"]["name"] == "n" * 255
    assert created["destination"]["config"]["url"] == url


@pytest.mark.usefixtures("webhooks_enabled", "listed_receiver_host")
async def test_listed_host_is_accepted_on_a_private_address(
    gql_client: AsyncGraphQLClient,
) -> None:
    created = await _create_destination(gql_client, url="http://receiver.internal:8080/webhooks")
    assert created["destination"]["config"]["url"] == "http://receiver.internal:8080/webhooks"


@pytest.mark.usefixtures("webhooks_enabled")
async def test_destination_event_types_are_the_types_a_destination_can_receive(
    gql_client: AsyncGraphQLClient,
) -> None:
    event_types = (await _execute(gql_client, _EVENT_TYPES))["destinationEventTypes"]
    assert event_types == [
        "prompt_version_tag.created",
        "prompt_version_tag.deleted",
        "prompt_version_tag.updated",
    ]
    created = await _create_destination(gql_client, event_types=event_types)
    assert created["destination"]["eventTypes"] == event_types


@pytest.mark.usefixtures("webhooks_enabled")
@pytest.mark.parametrize(
    "event_type",
    [
        pytest.param("prompt.created", id="no-payload-builder"),
        pytest.param("destination.test", id="test-event"),
        pytest.param("prompt_version_tag.renamed", id="unknown"),
    ],
)
async def test_event_type_without_a_payload_builder_is_refused(
    event_type: str, gql_client: AsyncGraphQLClient
) -> None:
    message = f"Webhooks cannot receive {event_type}. Choose from {_ROUTABLE_EVENT_TYPES}."
    assert (
        await _refused_message(
            gql_client,
            _CREATE,
            _create_variables(event_types=["prompt_version_tag.created", event_type]),
        )
        == message
    )
    destination_id = (await _create_destination(gql_client))["destination"]["id"]
    assert (
        await _refused_message(
            gql_client,
            _PATCH,
            {"input": {"destinationId": destination_id, "eventTypes": [event_type]}},
        )
        == message
    )


@pytest.mark.usefixtures("webhooks_enabled")
async def test_turning_a_destination_off_deletes_its_pending_deliveries(
    db: DbSessionFactory, gql_client: AsyncGraphQLClient
) -> None:
    destination_ids = [
        (await _create_destination(gql_client, name=name))["destination"]["id"]
        for name in ("turned-off", "left-on")
    ]
    for destination_id in destination_ids:
        for status in ("pending", "delivered", "failed"):
            await _add_delivery(db, destination_id=_row_id(destination_id), status=status)
    await _execute(
        gql_client, _PATCH, {"input": {"destinationId": destination_ids[0], "enabled": False}}
    )
    assert await _list_delivery_statuses(db, destination_id=_row_id(destination_ids[0])) == [
        "delivered",
        "failed",
    ]
    assert await _list_delivery_statuses(db, destination_id=_row_id(destination_ids[1])) == [
        "delivered",
        "failed",
        "pending",
    ]


@pytest.mark.usefixtures("webhooks_enabled")
async def test_test_event_is_sent_once_to_that_destination_only_even_while_it_is_off(
    db: DbSessionFactory, auth_app: FastAPI, admin_secret_client: httpx2.AsyncClient, dns: _FakeDns
) -> None:
    gql_client = AsyncGraphQLClient(admin_secret_client)
    destination_ids = [
        (await _create_destination(gql_client, name=name))["destination"]["id"]
        for name in ("tested", "other")
    ]
    await _execute(
        gql_client, _PATCH, {"input": {"destinationId": destination_ids[0], "enabled": False}}
    )
    delivery = (
        await _execute(
            gql_client, _SEND_TEST_EVENT, {"input": {"destinationId": destination_ids[0]}}
        )
    )["sendDestinationTestEvent"]["delivery"]
    assert delivery["eventType"] == "destination.test"
    assert delivery["status"] == "PENDING"
    assert delivery["numAttempts"] == 0
    assert delivery["nextAttemptAt"] is not None
    assert delivery["attempts"] == []
    async with db() as session:
        rows = (
            await session.execute(
                select(
                    models.Delivery.destination_id,
                    models.EventLog.event_id,
                    models.EventLog.payload,
                ).join(models.EventLog, models.EventLog.id == models.Delivery.event_log_id)
            )
        ).all()
    ((delivered_to, event_id, payload),) = rows
    assert delivered_to == _row_id(destination_ids[0])
    assert event_id == delivery["eventId"]
    event = json.loads(payload)
    assert event["id"] == event_id
    assert {key: event[key] for key in ("type", "resource_type", "action", "actor", "data")} == {
        "type": "destination.test",
        "resource_type": "destination",
        "action": "test",
        "actor": _admin_secret_actor(),
        "data": {},
    }
    requests: list[httpx2.Request] = []

    def fail(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(503)

    await _send_due_deliveries(db, decrypt=auth_app.state.decrypt, dns=dns, receive=fail)

    (request,) = requests
    assert request.headers["webhook-id"] == event_id
    sent = (await _execute(gql_client, _NODE, {"id": delivery["id"]}))["node"]
    assert (sent["status"], sent["numAttempts"], sent["nextAttemptAt"]) == ("FAILED", 1, None)
    assert [(attempt["statusCode"], attempt["errorType"]) for attempt in sent["attempts"]] == [
        (503, "HTTP_ERROR")
    ]
