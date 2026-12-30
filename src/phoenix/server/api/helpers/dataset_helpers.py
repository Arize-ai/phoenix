import json
from collections.abc import Mapping
from typing import Any, Literal, Optional, Sequence, TypedDict

from openinference.semconv.trace import (
    MessageAttributes,
    MessageContentAttributes,
    OpenInferenceMimeTypeValues,
    OpenInferenceSpanKindValues,
    SpanAttributes,
    ToolAttributes,
    ToolCallAttributes,
)
from strawberry.relay.types import GlobalID
from typing_extensions import NotRequired

from phoenix.db.models import Span, SpanAnnotation, User
from phoenix.trace.attributes import get_attribute_value


def get_dataset_example_input(span: Span) -> dict[str, Any]:
    """
    Extracts the input value from a span and returns it as a dictionary. Input
    values from LLM spans are extracted from the input messages and prompt
    template variables (if present). For other span kinds, the input is
    extracted from the input value and input mime type attributes.
    """
    span_kind = span.span_kind
    attributes = span.attributes
    input_value = get_attribute_value(attributes, INPUT_VALUE)
    input_mime_type = get_attribute_value(attributes, INPUT_MIME_TYPE)
    prompt_template_variables = get_attribute_value(attributes, LLM_PROMPT_TEMPLATE_VARIABLES)
    input_messages = get_attribute_value(attributes, LLM_INPUT_MESSAGES)
    tool_definitions = []
    if tools := get_attribute_value(attributes, LLM_TOOLS):
        for tool in tools:
            if definition := get_attribute_value(tool, TOOL_DEFINITION):
                tool_definitions.append(definition)
    if span_kind == LLM:
        return _get_llm_span_input(
            input_messages=input_messages,
            input_value=input_value,
            input_mime_type=input_mime_type,
            prompt_template_variables=prompt_template_variables,
            tools=tool_definitions,
        )
    return _get_generic_io_value(io_value=input_value, mime_type=input_mime_type, kind="input")


def get_dataset_example_output(span: Span) -> dict[str, Any]:
    """
    Extracts the output value from a span and returns it as a dictionary. Output
    values from LLM spans are extracted from the output messages (if present).
    Output from retriever spans are extracted from the retrieval documents (if
    present). For other span kinds, the output is extracted from the output
    value and output mime type attributes.
    """
    span_kind = span.span_kind
    attributes = span.attributes
    output_value = get_attribute_value(attributes, OUTPUT_VALUE)
    output_mime_type = get_attribute_value(attributes, OUTPUT_MIME_TYPE)
    output_messages = get_attribute_value(attributes, LLM_OUTPUT_MESSAGES)
    retrieval_documents = get_attribute_value(attributes, RETRIEVAL_DOCUMENTS)
    if span_kind == LLM:
        messages_or_output = _get_llm_span_output(
            output_messages=output_messages,
            output_value=output_value,
            output_mime_type=output_mime_type,
        )
        return {
            **messages_or_output,
        }
    if span_kind == OpenInferenceSpanKindValues.RETRIEVER.value:
        return _get_retriever_span_output(
            retrieval_documents=retrieval_documents,
            output_value=output_value,
            output_mime_type=output_mime_type,
        )
    return _get_generic_io_value(io_value=output_value, mime_type=output_mime_type, kind="output")


def get_dataset_example_metadata(
    span: Span,
    *,
    trace_id: str,
    annotations: Sequence[SpanAnnotation],
) -> dict[str, Any]:
    """The example ``metadata`` for a span: the span's own ``metadata`` attribute
    spread flat, the filter language's span scalars, and the record fields.
    Shared by the span→example converter, the evaluation context, and the
    example-revision preview, so all three agree on shape.
    """
    user_metadata = get_attribute_value(span.attributes, SpanAttributes.METADATA)
    return {
        **(user_metadata if isinstance(user_metadata, Mapping) else {}),
        "span_id": span.span_id,
        "trace_id": trace_id,
        "parent_id": span.parent_id,
        "name": span.name,
        "span_kind": span.span_kind,
        "status_code": span.status_code,
        "status_message": span.status_message,
        "latency_ms": span.latency_ms,
        "start_time": span.start_time.isoformat(),
        "end_time": span.end_time.isoformat(),
        "attributes": span.attributes,
        "events": span.events,
        "annotations": get_span_annotations_by_name(annotations),
    }


def dataset_example_eval_context(*, input: Any, output: Any, metadata: Any) -> dict[str, Any]:
    return {
        "input": input,
        "output": output,
        "metadata": metadata,
    }


def build_annotation_record(
    *,
    label: Optional[str],
    score: Optional[float],
    explanation: Optional[str],
    metadata: dict[str, Any],
    annotator_kind: str,
    user_id: Optional[str],
    username: Optional[str],
    email: Optional[str],
) -> dict[str, Any]:
    return {
        "label": label,
        "score": score,
        "explanation": explanation,
        "metadata": metadata,
        "annotator_kind": annotator_kind,
        "user_id": user_id,
        "username": username,
        "email": email,
    }


def get_span_annotations_by_name(
    annotations: Sequence[SpanAnnotation],
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for annotation in sorted(annotations, key=lambda a: a.id):
        grouped.setdefault(annotation.name, []).append(
            build_annotation_record(
                label=annotation.label,
                score=annotation.score,
                explanation=annotation.explanation,
                metadata=annotation.metadata_,
                annotator_kind=annotation.annotator_kind,
                user_id=str(GlobalID(User.__name__, str(user_id)))
                if (user_id := annotation.user_id) is not None
                else None,
                username=user.username if (user := annotation.user) is not None else None,
                email=user.email if user is not None else None,
            )
        )
    return grouped


def get_experiment_example_output(span: Span) -> dict[str, Any]:
    """
    Extracts the output value from an experiment run span and returns it as a dictionary. Output
    values from LLM spans are extracted from the output messages (if present).
    Output from retriever spans are extracted from the retrieval documents (if
    present). For other span kinds, the output is extracted from the output
    value and output mime type attributes.
    """
    span_kind = span.span_kind
    attributes = span.attributes
    output_value = get_attribute_value(attributes, OUTPUT_VALUE)
    output_mime_type = get_attribute_value(attributes, OUTPUT_MIME_TYPE)
    output_messages = get_attribute_value(attributes, LLM_OUTPUT_MESSAGES)
    retrieval_documents = get_attribute_value(attributes, RETRIEVAL_DOCUMENTS)
    if span_kind == LLM:
        messages_or_output = _get_llm_span_output(
            output_messages=output_messages,
            output_value=output_value,
            output_mime_type=output_mime_type,
        )
        tool_definitions = []
        if tools := get_attribute_value(attributes, LLM_TOOLS):
            for tool in tools:
                if definition := get_attribute_value(tool, TOOL_DEFINITION):
                    tool_definitions.append(definition)
        tool_definitions_data = [
            decoded
            for tool_definition in tool_definitions
            if (decoded := _safely_json_decode(tool_definition)) is not None
        ]
        return {
            **messages_or_output,
            "available_tools": tool_definitions_data,
        }
    if span_kind == OpenInferenceSpanKindValues.RETRIEVER.value:
        return _get_retriever_span_output(
            retrieval_documents=retrieval_documents,
            output_value=output_value,
            output_mime_type=output_mime_type,
        )
    return _get_generic_io_value(io_value=output_value, mime_type=output_mime_type, kind="output")


def _get_llm_span_input(
    input_messages: Any,
    input_value: Any,
    input_mime_type: Optional[str],
    prompt_template_variables: Any,
    tools: Any,
) -> dict[str, Any]:
    """
    Extracts the input value from an LLM span and returns it as a dictionary.
    The input is extracted from the input messages (if present) and prompt
    template variables (if present).
    """
    input: dict[str, Any] = {}
    if messages := [_get_message(m) for m in input_messages or ()]:
        input["messages"] = messages
    if not input:
        input = _get_generic_io_value(io_value=input_value, mime_type=input_mime_type, kind="input")
    if prompt_template_variables_data := _safely_json_decode(prompt_template_variables):
        # Hoist template variables to top level as individual key-value pairs
        input.update(prompt_template_variables_data)
        # Keep the original nested structure for compatibility
    if tool_definitions_data := [_safely_json_decode(tool_definition) for tool_definition in tools]:
        input["tools"] = tool_definitions_data
    return input


def _get_llm_span_output(
    output_messages: Any,
    output_value: Any,
    output_mime_type: Optional[str],
) -> dict[str, Any]:
    """
    Extracts the output value from an LLM span and returns it as a dictionary.
    The output is extracted from the output messages (if present).
    """
    raw = [_get_message(m) for m in output_messages or ()]
    if not raw:
        return _get_generic_io_value(
            io_value=output_value, mime_type=output_mime_type, kind="output"
        )
    # OpenAI Responses API emits one output item per message/tool_call; merge
    # consecutive assistant items into one (content + tool_calls).
    messages = _merge_assistant_output_items(raw)
    return {"messages": messages}


def _get_retriever_span_output(
    retrieval_documents: Any,
    output_value: Any,
    output_mime_type: Optional[str],
) -> dict[str, Any]:
    """
    Extracts the output value from a retriever span and returns it as a dictionary.
    The output is extracted from the retrieval documents (if present).
    """
    if (retrieval_documents := _parse_retrieval_documents(retrieval_documents)) is not None:
        return {"documents": retrieval_documents}
    return _get_generic_io_value(io_value=output_value, mime_type=output_mime_type, kind="output")


def _get_generic_io_value(
    io_value: Any, mime_type: Optional[str], kind: Literal["input", "output"]
) -> dict[str, Any]:
    """
    Makes a best-effort attempt to extract the input or output value from a span
    and returns it as a dictionary.
    """
    if (
        mime_type == OpenInferenceMimeTypeValues.JSON.value
        and (io_value_data := _safely_json_decode(io_value)) is not None
    ):
        if isinstance(io_value_data, dict):
            return io_value_data
        else:
            return {kind: io_value_data}
    if isinstance(io_value, str):
        return {kind: io_value}
    return {}


class _Function(TypedDict):
    name: str
    arguments: str


class _ToolCall(TypedDict):
    id: NotRequired[str]
    type: Literal["function"]
    function: _Function


class _Message(TypedDict):
    role: str
    content: NotRequired[Any]
    name: NotRequired[str]
    tool_call_id: NotRequired[str]
    tool_calls: NotRequired[Sequence[_ToolCall]]


def _merge_assistant_output_items(raw: list[_Message]) -> list[_Message]:
    """
    Merge consecutive assistant-role items into a single ``_Message``.

    The OpenAI Responses API instrumentor emits one ``LLM_OUTPUT_MESSAGES``
    item per output item (a text block *or* a tool-call), so a single
    assistant turn can arrive as two or three separate messages.  This
    function collapses each *run* of consecutive assistant items into one
    ``_Message`` that carries both ``content`` and ``tool_calls``.

    Non-assistant messages are passed through unchanged.
    """
    result: list[_Message] = []
    i = 0
    while i < len(raw):
        msg = raw[i]
        if msg["role"] != "assistant":
            result.append(msg)
            i += 1
            continue
        # Start a new merged assistant message from the first item in the run.
        content = msg.get("content")
        name = msg.get("name")
        tool_call_id = msg.get("tool_call_id")
        tool_calls: list[_ToolCall] = list(msg.get("tool_calls") or [])
        j = i + 1
        while j < len(raw) and raw[j]["role"] == "assistant":
            next_msg = raw[j]
            if next_tool_calls := next_msg.get("tool_calls"):
                tool_calls.extend(next_tool_calls)
            if content is None and next_msg.get("content") is not None:
                content = next_msg["content"]
            if name is None and next_msg.get("name") is not None:
                name = next_msg["name"]
            if tool_call_id is None and next_msg.get("tool_call_id") is not None:
                tool_call_id = next_msg["tool_call_id"]
            j += 1
        merged = _Message(role="assistant")
        if content is not None:
            merged["content"] = content
        if name is not None:
            merged["name"] = name
        if tool_call_id is not None:
            merged["tool_call_id"] = tool_call_id
        if tool_calls:
            merged["tool_calls"] = tool_calls
        result.append(merged)
        i = j
    return result


def _get_content_from_message_contents(message: Mapping[str, Any]) -> Optional[str]:
    """
    Extract plain-text content from OpenInference message.contents.

    The OpenAI Responses API instrumentor emits output under
    LLM_OUTPUT_MESSAGES.{i}.MESSAGE_CONTENTS.{j}.MESSAGE_CONTENT_TEXT (and
    MESSAGE_CONTENT_TYPE) for each content block, so after unflatten
    message.contents is a list of blocks; we take message_content.text from each.

    Reasoning blocks are skipped: they also carry message_content.text (e.g. the
    summary of a Responses API reasoning item), but they are not the reply.
    """
    contents = get_attribute_value(message, MESSAGE_CONTENTS)
    if not isinstance(contents, Sequence) or isinstance(contents, str):
        return None
    parts: list[str] = []
    for item in contents:
        if isinstance(item, Mapping):
            if get_attribute_value(item, MESSAGE_CONTENT_TYPE) == "reasoning":
                continue
            text = get_attribute_value(item, MESSAGE_CONTENT_TEXT)
            if isinstance(text, str):
                parts.append(text)
    return "\n\n".join(parts) if parts else None


def _serialize_tool_call_arguments(arguments: Any) -> str:
    """
    Return tool call arguments as a JSON string for Chat Completions compatibility.

    Strings (including already-encoded or malformed JSON) are preserved verbatim without
    double-encoding, missing arguments default to ``"{}"``, and non-string values are
    JSON-serialized.
    """
    if arguments is None:
        return "{}"
    if isinstance(arguments, str):
        return arguments
    try:
        return json.dumps(arguments)
    except (TypeError, ValueError):
        return str(arguments)


def _get_message(message: Mapping[str, Any]) -> _Message:
    content = get_attribute_value(message, MESSAGE_CONTENT)
    if content is None:
        content = _get_content_from_message_contents(message)
    name = get_attribute_value(message, MESSAGE_NAME)
    message_tool_call_id = get_attribute_value(message, MESSAGE_TOOL_CALL_ID)
    # Collect tool_calls from both legacy function_call and modern tool_calls attributes.
    tool_calls: list[_ToolCall] = []
    # Legacy: single function_call is folded into tool_calls.
    function_name = get_attribute_value(message, MESSAGE_FUNCTION_CALL_NAME)
    raw_arguments = get_attribute_value(message, MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON)
    if function_name is not None or raw_arguments is not None:
        function = _Function(
            name=function_name or "",
            arguments=_serialize_tool_call_arguments(raw_arguments),
        )
        tool_calls.append(_ToolCall(type="function", function=function))
    # Instrumentor emits MESSAGE_TOOL_CALLS.{j}.* with integer j; unflatten gives a list.
    raw_tool_calls = get_attribute_value(message, MESSAGE_TOOL_CALLS)
    if not isinstance(raw_tool_calls, Sequence) or isinstance(raw_tool_calls, str):
        raw_tool_calls = ()
    for raw_tool_call in raw_tool_calls:
        if not isinstance(raw_tool_call, Mapping):
            continue
        function_name = get_attribute_value(raw_tool_call, TOOL_CALL_FUNCTION_NAME)
        raw_arguments = get_attribute_value(raw_tool_call, TOOL_CALL_FUNCTION_ARGUMENTS_JSON)
        if function_name is not None or raw_arguments is not None:
            tool_call = _ToolCall(
                type="function",
                function=_Function(
                    name=function_name or "",
                    arguments=_serialize_tool_call_arguments(raw_arguments),
                ),
            )
            tool_call_id = get_attribute_value(raw_tool_call, TOOL_CALL_ID)
            if isinstance(tool_call_id, str) and tool_call_id:
                tool_call["id"] = tool_call_id
            tool_calls.append(tool_call)
    role = get_attribute_value(message, MESSAGE_ROLE) or "assistant"
    msg = _Message(role=role)
    if content is not None:
        msg["content"] = content
    if name is not None:
        msg["name"] = name
    if isinstance(message_tool_call_id, str) and message_tool_call_id:
        msg["tool_call_id"] = message_tool_call_id
    if tool_calls:
        msg["tool_calls"] = tool_calls
    return msg


def _parse_retrieval_documents(retrieval_documents: Any) -> Optional[list[dict[str, Any]]]:
    """
    Safely un-nests a list of retrieval documents.

    Example: [{"document": {"content": "..."}}] -> [{"content": "..."}]
    """
    if not isinstance(retrieval_documents, list):
        return None
    docs = []
    for retrieval_doc in retrieval_documents:
        if not isinstance(retrieval_doc, dict) or not (doc := retrieval_doc.get("document")):
            return None
        docs.append(doc)
    return docs


def _safely_json_decode(value: Any) -> Any:
    """
    Safely decodes a JSON-encoded value.
    """
    if isinstance(value, dict):
        return value
    if not isinstance(value, str):
        return None
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return None


# MessageAttributes
MESSAGE_CONTENT = MessageAttributes.MESSAGE_CONTENT
MESSAGE_CONTENTS = MessageAttributes.MESSAGE_CONTENTS
MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON = MessageAttributes.MESSAGE_FUNCTION_CALL_ARGUMENTS_JSON
MESSAGE_FUNCTION_CALL_NAME = MessageAttributes.MESSAGE_FUNCTION_CALL_NAME
MESSAGE_NAME = MessageAttributes.MESSAGE_NAME
MESSAGE_ROLE = MessageAttributes.MESSAGE_ROLE
MESSAGE_TOOL_CALL_ID = MessageAttributes.MESSAGE_TOOL_CALL_ID
MESSAGE_TOOL_CALLS = MessageAttributes.MESSAGE_TOOL_CALLS

# MessageContentAttributes (e.g. OpenAI Responses API output)
MESSAGE_CONTENT_TEXT = MessageContentAttributes.MESSAGE_CONTENT_TEXT
MESSAGE_CONTENT_TYPE = MessageContentAttributes.MESSAGE_CONTENT_TYPE

# OpenInferenceSpanKindValues
LLM = OpenInferenceSpanKindValues.LLM.value

# SpanAttributes
INPUT_MIME_TYPE = SpanAttributes.INPUT_MIME_TYPE
INPUT_VALUE = SpanAttributes.INPUT_VALUE
LLM_INPUT_MESSAGES = SpanAttributes.LLM_INPUT_MESSAGES
LLM_OUTPUT_MESSAGES = SpanAttributes.LLM_OUTPUT_MESSAGES
LLM_PROMPT_TEMPLATE_VARIABLES = SpanAttributes.LLM_PROMPT_TEMPLATE_VARIABLES
OUTPUT_MIME_TYPE = SpanAttributes.OUTPUT_MIME_TYPE
OUTPUT_VALUE = SpanAttributes.OUTPUT_VALUE
RETRIEVAL_DOCUMENTS = SpanAttributes.RETRIEVAL_DOCUMENTS

# ToolCallAttributes
TOOL_CALL_FUNCTION_ARGUMENTS_JSON = ToolCallAttributes.TOOL_CALL_FUNCTION_ARGUMENTS_JSON
TOOL_CALL_FUNCTION_NAME = ToolCallAttributes.TOOL_CALL_FUNCTION_NAME
TOOL_CALL_ID = ToolCallAttributes.TOOL_CALL_ID

# ToolAttributes
LLM_TOOLS = SpanAttributes.LLM_TOOLS
TOOL_DEFINITION = ToolAttributes.TOOL_JSON_SCHEMA
