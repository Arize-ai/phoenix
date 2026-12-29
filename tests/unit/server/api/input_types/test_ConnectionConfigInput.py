import pytest

from phoenix.db.types.experiment_config import OpenAIConnectionConfig
from phoenix.db.types.model_provider import ModelProvider, is_sdk_compatible_with_model_provider
from phoenix.server.api.helpers.chat_clients import (
    CHAT_ENDPOINTS,
    OPENAI_CHAT_COMPLETIONS_MODELS,
    OpenAIChatCompletionsClient,
    get_chat_client,
)
from phoenix.server.api.input_types.ConnectionConfigInput import (
    ConnectionConfigInput,
    to_connection_config,
)
from phoenix.server.api.input_types.ModelClientOptionsInput import OpenAIApiType
from phoenix.server.api.types.GenerativeProvider import GenerativeProviderKey
from phoenix.server.types import DbSessionFactory

# A model that is not on OPENAI_CHAT_COMPLETIONS_MODELS, so its unconfigured default
# is the Responses API.
OFF_LIST_MODEL = "gpt-5"


def test_explicit_chat_completions_without_base_url_is_kept() -> None:
    assert OFF_LIST_MODEL not in OPENAI_CHAT_COMPLETIONS_MODELS
    config = to_connection_config(
        model_provider=ModelProvider.OPENAI,
        connection_config_input=ConnectionConfigInput(
            openai_api_type=OpenAIApiType.CHAT_COMPLETIONS
        ),
    )
    assert isinstance(config, OpenAIConnectionConfig)
    assert config.openai_api_type == "chat_completions"


def test_explicit_responses_without_base_url_is_kept() -> None:
    config = to_connection_config(
        model_provider=ModelProvider.OPENAI,
        connection_config_input=ConnectionConfigInput(openai_api_type=OpenAIApiType.RESPONSES),
    )
    assert isinstance(config, OpenAIConnectionConfig)
    assert config.openai_api_type == "responses"
    assert config.base_url is None


def test_openai_without_routing_override_stores_no_connection() -> None:
    assert (
        to_connection_config(
            model_provider=ModelProvider.OPENAI,
            connection_config_input=ConnectionConfigInput(),
        )
        is None
    )


OPENAI_SDK_PROVIDER_KEYS = sorted(
    (provider_key for provider_key, endpoint in CHAT_ENDPOINTS.items() if endpoint.sdk == "openai"),
    key=lambda provider_key: provider_key.name,
)


@pytest.mark.parametrize(
    "provider_key",
    OPENAI_SDK_PROVIDER_KEYS,
    ids=[provider_key.name for provider_key in OPENAI_SDK_PROVIDER_KEYS],
)
def test_every_openai_sdk_provider_keeps_its_base_url_override(
    provider_key: GenerativeProviderKey,
) -> None:
    base_url = "https://openai-compatible.example/v1"
    config = to_connection_config(
        model_provider=provider_key.to_model_provider(),
        connection_config_input=ConnectionConfigInput(base_url=base_url),
    )
    assert isinstance(config, OpenAIConnectionConfig)
    assert config.base_url == base_url


@pytest.mark.parametrize(
    "provider_key",
    OPENAI_SDK_PROVIDER_KEYS,
    ids=[provider_key.name for provider_key in OPENAI_SDK_PROVIDER_KEYS],
)
def test_every_openai_sdk_provider_accepts_an_openai_custom_provider(
    provider_key: GenerativeProviderKey,
) -> None:
    assert is_sdk_compatible_with_model_provider("openai", provider_key.to_model_provider())


def test_openai_base_url_override_defaults_to_chat_completions() -> None:
    base_url = "https://openai-compatible.example/v1"
    config = to_connection_config(
        model_provider=ModelProvider.OPENAI,
        connection_config_input=ConnectionConfigInput(base_url=base_url),
    )
    assert isinstance(config, OpenAIConnectionConfig)
    assert config.base_url == base_url
    assert config.openai_api_type == "chat_completions"


async def test_explicit_chat_completions_without_base_url_selects_chat_completions_client(
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.delenv("OPENAI_BASE_URL", raising=False)
    assert OFF_LIST_MODEL not in OPENAI_CHAT_COMPLETIONS_MODELS
    connection = to_connection_config(
        model_provider=ModelProvider.OPENAI,
        connection_config_input=ConnectionConfigInput(
            base_url=None, openai_api_type=OpenAIApiType.CHAT_COMPLETIONS
        ),
    )
    async with db() as session:
        client = await get_chat_client(
            model_provider=ModelProvider.OPENAI,
            model_name=OFF_LIST_MODEL,
            session=session,
            decrypt=lambda value: value,
            connection=connection,
        )
    assert type(client) is OpenAIChatCompletionsClient
