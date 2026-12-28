"""Validate evaluator output configurations and decision input mappings."""

from typing import Optional, Sequence

from phoenix.db import models
from phoenix.db.types.annotation_configs import (
    CategoricalOutputConfig,
    OutputConfigType,
)
from phoenix.db.types.evaluators import InputMapping
from phoenix.db.types.prompts import (
    PromptToolChoiceNone,
    PromptToolChoiceSpecificFunctionTool,
    PromptToolFunction,
    PromptToolRaw,
)
from phoenix.server.api.exceptions import BadRequest
from phoenix.server.decisions.rendering import decision_variables


def require_prompt_tools(
    prompt_version: models.PromptVersion,
    *,
    output_configs: Sequence[CategoricalOutputConfig],
) -> None:
    """Refuse a prompt version that an LLM evaluator with these output configs cannot run.

    The model answers each output config by calling the function tool of the same name with a
    label, so the prompt version must:

    - define tools;
    - have a tool_choice other than 'none';
    - define a function tool named after each output config;
    - when its tool_choice forces one function, force a tool it defines, and have only the
      output config named after that tool, since the model calls no other tool.

    A prompt that breaks one of these rules fails every run, so it is refused when the
    evaluator is saved. A raw tool keeps its name in a provider-specific shape, so a prompt
    with one is checked only for tools and tool_choice.
    """
    output_names = [config.name for config in output_configs]
    tools = prompt_version.tools
    if tools is None:
        raise BadRequest(
            "An LLM evaluator's prompt version must define a function tool for each output "
            "config, named after it, that the model calls with a label. This prompt version "
            f"has no tools; add one for {_quoted_names(output_names)}."
        )
    tool_choice = tools.tool_choice
    if isinstance(tool_choice, PromptToolChoiceNone):
        raise BadRequest(
            "An LLM evaluator's prompt version must let the model call its tools, but its "
            "tool_choice is 'none'. Use 'one_or_more' so the model answers every output config."
        )
    if any(isinstance(tool, PromptToolRaw) for tool in tools.tools):
        return
    function_names = [
        tool.function.name for tool in tools.tools if isinstance(tool, PromptToolFunction)
    ]
    if isinstance(tool_choice, PromptToolChoiceSpecificFunctionTool):
        forced_name = tool_choice.function_name
        if forced_name not in function_names:
            raise BadRequest(
                f"The prompt version's tool_choice forces the tool {forced_name!r}, which it "
                f"does not define. Its tools: {_quoted_names(function_names)}."
            )
        if unanswered := [name for name in output_names if name != forced_name]:
            raise BadRequest(
                f"The prompt version's tool_choice forces only the tool {forced_name!r}, so "
                "the model never calls the tools for the output configs "
                f"{_quoted_names(unanswered)}. Use tool_choice 'one_or_more' so the model "
                "answers every output config."
            )
        return
    if unanswered := [name for name in output_names if name not in function_names]:
        raise BadRequest(
            "Each output config of an LLM evaluator needs a function tool of the same name in "
            "its prompt version, which the model calls with a label. The prompt version has "
            f"no tool for {_quoted_names(unanswered)}; its tools: "
            f"{_quoted_names(function_names)}."
        )


def _quoted_names(names: Sequence[str]) -> str:
    return ", ".join(repr(name) for name in names) or "none"


def require_categorical_output_configs(configs: Sequence[OutputConfigType]) -> None:
    """LLM evaluators answer through a label-choosing tool, so every output must be categorical."""
    if any(not isinstance(config, CategoricalOutputConfig) for config in configs):
        raise ValueError(
            "LLM evaluators only support categorical output configs. Non-categorical config found."
        )


# The keys of the context a dataset evaluator judges a run with (see experiment_runner).
EVALUATOR_CONTEXT_KEYS = ("input", "output", "reference", "metadata")
# What online evaluation fills from a span, trace, or session; there is no reference.
PROJECT_EVALUATOR_CONTEXT_KEYS = ("input", "output", "metadata")


def validate_decision_input_mapping(
    version: models.DecisionVersion,
    input_mapping: Optional[InputMapping],
    *,
    context_keys: Sequence[str] = EVALUATOR_CONTEXT_KEYS,
    context: str = "experiment run",
) -> None:
    """Reject a mapping that names variables the decision doesn't use, or leaves one of its
    variables unfillable.

    Keys the decision doesn't use would otherwise be silently dropped at run time. An
    unmapped variable is filled from the context only when it is named like one of the
    context's keys; any other would fail every run as missing.
    """
    declared = decision_variables(version.template_format, version.state, version.questions)
    mapped = (
        set(input_mapping.path_mapping) | set(input_mapping.literal_mapping)
        if input_mapping is not None
        else set()
    )
    if unknown := sorted(mapped - set(declared)):
        raise BadRequest(
            f"Input mapping names variables the decision doesn't use: "
            f"{', '.join(repr(k) for k in unknown)}. "
            f"Its variables: {', '.join(repr(n) for n in declared) or 'none'}"
        )
    if unfilled := [name for name in declared if name not in mapped and name not in context_keys]:
        raise BadRequest(
            f"Map the variables {', '.join(repr(name) for name in unfilled)}: only variables named "
            f"{', '.join(repr(key) for key in context_keys)} are filled from the "
            f"{context} without a mapping"
        )
