"""Exercise bound credential tokens over HTTP with authentication enabled."""

from __future__ import annotations

from secrets import token_hex

import pytest

from phoenix.server.redaction import Redactor
from tests.integration._helpers import _admin_auth, _AppInfo, _gql

_REDACTED_PREFIX = "\ue000REDACTED\ue000"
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


def _read_provider(app: _AppInfo, provider_id: str, *, secret: str) -> tuple[str, str]:
    """Return the provider's API key token and organization.

    The token's preview is the secret's last four characters, so a matching preview
    shows the stored key is still the original.
    """
    read, _ = _gql(app, _admin_auth(app), query=_READ_QUERY, variables={"id": provider_id})
    config = read["data"]["node"]["config"]
    token = config["openaiAuthenticationMethod"]["apiKey"]
    assert isinstance(token, str)
    assert token.startswith(f"{_REDACTED_PREFIX}{secret[-4:]}\ue000")
    assert secret not in token
    assert config["openaiClientKwargs"]["baseUrl"] == _BASE_URL
    return token, config["openaiClientKwargs"]["organization"]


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
        first_token, _ = _read_provider(_app, provider_id, secret=secret)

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
        second_token, organization = _read_provider(_app, provider_id, secret=secret)
        assert second_token != first_token
        assert organization == "org-b"

        with pytest.raises(RuntimeError, match="Enter the credential again"):
            _gql(
                _app,
                _admin_auth(_app),
                query=_PATCH_MUTATION,
                variables={
                    "input": {
                        "id": provider_id,
                        "clientConfig": _openai_client_config(
                            api_key=first_token, base_url=_BASE_URL, organization="org-c"
                        ),
                    }
                },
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

        _, organization = _read_provider(_app, provider_id, secret=secret)
        assert organization == "org-b"
    finally:
        _gql(
            _app,
            _admin_auth(_app),
            query=_DELETE_MUTATION,
            variables={"input": {"id": provider_id}},
        )
