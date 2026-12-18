import json
import logging
from typing import Any, Dict, List, Type, Union, cast

from ...prompts import (
    Message,
    MessageRole,
    PromptLike,
    classify_message_list_kind,
    normalize_role,
    validate_message_dict,
)
from ...registries import register_adapter, register_provider
from ...types import BaseLLMAdapter, ObjectGenerationMethod
from ._factories import GoogleGenAIClientWrapper, create_google_genai_client

__all__ = [
    "GoogleGenAIAdapter",
]

logger = logging.getLogger(__name__)


class GoogleGenAIRateLimitError(Exception):
    pass


def identify_google_genai_client(client: Any) -> bool:
    if isinstance(client, GoogleGenAIClientWrapper):
        return True
    if hasattr(client, "models") and hasattr(client, "chats"):
        return True
    return False


def get_google_genai_rate_limit_errors() -> list[Type[Exception]]:
    return [GoogleGenAIRateLimitError]


@register_adapter(
    identifier=identify_google_genai_client,
    name="google-genai",
)
@register_provider(
    provider="google",
    client_factory=create_google_genai_client,
    get_rate_limit_errors=get_google_genai_rate_limit_errors,
    dependencies=["google-genai"],
)
class GoogleGenAIAdapter(BaseLLMAdapter):
    def __init__(self, client: Any, model: str):
        super().__init__(client, model)
        self._validate_client()
        self._is_async = self._check_if_async_client()

    @classmethod
    def client_name(cls) -> str:
        return "google-genai"

    def _validate_client(self) -> None:
        if not hasattr(self.client, "models"):
            raise ValueError("GoogleGenAIAdapter requires a Google GenAI client.")

    def _check_if_async_client(self) -> bool:
        if hasattr(self.client, "aio"):
            return False
        return True

    def _safe_extract_config_params(self, config: Any) -> Dict[str, Any]:
        """Safely extract parameters from a GenerateContentConfig object.

        This method avoids using config.__dict__ directly, which may contain
        private attributes, internal state, or computed properties that the
        constructor doesn't accept.

        Args:
            config: A GenerateContentConfig object (or similar config object).

        Returns:
            A dictionary of public attributes that can be safely passed to the constructor.
        """
        # Try Pydantic v2 model_dump() method first
        if hasattr(config, "model_dump"):
            try:
                return config.model_dump()  # type: ignore[no-any-return]
            except Exception:
                pass

        # Try Pydantic v1 dict() method
        if hasattr(config, "dict"):
            try:
                return config.dict()  # type: ignore[no-any-return]
            except Exception:
                pass

        # Try to_dict() method (common in dataclasses and other models)
        if hasattr(config, "to_dict"):
            try:
                return config.to_dict()  # type: ignore[no-any-return]
            except Exception:
                pass

        # Fallback: filter __dict__ to exclude private attributes
        # This excludes attributes starting with _ (private) or __ (dunder)
        config_dict = {}
        for key, value in getattr(config, "__dict__", {}).items():
            # Only include public attributes (not starting with _)
            if not key.startswith("_"):
                config_dict[key] = value

        return config_dict

    def generate_text(self, prompt: PromptLike, **kwargs: Any) -> str:
        if self._is_async:
            raise ValueError(
                "Cannot call sync method generate_text() on async Google GenAI client."
            )

        content, system_instruction = self._build_content(prompt)

        # Add system_instruction to config if present
        if system_instruction:
            from google import genai

            config = kwargs.get("config")
            if config is None:
                config = genai.types.GenerateContentConfig(system_instruction=system_instruction)
            elif isinstance(config, dict):
                config["system_instruction"] = system_instruction
            else:
                # It's a GenerateContentConfig object, we need to merge
                config_params = self._safe_extract_config_params(config)
                config_params["system_instruction"] = system_instruction
                config = genai.types.GenerateContentConfig(**config_params)
            kwargs["config"] = config

        try:
            response = self.client.models.generate_content(
                model=self.client.model, contents=content, **kwargs
            )
            if hasattr(response, "text"):
                return cast(str, response.text)
            else:
                raise ValueError("Google GenAI returned unexpected content format")
        except Exception as e:
            self._handle_api_error(e)
            logger.error(f"Google GenAI completion failed: {e}")
            raise

    async def async_generate_text(self, prompt: PromptLike, **kwargs: Any) -> str:
        if not self._is_async:
            raise ValueError(
                "Cannot call async method async_generate_text() on sync Google GenAI client."
            )

        content, system_instruction = self._build_content(prompt)

        # Add system_instruction to config if present
        if system_instruction:
            from google import genai

            config = kwargs.get("config")
            if config is None:
                config = genai.types.GenerateContentConfig(system_instruction=system_instruction)
            elif isinstance(config, dict):
                config["system_instruction"] = system_instruction
            else:
                # It's a GenerateContentConfig object, we need to merge
                config_params = self._safe_extract_config_params(config)
                config_params["system_instruction"] = system_instruction
                config = genai.types.GenerateContentConfig(**config_params)
            kwargs["config"] = config

        try:
            response = await self.client.models.generate_content(
                model=self.client.model, contents=content, **kwargs
            )
            if hasattr(response, "text"):
                return cast(str, response.text)
            else:
                raise ValueError("Google GenAI returned unexpected content format")
        except Exception as e:
            self._handle_api_error(e)
            logger.error(f"Google GenAI async completion failed: {e}")
            raise

    def generate_object(
        self,
        prompt: PromptLike,
        schema: Dict[str, Any],
        method: ObjectGenerationMethod = ObjectGenerationMethod.AUTO,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        if self._is_async:
            raise ValueError(
                "Cannot call sync method generate_object() on async Google GenAI client. "
                "Use async_generate_object() instead or provide a sync Google GenAI client."
            )
        self._validate_schema(schema)

        if method == ObjectGenerationMethod.STRUCTURED_OUTPUT:
            return self._generate_with_structured_output(prompt, schema, **kwargs)

        elif method == ObjectGenerationMethod.TOOL_CALLING:
            return self._generate_with_tool_calling(prompt, schema, **kwargs)

        elif method == ObjectGenerationMethod.AUTO:
            # Discovery: try structured output first, fall back to tool calling only
            # on a genuine capability-mismatch signal. Rate-limit and transient
            # errors propagate so the outer RateLimiter can retry and so a
            # transient failure never silently downgrades the request to a path
            # without server-side schema enforcement.
            try:
                return self._generate_with_structured_output(prompt, schema, **kwargs)
            except Exception as structured_error:
                if not _is_capability_mismatch(structured_error):
                    raise
                logger.debug(
                    f"Structured output rejected by {self.client.model}, falling back to tool "
                    f"calling: {structured_error}"
                )
                try:
                    return self._generate_with_tool_calling(prompt, schema, **kwargs)
                except GoogleGenAIRateLimitError:
                    raise
                except Exception as tool_error:
                    raise ValueError(
                        f"Google GenAI model {self.client.model} failed with both structured "
                        f"output and tool calling. Structured output error: {structured_error}. "
                        f"Tool calling error: {tool_error}"
                    ) from tool_error

        else:
            raise ValueError(f"Unsupported object generation method: {method}")

    async def async_generate_object(
        self,
        prompt: PromptLike,
        schema: Dict[str, Any],
        method: ObjectGenerationMethod = ObjectGenerationMethod.AUTO,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        if not self._is_async:
            raise ValueError(
                "Cannot call async method async_generate_object() on sync Google GenAI client."
            )
        self._validate_schema(schema)

        if method == ObjectGenerationMethod.STRUCTURED_OUTPUT:
            return await self._async_generate_with_structured_output(prompt, schema, **kwargs)

        elif method == ObjectGenerationMethod.TOOL_CALLING:
            return await self._async_generate_with_tool_calling(prompt, schema, **kwargs)

        elif method == ObjectGenerationMethod.AUTO:
            # Same capability-mismatch-only fallback as the sync path above.
            try:
                return await self._async_generate_with_structured_output(prompt, schema, **kwargs)
            except Exception as structured_error:
                if not _is_capability_mismatch(structured_error):
                    raise
                logger.debug(
                    f"Structured output rejected by {self.client.model}, falling back to tool "
                    f"calling: {structured_error}"
                )
                try:
                    return await self._async_generate_with_tool_calling(prompt, schema, **kwargs)
                except GoogleGenAIRateLimitError:
                    raise
                except Exception as tool_error:
                    raise ValueError(
                        f"Google GenAI model {self.client.model} failed with both structured "
                        f"output and tool calling. Structured output error: {structured_error}. "
                        f"Tool calling error: {tool_error}"
                    ) from tool_error

        else:
            raise ValueError(f"Unsupported object generation method: {method}")

    def _build_object_config(self, kwargs: Dict[str, Any], **required: Any) -> Any:
        """Build the config for object generation, merging a caller-supplied ``config``.

        ``config`` is taken out of ``kwargs`` so it is not passed to ``generate_content`` twice.
        The caller's output schema and tool fields are dropped, including those that belong to the
        other generation method: the adapter sets the ones the chosen method needs. Any other value
        in ``required`` that is ``None`` falls back to the caller's value, if any.

        Args:
            kwargs: The keyword arguments of the call; a ``config`` entry is removed.
            **required: Config fields the adapter needs for the chosen generation method.

        Returns:
            A ``GenerateContentConfig`` combining both.
        """
        from google import genai

        caller_config = kwargs.pop("config", None)
        if caller_config is None:
            params: Dict[str, Any] = {}
        elif isinstance(caller_config, dict):
            params = dict(caller_config)
        else:
            params = self._safe_extract_config_params(caller_config)
        for key in (
            "response_mime_type",
            "response_schema",
            "response_json_schema",
            "tools",
            "tool_config",
        ):
            params.pop(key, None)
        params.update({key: value for key, value in required.items() if value is not None})
        return genai.types.GenerateContentConfig(**params)

    def _generate_with_structured_output(
        self,
        prompt: PromptLike,
        schema: Dict[str, Any],
        **kwargs: Any,
    ) -> Dict[str, Any]:

        content, system_instruction = self._build_content(prompt)

        config = self._build_object_config(
            kwargs,
            response_mime_type="application/json",
            response_schema=schema,
            system_instruction=system_instruction if system_instruction else None,
        )

        try:
            response = self.client.models.generate_content(
                model=self.client.model, contents=content, config=config, **kwargs
            )

            if hasattr(response, "text"):
                return cast(Dict[str, Any], json.loads(response.text))
            else:
                raise ValueError("Google GenAI returned no content")
        except Exception as e:
            self._handle_api_error(e)
            raise

    async def _async_generate_with_structured_output(
        self,
        prompt: PromptLike,
        schema: Dict[str, Any],
        **kwargs: Any,
    ) -> Dict[str, Any]:

        content, system_instruction = self._build_content(prompt)

        config = self._build_object_config(
            kwargs,
            response_mime_type="application/json",
            response_schema=schema,
            system_instruction=system_instruction if system_instruction else None,
        )

        try:
            response = await self.client.models.generate_content(
                model=self.client.model, contents=content, config=config, **kwargs
            )

            if hasattr(response, "text"):
                return cast(Dict[str, Any], json.loads(response.text))
            else:
                raise ValueError("Google GenAI returned no content")
        except Exception as e:
            self._handle_api_error(e)
            raise

    def _generate_with_tool_calling(
        self,
        prompt: PromptLike,
        schema: Dict[str, Any],
        **kwargs: Any,
    ) -> Dict[str, Any]:
        from google import genai

        content, system_instruction = self._build_content(prompt)
        tool = self._schema_to_tool(schema)
        any_config_mode = genai.types.FunctionCallingConfigMode("ANY")

        config = self._build_object_config(
            kwargs,
            tools=[tool],
            tool_config=genai.types.ToolConfig(
                function_calling_config=genai.types.FunctionCallingConfig(mode=any_config_mode)
            ),
            system_instruction=system_instruction if system_instruction else None,
        )

        try:
            response = self.client.models.generate_content(
                model=self.client.model, contents=content, config=config, **kwargs
            )

            if hasattr(response, "candidates") and response.candidates:
                for candidate in response.candidates:
                    if hasattr(candidate, "content") and hasattr(candidate.content, "parts"):
                        for part in candidate.content.parts:
                            if getattr(part, "function_call", None) is not None:
                                return cast(Dict[str, Any], dict(part.function_call.args))

            raise ValueError("No function call in response")
        except Exception as e:
            self._handle_api_error(e)
            raise

    async def _async_generate_with_tool_calling(
        self,
        prompt: PromptLike,
        schema: Dict[str, Any],
        **kwargs: Any,
    ) -> Dict[str, Any]:
        from google import genai

        content, system_instruction = self._build_content(prompt)
        tool = self._schema_to_tool(schema)
        any_config_mode = genai.types.FunctionCallingConfigMode("ANY")

        config = self._build_object_config(
            kwargs,
            tools=[tool],
            tool_config=genai.types.ToolConfig(
                function_calling_config=genai.types.FunctionCallingConfig(mode=any_config_mode)
            ),
            system_instruction=system_instruction if system_instruction else None,
        )

        try:
            response = await self.client.models.generate_content(
                model=self.client.model, contents=content, config=config, **kwargs
            )

            if hasattr(response, "candidates") and response.candidates:
                for candidate in response.candidates:
                    if hasattr(candidate, "content") and hasattr(candidate.content, "parts"):
                        for part in candidate.content.parts:
                            if getattr(part, "function_call", None) is not None:
                                return cast(Dict[str, Any], dict(part.function_call.args))

            raise ValueError("No function call in response")
        except Exception as e:
            self._handle_api_error(e)
            raise

    def _schema_to_tool(self, schema: Dict[str, Any]) -> Any:
        from google import genai

        description = schema.get(
            "description", "Extract structured data according to the provided schema"
        )

        function_declaration = genai.types.FunctionDeclaration(
            name="extract_structured_data",
            description=description,
            parameters_json_schema=schema,
        )

        return genai.types.Tool(function_declarations=[function_declaration])

    def _extract_text_from_content(self, content: Any) -> str:
        """Extract text from content, handling both string and structured content.

        Args:
            content: Either a string, a list of ContentPart dictionaries, or None.

        Returns:
            Extracted text content, joined with newlines if multiple parts. Returns empty string
            if content is None or empty.
        """
        if content is None:
            return ""

        if isinstance(content, str):
            return content

        # Extract text from TextContentPart items only
        text_parts = []
        for part in content:
            if part.get("type") == "text":
                text_parts.append(part["text"])

        # Join all text parts with newlines
        return "\n".join(text_parts)

    def _transform_messages_to_google(self, messages: List[Message]) -> List[Dict[str, Any]]:
        """Transform List[Message] TypedDict to Google GenAI format.

        Note: System messages are NOT included in the returned messages.
        They should be extracted separately and passed as the 'system_instruction' parameter.

        Args:
            messages: List of Message TypedDicts with MessageRole enum.

        Returns:
            List of Google-formatted message dicts with 'parts' structure (without system messages).
        """
        google_messages = []

        for msg in messages:
            role = msg["role"]
            content = msg["content"]

            # Skip system messages - they should be handled separately.
            # Google has no "developer" role, so DEVELOPER folds into the same
            # system-extraction path as SYSTEM.
            if role in (MessageRole.SYSTEM, MessageRole.DEVELOPER):
                continue

            # Map MessageRole enum to Google role strings
            # Google uses "model" instead of "assistant"
            if role == MessageRole.AI:
                google_role = "model"
            elif role == MessageRole.USER:
                google_role = "user"
            else:
                # Fallback
                google_role = role.value if isinstance(role, MessageRole) else str(role)
                # Special case for "assistant" string
                if google_role == "assistant":
                    google_role = "model"

            # Handle content - can be string or List[ContentPart]
            text_content = self._extract_text_from_content(content)
            google_messages.append({"role": google_role, "parts": [{"text": text_content}]})

        return google_messages

    def _build_content(self, prompt: PromptLike) -> tuple[Union[str, List[Dict[str, Any]]], str]:
        """Build content for Google GenAI API.

        Returns:
            Tuple of (content, system_instruction) where system_instruction is extracted
            from system messages
        """
        if isinstance(prompt, str):
            return prompt, ""

        if isinstance(prompt, list):
            if not prompt:
                raise ValueError("Prompt message list cannot be empty.")
            # Reject mixed lists (typed Message + raw dict) up front.
            if classify_message_list_kind(prompt) == "typed":
                messages_typed = cast(List[Message], prompt)
            else:
                # OpenAI-style dict messages — validate and canonicalize before
                # routing through the typed transform.  Normalizing ``developer``
                # to SYSTEM ensures those messages land in ``system_instruction``
                # rather than being rejected by the Google API.
                messages_typed = []
                for i, msg in enumerate(cast(List[Dict[str, Any]], prompt)):
                    validate_message_dict(msg, index=i)
                    role = normalize_role(msg["role"])
                    messages_typed.append(Message(role=role, content=msg["content"]))

            # Extract system messages first (DEVELOPER folds into SYSTEM here —
            # Google has no separate wire role for it).
            system_messages = [
                msg
                for msg in messages_typed
                if msg["role"] in (MessageRole.SYSTEM, MessageRole.DEVELOPER)
            ]
            system_instruction = "\n".join(
                self._extract_text_from_content(msg["content"]) for msg in system_messages
            )
            # Transform List[Message] to Google format (will skip system messages)
            google_messages = self._transform_messages_to_google(messages_typed)
            return google_messages, system_instruction

        # If we get here, prompt is an unexpected type
        raise ValueError(f"Expected prompt to be str or list, got {type(prompt).__name__}")

    def _validate_schema(self, schema: Dict[str, Any]) -> None:
        if not schema:
            raise ValueError(f"Schema must be a non-empty dictionary, got {type(schema)}")

        properties = schema.get("properties", {})
        required = schema.get("required", [])

        if properties and required:
            property_names = set(properties.keys())
            required_names = set(required)

            missing_properties = required_names - property_names
            if missing_properties:
                raise ValueError(
                    f"Schema validation error: Required fields {list(missing_properties)} "
                    f"are not defined in properties. "
                    f"Properties: {list(property_names)}, Required: {list(required_names)}"
                )

    def _handle_api_error(self, error: Exception) -> None:
        try:
            from google.genai.errors import APIError

            if isinstance(error, APIError):
                if (
                    getattr(error, "code", None) == 429
                    or getattr(error, "status", "") == "RESOURCE_EXHAUSTED"
                ):
                    raise GoogleGenAIRateLimitError(str(error)) from error
        except ImportError:
            pass


def _is_capability_mismatch(error: Exception) -> bool:
    """Whether the GenAI API rejected the request itself, so ``AUTO`` may retry it.

    Google reports an unsupported schema or response MIME type as 400
    ``INVALID_ARGUMENT``, and that is the only signal ``AUTO`` mode falls back on.
    Auth, not-found, timeout and server-side failures must propagate instead:
    re-sending the same request as a tool call would bypass the server-side
    schema enforcement of the structured-output path and defeat the outer
    ``RateLimiter``.
    """
    try:
        from google.genai.errors import APIError
    except ImportError:
        return False

    if not isinstance(error, APIError):
        return False
    code = getattr(error, "code", None)
    if code is None:
        return getattr(error, "status", "") == "INVALID_ARGUMENT"
    try:
        code = int(code)
    except (TypeError, ValueError):
        return False
    return code == 400
