from secrets import token_bytes

import pytest
from cryptography.fernet import InvalidToken

from phoenix.db.types import model_provider as mp
from phoenix.server.api.helpers.custom_provider_secrets import build_secret_binding_context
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

    @pytest.mark.parametrize("value", ["plaintext", "", "REDACTED", "REDACTED"])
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
        assert bound.startswith("REDACTEDwxyz")
        assert redactor.redact_bound(plaintext="short", context="ctx").startswith("REDACTED")


class TestProviderCredentialSerialization:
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


class TestSecretBindingContext:
    def _context(self, **overrides: object) -> str:
        arguments: dict[str, object] = {
            "provider_id": 1,
            "field_path": "openai.api_key",
            "config": _config("https://a.example"),
            "stored_config": b"stored",
        }
        arguments.update(overrides)
        return build_secret_binding_context(**arguments)  # type: ignore[arg-type]

    def test_unset_base_url_is_not_replaced_by_a_default(self) -> None:
        assert self._context(config=_config(None)) != self._context(
            config=_config("https://api.openai.com/v1")
        )

    @pytest.mark.parametrize(
        "overrides",
        [
            {"provider_id": 2},
            {"field_path": "openai.other"},
            {"config": _config("https://b.example")},
            {"config": _config(None)},
            {"config": _azure_config("https://b.example")},
            {"stored_config": b"saved since"},
        ],
    )
    def test_every_component_changes_the_context(self, overrides: dict[str, object]) -> None:
        assert self._context(**overrides) != self._context()

    @pytest.mark.parametrize(
        "changed", [{"tenant_id": "other"}, {"client_id": "other"}, {"scope": "other"}]
    )
    def test_azure_ad_identity_changes_the_secret_context(self, changed: dict[str, str]) -> None:
        field_path = "azure_openai.azure_ad_token_provider.azure_client_secret"
        assert self._context(
            field_path=field_path, config=_azure_ad_config(**changed)
        ) != self._context(field_path=field_path, config=_azure_ad_config())
