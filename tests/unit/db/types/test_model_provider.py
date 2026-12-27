from phoenix.db.types.model_provider import GoogleGenAICustomProviderConfig


async def test_google_custom_provider_client_pins_v1beta() -> None:
    config = GoogleGenAICustomProviderConfig(
        google_genai_authentication_method={"type": "api_key", "api_key": "test-key"},
    )
    factory = config.get_client_factory()
    async with factory() as client:
        assert client._api_client._http_options.api_version == "v1beta"
