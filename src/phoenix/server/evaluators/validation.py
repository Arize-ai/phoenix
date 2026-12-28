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
    """LLM evaluators read each output's label from a call to the tool named after it, so a
    prompt the model cannot answer every output through fails every run; refuse it when the
    evaluator is saved rather than when a job runs it."""
    tools = prompt_version.tools
    if tools is None:
        raise BadRequest("Evaluator prompts require tools")
    tool_choice = tools.tool_choice
    if isinstance(tool_choice, PromptToolChoiceNone):
        raise BadRequest(
            "Evaluator prompts must let the model call a tool; the tool choice is 'none'"
        )
    if any(isinstance(tool, PromptToolRaw) for tool in tools.tools):
        # A raw tool's name sits in a provider-specific shape, so the tool names can't be
        # checked against the outputs.
        return
    function_names = {
        tool.function.name for tool in tools.tools if isinstance(tool, PromptToolFunction)
    }
    if isinstance(tool_choice, PromptToolChoiceSpecificFunctionTool):
        if tool_choice.function_name not in function_names:
            raise BadRequest(
                f"The evaluator prompt's tool choice names {tool_choice.function_name!r}, "
                "which is not one of its tools"
            )
        answerable_names = {tool_choice.function_name}
    else:
        answerable_names = function_names
    if unanswered := [
        config.name for config in output_configs if config.name not in answerable_names
    ]:
        raise BadRequest(
            "Each evaluator output needs a tool of the same name that the model can call; "
            f"none for {', '.join(repr(name) for name in unanswered)}"
        )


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
