"""Exercise bound credential tokens over HTTP with authentication enabled."""

from __future__ import annotations

from secrets import token_hex

import pytest
from strawberry.relay import GlobalID

from phoenix.db.types import model_provider as mp
from phoenix.server.api.helpers.custom_provider_secrets import build_secret_binding_context
from phoenix.server.redaction import Redactor
from tests.integration._helpers import _admin_auth, _AppInfo, _gql

_REDACTED_PREFIX = "REDACTED"
_BASE_URL = "https://before.example.com"


_CREATE_MUTATION = """
mutation Create($input: CreateGenerativeModelCustomProviderMutationInput!) {
    createGenerativeModelCustomProvider(input: $input) {
        provider { id }
    }
}
"""

_PATCH_MUTATION = """
mutation Patch($input: PatchGenerativeModelCustomProviderMutationInput!) {
    patchGenerativeModelCustomProvider(input: $input) {
        provider { id }
    }
}
"""

_DELETE_MUTATION = """
mutation Delete($input: DeleteGenerativeModelCustomProviderMutationInput!) {
    deleteGenerativeModelCustomProvider(input: $input) { id }
}
"""

_READ_QUERY = """
query Read($id: ID!) {
    node(id: $id) {
        ... on GenerativeModelCustomProvider {
            config {
                ... on OpenAICustomProviderConfig {
                    openaiAuthenticationMethod { apiKey }
                    openaiClientKwargs { baseUrl organization }
                }
            }
        }
    }
}
"""


def _openai_client_config(*, api_key: str, base_url: str, organization: str) -> dict[str, object]:
    return {
        "openai": {
            "openaiAuthenticationMethod": {"apiKey": api_key},
            "openaiClientKwargs": {"baseUrl": base_url, "organization": organization},
        }
    }


def _unbind_api_key(*, redactor: Redactor, provider_id: str, token: str, base_url: str) -> str:
    context = build_secret_binding_context(
        provider_id=int(GlobalID.from_id(provider_id).node_id),
        field_path="openai.api_key",
        config=mp.GenerativeModelCustomerProviderConfig(
            root=mp.OpenAICustomProviderConfig(
                openai_authentication_method=mp.AuthenticationMethodApiKey(api_key="unused"),
                openai_client_kwargs=mp.OpenAIClientKwargs(base_url=base_url),
            )
        ),
    )
    return redactor.unredact_bound(token=token, context=context)


def _read_api_key_token(app: _AppInfo, provider_id: str) -> str:
    read, _ = _gql(app, _admin_auth(app), query=_READ_QUERY, variables={"id": provider_id})
    token = read["data"]["node"]["config"]["openaiAuthenticationMethod"]["apiKey"]
    assert isinstance(token, str) and token.startswith(_REDACTED_PREFIX)
    return token


def test_bound_apikey_round_trips_through_live_server(_app: _AppInfo, _redactor: Redactor) -> None:
    secret = token_hex(16)

    with pytest.raises(RuntimeError, match="Enter the credential again"):
        _gql(
            _app,
            _admin_auth(_app),
            query=_CREATE_MUTATION,
            variables={
                "input": {
                    "name": f"test-redact-integration-{token_hex(4)}",
                    "provider": "openai",
                    "clientConfig": _openai_client_config(
                        api_key=_redactor.redact(secret), base_url=_BASE_URL, organization="org-a"
                    ),
                }
            },
        )

    created, _ = _gql(
        _app,
        _admin_auth(_app),
        query=_CREATE_MUTATION,
        variables={
            "input": {
                "name": f"test-redact-integration-{token_hex(4)}",
                "provider": "openai",
                "clientConfig": _openai_client_config(
                    api_key=secret, base_url=_BASE_URL, organization="org-a"
                ),
            }
        },
    )
    provider_id = created["data"]["createGenerativeModelCustomProvider"]["provider"]["id"]

    try:
        first_token = _read_api_key_token(_app, provider_id)
        assert (
            _unbind_api_key(
                redactor=_redactor, provider_id=provider_id, token=first_token, base_url=_BASE_URL
            )
            == secret
        )

        _gql(
            _app,
            _admin_auth(_app),
            query=_PATCH_MUTATION,
            variables={
                "input": {
                    "id": provider_id,
                    "clientConfig": _openai_client_config(
                        api_key=first_token, base_url=_BASE_URL, organization="org-b"
                    ),
                }
            },
        )
        second_token = _read_api_key_token(_app, provider_id)
        assert second_token != first_token
        assert (
            _unbind_api_key(
                redactor=_redactor, provider_id=provider_id, token=second_token, base_url=_BASE_URL
            )
            == secret
        )

        with pytest.raises(RuntimeError, match="Enter the credential again"):
            _gql(
                _app,
                _admin_auth(_app),
                query=_PATCH_MUTATION,
                variables={
                    "input": {
                        "id": provider_id,
                        "clientConfig": _openai_client_config(
                            api_key=second_token,
                            base_url="https://after.example.com",
                            organization="org-b",
                        ),
                    }
                },
            )
    finally:
        _gql(
            _app,
            _admin_auth(_app),
            query=_DELETE_MUTATION,
            variables={"input": {"id": provider_id}},
        )
