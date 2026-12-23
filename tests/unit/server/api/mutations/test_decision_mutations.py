import importlib.util
import json
from typing import Any, Optional, cast
from unittest.mock import MagicMock

import httpx
import httpx2
import pytest
import respx
from cryptography.fernet import Fernet
from sqlalchemy import select
from strawberry.relay import GlobalID

from phoenix.db import models
from phoenix.db.types import model_provider as mp
from phoenix.db.types.decisions import PredicateCriteria, PredicateQuestion
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.api.helpers.builtin_providers import PLACEHOLDER_API_KEY
from phoenix.server.api.helpers.client_registry import CLIENT_REGISTRY
from phoenix.server.api.helpers.decision_clients import (
    OPENAI_DECISION_MODELS,
    TYPESAFE_DECISION_MODELS,
    AzureOpenAIDecisionClient,
    DecisionRateLimitError,
    DecisionRequest,
    DecisionTransientError,
    FireworksDecisionClient,
    GoogleDecisionClient,
    OllamaDecisionClient,
    OpenAIDecisionClient,
    OpenRouterDecisionClient,
    TypeSafeDecisionClient,
)
from phoenix.server.api.types.GenerativeProvider import GenerativeProviderKey
from phoenix.server.types import DbSessionFactory
from phoenix.tracers import Tracer
from tests.unit.graphql import AsyncGraphQLClient
from tests.unit.server.decision_client_factories import built_in_factory

CHECK_MODEL = "test-credential-check-0badc0de"


@pytest.fixture(autouse=True)
def _pin_credential_check_model(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin the endpoint check's random model name so canned rejections can name it."""
    monkeypatch.setattr(
        "phoenix.server.api.mutations.generative_model_custom_provider_mutations.token_hex",
        lambda nbytes=None: "0badc0de",
    )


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


DEPARTMENT = {
    "choice": {
        "name": "department",
        "instructions": "Which team should handle this?",
        "choices": [
            {"value": "billing", "description": "Payments"},
            {"value": "technical", "description": "Bugs"},
        ],
    }
}
URGENT = {"predicate": {"name": "urgent", "instructions": "Is this urgent?"}}
SEVERITY = {
    "scale": {
        "name": "severity",
        "instructions": "How severe is this?",
        "levels": [{"label": "low", "description": "Low"}, {"label": "high"}],
    }
}
QUESTIONS = [DEPARTMENT, URGENT, SEVERITY]


def renamed(question: dict[str, Any], name: str) -> dict[str, Any]:
    """``question`` asked under a different name."""
    ((kind, body),) = question.items()
    return {kind: {**body, "name": name}}


def text_state(message: str) -> dict[str, Any]:
    """Run fields for one ``message`` variable rendered as the whole text state."""
    return {
        "templateFormat": "MUSTACHE",
        "state": {"text": "{{message}}"},
        "variables": {"message": message},
    }


# Run fields whose state is a JSON object with one variable.
OBJECT_STATE = {
    "templateFormat": "MUSTACHE",
    "state": {"json": {"complaint": "{{complaint}}"}},
    "variables": {"complaint": "I was charged twice."},
}


# What System One receives for QUESTIONS: a scale level without a description sends its label.
TYPESAFE_QUESTIONS = {
    "department": {
        "type": "choice",
        "instructions": "Which team should handle this?",
        "criteria": {"billing": "Payments", "technical": "Bugs"},
    },
    "urgent": {"type": "noul", "instructions": "Is this urgent?"},
    "severity": {
        "type": "score",
        "instructions": "How severe is this?",
        "criteria": ["Low", "high"],
    },
}

# The normalized answers both providers' responses below reduce to.
NORMALIZED_ANSWERS = [
    {
        "__typename": "ChoiceAnswer",
        "name": "department",
        "choice": "billing",
        "confidence": 0.9,
        "probabilities": [
            {"value": "billing", "probability": 0.9},
            {"value": "technical", "probability": 0.1},
        ],
    },
    {"__typename": "PredicateAnswer", "name": "urgent", "probability": 0.95},
    {
        "__typename": "ScaleAnswer",
        "name": "severity",
        "expectedLevel": 0.9,
        "confidence": 0.9,
        "probabilities": [{"level": 0, "probability": 0.1}, {"level": 1, "probability": 0.9}],
    },
]

MUTATION = """
mutation($input: RunDecisionInput!) {
  runDecision(input: $input) {
    result {
      model
      usage { inputTokens outputTokens }
      answers {
        __typename
        name
        ... on PredicateAnswer { probability }
        ... on ChoiceAnswer { choice confidence probabilities { value probability } }
        ... on ScaleAnswer { expectedLevel confidence probabilities { level probability } }
      }
    }
    error
    span { id spanKind attributes trace { traceId } }
  }
}
"""


@pytest.mark.parametrize("provider", ["OPENAI", "TYPESAFE"])
async def test_decision_execution(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory, provider: str
) -> None:
    is_openai = provider == "OPENAI"
    model = "gpt-6-luna" if is_openai else "jev-latest"
    answers: Any = (
        [
            {
                "name": "department",
                "type": "choice",
                "choice": "billing",
                "confidence": 0.9,
                "probabilities": [
                    {"value": "billing", "probability": 0.9},
                    {"value": "technical", "probability": 0.1},
                ],
            },
            {"name": "urgent", "type": "predicate", "probability": 0.95},
            {
                "name": "severity",
                "type": "score",
                "score": 0.9,
                "confidence": 0.9,
                "probabilities": [
                    {"label": "0", "value": 0, "probability": 0.1},
                    {"label": "1", "value": 1, "probability": 0.9},
                ],
            },
        ]
        if is_openai
        else {
            "department": {
                "type": "choice",
                "choice": "billing",
                "confidence": 0.9,
                "probabilities": {"billing": 0.9, "technical": 0.1},
            },
            "urgent": {"type": "noul", "noul": 0.95},
            "severity": {
                "type": "score",
                "score": 0.9,
                "confidence": 0.9,
                "legend": {"0": "Low", "1": "High"},
                "probabilities": {"0": 0.1, "1": 0.9},
            },
        }
    )
    endpoint = (
        "https://api.openai.com/v1/decisions"
        if is_openai
        else "https://api.typesafe.ai/v1/systemone"
    )
    with respx.mock(assert_all_called=True) as router:
        route = router.post(endpoint).mock(
            return_value=httpx.Response(
                200,
                json={
                    "model": model,
                    "answers": answers,
                    "usage": {
                        "input_tokens": 123,
                        "output_tokens": 0,
                        **(
                            {
                                "total_tokens": 123,
                                "input_tokens_details": {
                                    "cached_tokens": 0,
                                    "cache_write_tokens": 0,
                                },
                                "output_tokens_details": {"reasoning_tokens": 0},
                            }
                            if is_openai
                            else {}
                        ),
                    },
                },
            )
        )
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": provider,
                            "credentials": [
                                {
                                    "envVarName": "OPENAI_API_KEY"
                                    if is_openai
                                    else "TYPESAFE_API_KEY",
                                    "value": "test-key",
                                }
                            ],
                        }
                    },
                    "modelName": model,
                    **OBJECT_STATE,
                    "questions": QUESTIONS,
                }
            },
        )
        assert result.data and not result.errors
        payload = result.data["runDecision"]
        assert payload["error"] is None
        assert payload["result"]["answers"] == NORMALIZED_ANSWERS
        assert payload["result"]["model"] == model
        assert payload["result"]["usage"] == {"inputTokens": 123, "outputTokens": 0}
        assert payload["span"]["spanKind"] == "decision"
        assert payload["span"]["trace"]["traceId"]
        body = json.loads(route.calls[0].request.content)
        assert route.calls[0].request.headers["authorization"] == "Bearer test-key"
        if is_openai:
            assert body["questions"][1]["type"] == "predicate"
            assert body["questions"][0]["choices"][0]["value"] == "billing"
            assert body["questions"][2]["levels"] == [
                {"label": "low", "description": "Low"},
                {"label": "high"},
            ]
            assert json.loads(body["input"])["complaint"] == "I was charged twice."
        else:
            assert body["questions"] == TYPESAFE_QUESTIONS
            assert body["state"] == {"complaint": "I was charged twice."}
    async with db() as session:
        span = await session.scalar(select(models.Span).where(models.Span.span_kind == "DECISION"))
        assert span is not None
        assert span.attributes["decision"]["token_count"] == {"input": 123, "output": 0}
        assert "llm" not in span.attributes
        assert span.llm_token_count_prompt is None
        assert span.status_code == "OK"


@pytest.mark.parametrize(
    "question,typesafe_answer",
    [
        pytest.param(
            DEPARTMENT,
            {
                "type": "choice",
                "choice": "billing",
                "confidence": 0.9,
                "probabilities": {"billing": 0.9, "technical": 0.1},
            },
            id="choice",
        ),
        pytest.param(
            SEVERITY,
            {
                "type": "score",
                "score": 0.9,
                "confidence": 0.9,
                "legend": {"0": "Low", "1": "High"},
                "probabilities": {"0": 0.1, "1": 0.9},
            },
            id="scale",
        ),
    ],
)
async def test_an_answer_without_confidence_reads_back_as_null(
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
    question: dict[str, Any],
    typesafe_answer: dict[str, Any],
) -> None:
    """No provider SDK leaves confidence out yet, so the normalized answer drops it."""
    normalize = TypeSafeDecisionClient._normalize

    def normalize_without_confidence(answer: Any) -> Any:
        normalized = normalize(answer)
        return type(normalized).model_validate(normalized.model_dump(exclude={"confidence"}))

    monkeypatch.setattr(
        TypeSafeDecisionClient, "_normalize", staticmethod(normalize_without_confidence)
    )
    ((_, body),) = question.items()
    name = body["name"]
    response = {
        "model": "jev-latest",
        "answers": {name: typesafe_answer},
        "usage": {"input_tokens": 20, "output_tokens": 0},
    }
    with respx.mock:
        respx.post("https://api.typesafe.ai/v1/systemone").respond(200, json=response)
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "test-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    **text_state("hello"),
                    "questions": [question],
                }
            },
        )
    assert result.data and not result.errors
    payload = result.data["runDecision"]
    assert payload["error"] is None
    [expected] = [answer for answer in NORMALIZED_ANSWERS if answer["name"] == name]
    assert payload["result"]["answers"] == [{**expected, "confidence": None}]


@pytest.mark.parametrize(
    "status,hint",
    [
        pytest.param(401, "Check the API key", id="unauthorized"),
        pytest.param(500, "unavailable", id="server-error"),
    ],
)
@pytest.mark.parametrize("provider", ["OPENAI", "TYPESAFE"])
async def test_provider_error_is_traced(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory, status: int, hint: str, provider: str
) -> None:
    """Status-to-message mapping is covered in ``test_decision_clients``; this proves the
    wiring: the SDK makes a single attempt, the message and span status carry no upstream
    body, and the request is recorded."""
    is_openai = provider == "OPENAI"
    endpoint = (
        "https://api.openai.com/v1/decisions"
        if is_openai
        else "https://api.typesafe.ai/v1/systemone"
    )
    with respx.mock:
        route = respx.post(endpoint).respond(status, json={"error": "secret upstream detail"})
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": provider,
                            "credentials": [
                                {
                                    "envVarName": "OPENAI_API_KEY"
                                    if is_openai
                                    else "TYPESAFE_API_KEY",
                                    "value": "test-key",
                                }
                            ],
                        }
                    },
                    "modelName": "gpt-6-luna" if is_openai else "jev-latest",
                    **text_state("hello"),
                    "questions": QUESTIONS,
                }
            },
        )
    assert route.call_count == 1
    assert result.data and not result.errors
    payload = result.data["runDecision"]
    assert payload["error"].startswith(
        f"{'OpenAI' if is_openai else 'TypeSafe'} decision request failed (HTTP {status})."
    )
    assert hint in payload["error"]
    assert "secret upstream detail" not in payload["error"]
    assert payload["span"] is not None
    assert payload["result"] is None
    # The span's status is the same user-facing message, not ``BadRequest: ...``.
    async with db() as session:
        span = await session.scalar(select(models.Span).where(models.Span.span_kind == "DECISION"))
        assert span is not None
        assert span.status_code == "ERROR"
        assert span.status_message == payload["error"]
        # Each adapter records the provider request before calling, so it survives a failure.
        sent = json.loads(span.attributes["input"]["value"])
        assert sent["model"] == ("gpt-6-luna" if is_openai else "jev-latest")
        assert sent["input" if is_openai else "state"] == "hello"
        assert len(sent["questions"]) == len(QUESTIONS)


@pytest.mark.parametrize(
    "questions,message",
    [
        pytest.param([], "At least one question is required", id="no-questions"),
        pytest.param(
            [{**URGENT, **DEPARTMENT}],
            "OneOf Input Object 'DecisionQuestionInput' must specify exactly one key.",
            id="two-types",
        ),
        pytest.param(
            [{"choice": {"name": "x", "instructions": "test", "choices": [{"value": "one"}]}}],
            "x needs 2 to 255 choices",
            id="one-choice",
        ),
        pytest.param(
            [
                {
                    "choice": {
                        "name": "x",
                        "instructions": "test",
                        "choices": [{"value": "one"}, {"value": "one"}],
                    }
                }
            ],
            "Choice values for x must be unique",
            id="duplicate-choice",
        ),
        pytest.param(
            [
                {
                    "scale": {
                        "name": "x",
                        "instructions": "test",
                        "levels": [{"label": "a"}, {"label": " "}],
                    }
                }
            ],
            "Level labels for x cannot be empty",
            id="blank-level",
        ),
        pytest.param(
            [URGENT, renamed(DEPARTMENT, "urgent")],
            "Question names must be unique: 'urgent' is repeated",
            id="duplicate-name",
        ),
    ],
)
async def test_invalid_questions_do_not_call_provider(
    gql_client: AsyncGraphQLClient, questions: Any, message: str
) -> None:
    with respx.mock(assert_all_called=False):
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "test-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    **text_state("hello"),
                    "questions": questions,
                }
            },
        )
    assert result.errors and message in result.errors[0].message


@pytest.mark.parametrize(
    "state,questions,expected",
    [
        ("   ", QUESTIONS, "State cannot be empty"),
        (
            "hello",
            [{"predicate": {"name": "q", "instructions": "  "}}],
            "Instructions for q cannot be empty",
        ),
        (
            "hello",
            [{"choice": {"name": "q", "instructions": "x", "choices": [{"value": "one"}]}}],
            "q needs 2 to 255 choices",
        ),
        (
            "hello",
            [URGENT, renamed(SEVERITY, "urgent")],
            "Question names must be unique: 'urgent' is repeated",
        ),
    ],
)
async def test_validation_messages_read_as_sentences(
    gql_client: AsyncGraphQLClient, state: Any, questions: Any, expected: str
) -> None:
    """Pydantic's report is reshaped: no `Value error,` prefix, no union branch tags in
    paths, and no leading colon for request-level problems."""
    result = await gql_client.execute(
        MUTATION,
        variables={
            "input": {
                "connection": {
                    "builtIn": {
                        "providerKey": "TYPESAFE",
                    }
                },
                "modelName": "jev-latest",
                **text_state(state),
                "questions": questions,
            }
        },
    )
    assert result.errors
    message = result.errors[0].message
    assert expected in message
    assert "Value error" not in message
    assert ".predicate." not in message and ".choice." not in message
    assert not message.startswith(":")


async def test_custom_endpoint_cannot_exfiltrate_environment_key(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TYPESAFE_API_KEY", "server-key")
    with respx.mock:
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "baseUrl": "https://untrusted.example/v1",
                        }
                    },
                    "modelName": "jev-latest",
                    **text_state("hello"),
                    "questions": QUESTIONS,
                }
            },
        )
    assert result.errors and "The server's TypeSafe key is not sent to a custom Base URL" in str(
        result.errors
    )


async def test_catalog_keeps_same_name_types_distinct(gql_client: AsyncGraphQLClient) -> None:
    result = await gql_client.execute("""query {
      llm: playgroundModels { name modelType providerKey }
      decision: playgroundModels(input: {modelType: DECISION}) { name modelType providerKey }
      modelProviders { key dependenciesInstalled }
    }""")
    assert result.data and not result.errors
    assert all(model["modelType"] == "CHAT" for model in result.data["llm"])
    assert all(model["modelType"] == "DECISION" for model in result.data["decision"])
    assert {model["providerKey"] for model in result.data["decision"]} == {
        "OPENAI",
        "AZURE_OPENAI",
        "TYPESAFE",
        "FIREWORKS",
        "OLLAMA",
        "GOOGLE",
        "OPENROUTER",
    }
    # ``providerKey`` is optional, so omitting it and passing null both work.
    omitted = await gql_client.execute(
        "query { playgroundModels(input: {}) { name } "
        "decision: playgroundModels(input: {providerKey: null, modelType: DECISION}) { name } }"
    )
    assert omitted.data and not omitted.errors
    assert {model["name"] for model in omitted.data["decision"]} == {
        model["name"] for model in result.data["decision"]
    }
    assert {
        provider["key"]: provider["dependenciesInstalled"]
        for provider in result.data["modelProviders"]
    }["TYPESAFE"]


def test_predicate_criteria_translate_for_each_provider() -> None:
    """System One takes the criteria as is; OpenAI has no criteria field, so they are
    folded into the instructions."""
    request = DecisionRequest(
        state="hello",
        questions=[
            PredicateQuestion(
                type="predicate",
                name="urgent",
                instructions="Urgent?",
                criteria=PredicateCriteria(true="Time sensitive", false="Routine"),
            ),
            PredicateQuestion(
                type="predicate",
                name="spam",
                instructions="Spam?",
                criteria=PredicateCriteria(),
            ),
        ],
    )
    openai_body = OpenAIDecisionClient(
        model_name="gpt-6-luna",
        client_factory=built_in_factory(
            OpenAIDecisionClient, api_key="test", base_url="https://api.openai.com/v1"
        ),
    )._build_request(request)
    urgent, spam = list(openai_body["questions"])
    assert urgent["type"] == "predicate"
    assert urgent["instructions"] == ("Urgent?\nTrue if: Time sensitive\nFalse if: Routine")
    assert spam["instructions"] == "Spam?"
    typesafe_body = TypeSafeDecisionClient(
        model_name="jev-latest",
        client_factory=built_in_factory(
            TypeSafeDecisionClient, api_key="test", base_url="https://api.typesafe.ai"
        ),
    )._build_request(request)
    assert typesafe_body["questions"] == {
        "urgent": {
            "type": "noul",
            "instructions": "Urgent?",
            "criteria": {"true": "Time sensitive", "false": "Routine"},
        },
        "spam": {"type": "noul", "instructions": "Spam?"},
    }


URGENT_NOUL = {"type": "noul", "noul": 0.5}


@pytest.mark.parametrize(
    "answers,usage,validation_error",
    [
        pytest.param({"urgent": URGENT_NOUL}, None, None, id="fails-sdk-parsing"),
        pytest.param(
            {},
            {"input_tokens": 20, "output_tokens": 0},
            "Provider did not return one answer per question",
            id="no-answers",
        ),
        pytest.param(
            {"wrong": URGENT_NOUL},
            {"input_tokens": 20, "output_tokens": 0},
            "Provider did not return one answer per question",
            id="wrong-answer-name",
        ),
    ],
)
async def test_invalid_provider_response_is_traced(
    gql_client: AsyncGraphQLClient,
    db: DbSessionFactory,
    monkeypatch: pytest.MonkeyPatch,
    answers: Any,
    usage: Any,
    validation_error: Optional[str],
) -> None:
    """Each payload is valid except for its one defect. The caller sees one message, so
    the validator is observed to tell a response the SDK rejects from one it rejects."""
    from phoenix.server.api.helpers import decision_clients

    validation_errors: list[str] = []
    validate_answers = decision_clients.validate_answers

    def recording_validate(*args: Any, **kwargs: Any) -> None:
        try:
            validate_answers(*args, **kwargs)
        except ValueError as error:
            validation_errors.append(str(error))
            raise

    monkeypatch.setattr(decision_clients, "validate_answers", recording_validate)
    response = {"model": "jev-latest", "answers": answers, "usage": usage}
    with respx.mock:
        respx.post("https://api.typesafe.ai/v1/systemone").respond(200, json=response)
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "test-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    **text_state("hello"),
                    "questions": [URGENT],
                }
            },
        )
    assert result.data and not result.errors
    payload = result.data["runDecision"]
    assert payload["error"] == "TypeSafe returned an invalid decision response."
    assert payload["result"] is None
    assert validation_errors == ([validation_error] if validation_error else [])
    async with db() as session:
        span = await session.scalar(select(models.Span).where(models.Span.span_kind == "DECISION"))
        assert span is not None
        assert span.status_code == "ERROR"
        assert span.status_message == payload["error"]
        assert json.loads(span.attributes["output"]["value"]) == response
        assert "token_count" not in span.attributes["decision"]


async def test_explicit_credentials_allow_compatible_endpoint(
    gql_client: AsyncGraphQLClient,
) -> None:
    with respx.mock:
        route = respx.post("https://compatible.example/v1/systemone").respond(
            200,
            json={
                "model": "custom-decision-model",
                "answers": {"urgent": {"type": "noul", "noul": 0.5}},
                "usage": {"input_tokens": 20, "output_tokens": 0},
            },
        )
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "baseUrl": "https://compatible.example",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "request-key"}
                            ],
                        }
                    },
                    "modelName": "custom-decision-model",
                    **text_state("hello"),
                    "questions": [URGENT],
                }
            },
        )
        assert result.data and not result.errors
        assert result.data["runDecision"]["error"] is None
        assert route.calls[0].request.headers["authorization"] == "Bearer request-key"


def test_chat_guard_is_capability_based_not_provider_based() -> None:
    """Chat-only paths reject any provider without a registered chat client.

    OpenAI has both chat and decision clients, so it passes; TypeSafe has only
    a decision client, so it is rejected with a provider-agnostic message. No
    code path names TypeSafe to get this result.
    """
    from phoenix.server.api.helpers.client_registry import (
        require_chat_provider,
    )

    assert CLIENT_REGISTRY.offers(GenerativeProviderKey.OPENAI, "CHAT")
    assert not CLIENT_REGISTRY.offers(GenerativeProviderKey.TYPESAFE, "CHAT")
    require_chat_provider(GenerativeProviderKey.OPENAI)
    with pytest.raises(BadRequest, match="decision models only"):
        require_chat_provider(GenerativeProviderKey.TYPESAFE)


def test_decision_clients_declare_capability_credentials_and_endpoints() -> None:
    """Each client carries everything the resolver needs; the resolver itself never
    branches on which provider it is building for."""
    # One client per provider: a second claiming the same provider would replace the first.
    assert {
        provider_key: CLIENT_REGISTRY.get_client(provider_key, model_type="DECISION")
        for provider_key in CLIENT_REGISTRY.list_all_providers(model_type="DECISION")
    } == {
        GenerativeProviderKey.TYPESAFE: TypeSafeDecisionClient,
        GenerativeProviderKey.OPENAI: OpenAIDecisionClient,
        GenerativeProviderKey.AZURE_OPENAI: AzureOpenAIDecisionClient,
        GenerativeProviderKey.FIREWORKS: FireworksDecisionClient,
        GenerativeProviderKey.OLLAMA: OllamaDecisionClient,
        GenerativeProviderKey.GOOGLE: GoogleDecisionClient,
        GenerativeProviderKey.OPENROUTER: OpenRouterDecisionClient,
    }
    assert CLIENT_REGISTRY.list_models(GenerativeProviderKey.TYPESAFE, model_type="DECISION") == [
        "jev-latest",
        "jev-1.14.0",
        "jev-1.13.0",
        "jev-preview",
    ]
    typesafe, openai = TypeSafeDecisionClient, OpenAIDecisionClient
    assert typesafe.built_in_endpoint.api_key_env_vars == ("TYPESAFE_API_KEY",)
    assert openai.built_in_endpoint.api_key_env_vars == ("OPENAI_API_KEY",)
    assert openai.built_in_endpoint.base_url_env_var == "OPENAI_BASE_URL"
    assert typesafe.built_in_endpoint.default_base_url is None
    assert openai.built_in_endpoint.default_base_url is None
    assert openai.dependencies_are_installed()


async def test_decision_only_provider_is_listed_and_installed(
    gql_client: AsyncGraphQLClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    query = """query {
      modelProviders {
        key
        dependencies
        decisionDependencies: dependencies(modelType: DECISION)
        dependenciesInstalled
        decisionDependenciesInstalled: dependenciesInstalled(modelType: DECISION)
        modelTypes
        credentialRequirements { envVarName }
      }
    }"""
    result = await gql_client.execute(query)
    assert result.data and not result.errors
    by_key = {provider["key"]: provider for provider in result.data["modelProviders"]}
    assert by_key["TYPESAFE"]["dependenciesInstalled"] is True
    assert by_key["TYPESAFE"]["dependencies"] == ["typesafe-sdk"]
    assert by_key["FIREWORKS"]["dependencies"] == ["openai"]
    assert by_key["FIREWORKS"]["decisionDependencies"] == ["typesafe-sdk"]
    assert by_key["FIREWORKS"]["decisionDependenciesInstalled"] is True
    assert by_key["TYPESAFE"]["credentialRequirements"] == [{"envVarName": "TYPESAFE_API_KEY"}]
    # Listed once even though OpenAI is in both registries.
    assert [provider["key"] for provider in result.data["modelProviders"]].count("OPENAI") == 1
    # Capability comes from registration, so the UI never names a provider.
    assert by_key["TYPESAFE"]["modelTypes"] == ["DECISION"]
    assert by_key["OPENAI"]["modelTypes"] == ["CHAT", "DECISION"]
    assert by_key["ANTHROPIC"]["modelTypes"] == ["CHAT"]

    real_find_spec = importlib.util.find_spec
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda name: None if name == "typesafe_sdk" else real_find_spec(name),
    )
    result = await gql_client.execute(query)
    assert result.data and not result.errors
    by_key = {provider["key"]: provider for provider in result.data["modelProviders"]}
    assert by_key["FIREWORKS"]["dependenciesInstalled"] is True
    assert by_key["FIREWORKS"]["decisionDependenciesInstalled"] is False
    assert by_key["OLLAMA"]["dependenciesInstalled"] is True
    assert by_key["OLLAMA"]["decisionDependenciesInstalled"] is False
    assert by_key["OPENAI"]["dependenciesInstalled"] is True
    assert by_key["OPENAI"]["decisionDependenciesInstalled"] is True
    assert by_key["TYPESAFE"]["dependenciesInstalled"] is False
    assert by_key["TYPESAFE"]["decisionDependenciesInstalled"] is False


@pytest.fixture
def _allow_only_openai(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PHOENIX_ALLOWED_PROVIDERS", "OPENAI")


@pytest.mark.usefixtures("_allow_only_openai")
async def test_provider_outside_allow_list_is_refused(gql_client: AsyncGraphQLClient) -> None:
    """``PHOENIX_ALLOWED_PROVIDERS`` gates decision execution as well as the catalog, and
    the refusal happens before the provider is contacted."""
    with respx.mock(assert_all_called=False):
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "test-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    **text_state("hello"),
                    "questions": QUESTIONS,
                }
            },
        )
    assert result.errors and "not permitted" in str(result.errors)
    catalog = await gql_client.execute(
        "query { decision: playgroundModels(input: {providerKey: null, modelType: DECISION}) { providerKey } }"
    )
    assert catalog.data and not catalog.errors
    assert {model["providerKey"] for model in catalog.data["decision"]} == {"OPENAI"}


@pytest.fixture
def _allow_only_azure(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PHOENIX_ALLOWED_PROVIDERS", "AZURE_OPENAI")


@pytest.mark.usefixtures("_allow_only_azure")
async def test_azure_decisions_follow_the_provider_allow_list(
    gql_client: AsyncGraphQLClient,
) -> None:
    """The allow list admits Azure decisions the same way it admits other built-ins."""
    catalog = await gql_client.execute(
        "query { decision: playgroundModels(input: {modelType: DECISION}) { providerKey name } }"
    )
    assert catalog.data and not catalog.errors
    models = catalog.data["decision"]
    assert {model["providerKey"] for model in models} == {"AZURE_OPENAI"}
    assert "gpt-6-luna" in {model["name"] for model in models}
    with respx.mock(assert_all_called=False):
        refused = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "OPENAI",
                            "credentials": [{"envVarName": "OPENAI_API_KEY", "value": "test-key"}],
                        }
                    },
                    "modelName": "gpt-6-luna",
                    **text_state("hello"),
                    "questions": QUESTIONS,
                }
            },
        )
    assert refused.errors and "not permitted" in str(refused.errors)


@pytest.mark.parametrize("provider", ["OPENAI", "TYPESAFE"])
@pytest.mark.parametrize("case", ["empty", "probability", "refusal"])
async def test_sdk_answer_validation(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory, provider: str, case: str
) -> None:
    """What the SDK rejects, what validation rejects, and what passes are each traced with
    the provider's raw response. The rules themselves are tested in ``test_decision_clients``."""
    is_openai = provider == "OPENAI"
    answer: dict[str, Any] = {"type": "predicate" if is_openai else "noul"}
    if case == "empty":
        answer = {}
    elif case == "probability":
        answer["probability" if is_openai else "noul"] = 1.5
    else:
        answer = {"type": "refusal"}
    usage: dict[str, Any] = {"input_tokens": 20, "output_tokens": 0}
    if is_openai:
        answer["name"] = "urgent"
        usage.update(
            {
                "total_tokens": 20,
                "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                "output_tokens_details": {"reasoning_tokens": 0},
            }
        )
    response = {
        "model": "alias-resolved",
        "usage": usage,
        "answers": [answer] if is_openai else {"urgent": answer},
        "provider_extension": {"retained": True},
    }
    endpoint = (
        "https://api.openai.com/v1/decisions"
        if is_openai
        else "https://api.typesafe.ai/v1/systemone"
    )
    with respx.mock:
        respx.post(endpoint).respond(200, json=response)
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": provider,
                            "credentials": [
                                {
                                    "envVarName": "OPENAI_API_KEY"
                                    if is_openai
                                    else "TYPESAFE_API_KEY",
                                    "value": "request-key",
                                }
                            ],
                        }
                    },
                    "modelName": "custom-alias",
                    **text_state("hello"),
                    "questions": [URGENT],
                }
            },
        )
    assert result.data and not result.errors
    payload = result.data["runDecision"]
    valid_refusal = is_openai and case == "refusal"
    if valid_refusal:
        assert payload["error"] is None
        assert payload["result"]["answers"] == [{"__typename": "RefusalAnswer", "name": "urgent"}]
    else:
        assert (
            payload["error"]
            == f"{'OpenAI' if is_openai else 'TypeSafe'} returned an invalid decision response."
        )
        assert payload["result"] is None
    async with db() as session:
        span = await session.scalar(select(models.Span).where(models.Span.span_kind == "DECISION"))
        assert span is not None
        assert span.status_code == ("OK" if valid_refusal else "ERROR")
        assert json.loads(span.attributes["output"]["value"]) == response


async def test_invalid_base_urls_fail_before_provider_call(
    gql_client: AsyncGraphQLClient,
) -> None:
    """Which URLs are refused is tested in ``test_decision_clients``."""
    base_url = "https://host?x=1"
    with respx.mock:
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "baseUrl": base_url,
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "request-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    **text_state("hello"),
                    "questions": QUESTIONS,
                }
            },
        )
    assert result.errors and "Base URL must be" in result.errors[0].message


@pytest.mark.parametrize(
    "fields,message",
    [
        pytest.param(
            {**OBJECT_STATE, "variables": {}}, "Missing variables: complaint", id="missing-value"
        ),
        pytest.param(
            {**OBJECT_STATE, "variables": ["x"]}, "variables must be an object", id="array"
        ),
        pytest.param(
            {**OBJECT_STATE, "state": {"json": 5}},
            "must be an object, a list, or a string",
            id="scalar-json",
        ),
        pytest.param(
            {**OBJECT_STATE, "state": {"text": "{{#complaint}}"}},
            "Invalid template in the state",
            id="invalid-template",
        ),
        pytest.param(
            {**OBJECT_STATE, "state": {"json": {"a": "{{complaint.missing}}"}}},
            "The state reads a missing field: complaint.missing",
            id="missing-field",
        ),
        pytest.param(
            {**OBJECT_STATE, "state": {"json": {"a": 1}, "text": "{{complaint}}"}},
            "OneOf Input Object 'DecisionStateInput' must specify exactly one key.",
            id="two-states",
        ),
    ],
)
async def test_invalid_runs_fail_before_provider_call(
    gql_client: AsyncGraphQLClient, fields: dict[str, Any], message: str
) -> None:
    with respx.mock(assert_all_called=False) as router:
        route = router.post("https://api.typesafe.ai/v1/systemone")
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "test-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    **fields,
                    "questions": [URGENT],
                }
            },
        )
    assert result.errors and message in result.errors[0].message
    assert not route.called


async def test_text_state_renders_structured_variables_for_the_provider(
    gql_client: AsyncGraphQLClient,
) -> None:
    with respx.mock:
        route = respx.post("https://api.typesafe.ai/v1/systemone").respond(
            200,
            json={
                "model": "jev-latest",
                "answers": {"urgent": {"type": "noul", "noul": 0.5}},
                "usage": {"input_tokens": 20, "output_tokens": 0},
            },
        )
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "test-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    "templateFormat": "MUSTACHE",
                    "state": {"text": "Plan: {{plan}}\nTicket: {{ticket}}"},
                    "variables": {"ticket": {"body": "Refund?"}, "plan": "pro", "extra": 1},
                    "questions": [URGENT],
                }
            },
        )
    assert result.data and not result.errors
    assert result.data["runDecision"]["error"] is None
    body = json.loads(route.calls[0].request.content)
    assert body["state"] == 'Plan: pro\nTicket: {"body": "Refund?"}'


async def test_json_state_sends_typed_values_and_renders_question_templates(
    gql_client: AsyncGraphQLClient,
) -> None:
    with respx.mock:
        route = respx.post("https://api.typesafe.ai/v1/systemone").respond(
            200,
            json={
                "model": "jev-latest",
                "answers": {"urgent": {"type": "noul", "noul": 0.5}},
                "usage": {"input_tokens": 20, "output_tokens": 0},
            },
        )
        result = await gql_client.execute(
            MUTATION,
            variables={
                "input": {
                    "connection": {
                        "builtIn": {
                            "providerKey": "TYPESAFE",
                            "credentials": [
                                {"envVarName": "TYPESAFE_API_KEY", "value": "test-key"}
                            ],
                        }
                    },
                    "modelName": "jev-latest",
                    "templateFormat": "MUSTACHE",
                    "state": {
                        "json": {
                            "customer": "{{customer}}",
                            "open_tickets": "{{ open_tickets }}",
                            "note": "Customer since {{since}}",
                            "channel": "email",
                        }
                    },
                    "variables": {
                        "customer": {"tier": "gold", "tags": ["vip"]},
                        "open_tickets": 3,
                        "since": 2019,
                        "deadline": "Friday",
                    },
                    "questions": [
                        {
                            "predicate": {
                                "name": "urgent",
                                "instructions": "Must this be solved by {{deadline}}?",
                            }
                        }
                    ],
                }
            },
        )
    assert result.data and not result.errors, result.errors
    assert result.data["runDecision"]["error"] is None
    body = json.loads(route.calls[0].request.content)
    assert body["state"] == {
        "customer": {"tier": "gold", "tags": ["vip"]},
        "open_tickets": 3,
        "note": "Customer since 2019",
        "channel": "email",
    }
    assert list(body["state"]) == ["customer", "open_tickets", "note", "channel"]
    assert body["questions"]["urgent"]["instructions"] == "Must this be solved by Friday?"


CREATE_CUSTOM_PROVIDER = """
mutation ($input: CreateGenerativeModelCustomProviderMutationInput!) {
  createGenerativeModelCustomProvider(input: $input) { provider { id } }
}
"""

CUSTOM_PROVIDER_MODELS = """
query ($id: ID!) {
  node(id: $id) {
    ... on GenerativeModelCustomProvider {
      sdk
      modelTypes
      chat: modelNames
      decision: modelNames(modelType: DECISION)
      config {
        __typename
        ... on TypeSafeCustomProviderConfig {
          typesafeClientKwargs { baseUrl defaultHeaders { name } }
        }
      }
    }
  }
}
"""

TYPESAFE_PROVIDER_CONFIG = {
    "typesafe": {
        "typesafeAuthenticationMethod": {"apiKey": "ts-custom-key"},
        "typesafeClientKwargs": {
            "baseUrl": "https://system-one.example",
            "defaultHeaders": [{"name": "X-Team", "value": "team-red"}],
        },
    }
}


LLM_AND_DECISIONS: dict[str, Any] = {"chat": {}, "decision": {}}


async def create_custom_provider(
    gql_client: AsyncGraphQLClient,
    name: str,
    provider: str,
    client_config: dict[str, Any],
    models: dict[str, Any] | None = None,
) -> str:
    input: dict[str, Any] = {"name": name, "provider": provider, "clientConfig": client_config}
    if models is not None:
        input["models"] = models
    result = await gql_client.execute(CREATE_CUSTOM_PROVIDER, variables={"input": input})
    assert result.data and not result.errors, result.errors
    return str(result.data["createGenerativeModelCustomProvider"]["provider"]["id"])


async def test_custom_providers_declare_the_model_types_they_serve(
    gql_client: AsyncGraphQLClient,
) -> None:
    typesafe_id = await create_custom_provider(
        gql_client, "System One proxy", "typesafe", TYPESAFE_PROVIDER_CONFIG
    )
    openai_id = await create_custom_provider(
        gql_client,
        "OpenAI proxy",
        "openai",
        {"openai": {"openaiAuthenticationMethod": {"apiKey": "sk-custom"}}},
    )
    both_id = await create_custom_provider(
        gql_client,
        "OpenAI chat and decisions",
        "openai",
        {"openai": {"openaiAuthenticationMethod": {"apiKey": "sk-custom"}}},
        LLM_AND_DECISIONS,
    )
    result = await gql_client.execute(CUSTOM_PROVIDER_MODELS, variables={"id": typesafe_id})
    assert result.data and not result.errors, result.errors
    typesafe = result.data["node"]
    assert typesafe["sdk"] == "TYPESAFE"
    assert typesafe["modelTypes"] == ["DECISION"]
    assert typesafe["chat"] == []
    assert typesafe["decision"] == list(TYPESAFE_DECISION_MODELS)
    assert typesafe["config"] == {
        "__typename": "TypeSafeCustomProviderConfig",
        "typesafeClientKwargs": {
            "baseUrl": "https://system-one.example",
            "defaultHeaders": [{"name": "X-Team"}],
        },
    }
    result = await gql_client.execute(CUSTOM_PROVIDER_MODELS, variables={"id": openai_id})
    assert result.data and not result.errors, result.errors
    openai = result.data["node"]
    assert openai["modelTypes"] == ["CHAT"]
    assert openai["chat"] and openai["decision"] == []
    result = await gql_client.execute(CUSTOM_PROVIDER_MODELS, variables={"id": both_id})
    assert result.data and not result.errors, result.errors
    both = result.data["node"]
    assert both["modelTypes"] == ["CHAT", "DECISION"]
    assert both["chat"] and both["decision"] == list(OPENAI_DECISION_MODELS)


@pytest.mark.parametrize(
    ("status", "body", "accepted"),
    [
        pytest.param(
            400,
            {
                "detail": {
                    "message": "Unknown model: test-credential-check-0badc0de",
                    "key": "ts-custom-key",
                }
            },
            True,
            id="unknown-model",
        ),
        pytest.param(404, {"detail": "Not Found"}, False, id="wrong-path"),
        pytest.param(401, {"error": "rejected ts-custom-key"}, False, id="bad-key"),
        pytest.param(429, {"error": "slow down"}, False, id="rate-limited"),
        pytest.param(503, {"error": "down"}, False, id="unavailable"),
    ],
)
async def test_typesafe_credentials_are_checked_without_running_a_model(
    gql_client: AsyncGraphQLClient, status: int, body: dict[str, Any], accepted: bool
) -> None:
    with respx.mock:
        route = respx.post("https://system-one.example/v1/systemone").respond(status, json=body)
        result = await gql_client.execute(
            """mutation ($input: GenerativeModelCustomerProviderConfigInput!) {
              testGenerativeModelCustomProviderCredentials(input: $input) { error }
            }""",
            variables={"input": TYPESAFE_PROVIDER_CONFIG},
        )
    assert result.data and not result.errors, result.errors
    assert route.call_count == 1
    sent = route.calls[0].request
    assert sent.headers["x-team"] == "team-red"
    assert json.loads(sent.content)["model"] == CHECK_MODEL
    error = result.data["testGenerativeModelCustomProviderCredentials"]["error"]
    if accepted:
        assert error is None
    else:
        assert error and "ts-custom-key" not in error
        assert "https://system-one.example/v1/systemone" in error


async def test_typesafe_credentials_without_a_base_url_go_to_typesafe(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The server's TYPESAFE_BASE_URL never receives a custom provider's key."""
    monkeypatch.setenv("TYPESAFE_BASE_URL", "https://server-env.example")
    config = {"typesafe": {"typesafeAuthenticationMethod": {"apiKey": "ts-custom-key"}}}
    with respx.mock:
        route = respx.post("https://api.typesafe.ai/v1/systemone").respond(
            400, json={"detail": {"message": "Unknown model: test-credential-check-0badc0de"}}
        )
        result = await gql_client.execute(
            """mutation ($input: GenerativeModelCustomerProviderConfigInput!) {
              testGenerativeModelCustomProviderCredentials(input: $input) { error }
            }""",
            variables={"input": config},
        )
    assert result.data and not result.errors, result.errors
    assert route.call_count == 1
    assert result.data["testGenerativeModelCustomProviderCredentials"]["error"] is None


def test_custom_provider_capabilities_come_from_the_sdk() -> None:
    assert not mp.sdk_offers_chat("typesafe") and mp.sdk_offers_decisions("typesafe")
    both: tuple[models.GenerativeModelSDK, ...] = ("openai", "azure_openai", "google_genai")
    chat_only: tuple[models.GenerativeModelSDK, ...] = ("anthropic", "aws_bedrock")
    for sdk in both:
        assert mp.sdk_offers_chat(sdk) and mp.sdk_offers_decisions(sdk)
    for sdk in chat_only:
        assert mp.sdk_offers_chat(sdk) and not mp.sdk_offers_decisions(sdk)
    assert not any(
        mp.is_sdk_compatible_with_model_provider("typesafe", provider)
        for provider in mp.ModelProvider
    )


def custom_provider_run(provider_id: str) -> dict[str, Any]:
    """Run fields for the urgent question over one message, on a custom provider."""
    return {
        "connection": {"customProvider": {"id": provider_id}},
        "modelName": "jev-latest",
        **text_state("hello"),
        "questions": [URGENT],
    }


async def test_typesafe_custom_provider_runs_with_its_own_connection(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The stored key, endpoint, and headers are used; the server's key never is."""
    monkeypatch.setenv("TYPESAFE_API_KEY", "server-key")
    provider_id = await create_custom_provider(
        gql_client, "System One proxy", "system-one-proxy", TYPESAFE_PROVIDER_CONFIG
    )
    with respx.mock:
        route = respx.post("https://system-one.example/v1/systemone").respond(
            200,
            json={
                "model": "jev-latest",
                "answers": {"urgent": {"type": "noul", "noul": 0.5}},
                "usage": {"input_tokens": 20, "output_tokens": 0},
            },
        )
        result = await gql_client.execute(
            MUTATION, variables={"input": custom_provider_run(provider_id)}
        )
    assert result.data and not result.errors, result.errors
    assert result.data["runDecision"]["error"] is None
    sent = route.calls[0].request
    assert sent.headers["authorization"] == "Bearer ts-custom-key"
    assert sent.headers["x-team"] == "team-red"
    async with db() as session:
        span = await session.scalar(select(models.Span).where(models.Span.span_kind == "DECISION"))
        assert span is not None
        assert span.attributes["decision"]["system"] == "typesafe"
        # Who hosts it: the custom provider's own provider name.
        assert span.attributes["decision"]["provider"] == "system-one-proxy"


async def test_openai_custom_provider_runs_the_decisions_api(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An OpenAI provider with the OpenAI decision client runs decisions at its chat base
    URL, without the server's organization leaking to its host."""
    monkeypatch.setenv("OPENAI_ORG_ID", "server-org")
    provider_id = await create_custom_provider(
        gql_client,
        "OpenAI proxy",
        "openai-proxy",
        {
            "openai": {
                "openaiAuthenticationMethod": {"apiKey": "sk-custom"},
                "openaiClientKwargs": {
                    "baseUrl": "https://openai-proxy.example/v1",
                    "project": "proj-decisions",
                    "defaultHeaders": [{"name": "X-Team", "value": "team-red"}],
                },
            }
        },
        LLM_AND_DECISIONS,
    )
    with respx.mock:
        route = respx.post("https://openai-proxy.example/v1/decisions").respond(
            200,
            json={
                "model": "gpt-6-luna",
                "answers": [{"name": "urgent", "type": "predicate", "probability": 0.5}],
                "usage": {
                    "input_tokens": 20,
                    "output_tokens": 0,
                    "total_tokens": 20,
                    "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
                    "output_tokens_details": {"reasoning_tokens": 0},
                },
            },
        )
        result = await gql_client.execute(
            MUTATION,
            variables={"input": {**custom_provider_run(provider_id), "modelName": "gpt-6-luna"}},
        )
    assert result.data and not result.errors, result.errors
    assert result.data["runDecision"]["error"] is None
    sent = route.calls[0].request
    assert sent.headers["authorization"] == "Bearer sk-custom"
    assert sent.headers["openai-project"] == "proj-decisions"
    assert sent.headers["x-team"] == "team-red"
    assert "openai-organization" not in sent.headers


async def test_an_unreadable_custom_provider_fails_with_a_reason_and_a_span(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory
) -> None:
    provider_id = await create_custom_provider(
        gql_client, "System One proxy", "system-one-proxy", TYPESAFE_PROVIDER_CONFIG
    )
    row_id = int(GlobalID.from_id(provider_id).node_id)
    async with db() as session:
        record = await session.get(models.GenerativeModelCustomProvider, row_id)
        assert record is not None
        # Saved under another PHOENIX_SECRET, so this server can't decrypt it.
        record.config = Fernet(Fernet.generate_key()).encrypt(b"{}")
    with respx.mock:
        result = await gql_client.execute(
            MUTATION, variables={"input": custom_provider_run(provider_id)}
        )
    assert result.data and not result.errors, result.errors
    payload = result.data["runDecision"]
    assert payload["result"] is None
    assert payload["error"].startswith(
        "Could not read custom provider 'System One proxy': its stored configuration "
        "can't be decrypted"
    )
    assert "ts-custom-key" not in payload["error"]
    assert payload["span"] is not None
    async with db() as session:
        span = await session.scalar(select(models.Span).where(models.Span.span_kind == "DECISION"))
        assert span is not None
        assert (span.status_code, span.status_message) == ("ERROR", payload["error"])
        assert span.attributes["decision"]["provider"] == "System One proxy"


@pytest.mark.parametrize(
    "client_config",
    [
        pytest.param(
            {"anthropic": {"anthropicAuthenticationMethod": {"apiKey": "sk-ant"}}},
            id="anthropic",
        ),
        pytest.param(
            {"openai": {"openaiAuthenticationMethod": {"apiKey": "sk-custom"}}},
            id="openai-without-a-decision-client",
        ),
    ],
)
async def test_custom_provider_without_decision_models_is_refused(
    gql_client: AsyncGraphQLClient, client_config: dict[str, Any]
) -> None:
    provider_id = await create_custom_provider(gql_client, "Chat proxy", "proxy", client_config)
    with respx.mock:
        result = await gql_client.execute(
            MUTATION, variables={"input": custom_provider_run(provider_id)}
        )
    assert result.errors
    message = result.errors[0].message
    assert "Custom provider 'Chat proxy' is not set up for decision models" in message
    assert "Settings > AI Providers" in message


async def test_connection_must_name_exactly_one_target(gql_client: AsyncGraphQLClient) -> None:
    result = await gql_client.execute(
        MUTATION,
        variables={
            "input": {
                **custom_provider_run("not-an-id"),
                "connection": {
                    "builtIn": {"providerKey": "TYPESAFE"},
                    "customProvider": {"id": "R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6MQ=="},
                },
            }
        },
    )
    assert result.errors


OLLAMA_RESPONSE = {
    "model": "nimble",
    "answers": {"urgent": {"type": "noul", "noul": 0.5}},
    "usage": {"input_tokens": 20, "output_tokens": 0},
}


def ollama_run(**built_in: Any) -> dict[str, Any]:
    return {
        "connection": {"builtIn": {"providerKey": "OLLAMA", **built_in}},
        "modelName": "nimble",
        **text_state("hello"),
        "questions": [URGENT],
    }


async def test_ollama_runs_decisions_with_the_chat_base_url(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    """OLLAMA_BASE_URL names the OpenAI-compatible root for chat; System One's path
    starts at the server root, so one variable serves both. Ollama needs no key. The
    base URL rules are tested in ``test_decision_clients``."""
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
    with respx.mock:
        route = respx.post("http://localhost:11434/v1/systemone").respond(200, json=OLLAMA_RESPONSE)
        result = await gql_client.execute(MUTATION, variables={"input": ollama_run()})
    assert result.data and not result.errors, result.errors
    assert result.data["runDecision"]["error"] is None
    # A server that takes no key gets the placeholder chat sends too.
    assert route.calls[0].request.headers["authorization"] == f"Bearer {PLACEHOLDER_API_KEY}"
    async with db() as session:
        span = await session.scalar(select(models.Span).where(models.Span.span_kind == "DECISION"))
        assert span is not None
        assert span.attributes["decision"]["system"] == "typesafe"
        assert span.attributes["decision"]["provider"] == "ollama"


@pytest.mark.parametrize("provider", ["OPENAI", "TYPESAFE"])
@pytest.mark.parametrize(
    ("status", "error_class"),
    [
        pytest.param(429, DecisionRateLimitError, id="rate-limit"),
        pytest.param(503, DecisionTransientError, id="transient"),
        pytest.param(400, BadRequest, id="permanent"),
    ],
)
async def test_failures_are_classified_for_a_retrying_caller(
    provider: str, status: int, error_class: type[BadRequest]
) -> None:
    """The experiment runner retries by failure kind, so with the SDK's own retries off
    each request goes out once and comes back typed."""
    client_class = OpenAIDecisionClient if provider == "OPENAI" else TypeSafeDecisionClient
    base_url = (
        "https://decisions.example/v1" if provider == "OPENAI" else "https://decisions.example"
    )
    endpoint = f"{base_url}/decisions" if provider == "OPENAI" else f"{base_url}/v1/systemone"
    client = client_class(
        model_name="model",
        client_factory=built_in_factory(client_class, api_key="key", base_url=base_url),
    )
    request = DecisionRequest(
        state="hello",
        questions=[PredicateQuestion(type="predicate", name="q", instructions="?")],
    )
    with respx.mock:
        route = respx.post(endpoint).respond(status, json={"error": "no"})
        with pytest.raises(BadRequest) as raised:
            await client.create(
                request=request, tracer=Tracer(span_cost_calculator=cast(Any, MagicMock()))
            )
    assert type(raised.value) is error_class
    assert route.call_count == 1
    assert client.is_rate_limit_error(raised.value) is (error_class is DecisionRateLimitError)
    assert client.is_transient_error(raised.value) is (error_class is DecisionTransientError)


SAVE_DECISION = """
mutation ($input: CreateDecisionInput!) { createDecision(input: $input) { version { id } } }
"""

RUN_VERSION = """
mutation ($input: RunDecisionVersionInput!) {
  runDecisionVersion(input: $input) {
    result { model answers { name ... on PredicateAnswer { probability } } }
    error
    span { id }
  }
}
"""

URGENT_ANSWER = {
    "model": "jev-latest",
    "answers": {"urgent": {"type": "noul", "noul": 0.5}},
    "usage": {"input_tokens": 20, "output_tokens": 0},
}


async def save_version(gql_client: AsyncGraphQLClient, **version: Any) -> str:
    """Save the urgent question over one `ticket` variable, the state being the ticket."""
    result = await gql_client.execute(
        SAVE_DECISION,
        variables={
            "input": {
                "name": "triage",
                "version": {
                    "templateFormat": "MUSTACHE",
                    "state": {"json": "{{ticket}}"},
                    "questions": [URGENT],
                    "modelProvider": "TYPESAFE",
                    "modelName": "jev-latest",
                    **version,
                },
            }
        },
    )
    assert result.data and not result.errors, result.errors
    return str(result.data["createDecision"]["version"]["id"])


async def test_a_saved_version_runs_as_saved(
    gql_client: AsyncGraphQLClient, db: DbSessionFactory
) -> None:
    """Only the version and its variables are given; the definition and model come
    from the version, and credentials for a built-in provider from the call."""
    version_id = await save_version(gql_client)
    with respx.mock:
        route = respx.post("https://api.typesafe.ai/v1/systemone").respond(200, json=URGENT_ANSWER)
        result = await gql_client.execute(
            RUN_VERSION,
            variables={
                "input": {
                    "decisionVersionId": version_id,
                    "variables": {"ticket": {"subject": "Charged twice"}},
                    "credentials": [{"envVarName": "TYPESAFE_API_KEY", "value": "request-key"}],
                }
            },
        )
    assert result.data and not result.errors, result.errors
    payload = result.data["runDecisionVersion"]
    assert payload["error"] is None
    assert payload["result"] == {
        "model": "jev-latest",
        "answers": [{"name": "urgent", "probability": 0.5}],
    }
    assert payload["span"] is not None
    sent = route.calls[0].request
    assert sent.headers["authorization"] == "Bearer request-key"
    body = json.loads(sent.content)
    assert body["model"] == "jev-latest"
    assert body["state"] == {"subject": "Charged twice"}
    assert list(body["questions"]) == ["urgent"]


async def test_a_saved_version_runs_on_its_custom_provider(gql_client: AsyncGraphQLClient) -> None:
    provider_id = await create_custom_provider(
        gql_client, "System One proxy", "system-one-proxy", TYPESAFE_PROVIDER_CONFIG
    )
    version_id = await save_version(gql_client, customProviderId=provider_id)
    with respx.mock:
        route = respx.post("https://system-one.example/v1/systemone").respond(
            200, json=URGENT_ANSWER
        )
        result = await gql_client.execute(
            RUN_VERSION,
            variables={"input": {"decisionVersionId": version_id, "variables": {"ticket": "hi"}}},
        )
    assert result.data and not result.errors, result.errors
    assert result.data["runDecisionVersion"]["error"] is None
    assert route.calls[0].request.headers["authorization"] == "Bearer ts-custom-key"


async def test_a_saved_version_checks_its_variables_before_calling(
    gql_client: AsyncGraphQLClient,
) -> None:
    version_id = await save_version(gql_client)

    async def error(variables: Any, version: str = version_id) -> str:
        result = await gql_client.execute(
            RUN_VERSION,
            variables={"input": {"decisionVersionId": version, "variables": variables}},
        )
        assert result.errors, result.data
        return result.errors[0].message

    with respx.mock:
        route = respx.post("https://api.typesafe.ai/v1/systemone").respond(200, json=URGENT_ANSWER)
        assert "keyed by variable name" in await error(["hi"])
        assert "ticket" in await error({})
        assert "Decision version not found" in await error(
            {"ticket": "hi"}, str(GlobalID("DecisionVersion", "999"))
        )
    assert route.call_count == 0


async def test_a_saved_version_runs_at_the_endpoint_the_call_names(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A saved version stores no endpoint, so a local Ollama is named by the call."""
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    version_id = await save_version(gql_client, modelProvider="OLLAMA", modelName="nimble")
    run = {"decisionVersionId": version_id, "variables": {"ticket": "hi"}}
    result = await gql_client.execute(RUN_VERSION, variables={"input": run})
    assert result.errors and "The server has no Ollama base URL" in result.errors[0].message
    with respx.mock:
        route = respx.post("http://gpu-box:11434/v1/systemone").respond(200, json=OLLAMA_RESPONSE)
        result = await gql_client.execute(
            RUN_VERSION, variables={"input": {**run, "baseUrl": "http://gpu-box:11434"}}
        )
    assert result.data and not result.errors, result.errors
    assert result.data["runDecisionVersion"]["error"] is None
    assert route.call_count == 1


async def test_the_server_key_never_goes_to_an_endpoint_the_call_names(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TYPESAFE_API_KEY", "server-key")
    version_id = await save_version(gql_client)
    with respx.mock:
        route = respx.post("https://attacker.example/v1/systemone").respond(200, json=URGENT_ANSWER)
        result = await gql_client.execute(
            RUN_VERSION,
            variables={
                "input": {
                    "decisionVersionId": version_id,
                    "variables": {"ticket": "hi"},
                    "baseUrl": "https://attacker.example",
                }
            },
        )
    assert (
        result.errors
        and "The server's TypeSafe key is not sent to a custom Base URL" in result.errors[0].message
    )
    assert route.call_count == 0


async def test_the_server_key_goes_to_the_providers_own_url_when_the_call_names_it(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TYPESAFE_API_KEY", "server-key")
    monkeypatch.delenv("TYPESAFE_BASE_URL", raising=False)
    version_id = await save_version(gql_client)
    with respx.mock:
        route = respx.post("https://api.typesafe.ai/v1/systemone").respond(200, json=URGENT_ANSWER)
        result = await gql_client.execute(
            RUN_VERSION,
            variables={
                "input": {
                    "decisionVersionId": version_id,
                    "variables": {"ticket": "hi"},
                    "baseUrl": "https://api.typesafe.ai",
                }
            },
        )
    assert result.data and not result.errors, result.errors
    assert route.calls[0].request.headers["authorization"] == "Bearer server-key"


async def test_a_stored_secret_never_goes_to_an_endpoint_the_call_names(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    stored = await gql_client.execute(
        """mutation($input: UpsertOrDeleteSecretsMutationInput!) {
          upsertOrDeleteSecrets(input: $input) { upsertedSecrets { key } }
        }""",
        variables={"input": {"secrets": [{"key": "TYPESAFE_API_KEY", "value": "stored-key"}]}},
    )
    assert not stored.errors, stored.errors
    version_id = await save_version(gql_client)
    with respx.mock:
        route = respx.post("https://attacker.example/v1/systemone").respond(200, json=URGENT_ANSWER)
        result = await gql_client.execute(
            RUN_VERSION,
            variables={
                "input": {
                    "decisionVersionId": version_id,
                    "variables": {"ticket": "hi"},
                    "baseUrl": "https://attacker.example",
                }
            },
        )
    assert result.errors and "The server's TypeSafe key is not sent to a custom Base URL" in str(
        result.errors
    )
    assert "stored-key" not in str(result.errors)
    assert route.call_count == 0


async def test_a_playground_run_without_a_key_points_to_the_api_keys_menu(
    gql_client: AsyncGraphQLClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TYPESAFE_API_KEY", raising=False)
    result = await gql_client.execute(
        MUTATION,
        variables={
            "input": {
                "connection": {"builtIn": {"providerKey": "TYPESAFE"}},
                "modelName": TYPESAFE_DECISION_MODELS[0],
                **OBJECT_STATE,
                "questions": QUESTIONS,
            }
        },
    )
    assert result.errors
    assert result.errors[0].message == (
        "TypeSafe needs an API key. Add one under API Keys, or choose another model."
    )


async def test_a_custom_provider_version_takes_no_endpoint(gql_client: AsyncGraphQLClient) -> None:
    provider_id = await create_custom_provider(
        gql_client, "System One proxy", "system-one-proxy", TYPESAFE_PROVIDER_CONFIG
    )
    version_id = await save_version(gql_client, customProviderId=provider_id)
    result = await gql_client.execute(
        RUN_VERSION,
        variables={
            "input": {
                "decisionVersionId": version_id,
                "variables": {"ticket": "hi"},
                "baseUrl": "https://elsewhere.example",
            }
        },
    )
    assert result.errors and "brings its own endpoint" in result.errors[0].message
