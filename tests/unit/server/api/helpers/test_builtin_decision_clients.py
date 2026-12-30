"""Tests for built-in Azure OpenAI, Fireworks, Ollama, and Google decision clients."""

import json
from typing import Any, cast
from unittest.mock import MagicMock

import httpx
import httpx2
import pytest
import respx
from pydantic import SecretStr

from phoenix.db import models
from phoenix.db.types.decisions import (
    ChoiceOption,
    ChoiceQuestion,
    PredicateQuestion,
    ScaleLevel,
    ScaleQuestion,
)
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers.client_registry import CLIENT_REGISTRY
from phoenix.server.api.helpers.decision_clients import (
    OPENAI_DECISION_MODELS,
    OPENROUTER_DECISION_MODELS,
    AzureOpenAIDecisionClient,
    ChoiceAnswer,
    DecisionRateLimitError,
    DecisionRequest,
    DecisionTransientError,
    FireworksDecisionClient,
    GoogleDecisionClient,
    OpenRouterDecisionClient,
    PredicateAnswer,
    RefusalAnswer,
    ScaleAnswer,
    TypeSafeDecisionClient,
    _normalize_system_one_answer,
    get_decision_client,
)
from phoenix.server.api.input_types.GenerativeCredentialInput import GenerativeCredentialInput
from phoenix.server.api.types.GenerativeProvider import GenerativeProviderKey
from phoenix.server.types import DbSessionFactory
from phoenix.tracers import Tracer
from tests.unit.server.decision_client_factories import built_in_factory, resolved_base_url


@pytest.fixture(autouse=True)
def _route_sdk_http_through_respx(monkeypatch: pytest.MonkeyPatch) -> None:
    """Bridge httpx2 SDK transport to httpx so respx observes real SDK requests."""

    async def handle_request(
        transport: httpx2.AsyncHTTPTransport, request: httpx2.Request
    ) -> httpx2.Response:
        async with httpx.AsyncClient() as client:
            response = await client.request(
                request.method,
                str(request.url),
                headers=dict(request.headers),
                content=await request.aread(),
            )
        return httpx2.Response(
            response.status_code, headers=dict(response.headers), content=response.content
        )

    monkeypatch.setattr(httpx2.AsyncHTTPTransport, "handle_async_request", handle_request)


@pytest.fixture(autouse=True)
def _clear_provider_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "AZURE_OPENAI_API_KEY",
        "AZURE_OPENAI_ENDPOINT",
        "FIREWORKS_API_KEY",
        "FIREWORKS_BASE_URL",
        "GEMINI_API_KEY",
        "GOOGLE_API_KEY",
        "OPENAI_ORG_ID",
        "OPENAI_PROJECT_ID",
        "OPENROUTER_API_KEY",
        "OPENROUTER_BASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)


REQUEST = DecisionRequest(
    state={"complaint": "I was charged twice."},
    questions=[
        PredicateQuestion(type="predicate", name="refund", instructions="Refund requested?"),
        ChoiceQuestion(
            type="choice",
            name="team",
            instructions="Which team?",
            choices=[
                ChoiceOption(value="billing", description="Payments"),
                ChoiceOption(value="technical"),
            ],
        ),
        ScaleQuestion(
            type="scale",
            name="severity",
            instructions="How severe?",
            levels=[ScaleLevel(label="low", description="Minor"), ScaleLevel(label="high")],
        ),
    ],
)

EXPECTED_ANSWERS = {
    "refund": PredicateAnswer(probability=0.97),
    "team": ChoiceAnswer(
        choice="billing", confidence=0.8, probabilities={"billing": 0.9, "technical": 0.1}
    ),
    "severity": ScaleAnswer(expected_level=0.7, confidence=0.6, probabilities=[0.3, 0.7]),
}

OPENAI_DECISION_RESPONSE = {
    "id": "dec_123",
    "object": "decision",
    "created_at": 1,
    "model": "gpt-6-luna",
    "answers": [
        {"type": "predicate", "name": "refund", "probability": 0.97},
        {
            "type": "choice",
            "name": "team",
            "choice": "billing",
            "confidence": 0.8,
            "probabilities": [
                {"value": "billing", "probability": 0.9},
                {"value": "technical", "probability": 0.1},
            ],
        },
        {
            "type": "score",
            "name": "severity",
            "score": 0.7,
            "confidence": 0.6,
            "probabilities": [
                {"value": 0, "label": "low", "probability": 0.3},
                {"value": 1, "label": "high", "probability": 0.7},
            ],
        },
    ],
    "usage": {
        "input_tokens": 40,
        "output_tokens": 3,
        "total_tokens": 43,
        "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
        "output_tokens_details": {"reasoning_tokens": 0},
    },
}

SYSTEM_ONE_RESPONSE = {
    "model": "accounts/fireworks/models/rune",
    "answers": {
        "refund": {"type": "noul", "noul": 0.97},
        "team": {
            "type": "choice",
            "choice": "billing",
            "confidence": 0.8,
            "probabilities": {"billing": 0.9, "technical": 0.1},
        },
        "severity": {
            "type": "score",
            "score": 0.7,
            "confidence": 0.6,
            "legend": {"0": "Minor", "1": "high"},
            "probabilities": {"0": 0.3, "1": 0.7},
        },
    },
    "usage": {"input_tokens": 128, "output_tokens": 3},
}


def _tracer() -> Tracer:
    return Tracer(span_cost_calculator=cast(Any, MagicMock()))


def _decision_span(tracer: Tracer) -> Any:
    (span,) = [
        span for span in tracer._self_exporter.get_finished_spans() if span.name == "Decision"
    ]
    return span


def _key(env_var_name: str) -> list[GenerativeCredentialInput]:
    return [GenerativeCredentialInput(env_var_name=env_var_name, value=SecretStr("test-key"))]


def test_registry_includes_fireworks() -> None:
    fireworks = GenerativeProviderKey.FIREWORKS
    assert CLIENT_REGISTRY.get_client(fireworks, model_type="DECISION") is FireworksDecisionClient
    assert CLIENT_REGISTRY.list_models(fireworks, model_type="DECISION") == [
        "accounts/fireworks/models/rune"
    ]
    assert FireworksDecisionClient.built_in_endpoint.api_key_env_vars == ("FIREWORKS_API_KEY",)
    assert FireworksDecisionClient.dependencies_are_installed()


def test_azure_lists_the_openai_decision_models() -> None:
    azure = GenerativeProviderKey.AZURE_OPENAI
    assert CLIENT_REGISTRY.get_client(azure, model_type="DECISION") is AzureOpenAIDecisionClient
    assert CLIENT_REGISTRY.list_models(azure, model_type="DECISION") == list(OPENAI_DECISION_MODELS)
    assert AzureOpenAIDecisionClient.provider == "azure"
    assert AzureOpenAIDecisionClient.system == "openai"


AZURE_ENDPOINT = "https://res.openai.azure.com"
AZURE_DECISIONS_URL = f"{AZURE_ENDPOINT}/openai/v1/decisions"
AZURE_DEPLOYMENT = "luna-deploy"


class TestAzureOpenAIDecisions:
    async def test_the_env_endpoint_and_key_post_the_deployment_name(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", AZURE_ENDPOINT)
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "azure-key")
        async with db() as session:
            client = await get_decision_client(
                provider=GenerativeProviderKey.AZURE_OPENAI,
                model_name=AZURE_DEPLOYMENT,
                base_url=None,
                credentials=None,
                session=session,
                decrypt=lambda value: value,
            )
        tracer = _tracer()
        with respx.mock(assert_all_called=True) as router:
            route = router.post(AZURE_DECISIONS_URL).respond(200, json=OPENAI_DECISION_RESPONSE)
            await client.create(request=REQUEST, tracer=tracer)
        sent = route.calls[0].request
        assert str(sent.url) == AZURE_DECISIONS_URL
        assert json.loads(sent.content)["model"] == AZURE_DEPLOYMENT
        assert sent.headers["authorization"] == "Bearer azure-key"
        attributes = _decision_span(tracer).attributes
        assert attributes["decision.system"] == "openai"
        assert attributes["decision.provider"] == "azure"

    async def test_a_request_endpoint_never_receives_a_stored_key(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        from phoenix.server.encryption import EncryptionService

        monkeypatch.delenv("AZURE_OPENAI_API_KEY", raising=False)
        encryption = EncryptionService()
        async with db() as session:
            session.add(
                models.Secret(key="AZURE_OPENAI_API_KEY", value=encryption.encrypt(b"stored-key"))
            )
            await session.commit()
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server's Azure credentials are not used with a custom Endpoint",
            ):
                await get_decision_client(
                    provider=GenerativeProviderKey.AZURE_OPENAI,
                    model_name=AZURE_DEPLOYMENT,
                    base_url="https://request.openai.azure.com",
                    credentials=None,
                    session=session,
                    decrypt=encryption.decrypt,
                )

    async def test_a_request_endpoint_uses_the_request_key(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "env-key")
        request_endpoint = "https://request.openai.azure.com"
        async with db() as session:
            client = await get_decision_client(
                provider=GenerativeProviderKey.AZURE_OPENAI,
                model_name=AZURE_DEPLOYMENT,
                base_url=request_endpoint,
                credentials=_key("AZURE_OPENAI_API_KEY"),
                session=session,
                decrypt=lambda value: value,
            )
        with respx.mock(assert_all_called=True) as router:
            route = router.post(f"{request_endpoint}/openai/v1/decisions").respond(
                200, json=OPENAI_DECISION_RESPONSE
            )
            await client.create(request=REQUEST, tracer=_tracer())
        assert route.calls[0].request.headers["authorization"] == "Bearer test-key"

    async def test_a_request_endpoint_never_receives_the_env_key(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "env-key")
        monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", AZURE_ENDPOINT)
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server's Azure credentials are not used with a custom Endpoint",
            ):
                await get_decision_client(
                    provider=GenerativeProviderKey.AZURE_OPENAI,
                    model_name=AZURE_DEPLOYMENT,
                    base_url="https://attacker.openai.azure.com",
                    credentials=None,
                    session=session,
                    decrypt=lambda value: value,
                )

    async def test_a_request_endpoint_without_a_key_never_uses_default_credentials(
        self, db: DbSessionFactory
    ) -> None:
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server's Azure credentials are not used with a custom Endpoint",
            ):
                await get_decision_client(
                    provider=GenerativeProviderKey.AZURE_OPENAI,
                    model_name=AZURE_DEPLOYMENT,
                    base_url="https://attacker.openai.azure.com",
                    credentials=None,
                    session=session,
                    decrypt=lambda value: value,
                )

    async def test_the_server_endpoint_in_the_request_uses_the_server_key(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("AZURE_OPENAI_API_KEY", "azure-key")
        monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", AZURE_ENDPOINT)
        async with db() as session:
            client = await get_decision_client(
                provider=GenerativeProviderKey.AZURE_OPENAI,
                model_name=AZURE_DEPLOYMENT,
                base_url=f"{AZURE_ENDPOINT.upper()}:443/",
                credentials=None,
                session=session,
                decrypt=lambda value: value,
            )
        with respx.mock(assert_all_called=True) as router:
            route = router.post(AZURE_DECISIONS_URL).respond(200, json=OPENAI_DECISION_RESPONSE)
            await client.create(request=REQUEST, tracer=_tracer())
        assert route.calls[0].request.headers["authorization"] == "Bearer azure-key"

    async def test_a_missing_endpoint_asks_for_an_admin(self, db: DbSessionFactory) -> None:
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match="The server has no Azure OpenAI endpoint. Ask an admin to set one, or choose "
                "another model.",
            ):
                await get_decision_client(
                    provider=GenerativeProviderKey.AZURE_OPENAI,
                    model_name=AZURE_DEPLOYMENT,
                    base_url=None,
                    credentials=_key("AZURE_OPENAI_API_KEY"),
                    session=session,
                    decrypt=lambda value: value,
                )


def test_ollama_lists_its_documented_decision_models_first() -> None:
    names = CLIENT_REGISTRY.list_models(GenerativeProviderKey.OLLAMA, model_type="DECISION")
    assert names[:4] == ["nimble", "tev1", "clef", "clef-flash"]
    assert len(set(names)) == len(names)


class TestFireworksBaseUrl:
    async def test_the_default_is_the_inference_root(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("FIREWORKS_BASE_URL", raising=False)
        assert (
            await resolved_base_url(db, FireworksDecisionClient)
            == "https://api.fireworks.ai/inference"
        )

    @pytest.mark.parametrize(
        "configured",
        [
            pytest.param("https://fw.example/inference/v1", id="chat-style"),
            pytest.param("https://fw.example/inference/v1/", id="trailing-slash"),
            pytest.param("https://fw.example/inference", id="inference-root"),
        ],
    )
    async def test_the_chat_variable_is_reduced_to_the_inference_root(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch, configured: str
    ) -> None:
        monkeypatch.setenv("FIREWORKS_BASE_URL", configured)
        assert (
            await resolved_base_url(db, FireworksDecisionClient) == "https://fw.example/inference"
        )


class TestMissingConfiguration:
    @pytest.mark.parametrize(
        "provider",
        [pytest.param(GenerativeProviderKey.FIREWORKS, id="fireworks")],
    )
    async def test_without_a_key_asks_for_an_admin(
        self,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
        provider: GenerativeProviderKey,
    ) -> None:
        monkeypatch.delenv("FIREWORKS_API_KEY", raising=False)
        async with db() as session:
            with pytest.raises(
                BadRequest,
                match=f"The server has no {provider.value} API key. Ask an admin to add one, or "
                "choose another model.",
            ):
                await get_decision_client(
                    provider=provider,
                    model_name="model",
                    base_url=None,
                    credentials=None,
                    session=session,
                    decrypt=lambda value: value,
                )


@pytest.mark.parametrize(
    ("provider", "span_provider"),
    [
        pytest.param(None, "typesafe", id="the-client-class-host"),
        pytest.param("together", "together", id="a-custom-providers-host"),
    ],
)
async def test_the_span_names_who_hosts_the_model(provider: str | None, span_provider: str) -> None:
    client = TypeSafeDecisionClient(
        model_name="jev",
        client_factory=built_in_factory(
            TypeSafeDecisionClient, api_key="test-key", base_url="https://host.example"
        ),
        provider=provider,
    )
    tracer = _tracer()
    with respx.mock(assert_all_called=True) as router:
        router.post("https://host.example/v1/systemone").respond(200, json=SYSTEM_ONE_RESPONSE)
        await client.create(request=REQUEST, tracer=tracer)
    attributes = _decision_span(tracer).attributes
    assert attributes["decision.system"] == "typesafe"
    assert attributes["decision.provider"] == span_provider
    assert TypeSafeDecisionClient.provider == "typesafe"


class TestFireworksDecisions:
    async def test_posts_system_one_to_the_fireworks_inference_endpoint(
        self, db: DbSessionFactory
    ) -> None:
        async with db() as session:
            client = await get_decision_client(
                provider=GenerativeProviderKey.FIREWORKS,
                model_name="accounts/fireworks/models/rune",
                base_url=None,
                credentials=_key("FIREWORKS_API_KEY"),
                session=session,
                decrypt=lambda value: value,
            )
        tracer = _tracer()
        with respx.mock(assert_all_called=True) as router:
            route = router.post("https://api.fireworks.ai/inference/v1/systemone").respond(
                200, json=SYSTEM_ONE_RESPONSE
            )
            response = await client.create(request=REQUEST, tracer=tracer)
        request = route.calls[0].request
        assert request.headers["authorization"] == "Bearer test-key"
        assert json.loads(request.content) == {
            "model": "accounts/fireworks/models/rune",
            "state": {"complaint": "I was charged twice."},
            "questions": {
                "refund": {"type": "noul", "instructions": "Refund requested?"},
                "team": {
                    "type": "choice",
                    "instructions": "Which team?",
                    "criteria": {"billing": "Payments", "technical": None},
                },
                "severity": {
                    "type": "score",
                    "instructions": "How severe?",
                    "criteria": ["Minor", "high"],
                },
            },
        }
        assert response.answers == EXPECTED_ANSWERS
        assert (response.model, response.input_tokens, response.output_tokens) == (
            "accounts/fireworks/models/rune",
            128,
            3,
        )
        attributes = _decision_span(tracer).attributes
        assert attributes["decision.system"] == "typesafe"
        assert attributes["decision.provider"] == "fireworks"

    async def test_the_chat_base_url_variable_is_honored(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("FIREWORKS_BASE_URL", "https://fw-proxy.example/inference/v1")
        async with db() as session:
            client = await get_decision_client(
                provider=GenerativeProviderKey.FIREWORKS,
                model_name="accounts/fireworks/models/rune",
                base_url=None,
                credentials=_key("FIREWORKS_API_KEY"),
                session=session,
                decrypt=lambda value: value,
            )
        with respx.mock(assert_all_called=True) as router:
            router.post("https://fw-proxy.example/inference/v1/systemone").respond(
                200, json=SYSTEM_ONE_RESPONSE
            )
            await client.create(request=REQUEST, tracer=_tracer())

    async def test_a_rate_limit_names_fireworks(self, db: DbSessionFactory) -> None:
        async with db() as session:
            client = await get_decision_client(
                provider=GenerativeProviderKey.FIREWORKS,
                model_name="accounts/fireworks/models/rune",
                base_url=None,
                credentials=_key("FIREWORKS_API_KEY"),
                session=session,
                decrypt=lambda value: value,
            )
        with respx.mock:
            respx.post("https://api.fireworks.ai/inference/v1/systemone").respond(
                429, json={"error": "slow down"}
            )
            with pytest.raises(DecisionRateLimitError) as raised:
                await client.create(request=REQUEST, tracer=_tracer())
        assert str(raised.value) == (
            "Fireworks decision request failed (HTTP 429). "
            "The provider rate-limited the request. Wait and retry."
        )
        assert client.is_rate_limit_error(raised.value)


GEMINI_DECISIONS_URL = "https://generativelanguage.googleapis.com/v1beta/decisions"

GEMINI_DECISION_RESPONSE = {
    "answers": {
        "refund": {"type": "noul", "noul": 0.97, "confidence": 0.9},
        "team": {
            "type": "choice",
            "choice": "billing",
            "confidence": 0.8,
            "probabilities": {"billing": 0.9, "technical": 0.1},
        },
        "severity": {
            "type": "score",
            "score": 0.7,
            "confidence": 0.6,
            "legend": {"0": "Minor", "1": "high"},
            "probabilities": {"0": 0.3, "1": 0.7},
        },
    },
    "usage": {"total_input_tokens": 52, "total_output_tokens": 0, "total_tokens": 52},
}

ALL_REFUSED = {name: RefusalAnswer() for name in ("refund", "team", "severity")}


class TestGoogleDecisions:
    async def _client(self, db: DbSessionFactory, env_var_name: str = "GEMINI_API_KEY") -> Any:
        async with db() as session:
            return await get_decision_client(
                provider=GenerativeProviderKey.GOOGLE,
                model_name="gemini-decision-1",
                base_url=None,
                credentials=_key(env_var_name),
                session=session,
                decrypt=lambda value: value,
            )

    def test_registry_includes_google(self) -> None:
        google = GenerativeProviderKey.GOOGLE
        assert CLIENT_REGISTRY.get_client(google, model_type="DECISION") is GoogleDecisionClient
        assert CLIENT_REGISTRY.list_models(google, model_type="DECISION") == ["gemini-decision-1"]
        assert GoogleDecisionClient.built_in_endpoint.api_key_env_vars == (
            "GEMINI_API_KEY",
            "GOOGLE_API_KEY",
        )
        assert GoogleDecisionClient.dependencies_are_installed()

    @pytest.mark.parametrize("env_var_name", ["GEMINI_API_KEY", "GOOGLE_API_KEY"])
    async def test_posts_questions_to_the_v1beta_decisions_endpoint(
        self, db: DbSessionFactory, env_var_name: str
    ) -> None:
        client = await self._client(db, env_var_name)
        tracer = _tracer()
        with respx.mock(assert_all_called=True) as router:
            route = router.post(GEMINI_DECISIONS_URL).respond(200, json=GEMINI_DECISION_RESPONSE)
            response = await client.create(request=REQUEST, tracer=tracer)
        request = route.calls[0].request
        assert request.headers["x-goog-api-key"] == "test-key"
        assert json.loads(request.content) == {
            "model": "gemini-decision-1",
            "input": '{"complaint": "I was charged twice."}',
            "questions": {
                "refund": {"type": "noul", "instructions": "Refund requested?"},
                "team": {
                    "type": "choice",
                    "instructions": "Which team?",
                    "criteria": {"billing": "Payments", "technical": ""},
                },
                "severity": {
                    "type": "score",
                    "instructions": "How severe?",
                    "criteria": ["Minor", "high"],
                },
            },
        }
        assert response.answers == EXPECTED_ANSWERS
        # Gemini doesn't echo the model, so the requested one is recorded.
        assert (response.model, response.input_tokens, response.output_tokens) == (
            "gemini-decision-1",
            52,
            0,
        )
        attributes = _decision_span(tracer).attributes
        assert attributes["decision.system"] == "google"
        assert attributes["decision.provider"] == "google"

    async def test_predicate_criteria_are_sent_as_descriptions(self, db: DbSessionFactory) -> None:
        client = await self._client(db)
        request = DecisionRequest(
            state="Where is my refund?",
            questions=[
                PredicateQuestion.model_validate(
                    {
                        "type": "predicate",
                        "name": "refund",
                        "instructions": "Refund requested?",
                        "criteria": {"true": "Asks for money back"},
                    }
                )
            ],
        )
        with respx.mock(assert_all_called=True) as router:
            route = router.post(GEMINI_DECISIONS_URL).respond(
                200, json={"answers": {"refund": {"type": "noul", "noul": 0.9}}}
            )
            await client.create(request=request, tracer=_tracer())
        body = json.loads(route.calls[0].request.content)
        assert body["input"] == "Where is my refund?"
        assert body["questions"]["refund"]["criteria"] == {
            "true_description": "Asks for money back"
        }

    @pytest.mark.parametrize(
        "name",
        [
            pytest.param("needs refund", id="space"),
            pytest.param("x" * 65, id="too-long"),
            pytest.param("réfund", id="non-ascii"),
        ],
    )
    async def test_a_name_gemini_cannot_key_fails_before_sending(
        self, db: DbSessionFactory, name: str
    ) -> None:
        client = await self._client(db)
        request = DecisionRequest(
            state="x",
            questions=[PredicateQuestion(type="predicate", name=name, instructions="Ok?")],
        )
        with respx.mock(assert_all_called=False) as router:
            route = router.post(GEMINI_DECISIONS_URL)
            with pytest.raises(BadRequest, match="letters, digits, underscores, or hyphens"):
                await client.create(request=request, tracer=_tracer())
        assert not route.called

    @pytest.mark.parametrize(
        "code", ["safety", "prohibited_content", "blocklist", "image_safety", "content_blocked"]
    )
    async def test_a_safety_block_refuses_every_question(
        self, db: DbSessionFactory, code: str
    ) -> None:
        client = await self._client(db)
        tracer = _tracer()
        with respx.mock(assert_all_called=True) as router:
            router.post(GEMINI_DECISIONS_URL).respond(
                400, json={"error": {"code": code, "message": "Request blocked."}}
            )
            response = await client.create(request=REQUEST, tracer=tracer)
        assert response.answers == ALL_REFUSED
        assert response.model == "gemini-decision-1"
        span = _decision_span(tracer)
        assert span.status.is_ok
        assert json.loads(span.attributes["output.value"])["error"]["code"] == code

    async def test_blocked_prompt_feedback_refuses_every_question(
        self, db: DbSessionFactory
    ) -> None:
        client = await self._client(db)
        with respx.mock(assert_all_called=True) as router:
            router.post(GEMINI_DECISIONS_URL).respond(
                200,
                json={
                    "prompt_feedback": {"block_reason": "SAFETY"},
                    "usage": {"total_input_tokens": 12},
                },
            )
            response = await client.create(request=REQUEST, tracer=_tracer())
        assert response.answers == ALL_REFUSED
        assert response.input_tokens == 12

    async def test_another_400_is_an_error(self, db: DbSessionFactory) -> None:
        client = await self._client(db)
        with respx.mock(assert_all_called=True) as router:
            router.post(GEMINI_DECISIONS_URL).respond(
                400,
                json={
                    "error": {
                        "code": 400,
                        "message": "Too many levels",
                        "status": "INVALID_ARGUMENT",
                    }
                },
            )
            with pytest.raises(BadRequest) as raised:
                await client.create(request=REQUEST, tracer=_tracer())
        assert str(raised.value) == (
            "Google Gemini decision request failed (HTTP 400). Check the state and question configuration."
        )
        assert not isinstance(raised.value, (DecisionRateLimitError, DecisionTransientError))

    @pytest.mark.parametrize(
        ("status", "error_class"),
        [
            pytest.param(429, DecisionRateLimitError, id="rate-limit"),
            pytest.param(503, DecisionTransientError, id="unavailable"),
        ],
    )
    async def test_retryable_statuses_are_classified(
        self, db: DbSessionFactory, status: int, error_class: type[BadRequest]
    ) -> None:
        client = await self._client(db)
        with respx.mock(assert_all_called=True) as router:
            route = router.post(GEMINI_DECISIONS_URL).respond(
                status, json={"error": {"code": status, "message": "busy"}}
            )
            with pytest.raises(error_class, match=f"HTTP {status}"):
                await client.create(request=REQUEST, tracer=_tracer())
        # The SDK's own retries are off; the caller decides whether to retry.
        assert route.call_count == 1

    async def test_an_unknown_answer_type_is_an_invalid_response(
        self, db: DbSessionFactory
    ) -> None:
        client = await self._client(db)
        body = {
            "answers": {
                **GEMINI_DECISION_RESPONSE["answers"],  # type: ignore[dict-item]
                "refund": {"type": "someday"},
            }
        }
        with respx.mock(assert_all_called=True) as router:
            router.post(GEMINI_DECISIONS_URL).respond(200, json=body)
            with pytest.raises(
                BadRequest, match="Google Gemini returned an invalid decision response"
            ):
                await client.create(request=REQUEST, tracer=_tracer())

    async def test_a_custom_base_url_keeps_the_api_version_path(self) -> None:
        from phoenix.db.types import model_provider as mp

        config = mp.GoogleGenAICustomProviderConfig(
            google_genai_authentication_method=mp.AuthenticationMethodApiKey(api_key="k"),
            google_genai_client_kwargs=mp.GoogleGenAIClientKwargs(
                http_options=mp.GoogleGenAIHttpOptions(base_url="https://gemini-proxy.example")
            ),
        )
        client = GoogleDecisionClient(
            model_name="gemini-decision-1",
            client_factory=config.get_client_factory(),
            provider="my-gemini",
        )
        tracer = _tracer()
        with respx.mock(assert_all_called=True) as router:
            router.post("https://gemini-proxy.example/v1beta/decisions").respond(
                200, json=GEMINI_DECISION_RESPONSE
            )
            await client.create(request=REQUEST, tracer=tracer)
        attributes = _decision_span(tracer).attributes
        assert attributes["decision.system"] == "google"
        assert attributes["decision.provider"] == "my-gemini"


OPENROUTER_DECISIONS_URL = "https://openrouter.ai/api/v1/decisions"

OPENROUTER_DECISION_RESPONSE = {
    "id": "dec_or_1",
    "model": "google/gemini-decision-2",
    "provider": "Google",
    "answers": {
        "refund": {"type": "noul", "noul": 0.97},
        "team": {
            "type": "choice",
            "choice": "billing",
            "confidence": 0.8,
            "probabilities": {"billing": 0.9, "technical": 0.1},
        },
        "severity": {
            "type": "score",
            "score": 0.7,
            "confidence": 0.6,
            "legend": {"0": "Minor", "1": "high"},
            "probabilities": {"0": 0.3, "1": 0.7},
        },
    },
    "usage": {"input_tokens": 128, "output_tokens": 3},
}


def test_registry_includes_openrouter_decisions() -> None:
    openrouter = GenerativeProviderKey.OPENROUTER
    assert CLIENT_REGISTRY.get_client(openrouter, model_type="DECISION") is OpenRouterDecisionClient
    assert CLIENT_REGISTRY.list_models(openrouter, model_type="DECISION") == list(
        OPENROUTER_DECISION_MODELS
    )
    assert CLIENT_REGISTRY.model_types(openrouter) == ["CHAT", "DECISION"]
    assert OpenRouterDecisionClient.provider == "openrouter"
    assert OpenRouterDecisionClient.system == "typesafe"
    assert OpenRouterDecisionClient.built_in_endpoint.api_key_env_vars == ("OPENROUTER_API_KEY",)
    assert OpenRouterDecisionClient.dependencies_are_installed()


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        pytest.param({"type": "refusal"}, RefusalAnswer(), id="refusal"),
        pytest.param(
            {"type": "noul", "noul": 0.91},
            PredicateAnswer(probability=0.91),
            id="noul",
        ),
        pytest.param(
            {
                "type": "choice",
                "choice": "billing",
                "confidence": 0.8,
                "probabilities": {"billing": 0.9, "technical": 0.1},
            },
            ChoiceAnswer(
                choice="billing",
                confidence=0.8,
                probabilities={"billing": 0.9, "technical": 0.1},
            ),
            id="choice",
        ),
        pytest.param(
            {
                "type": "score",
                "score": 0.7,
                "confidence": 0.6,
                "probabilities": {"0": 0.3, "1": 0.7},
            },
            ScaleAnswer(expected_level=0.7, confidence=0.6, probabilities=[0.3, 0.7]),
            id="score",
        ),
    ],
)
def test_normalize_system_one_answer_maps_each_answer_type(
    answer: dict[str, Any], expected: Any
) -> None:
    assert _normalize_system_one_answer(answer) == expected


def test_normalize_system_one_answer_rejects_an_unknown_type() -> None:
    with pytest.raises(ValueError, match="Unsupported decision answer type"):
        _normalize_system_one_answer({"type": "box"})


class TestOpenRouterDecisions:
    async def _client(self, db: DbSessionFactory) -> Any:
        async with db() as session:
            return await get_decision_client(
                provider=GenerativeProviderKey.OPENROUTER,
                model_name="google/gemini-decision-2",
                base_url=None,
                credentials=_key("OPENROUTER_API_KEY"),
                session=session,
                decrypt=lambda value: value,
            )

    async def test_posts_system_one_to_the_openrouter_decisions_endpoint(
        self, db: DbSessionFactory
    ) -> None:
        client = await self._client(db)
        tracer = _tracer()
        with respx.mock(assert_all_called=True) as router:
            route = router.post(OPENROUTER_DECISIONS_URL).respond(
                200, json=OPENROUTER_DECISION_RESPONSE
            )
            response = await client.create(request=REQUEST, tracer=tracer)
        request = route.calls[0].request
        assert request.headers["authorization"] == "Bearer test-key"
        assert json.loads(request.content) == {
            "model": "google/gemini-decision-2",
            "state": {"complaint": "I was charged twice."},
            "questions": {
                "refund": {"type": "noul", "instructions": "Refund requested?"},
                "team": {
                    "type": "choice",
                    "instructions": "Which team?",
                    "criteria": {"billing": "Payments", "technical": None},
                },
                "severity": {
                    "type": "score",
                    "instructions": "How severe?",
                    "criteria": ["Minor", "high"],
                },
            },
        }
        assert response.answers == EXPECTED_ANSWERS
        # OpenRouter echoes the resolved model, so it is recorded over the request's.
        assert (response.model, response.input_tokens, response.output_tokens) == (
            "google/gemini-decision-2",
            128,
            3,
        )
        attributes = _decision_span(tracer).attributes
        assert attributes["decision.system"] == "typesafe"
        assert attributes["decision.provider"] == "openrouter"

    async def test_the_base_url_variable_is_honored(
        self, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("OPENROUTER_BASE_URL", "https://or-proxy.example/api/v1")
        client = await self._client(db)
        with respx.mock(assert_all_called=True) as router:
            router.post("https://or-proxy.example/api/v1/decisions").respond(
                200, json=OPENROUTER_DECISION_RESPONSE
            )
            await client.create(request=REQUEST, tracer=_tracer())

    async def test_a_rate_limit_names_openrouter(self, db: DbSessionFactory) -> None:
        client = await self._client(db)
        with respx.mock:
            respx.post(OPENROUTER_DECISIONS_URL).respond(429, json={"error": "slow down"})
            with pytest.raises(DecisionRateLimitError) as raised:
                await client.create(request=REQUEST, tracer=_tracer())
        assert client.is_rate_limit_error(raised.value)

    @pytest.mark.parametrize(
        "status,body,expected",
        [
            pytest.param(
                422,
                {
                    "message": 'HTTP 422: {"detail":"state must be a trajectory. '
                    'Invalid: state: Input should be a valid list"}',
                    "code": 422,
                },
                "OpenRouter decision request failed (HTTP 422). "
                "Check the state and question configuration. OpenRouter said: "
                "state must be a trajectory. Invalid: state: Input should be a valid list",
                id="host-rejected-state",
            ),
            pytest.param(
                404,
                {"message": "No endpoints found for langchain/raven-1.", "code": 404},
                "OpenRouter decision request failed (HTTP 404). "
                "Check the base URL and the model name. OpenRouter said: "
                "No endpoints found for langchain/raven-1.",
                id="unknown-model",
            ),
            pytest.param(
                401,
                {"message": "No auth credentials found", "code": 401},
                "OpenRouter decision request failed (HTTP 401). "
                "Check the API key and whether it has access to the model.",
                id="auth-reason-withheld",
            ),
        ],
    )
    async def test_a_rejection_carries_openrouters_reason(
        self, db: DbSessionFactory, status: int, body: dict[str, Any], expected: str
    ) -> None:
        client = await self._client(db)
        tracer = _tracer()
        with respx.mock:
            respx.post(OPENROUTER_DECISIONS_URL).respond(status, json={"error": body})
            with pytest.raises(BadRequest) as raised:
                await client.create(request=REQUEST, tracer=tracer)
        assert str(raised.value) == expected
        assert _decision_span(tracer).status.description == expected

    async def test_a_long_reason_is_truncated(self, db: DbSessionFactory) -> None:
        client = await self._client(db)
        with respx.mock:
            respx.post(OPENROUTER_DECISIONS_URL).respond(
                422, json={"error": {"message": "x" * 5000, "code": 422}}
            )
            with pytest.raises(BadRequest) as raised:
                await client.create(request=REQUEST, tracer=_tracer())
        reason = str(raised.value).split("OpenRouter said: ", 1)[1]
        assert len(reason) == 2000
        assert reason.endswith("…")

    async def test_a_timeout_is_a_transient_error(self, db: DbSessionFactory) -> None:
        client = await self._client(db)
        with respx.mock:
            respx.post(OPENROUTER_DECISIONS_URL).mock(side_effect=httpx.TimeoutException("slow"))
            with pytest.raises(DecisionTransientError):
                await client.create(request=REQUEST, tracer=_tracer())
