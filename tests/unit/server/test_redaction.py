from collections.abc import Callable
from secrets import token_bytes

import pytest
from cryptography.fernet import InvalidToken

from phoenix.db.types import model_provider as mp
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers.custom_provider_secrets import (
    REENTER_MESSAGE,
    bind_config_secrets,
    build_secret_binding_context,
    list_config_secrets,
    unbind_config_secrets,
)
from phoenix.server.api.types.SealedString import sealed_string_scalar_definition
from phoenix.server.redaction import BoundTokenError, Redactor, has_redaction_prefix


class TestBoundTokens:
    def test_round_trip_under_the_same_context(self) -> None:
        redactor = Redactor(token_bytes(32))
        token = redactor.redact_bound(plaintext="sk-secret", context="ctx")
        assert has_redaction_prefix(token)
        assert "sk-secret" not in token
        assert redactor.unredact_bound(token=token, context="ctx") == "sk-secret"

    def test_other_context_is_rejected(self) -> None:
        redactor = Redactor(token_bytes(32))
        token = redactor.redact_bound(plaintext="sk-secret", context="ctx")
        with pytest.raises(BoundTokenError):
            redactor.unredact_bound(token=token, context="other")

    def test_other_key_is_rejected(self) -> None:
        token = Redactor(token_bytes(32)).redact_bound(plaintext="sk-secret", context="ctx")
        with pytest.raises(BoundTokenError):
            Redactor(token_bytes(32)).unredact_bound(token=token, context="ctx")

    @pytest.mark.parametrize(
        "value", ["plaintext", "", "\ue000REDACTED\ue000", "\ue000REDACTED\ue000\ue000"]
    )
    def test_non_tokens_are_rejected(self, value: str) -> None:
        with pytest.raises(BoundTokenError):
            Redactor(token_bytes(32)).unredact_bound(token=value, context="ctx")

    def test_plain_and_bound_tokens_are_not_interchangeable(self) -> None:
        redactor = Redactor(token_bytes(32))
        with pytest.raises(BoundTokenError):
            redactor.unredact_bound(token=redactor.redact("sk-secret"), context="ctx")
        with pytest.raises(InvalidToken):
            redactor.unredact(redactor.redact_bound(plaintext="sk-secret", context="ctx"))

    def test_preview_matches_the_plain_wire_format(self) -> None:
        redactor = Redactor(token_bytes(32))
        secret = "k" * 40 + "wxyz"
        bound = redactor.redact_bound(plaintext=secret, context="ctx")
        assert bound.startswith("\ue000REDACTED\ue000wxyz\ue000")
        assert redactor.redact_bound(plaintext="short", context="ctx").startswith(
            "\ue000REDACTED\ue000\ue000"
        )


class TestSealedStringSerialization:
    def test_tokens_and_empty_strings_pass_through(self) -> None:
        serialize = sealed_string_scalar_definition.serialize
        assert serialize is not None
        token = Redactor(token_bytes(32)).redact_bound(plaintext="sk-secret", context="ctx")
        assert serialize(token) == token
        assert serialize("") == ""

    @pytest.mark.parametrize("value", ["sk-secret", "REDACTED", " \ue000REDACTED\ue000x"])
    def test_plaintext_is_never_emitted(self, value: str) -> None:
        serialize = sealed_string_scalar_definition.serialize
        assert serialize is not None
        with pytest.raises(TypeError):
            serialize(value)


def _config(base_url: str | None) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.OpenAICustomProviderConfig(
            openai_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
            openai_client_kwargs=mp.OpenAIClientKwargs(base_url=base_url),
        )
    )


_HEADERS = {"X-Key": "secret", "X-Team": "evals"}


def _headers_config(headers: dict[str, str]) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.OpenAICustomProviderConfig(
            openai_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
            openai_client_kwargs=mp.OpenAIClientKwargs(
                base_url="https://a.example", default_headers=headers
            ),
        )
    )


def _azure_config(endpoint: str) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.AzureOpenAICustomProviderConfig(
            azure_openai_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
            azure_openai_client_kwargs=mp.AzureOpenAIClientKwargs(azure_endpoint=endpoint),
        )
    )


def _azure_ad_config(
    *, tenant_id: str = "tenant", client_id: str = "client", scope: str = "scope"
) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.AzureOpenAICustomProviderConfig(
            azure_openai_authentication_method=mp.AuthenticationMethodAzureADTokenProvider(
                azure_tenant_id=tenant_id,
                azure_client_id=client_id,
                azure_client_secret="s",
                scope=scope,
            ),
            azure_openai_client_kwargs=mp.AzureOpenAIClientKwargs(azure_endpoint="https://a"),
        )
    )


def _aws_config(
    *, region_name: str = "us-east-1", endpoint_url: str | None = None, access_key_id: str = "id"
) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.AWSBedrockCustomProviderConfig(
            aws_bedrock_authentication_method=mp.AWSBedrockAuthenticationMethodAccessKeys(
                aws_access_key_id=access_key_id, aws_secret_access_key="s"
            ),
            aws_bedrock_client_kwargs=mp.AWSBedrockClientKwargs(
                region_name=region_name, endpoint_url=endpoint_url
            ),
        )
    )


def _anthropic_config(
    base_url: str | None, *, api_key: str = "k"
) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.AnthropicCustomProviderConfig(
            anthropic_authentication_method=mp.AuthenticationMethodApiKey(api_key=api_key),
            anthropic_client_kwargs=mp.AnthropicClientKwargs(base_url=base_url),
        )
    )


def _typesafe_config(base_url: str | None) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.TypeSafeCustomProviderConfig(
            typesafe_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
            typesafe_client_kwargs=mp.TypeSafeClientKwargs(base_url=base_url),
        )
    )


def _google_config(base_url: str | None) -> mp.GenerativeModelCustomerProviderConfig:
    return mp.GenerativeModelCustomerProviderConfig(
        root=mp.GoogleGenAICustomProviderConfig(
            google_genai_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
            google_genai_client_kwargs=mp.GoogleGenAIClientKwargs(
                http_options=mp.GoogleGenAIHttpOptions(base_url=base_url)
            ),
        )
    )


def _context(
    *,
    provider_id: int = 1,
    field_path: str = "openai.api_key",
    config: mp.GenerativeModelCustomerProviderConfig | None = None,
    stored_config: bytes = b"stored",
) -> str:
    return build_secret_binding_context(
        provider_id=provider_id,
        field_path=field_path,
        config=config if config is not None else _config("https://a.example"),
        stored_config=stored_config,
    )


class TestSecretBindingContext:
    def test_unset_base_url_is_not_replaced_by_a_default(self) -> None:
        assert _context(config=_config(None)) != _context(
            config=_config("https://api.openai.com/v1")
        )

    @pytest.mark.parametrize(
        "changed_context",
        [
            pytest.param(lambda: _context(provider_id=2), id="provider_id"),
            pytest.param(lambda: _context(field_path="openai.other"), id="field_path"),
            pytest.param(lambda: _context(config=_config("https://b.example")), id="base_url"),
            pytest.param(lambda: _context(config=_config(None)), id="unset_base_url"),
            pytest.param(lambda: _context(stored_config=b"saved since"), id="stored_config"),
        ],
    )
    def test_every_component_changes_the_context(self, changed_context: Callable[[], str]) -> None:
        assert changed_context() != _context()

    @pytest.mark.parametrize(
        ("config", "changed"),
        [
            pytest.param(
                _azure_config("https://a.example"),
                _azure_config("https://b.example"),
                id="azure_endpoint",
            ),
            pytest.param(_aws_config(), _aws_config(region_name="eu-west-1"), id="aws_region"),
            pytest.param(
                _aws_config(), _aws_config(endpoint_url="https://b.example"), id="aws_endpoint"
            ),
            pytest.param(_aws_config(), _aws_config(access_key_id="other"), id="aws_access_key_id"),
            pytest.param(
                _google_config("https://a.example"),
                _google_config("https://b.example"),
                id="google_base_url",
            ),
            pytest.param(
                _anthropic_config("https://a.example"),
                _anthropic_config("https://b.example"),
                id="anthropic_base_url",
            ),
            pytest.param(
                _typesafe_config("https://a.example"),
                _typesafe_config("https://b.example"),
                id="typesafe_base_url",
            ),
        ],
    )
    def test_each_sdk_destination_and_identity_change_the_context(
        self,
        config: mp.GenerativeModelCustomerProviderConfig,
        changed: mp.GenerativeModelCustomerProviderConfig,
    ) -> None:
        assert _context(config=changed) != _context(config=config)

    @pytest.mark.parametrize(
        "changed", [{"tenant_id": "other"}, {"client_id": "other"}, {"scope": "other"}]
    )
    def test_azure_ad_identity_changes_the_secret_context(self, changed: dict[str, str]) -> None:
        field_path = "azure_openai.azure_ad_token_provider.azure_client_secret"
        assert _context(field_path=field_path, config=_azure_ad_config(**changed)) != _context(
            field_path=field_path, config=_azure_ad_config()
        )

    def test_token_cannot_move_to_another_sdk_with_the_same_base_url(self) -> None:
        redactor = Redactor(token_bytes(32))
        base_url = "https://gateway.example/v1"
        bound = bind_config_secrets(
            redactor=redactor,
            provider_id=1,
            config=_config(base_url),
            stored_config=b"stored",
        )
        assert isinstance(bound.root, mp.OpenAICustomProviderConfig)
        token = bound.root.openai_authentication_method.api_key
        with pytest.raises(BadRequest, match=REENTER_MESSAGE):
            unbind_config_secrets(
                redactor=redactor,
                provider_id=1,
                config=_anthropic_config(base_url, api_key=token),
                stored_config=b"stored",
            )

    @pytest.mark.parametrize(
        ("changed_headers", "header_context_changes"),
        [
            pytest.param({"X-Key": "other"}, False, id="value"),
            pytest.param({"X-Other": "secret"}, True, id="name"),
            pytest.param({"X-Key": "secret", "Host": "internal"}, True, id="added"),
        ],
    )
    def test_headers_change_the_credential_context_and_header_names_the_header_context(
        self, changed_headers: dict[str, str], header_context_changes: bool
    ) -> None:
        original = _headers_config({"X-Key": "secret"})
        changed = _headers_config(changed_headers)
        assert _context(config=changed) != _context(config=original)
        header_path = "openai.headers.x-key"
        assert (
            _context(field_path=header_path, config=changed)
            != _context(field_path=header_path, config=original)
        ) is header_context_changes

    def test_header_names_bind_case_insensitively(self) -> None:
        assert _context(config=_headers_config({"x-key": "secret"})) == _context(
            config=_headers_config({"X-Key": "secret"})
        )

    @pytest.mark.parametrize(
        "config",
        [
            pytest.param(_headers_config(_HEADERS), id="openai"),
            pytest.param(
                mp.GenerativeModelCustomerProviderConfig(
                    root=mp.AzureOpenAICustomProviderConfig(
                        azure_openai_authentication_method=mp.AuthenticationMethodApiKey(
                            api_key="k"
                        ),
                        azure_openai_client_kwargs=mp.AzureOpenAIClientKwargs(
                            azure_endpoint="https://a.example", default_headers=_HEADERS
                        ),
                    )
                ),
                id="azure_openai",
            ),
            pytest.param(
                mp.GenerativeModelCustomerProviderConfig(
                    root=mp.AnthropicCustomProviderConfig(
                        anthropic_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
                        anthropic_client_kwargs=mp.AnthropicClientKwargs(default_headers=_HEADERS),
                    )
                ),
                id="anthropic",
            ),
            pytest.param(
                mp.GenerativeModelCustomerProviderConfig(
                    root=mp.GoogleGenAICustomProviderConfig(
                        google_genai_authentication_method=mp.AuthenticationMethodApiKey(
                            api_key="k"
                        ),
                        google_genai_client_kwargs=mp.GoogleGenAIClientKwargs(
                            http_options=mp.GoogleGenAIHttpOptions(headers=_HEADERS)
                        ),
                    )
                ),
                id="google_genai",
            ),
            pytest.param(
                mp.GenerativeModelCustomerProviderConfig(
                    root=mp.TypeSafeCustomProviderConfig(
                        typesafe_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
                        typesafe_client_kwargs=mp.TypeSafeClientKwargs(default_headers=_HEADERS),
                    )
                ),
                id="typesafe",
            ),
        ],
    )
    def test_header_tokens_round_trip_with_the_api_key(
        self, config: mp.GenerativeModelCustomerProviderConfig
    ) -> None:
        redactor = Redactor(token_bytes(32))
        assert set(_HEADERS.values()) <= set(list_config_secrets(config))
        bound = bind_config_secrets(
            redactor=redactor, provider_id=1, config=config, stored_config=b"stored"
        )
        assert all(has_redaction_prefix(value) for value in list_config_secrets(bound))
        assert (
            unbind_config_secrets(
                redactor=redactor, provider_id=1, config=bound, stored_config=b"stored"
            )
            == config
        )

    def test_header_token_cannot_move_to_another_header_name(self) -> None:
        redactor = Redactor(token_bytes(32))
        bound = bind_config_secrets(
            redactor=redactor,
            provider_id=1,
            config=_headers_config({"X-Key": "secret"}),
            stored_config=b"stored",
        )
        assert isinstance(bound.root, mp.OpenAICustomProviderConfig)
        assert bound.root.openai_client_kwargs is not None
        token = (bound.root.openai_client_kwargs.default_headers or {})["X-Key"]
        moved = _headers_config({"X-Echo": token})
        with pytest.raises(BadRequest, match=REENTER_MESSAGE):
            unbind_config_secrets(
                redactor=redactor, provider_id=1, config=moved, stored_config=b"stored"
            )
