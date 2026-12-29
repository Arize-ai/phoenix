"""Decision model clients, answer validation, and OpenInference tracing."""

from __future__ import annotations

import asyncio
import json
import re
from abc import abstractmethod
from dataclasses import dataclass
from typing import (
    TYPE_CHECKING,
    Annotated,
    Any,
    Callable,
    ClassVar,
    Hashable,
    Iterable,
    Literal,
    Mapping,
    Optional,
    Sequence,
    TypedDict,
    TypeGuard,
)

from openinference.semconv.trace import (
    OpenInferenceDecisionProviderValues,
    OpenInferenceDecisionSystemValues,
    OpenInferenceSpanKindValues,
    SpanAttributes,
)
from opentelemetry.context import Context as OtelContext
from opentelemetry.trace import Span as OtelSpan
from opentelemetry.trace import Status, StatusCode, Tracer
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession
from typing_extensions import TypeAlias, assert_never, override

from phoenix.db import models
from phoenix.db.types.decisions import (
    ChoiceQuestion,
    DecisionQuestion,
    PredicateQuestion,
    ScaleQuestion,
)
from phoenix.db.types.model_provider import (
    AzureOpenAICustomProviderConfig,
    ClientFactory,
    GenerativeModelCustomerProviderConfig,
    GenerativeModelCustomerProviderConfigType,
    GoogleGenAICustomProviderConfig,
    ModelProvider,
    OpenAICustomProviderConfig,
    TypeSafeCustomProviderConfig,
)
from phoenix.server.api.exceptions import BadRequest, NotFound
from phoenix.server.api.helpers.builtin_providers import (
    BuiltInEndpoint,
    check_provider_base_urls,
    credential_env_vars,
    resolve_azure_openai_config,
    resolve_builtin_config,
)
from phoenix.server.api.helpers.chat_clients import CHAT_ENDPOINTS
from phoenix.server.api.helpers.client_registry import (
    CLIENT_REGISTRY,
    PROVIDER_DEFAULT,
    register_client,
)
from phoenix.server.api.helpers.model_clients import ClientT, Dependency, ModelClient
from phoenix.server.api.input_types.GenerativeCredentialInput import GenerativeCredentialInput
from phoenix.server.api.types.GenerativeProvider import GenerativeProviderKey
from phoenix.server.decisions.validation import custom_provider_without_decisions_error

if TYPE_CHECKING:
    from google.genai.client import AsyncClient as GoogleAsyncClient
    from google.genai.decisions import Answer as GeminiAnswer
    from google.genai.decisions import CreateDecisionRequestParam as GeminiRequest
    from google.genai.decisions import NoulCriteriaParam as GeminiNoulCriteria
    from google.genai.decisions import NoulQuestionParam as GeminiNoulQuestion
    from google.genai.decisions import QuestionParam as GeminiQuestion
    from openai import AsyncOpenAI
    from openai.types.decision import Answer as OpenAIAnswer
    from openai.types.decision_create_params import DecisionCreateParams
    from openai.types.decision_create_params import Question as OpenAIQuestion
    from typesafe_sdk import Answer as TypeSafeAnswer
    from typesafe_sdk import AsyncTypeSafeClient, Content, NoulCriteria, NoulModel
    from typesafe_sdk import QuestionModel as TypeSafeQuestion

    class SystemOneRequest(TypedDict):
        """The arguments ``system_one`` is called with."""

        model: str
        state: Content
        questions: dict[str, TypeSafeQuestion]


JSONValue = str | dict[str, Any] | list[Any]


@dataclass(frozen=True)
class DecisionRequest:
    """One run: the state, and the questions in their stored form and order."""

    state: JSONValue
    questions: Sequence[DecisionQuestion]

    def questions_by_name(self) -> dict[str, DecisionQuestion]:
        return {question.name: question for question in self.questions}


class _Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PredicateAnswer(_Answer):
    type: Literal["predicate"] = "predicate"
    probability: float
    """The probability that the statement is true."""


class ChoiceAnswer(_Answer):
    type: Literal["choice"] = "choice"
    choice: str
    confidence: float | None = None
    """The model's certainty in ``choice``, from 0 to 1; not a probability."""
    probabilities: dict[str, float]
    """Probability per choice value."""


class ScaleAnswer(_Answer):
    type: Literal["scale"] = "scale"
    expected_level: float
    """The probability-weighted average of the levels; it can fall between levels."""
    confidence: float | None = None
    """The model's certainty in ``expected_level``, from 0 to 1; not a probability."""
    probabilities: list[float]
    """Probability per level; position is the level index."""


class RefusalAnswer(_Answer):
    type: Literal["refusal"] = "refusal"


DecisionAnswer = Annotated[
    PredicateAnswer | ChoiceAnswer | ScaleAnswer | RefusalAnswer, Field(discriminator="type")
]


@dataclass(frozen=True)
class DecisionResponse:
    """Normalized answers and accounting; the provider's own response goes on the span."""

    model: str
    answers: dict[str, DecisionAnswer]
    input_tokens: int | None
    output_tokens: int | None


def validate_answers(request: DecisionRequest, answers: dict[str, DecisionAnswer]) -> None:
    """Check normalized answers against the questions they answer.

    Raises:
        ValueError: An answer is missing, extra, of the wrong type, or out of range.
    """
    questions = request.questions_by_name()
    if set(answers) != set(questions):
        raise ValueError("Provider did not return one answer per question")
    for name, answer in answers.items():
        if isinstance(answer, RefusalAnswer):
            continue
        question = questions[name]
        if answer.type != question.type:
            raise ValueError("Answer type does not match question")
        if isinstance(answer, PredicateAnswer):
            probabilities = [answer.probability]
        else:
            if answer.confidence is not None and not 0 <= answer.confidence <= 1:
                raise ValueError("Invalid confidence")
            probabilities = (
                answer.probabilities
                if isinstance(answer, ScaleAnswer)
                else list(answer.probabilities.values())
            )
        if not all(0 <= probability <= 1 for probability in probabilities):
            raise ValueError("Invalid probability")
        if isinstance(answer, ChoiceAnswer) and isinstance(question, ChoiceQuestion):
            values = {option.value for option in question.choices}
            if answer.choice not in values or set(answer.probabilities) != values:
                raise ValueError("Unknown choice")
        elif isinstance(answer, ScaleAnswer) and isinstance(question, ScaleQuestion):
            if not 0 <= answer.expected_level <= len(question.levels) - 1:
                raise ValueError("Expected level out of range")
            if len(answer.probabilities) != len(question.levels):
                raise ValueError("Scale probabilities must have one entry per level")


def _order_level_probabilities(items: Iterable[tuple[int, float]]) -> list[float]:
    """Probabilities in level order from ``(level index, probability)`` pairs.

    Raises:
        ValueError: A level is repeated, or the levels are not exactly ``0..n-1``.
    """
    by_level: dict[int, float] = {}
    for level, probability in items:
        if level in by_level:
            raise ValueError("Duplicate level probability")
        by_level[level] = probability
    if set(by_level) != set(range(len(by_level))):
        raise ValueError("Level probabilities must cover each level once")
    return [by_level[level] for level in range(len(by_level))]


def _token_count(count: Any) -> int | None:
    """A provider token count, or None when it is missing or not a non-negative integer."""
    if isinstance(count, int) and not isinstance(count, bool) and count >= 0:
        return count
    return None


def _record_input(span: OtelSpan, parameters: Mapping[str, Any]) -> None:
    span.set_attribute(SpanAttributes.INPUT_VALUE, json.dumps(parameters, ensure_ascii=False))


def _record_output(span: OtelSpan, body: Any) -> None:
    span.set_attribute(SpanAttributes.OUTPUT_MIME_TYPE, "application/json")
    span.set_attribute(SpanAttributes.OUTPUT_VALUE, json.dumps(body, ensure_ascii=False))


def _as_text(value: JSONValue) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def describe_http_failure(provider_name: str, status_code: int) -> str:
    """A user-facing message for a failed provider call, with a hint that fits the status.

    The upstream body is never included: it may echo the request or carry provider
    internals.
    """
    if status_code in (401, 403):
        hint = "Check the API key and whether it has access to the model."
    elif status_code == 404:
        hint = "Check the base URL and the model name."
    elif status_code == 429:
        hint = "The provider rate-limited the request. Wait and retry."
    elif status_code in (400, 422):
        hint = "Check the state and question configuration."
    elif 300 <= status_code < 400:
        hint = "The endpoint redirected; use the final URL as the base URL."
    elif status_code >= 500:
        hint = "The provider is unavailable. Retry later."
    else:
        hint = "Check the API key, model access, endpoint, and question configuration."
    return f"{provider_name} decision request failed (HTTP {status_code}). {hint}"


class UnreadableCustomProviderError(BadRequest):
    """A custom provider's stored configuration can't be decrypted or parsed, so the run
    fails before any request is sent. Like a provider failure, it is recorded as a span."""

    def __init__(self, message: str, *, provider_name: str) -> None:
        super().__init__(message)
        self.provider_name = provider_name


class DecisionRateLimitError(BadRequest):
    """The provider rate-limited the request (HTTP 429). Worth retrying after a wait."""


class DecisionTransientError(BadRequest):
    """A timeout, a connection failure, or a provider error (HTTP 5xx). Worth retrying."""


def _status_error_class(status_code: int) -> type[BadRequest]:
    if status_code == 429:
        return DecisionRateLimitError
    if status_code >= 500:
        return DecisionTransientError
    return BadRequest


def _fail(span: OtelSpan, message: str, error_class: type[BadRequest] = BadRequest) -> BadRequest:
    """Record ``message`` as the span's error status and return the error to raise.

    ``error_class`` says what kind of failure it is, so a caller that retries (the
    experiment runner) can tell a rate limit or a transient failure from a request the
    provider will always reject. Every kind is a ``BadRequest`` with the same message.
    """
    span.set_status(Status(StatusCode.ERROR, message))
    return error_class(message)


class DecisionClient(ModelClient[ClientT]):
    """A model client whose call is a decision: a non-streaming request answered
    without chat/tool emulation."""

    provider_key: ClassVar[GenerativeProviderKey]
    system: ClassVar[str]
    """The ``decision.system`` value: the decision API the client calls."""
    built_in_endpoint: ClassVar[BuiltInEndpoint]
    """How this provider finds its URL and API key for a built-in run."""

    @classmethod
    async def resolve_config(
        cls,
        *,
        base_url: str | None,
        credentials: Sequence[GenerativeCredentialInput] | None,
        session: AsyncSession,
        decrypt: Callable[[bytes], bytes],
    ) -> GenerativeModelCustomerProviderConfigType:
        """Resolve this provider's built-in config for one decision run.

        ``base_url`` is the endpoint supplied with the request. Unless it has the same
        origin as the provider's own or the server-configured URL, only an API key
        supplied with the request is sent there.

        Raises:
            BadRequest: The provider's URL or credentials can't be used.
        """
        return await resolve_builtin_config(
            cls.built_in_endpoint,
            base_url=base_url,
            credentials=credentials,
            session=session,
            decrypt=decrypt,
        )

    @override
    def get_rate_limit_key(self) -> Hashable:
        return ("decision", self.system, self._client_factory.rate_limit_key)

    @override
    def is_rate_limit_error(self, e: Exception) -> bool:
        return isinstance(e, DecisionRateLimitError)

    @override
    def is_transient_error(self, e: Exception) -> bool:
        return isinstance(e, DecisionTransientError)

    @abstractmethod
    async def invoke(self, request: DecisionRequest, span: OtelSpan) -> DecisionResponse:
        """Translate the request, call the provider SDK, and normalize its answers.

        Implementations record on ``span`` the provider request before calling, so a
        failed call still shows what was sent, and the provider's raw response after.
        Checking the answers against the questions is left to :meth:`create`.

        Raises:
            BadRequest: The request uses something this provider can't express, or the
                provider call failed.
        """
        ...

    async def create(
        self,
        *,
        request: DecisionRequest,
        tracer: Tracer,
        otel_context: Optional[OtelContext] = None,
    ) -> DecisionResponse:
        """Run the request and trace the provider's request, response, model, and usage.

        Args:
            request: Validated state and named questions.
            tracer: Trace collector owned by this execution.
            otel_context: Explicit span parent; None inherits the active context.

        Returns:
            Validated answers keyed by question name, with the resolved model and usage.

        Raises:
            BadRequest: Provider rejected the input or returned an invalid response.
        """
        with tracer.start_as_current_span(
            "Decision",
            context=otel_context,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: OpenInferenceSpanKindValues.DECISION.value,
                SpanAttributes.DECISION_SYSTEM: self.system,
                SpanAttributes.DECISION_PROVIDER: self.provider,
                SpanAttributes.DECISION_MODEL_NAME: self.model_name,
                SpanAttributes.DECISION_REQUEST_MODEL_NAME: self.model_name,
                SpanAttributes.INPUT_MIME_TYPE: "application/json",
            },
            # Without this, the SDK replaces the status ``_fail`` sets with
            # ``BadRequest: ...`` as the exception leaves the block.
            set_status_on_exception=False,
        ) as span:
            try:
                response = await self.invoke(request, span)
                validate_answers(request, response.answers)
                resolved_model = response.model.strip() or self.model_name
                span.set_attribute(SpanAttributes.DECISION_RESPONSE_MODEL_NAME, resolved_model)
                span.set_attribute(SpanAttributes.DECISION_MODEL_NAME, resolved_model)
                input_tokens = _token_count(response.input_tokens)
                output_tokens = _token_count(response.output_tokens)
                for count, attribute in (
                    (input_tokens, SpanAttributes.DECISION_TOKEN_COUNT_INPUT),
                    (output_tokens, SpanAttributes.DECISION_TOKEN_COUNT_OUTPUT),
                ):
                    if count is not None:
                        span.set_attribute(attribute, count)
                span.set_status(Status(StatusCode.OK))
                return DecisionResponse(
                    model=resolved_model,
                    answers=response.answers,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                )
            except asyncio.CancelledError:
                span.set_status(Status(StatusCode.ERROR, "Decision execution cancelled"))
                raise
            except BadRequest as error:
                raise _fail(span, str(error), type(error)) from error
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                raise _fail(
                    span, f"{self.provider_key.value} returned an invalid decision response."
                ) from error


def build_system_one_request(request: DecisionRequest, model_name: str) -> "SystemOneRequest":
    """Translate Phoenix questions into a System One request body: a predicate is a
    ``noul``, a scale is a ``score`` whose criteria are the level descriptions.

    Shared by every System One host (TypeSafe directly, and OpenRouter's
    ``/decisions`` endpoint), which all accept the same request shape.
    """
    questions: dict[str, "TypeSafeQuestion"] = {}
    for question in request.questions:
        name = question.name
        if isinstance(question, PredicateQuestion):
            noul: NoulModel = {"type": "noul", "instructions": question.instructions}
            if question.criteria is not None:
                criteria: NoulCriteria = {}
                if question.criteria.true is not None:
                    criteria["true"] = question.criteria.true
                if question.criteria.false is not None:
                    criteria["false"] = question.criteria.false
                if criteria:
                    noul["criteria"] = criteria
            questions[name] = noul
        elif isinstance(question, ChoiceQuestion):
            questions[name] = {
                "type": "choice",
                "instructions": question.instructions,
                "criteria": {option.value: option.description for option in question.choices},
            }
        elif isinstance(question, ScaleQuestion):
            questions[name] = {
                "type": "score",
                "instructions": question.instructions,
                "criteria": [
                    level.label if level.description is None else level.description
                    for level in question.levels
                ],
            }
        elif TYPE_CHECKING:
            assert_never(question)
    return {"model": model_name, "state": request.state, "questions": questions}


TYPESAFE_DECISION_MODELS: tuple[str, ...] = (
    "jev-latest",
    "jev-1.14.0",
    "jev-1.13.0",
    "jev-preview",
)


@register_client(
    GenerativeProviderKey.TYPESAFE,
    (PROVIDER_DEFAULT, *TYPESAFE_DECISION_MODELS),
    model_type="DECISION",
)
class TypeSafeDecisionClient(DecisionClient["AsyncTypeSafeClient"]):
    """TypeSafe System One. Any System One-compatible host (OpenRouter, a LiteLLM
    proxy, self-hosted vLLM Decision models) works through ``TYPESAFE_BASE_URL``."""

    provider_key = GenerativeProviderKey.TYPESAFE
    system = OpenInferenceDecisionSystemValues.TYPESAFE.value
    provider = OpenInferenceDecisionProviderValues.TYPESAFE.value
    built_in_endpoint = BuiltInEndpoint(
        label=GenerativeProviderKey.TYPESAFE.value,
        sdk="typesafe",
        api_key_env_vars=credential_env_vars(GenerativeProviderKey.TYPESAFE),
        base_url_env_var="TYPESAFE_BASE_URL",
        sdk_base_url="https://api.typesafe.ai",
    )

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="typesafe-sdk", module_name="typesafe_sdk")]

    def _build_request(self, request: DecisionRequest) -> SystemOneRequest:
        """Translate Phoenix questions into System One's: a predicate is a ``noul``, a
        scale is a ``score`` whose criteria are the level descriptions."""
        return build_system_one_request(request, self.model_name)

    @override
    async def invoke(self, request: DecisionRequest, span: OtelSpan) -> DecisionResponse:
        from typesafe_sdk import (
            TypeSafeAPIConnectionError,
            TypeSafeAPIError,
            TypeSafeAPIResponseValidationError,
            TypeSafeAPITimeoutError,
            TypeSafeError,
        )

        parameters = self._build_request(request)
        _record_input(span, parameters)
        try:
            async with self._client_factory() as client:
                response = await client.system_one(**parameters, timeout=60)
            _record_output(span, response.raw_http_response.json())
        except TypeSafeAPIResponseValidationError as error:
            _record_output(span, error.body)
            raise ValueError("Invalid TypeSafe response") from error
        except TypeSafeAPITimeoutError as error:
            raise _fail(
                span,
                "Decision request timed out. Retry or reduce the input.",
                DecisionTransientError,
            ) from error
        except TypeSafeAPIConnectionError as error:
            raise _fail(
                span, f"Could not connect to {self.provider_key.value}.", DecisionTransientError
            ) from error
        except TypeSafeAPIError as error:
            raise _fail(
                span,
                describe_http_failure(self.provider_key.value, error.status),
                _status_error_class(error.status),
            ) from error
        except TypeSafeError as error:
            raise _fail(span, "Invalid TypeSafe client configuration.") from error
        return DecisionResponse(
            model=response.model,
            answers={name: self._normalize(answer) for name, answer in response.answers.items()},
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
        )

    @staticmethod
    def _normalize(answer: TypeSafeAnswer) -> DecisionAnswer:
        if answer.type == "noul":
            return PredicateAnswer(probability=answer.noul)
        if answer.type == "choice":
            return ChoiceAnswer(
                choice=answer.choice,
                confidence=answer.confidence,
                probabilities=dict(answer.probabilities),
            )
        if answer.type == "score":
            return ScaleAnswer(
                expected_level=answer.score,
                confidence=answer.confidence,
                probabilities=_order_level_probabilities(answer.probabilities.items()),
            )
        raise ValueError(f"Unsupported TypeSafe answer type {answer.type!r}")


OPENAI_DECISION_MODELS: tuple[str, ...] = ("gpt-6-luna",)


class _OpenAIDecisionsAPIClient(DecisionClient["AsyncOpenAI"]):
    """OpenAI Decisions API request and response handling.

    OpenAI and Azure OpenAI both speak this API. Only OpenAI is a base URL plus
    an API key, so ``built_in_endpoint`` stays unset here: ``OpenAIDecisionClient``
    sets one, and ``AzureOpenAIDecisionClient`` resolves a resource URL instead.
    """

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="openai")]

    def _build_request(self, request: DecisionRequest) -> DecisionCreateParams:
        """Translate Phoenix questions into the SDK's discriminated request types.

        OpenAI's ``input`` is text, so a structured state is sent as JSON, and a
        predicate's criteria are folded into its instructions since OpenAI has no field
        for them.
        """
        questions: list[OpenAIQuestion] = []
        for question in request.questions:
            name = question.name
            instructions = question.instructions
            if isinstance(question, ChoiceQuestion):
                questions.append(
                    {
                        "name": name,
                        "type": "choice",
                        "instructions": instructions,
                        "choices": [
                            {"value": option.value}
                            if option.description is None
                            else {
                                "value": option.value,
                                "description": option.description,
                            }
                            for option in question.choices
                        ],
                    }
                )
            elif isinstance(question, ScaleQuestion):
                questions.append(
                    {
                        "name": name,
                        "type": "score",
                        "instructions": instructions,
                        "levels": [
                            {"label": level.label}
                            if level.description is None
                            else {"label": level.label, "description": level.description}
                            for level in question.levels
                        ],
                    }
                )
            elif isinstance(question, PredicateQuestion):
                if question.criteria is not None:
                    for outcome, description in (
                        ("True", question.criteria.true),
                        ("False", question.criteria.false),
                    ):
                        if description is not None:
                            instructions += f"\n{outcome} if: {description}"
                questions.append({"name": name, "type": "predicate", "instructions": instructions})
            elif TYPE_CHECKING:
                assert_never(question)
        return {"model": self.model_name, "input": _as_text(request.state), "questions": questions}

    @override
    async def invoke(self, request: DecisionRequest, span: OtelSpan) -> DecisionResponse:
        from openai import (
            APIConnectionError,
            APIStatusError,
            APITimeoutError,
        )
        from openai.types import Decision

        parameters = self._build_request(request)
        _record_input(span, parameters)
        try:
            async with self._client_factory() as client:
                response = await client.decisions.with_raw_response.create(**parameters, timeout=60)
                raw = response.http_response.json()
                _record_output(span, raw)
                decision = Decision.model_validate(raw)
        except APITimeoutError as error:
            raise _fail(
                span,
                "Decision request timed out. Retry or reduce the input.",
                DecisionTransientError,
            ) from error
        except APIConnectionError as error:
            raise _fail(
                span, f"Could not connect to {self.provider_key.value}.", DecisionTransientError
            ) from error
        except APIStatusError as error:
            raise _fail(
                span,
                describe_http_failure(self.provider_key.value, error.status_code),
                _status_error_class(error.status_code),
            ) from error
        answers: dict[str, DecisionAnswer] = {}
        for answer in decision.answers:
            if answer.name is None or answer.name in answers:
                raise ValueError("Missing or duplicate answer name")
            answers[answer.name] = self._normalize(answer)
        return DecisionResponse(
            model=decision.model,
            answers=answers,
            input_tokens=decision.usage.input_tokens,
            output_tokens=decision.usage.output_tokens,
        )

    @staticmethod
    def _normalize(answer: OpenAIAnswer) -> DecisionAnswer:
        if answer.type == "refusal":
            return RefusalAnswer()
        if answer.type == "predicate":
            return PredicateAnswer(probability=answer.probability)
        if answer.type == "choice":
            probabilities = {item.value: item.probability for item in answer.probabilities}
            if len(probabilities) != len(answer.probabilities):
                raise ValueError("Duplicate choice probability")
            return ChoiceAnswer.model_validate(
                {
                    "choice": answer.choice,
                    "confidence": answer.confidence,
                    "probabilities": probabilities,
                },
                strict=True,
            )
        return ScaleAnswer(
            expected_level=answer.score,
            confidence=answer.confidence,
            probabilities=_order_level_probabilities(
                (item.value, item.probability) for item in answer.probabilities
            ),
        )


@register_client(
    GenerativeProviderKey.OPENAI,
    (PROVIDER_DEFAULT, *OPENAI_DECISION_MODELS),
    model_type="DECISION",
)
class OpenAIDecisionClient(_OpenAIDecisionsAPIClient):
    """OpenAI Decisions API client."""

    provider_key = GenerativeProviderKey.OPENAI
    system = OpenInferenceDecisionSystemValues.OPENAI.value
    provider = OpenInferenceDecisionProviderValues.OPENAI.value
    built_in_endpoint = CHAT_ENDPOINTS[GenerativeProviderKey.OPENAI]


@register_client(
    GenerativeProviderKey.AZURE_OPENAI,
    (PROVIDER_DEFAULT, *OPENAI_DECISION_MODELS),
    model_type="DECISION",
)
class AzureOpenAIDecisionClient(_OpenAIDecisionsAPIClient):
    """OpenAI Decisions API on Azure. The model name is the deployment name.

    The client posts to ``{endpoint}/openai/v1/decisions``. ``endpoint`` is the
    Azure resource URL from the request or ``AZURE_OPENAI_ENDPOINT``. A resource
    URL plus optional default credentials is not a :class:`BuiltInEndpoint`, so
    this class resolves that config itself.
    """

    provider_key = GenerativeProviderKey.AZURE_OPENAI
    system = OpenInferenceDecisionSystemValues.OPENAI.value
    provider = "azure"  # OpenInference has no Azure decision provider value yet.

    @classmethod
    @override
    async def resolve_config(
        cls,
        *,
        base_url: str | None,
        credentials: Sequence[GenerativeCredentialInput] | None,
        session: AsyncSession,
        decrypt: Callable[[bytes], bytes],
    ) -> GenerativeModelCustomerProviderConfigType:
        return await resolve_azure_openai_config(
            endpoint=base_url,
            credentials=credentials,
            session=session,
            decrypt=decrypt,
        )


GOOGLE_DECISION_MODELS: tuple[str, ...] = ("gemini-decision-1",)

_GOOGLE_QUESTION_KEY = re.compile(r"[A-Za-z0-9_-]{1,64}")
_GOOGLE_MAX_QUESTIONS = 1000
_GOOGLE_BLOCK_CODES = frozenset(
    {"safety", "prohibited_content", "blocklist", "image_safety", "content_blocked"}
)
"""The ``error.code`` values of the HTTP 400 Gemini returns when safety filters block the
input."""


@register_client(
    GenerativeProviderKey.GOOGLE,
    (PROVIDER_DEFAULT, *GOOGLE_DECISION_MODELS),
    model_type="DECISION",
)
class GoogleDecisionClient(DecisionClient["GoogleAsyncClient"]):
    """Gemini Decisions API client (``/v1beta/decisions``)."""

    provider_key = GenerativeProviderKey.GOOGLE
    system = "google"  # OpenInference has no Google decision system value yet.
    provider = "google"  # OpenInference has no Google decision provider value yet.
    built_in_endpoint = CHAT_ENDPOINTS[GenerativeProviderKey.GOOGLE]

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="google-genai", module_name="google.genai")]

    def _build_request(self, request: DecisionRequest) -> GeminiRequest:
        """Translate Phoenix questions into Gemini's: a predicate is a ``noul``, a scale
        is a ``score`` whose criteria are the level descriptions. The question name is
        the key, so it must fit Gemini's key rule."""
        if len(request.questions) > _GOOGLE_MAX_QUESTIONS:
            raise BadRequest(
                f"{self.provider_key.value} decision models accept at most "
                f"{_GOOGLE_MAX_QUESTIONS} questions."
            )
        questions: dict[str, GeminiQuestion] = {}
        for question in request.questions:
            name = question.name
            if not _GOOGLE_QUESTION_KEY.fullmatch(name):
                raise BadRequest(
                    f"Question name {name!r} can't be sent to {self.provider_key.value}: "
                    "use 1 to 64 letters, digits, underscores, or hyphens."
                )
            if isinstance(question, PredicateQuestion):
                noul: GeminiNoulQuestion = {"type": "noul", "instructions": question.instructions}
                if question.criteria is not None:
                    criteria: GeminiNoulCriteria = {}
                    if question.criteria.true is not None:
                        criteria["true_description"] = question.criteria.true
                    if question.criteria.false is not None:
                        criteria["false_description"] = question.criteria.false
                    if criteria:
                        noul["criteria"] = criteria
                questions[name] = noul
            elif isinstance(question, ChoiceQuestion):
                questions[name] = {
                    "type": "choice",
                    "instructions": question.instructions,
                    "criteria": {
                        option.value: option.description or "" for option in question.choices
                    },
                }
            elif isinstance(question, ScaleQuestion):
                questions[name] = {
                    "type": "score",
                    "instructions": question.instructions,
                    "criteria": [
                        level.label if level.description is None else level.description
                        for level in question.levels
                    ],
                }
            elif TYPE_CHECKING:
                assert_never(question)
        return {"model": self.model_name, "input": _as_text(request.state), "questions": questions}

    @override
    async def invoke(self, request: DecisionRequest, span: OtelSpan) -> DecisionResponse:
        from google.genai._interactions import (
            APIConnectionError,
            APIStatusError,
            APITimeoutError,
            BadRequestError,
        )

        parameters = self._build_request(request)
        _record_input(span, parameters)
        try:
            async with self._client_factory() as client:
                response = await client.decisions.create(
                    **parameters, api_version="v1beta", timeout=60
                )
        except APITimeoutError as error:
            raise _fail(
                span,
                "Decision request timed out. Retry or reduce the input.",
                DecisionTransientError,
            ) from error
        except APIConnectionError as error:
            raise _fail(
                span, f"Could not connect to {self.provider_key.value}.", DecisionTransientError
            ) from error
        except BadRequestError as error:
            if not _is_google_safety_block(error.body):
                raise _fail(
                    span, describe_http_failure(self.provider_key.value, error.response.status_code)
                ) from error
            _record_output(span, error.body)
            return self._refusals(request)
        except APIStatusError as error:
            raise _fail(
                span,
                describe_http_failure(self.provider_key.value, error.response.status_code),
                _status_error_class(error.response.status_code),
            ) from error
        _record_output(span, response.model_dump(mode="json", exclude_none=True))
        usage = response.usage
        input_tokens = usage.total_input_tokens if usage else None
        output_tokens = usage.total_output_tokens if usage else None
        if response.prompt_feedback is not None and response.prompt_feedback.block_reason:
            return self._refusals(request, input_tokens=input_tokens)
        if response.answers is None:
            raise ValueError("Gemini returned no answers")
        return DecisionResponse(
            model="",
            answers={name: self._normalize(answer) for name, answer in response.answers.items()},
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )

    @staticmethod
    def _refusals(request: DecisionRequest, *, input_tokens: int | None = None) -> DecisionResponse:
        """Gemini blocks the whole input, not one question, so every question is refused."""
        return DecisionResponse(
            model="",
            answers={question.name: RefusalAnswer() for question in request.questions},
            input_tokens=input_tokens,
            output_tokens=None,
        )

    @staticmethod
    def _normalize(answer: GeminiAnswer) -> DecisionAnswer:
        if answer.type == "noul":
            return PredicateAnswer(probability=answer.noul)
        if answer.type == "choice":
            return ChoiceAnswer(
                choice=answer.choice,
                confidence=answer.confidence,
                probabilities=dict(answer.probabilities),
            )
        if answer.type == "score":
            return ScaleAnswer(
                expected_level=answer.score,
                confidence=answer.confidence,
                probabilities=_order_level_probabilities(
                    (int(index), probability) for index, probability in answer.probabilities.items()
                ),
            )
        raise ValueError(f"Unsupported Gemini answer type {answer.type!r}")


def _is_google_safety_block(body: object) -> bool:
    """Whether a Gemini HTTP 400 body says safety filters blocked the input."""
    error = body.get("error") if isinstance(body, dict) else None
    code = error.get("code") if isinstance(error, dict) else None
    return isinstance(code, str) and code.lower() in _GOOGLE_BLOCK_CODES


FIREWORKS_DECISION_MODELS: tuple[str, ...] = ("accounts/fireworks/models/rune",)


@register_client(
    GenerativeProviderKey.FIREWORKS,
    (PROVIDER_DEFAULT, *FIREWORKS_DECISION_MODELS),
    model_type="DECISION",
)
class FireworksDecisionClient(TypeSafeDecisionClient):
    """Fireworks System One decision client (``/inference/v1/systemone``)."""

    provider_key = GenerativeProviderKey.FIREWORKS
    system = OpenInferenceDecisionSystemValues.TYPESAFE.value
    provider = "fireworks"  # OpenInference has no Fireworks decision provider value yet.
    built_in_endpoint = BuiltInEndpoint(
        label=GenerativeProviderKey.FIREWORKS.value,
        sdk="typesafe",
        api_key_env_vars=credential_env_vars(GenerativeProviderKey.FIREWORKS),
        base_url_env_var="FIREWORKS_BASE_URL",
        default_base_url="https://api.fireworks.ai/inference",
        base_url_drops_v1=True,
    )


OLLAMA_DECISION_MODELS: tuple[str, ...] = (
    "nimble",
    "tev1",
    "clef",
    "clef-flash",
    "d3",
    "d1",
    "d1-omni",
    "nimble-v3",
    "pplx-decider",
    "kev",
    "laya",
    "strands-decider",
)
"""Ollama's decision models: first the four its decision guide names
(docs.ollama.com/capabilities/decision), then the rest of its library's decision
category (ollama.com/search?c=decision). ``clef`` runs locally or, as ``clef:cloud``,
on Ollama's cloud."""


@register_client(
    GenerativeProviderKey.OLLAMA,
    (PROVIDER_DEFAULT, *OLLAMA_DECISION_MODELS),
    model_type="DECISION",
)
class OllamaDecisionClient(TypeSafeDecisionClient):
    """Ollama System One decision client (``/v1/systemone``)."""

    provider_key = GenerativeProviderKey.OLLAMA
    system = OpenInferenceDecisionSystemValues.TYPESAFE.value
    provider = "ollama"  # OpenInference has no Ollama decision provider value yet.
    built_in_endpoint = BuiltInEndpoint(
        label=GenerativeProviderKey.OLLAMA.value,
        sdk="typesafe",
        api_key_env_vars=(),
        base_url_env_var="OLLAMA_BASE_URL",
        base_url_required=True,
        base_url_drops_v1=True,
    )


def _normalize_system_one_answer(answer: Mapping[str, Any]) -> DecisionAnswer:
    """Map one System One JSON answer to a Phoenix ``DecisionAnswer``.

    Phoenix only asks predicate, choice, and scale questions, so only ``noul``,
    ``choice``, ``score``, and ``refusal`` answers can come back.
    """
    answer_type = answer.get("type")
    if answer_type == "refusal":
        return RefusalAnswer()
    if answer_type == "noul":
        return PredicateAnswer(probability=answer["noul"])
    if answer_type == "choice":
        return ChoiceAnswer.model_validate(
            {
                "choice": answer["choice"],
                "confidence": answer.get("confidence"),
                "probabilities": answer.get("probabilities") or {},
            },
            strict=True,
        )
    if answer_type == "score":
        probabilities = answer.get("probabilities") or {}
        return ScaleAnswer(
            expected_level=answer["score"],
            confidence=answer.get("confidence"),
            probabilities=_order_level_probabilities(
                (int(level), probability) for level, probability in probabilities.items()
            ),
        )
    raise ValueError(f"Unsupported decision answer type {answer_type!r}")


OPENROUTER_DECISION_MODELS: tuple[str, ...] = (
    "typesafe/jev-1.16",
    "google/gemini-decision-2",
    "perplexity/guardian-1-decider",
    "nvidia/nemotron-3.5-decision-8b",
    "microsoft/microsoft-decision-1.1",
    "cloudflare/clef-2",
    "liquid/d1.3",
    "celeris/celeris-1.1-decision",
)
"""A curated subset of OpenRouter's decision catalog
(``GET /api/v1/models?output_modalities=decisions``). The full catalog changes
often, so this is a starter menu; the free-text picker still accepts any decision
model OpenRouter serves at ``/decisions``."""


@register_client(
    GenerativeProviderKey.OPENROUTER,
    (PROVIDER_DEFAULT, *OPENROUTER_DECISION_MODELS),
    model_type="DECISION",
)
class OpenRouterDecisionClient(DecisionClient["AsyncOpenAI"]):
    """OpenRouter decision models over its System One ``/decisions`` endpoint.

    OpenRouter is a gateway: every decision model, whatever the vendor, is reached
    through one System One-shaped ``POST /api/v1/decisions``. The request and
    response match TypeSafe's System One, so the request body is built the same way
    and the answers are normalized the same way; only the transport differs. It
    reuses the OpenAI-compatible client OpenRouter already uses for chat (the
    ``openai`` SDK's low-level ``post`` posts the System One body to ``/decisions``),
    so no extra dependency or base URL is introduced.
    """

    provider_key = GenerativeProviderKey.OPENROUTER
    system = OpenInferenceDecisionSystemValues.TYPESAFE.value
    provider = "openrouter"  # OpenInference has no OpenRouter decision provider value yet.
    built_in_endpoint = CHAT_ENDPOINTS[GenerativeProviderKey.OPENROUTER]

    @classmethod
    @override
    def dependencies(cls) -> list[Dependency]:
        return [Dependency(name="openai")]

    def _build_request(self, request: DecisionRequest) -> "SystemOneRequest":
        return build_system_one_request(request, self.model_name)

    @override
    async def invoke(self, request: DecisionRequest, span: OtelSpan) -> DecisionResponse:
        from openai import APIConnectionError, APIStatusError, APITimeoutError

        parameters = self._build_request(request)
        _record_input(span, parameters)
        try:
            async with self._client_factory() as client:
                raw = await client.post(
                    "/decisions",
                    cast_to=object,
                    body=dict(parameters),
                    options={"timeout": 60},
                )
        except APITimeoutError as error:
            raise _fail(
                span,
                "Decision request timed out. Retry or reduce the input.",
                DecisionTransientError,
            ) from error
        except APIConnectionError as error:
            raise _fail(
                span, f"Could not connect to {self.provider_key.value}.", DecisionTransientError
            ) from error
        except APIStatusError as error:
            message = describe_http_failure(self.provider_key.value, error.status_code)
            if error.status_code in _OPENROUTER_REJECTION_STATUSES and (
                reason := _openrouter_rejection_reason(error.body)
            ):
                message = f"{message} OpenRouter said: {reason}"
            raise _fail(span, message, _status_error_class(error.status_code)) from error
        _record_output(span, raw)
        if not isinstance(raw, Mapping):
            raise ValueError("Decision response was not an object.")
        answers_body = raw.get("answers")
        if not isinstance(answers_body, Mapping):
            raise ValueError("Decision response was missing its answers.")
        answers = {
            name: _normalize_system_one_answer(answer) for name, answer in answers_body.items()
        }
        usage = raw.get("usage")
        usage_mapping = usage if isinstance(usage, Mapping) else {}
        resolved_model = raw.get("model")
        return DecisionResponse(
            model=resolved_model if isinstance(resolved_model, str) else self.model_name,
            answers=answers,
            input_tokens=usage_mapping.get("input_tokens"),
            output_tokens=usage_mapping.get("output_tokens"),
        )


_OPENROUTER_REJECTION_STATUSES = frozenset({400, 404, 422})
"""Statuses where OpenRouter rejected the request itself, so its reason says what to
change. Auth failures are left out so a reason never echoes anything about the key."""

_MAX_OPENROUTER_REASON_LENGTH = 2000

_WRAPPED_HOST_ERROR = re.compile(r"HTTP \d{3}: (?P<body>\{.*\})", re.DOTALL)


def _openrouter_rejection_reason(body: object) -> Optional[str]:
    """OpenRouter's reason for rejecting a decision request, or None if it gave none.

    Unlike other providers' error bodies, this one is shown: OpenRouter is the gateway
    the user configured, and only its reason names the fix, such as a model it doesn't
    serve or a state the model can't read. OpenRouter puts the reason in ``message``.
    When the model's host rejected the request, the message wraps the host's own body
    (``HTTP 422: {"detail": "..."}``), whose ``detail`` is the reason.
    """
    if not isinstance(body, Mapping):
        return None
    message = body.get("message")
    if not isinstance(message, str):
        return None
    reason = message.strip()
    if wrapped := _WRAPPED_HOST_ERROR.fullmatch(reason):
        try:
            host_body = json.loads(wrapped.group("body"))
        except json.JSONDecodeError:
            host_body = None
        if isinstance(host_body, Mapping) and isinstance(host_body.get("detail"), str):
            reason = host_body["detail"].strip()
    if not reason:
        return None
    if len(reason) > _MAX_OPENROUTER_REASON_LENGTH:
        reason = reason[: _MAX_OPENROUTER_REASON_LENGTH - 1] + "…"
    return reason


def decision_client_class(
    provider_key: GenerativeProviderKey,
) -> Optional[type[DecisionClient[Any]]]:
    client_class = CLIENT_REGISTRY.get_client(provider_key, model_type="DECISION")
    assert client_class is None or issubclass(client_class, DecisionClient)
    return client_class


def _require_model_name(model_name: str) -> None:
    if not model_name.strip():
        raise BadRequest("A decision model name is required.")


def _require_dependencies(client_class: type[DecisionClient[Any]]) -> None:
    if not client_class.dependencies_are_installed():
        names = ", ".join(dependency.name for dependency in client_class.dependencies())
        raise BadRequest(f"Install {names} to run decision models.")


async def get_decision_client(
    *,
    provider: GenerativeProviderKey,
    model_name: str,
    base_url: str | None,
    credentials: Sequence[GenerativeCredentialInput] | None,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
    allowed_provider_names: Optional[frozenset[str]] = None,
) -> DecisionClient[Any]:
    """Resolve the decision client for a built-in ``provider``."""
    if allowed_provider_names is not None and provider.name not in allowed_provider_names:
        raise BadRequest("This decision provider is not permitted by the server configuration.")
    client_class = decision_client_class(provider)
    if client_class is None:
        raise BadRequest(f"{provider.value} does not offer decision models.")
    _require_model_name(model_name)
    _require_dependencies(client_class)
    config = await client_class.resolve_config(
        base_url=base_url,
        credentials=credentials,
        session=session,
        decrypt=decrypt,
    )
    return client_class(client_factory=config.get_client_factory(), model_name=model_name)


DecisionCustomProviderConfig: TypeAlias = (
    OpenAICustomProviderConfig
    | AzureOpenAICustomProviderConfig
    | TypeSafeCustomProviderConfig
    | GoogleGenAICustomProviderConfig
)

_DECISION_CUSTOM_PROVIDER_CONFIGS = (
    OpenAICustomProviderConfig,
    AzureOpenAICustomProviderConfig,
    TypeSafeCustomProviderConfig,
    GoogleGenAICustomProviderConfig,
)


def is_decision_custom_provider_config(
    config: GenerativeModelCustomerProviderConfigType,
) -> TypeGuard[DecisionCustomProviderConfig]:
    return isinstance(config, _DECISION_CUSTOM_PROVIDER_CONFIGS)


def custom_provider_decision_client_class(
    config: GenerativeModelCustomerProviderConfigType, *, provider_name: str
) -> type[DecisionClient[Any]]:
    if isinstance(config, (OpenAICustomProviderConfig, AzureOpenAICustomProviderConfig)):
        # Azure's factory returns AsyncOpenAI rooted at ``{endpoint}/openai/v1/``, where
        # Azure serves the OpenAI Decisions API, so the OpenAI client works unchanged.
        return OpenAIDecisionClient
    if isinstance(config, TypeSafeCustomProviderConfig):
        return TypeSafeDecisionClient
    if isinstance(config, GoogleGenAICustomProviderConfig):
        return GoogleDecisionClient
    raise custom_provider_without_decisions_error(provider_name)


def custom_provider_decision_client_factory(
    config: DecisionCustomProviderConfig,
) -> (
    ClientFactory[AsyncOpenAI]
    | ClientFactory[AsyncTypeSafeClient]
    | ClientFactory[GoogleAsyncClient]
):
    check_provider_base_urls(config)
    return config.get_client_factory()


async def get_custom_provider_decision_client(
    *,
    custom_provider_id: int,
    model_name: str,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
) -> DecisionClient[Any]:
    """Resolve the decision client for a custom provider.

    Raises:
        NotFound: No custom provider has this ID.
        BadRequest: The provider does not serve decision models or has an invalid base URL.
        UnreadableCustomProviderError: Stored configuration cannot be decrypted or parsed.
    """
    record = await session.get(models.GenerativeModelCustomProvider, custom_provider_id)
    if record is None:
        raise NotFound("Custom provider not found.")
    if record.models.decision is None:
        raise custom_provider_without_decisions_error(record.name)
    _require_model_name(model_name)
    try:
        decrypted = decrypt(record.config)
    except Exception as error:
        raise UnreadableCustomProviderError(
            f"Could not read custom provider '{record.name}': its stored configuration "
            "can't be decrypted, which happens when PHOENIX_SECRET changed after it was "
            "saved. Re-enter its settings under Settings > AI Providers.",
            provider_name=record.name,
        ) from error
    try:
        config = GenerativeModelCustomerProviderConfig.model_validate_json(decrypted).root
    except ValidationError as error:
        # Include only field paths, never secret values.
        fields = sorted(
            {".".join(str(part) for part in detail["loc"]) or "(root)" for detail in error.errors()}
        )
        raise UnreadableCustomProviderError(
            f"Could not read custom provider '{record.name}': its stored configuration is "
            f"invalid ({', '.join(fields)}). Edit it under Settings > AI Providers.",
            provider_name=record.name,
        ) from error
    client_class = custom_provider_decision_client_class(config, provider_name=record.name)
    _require_dependencies(client_class)
    assert is_decision_custom_provider_config(config)
    return client_class(
        model_name=model_name,
        client_factory=custom_provider_decision_client_factory(config),
        provider=record.provider,
    )


async def resolve_decision_client(
    *,
    model_provider: ModelProvider,
    model_name: str,
    custom_provider_id: Optional[int] = None,
    base_url: Optional[str] = None,
    credentials: Optional[Sequence[GenerativeCredentialInput]] = None,
    session: AsyncSession,
    decrypt: Callable[[bytes], bytes],
) -> DecisionClient[Any]:
    """Resolve either a custom-provider or built-in DecisionClient."""
    if custom_provider_id is not None:
        return await get_custom_provider_decision_client(
            custom_provider_id=custom_provider_id,
            model_name=model_name,
            session=session,
            decrypt=decrypt,
        )
    return await get_decision_client(
        provider=GenerativeProviderKey.from_model_provider(model_provider),
        model_name=model_name,
        base_url=base_url,
        credentials=credentials,
        session=session,
        decrypt=decrypt,
    )
