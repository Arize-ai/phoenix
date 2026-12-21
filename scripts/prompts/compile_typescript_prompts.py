"""
Compiles YAML prompts into TypeScript code.
"""

import argparse
import json
import re
from pathlib import Path
from typing import Literal, Optional

import yaml
from jinja2 import Template
from phoenix.evals.llm.prompts import FormatterFactory
from pydantic import BaseModel, field_validator, model_validator


class PromptMessage(BaseModel):
    role: Literal["user"]
    content: str


EvaluatorScope = Literal["span", "trace", "session"]
EvaluatorCategory = Literal[
    "grounding_and_retrieval",
    "agents",
    "response_quality",
    "safety_and_security",
    "user_experience",
]


class EvaluatorInput(BaseModel):
    description: str

    @field_validator("description")
    @classmethod
    def description_must_not_be_empty(cls, description: str) -> str:
        if not description.strip():
            raise ValueError("input description must not be empty")
        return description


class ClassificationEvaluatorConfig(BaseModel):
    name: str
    description: str
    optimization_direction: Literal["minimize", "maximize", "neutral"]
    messages: list[PromptMessage]
    choices: list[str] | dict[str, float]
    substitutions: Optional[dict[str, str]] = None
    labels: list[str] = []
    scope: Optional[EvaluatorScope] = None
    recommended: bool = False
    category: Optional[EvaluatorCategory] = None
    details: Optional[str] = None
    inputs: Optional[dict[str, EvaluatorInput]] = None
    # Gallery defaults for a project evaluator created from this config: the
    # filter condition in the DSL of `scope`, and JSONPath expressions keyed by
    # declared input name. Omit either to fall back to the level's defaults.
    default_filter_condition: Optional[str] = None
    default_path_mapping: Optional[dict[str, str]] = None

    @field_validator("inputs")
    @classmethod
    def input_names_must_not_be_empty(
        cls, inputs: Optional[dict[str, EvaluatorInput]]
    ) -> Optional[dict[str, EvaluatorInput]]:
        if inputs is not None and any(not input_name.strip() for input_name in inputs):
            raise ValueError("input name must not be empty")
        return inputs

    @model_validator(mode="after")
    def validate_source_inputs(self) -> "ClassificationEvaluatorConfig":
        if self.inputs is None:
            return self

        source_variables = set()
        for message in self.messages:
            source_variables.update(_get_template_variables(message.content))

        declared_inputs = set(self.inputs)
        missing_inputs = source_variables - declared_inputs
        unused_inputs = declared_inputs - source_variables
        if missing_inputs or unused_inputs:
            errors = []
            if missing_inputs:
                errors.append(f"missing inputs: {sorted(missing_inputs)}")
            if unused_inputs:
                errors.append(f"unused inputs: {sorted(unused_inputs)}")
            raise ValueError("; ".join(errors))
        return self

    @model_validator(mode="after")
    def validate_gallery_defaults(self) -> "ClassificationEvaluatorConfig":
        filter_condition = self.default_filter_condition
        if filter_condition is not None and not filter_condition.strip():
            raise ValueError("default filter condition must not be empty")
        if self.default_path_mapping is None:
            return self
        if self.inputs is None:
            raise ValueError("default path mapping requires declared inputs")
        undeclared = sorted(set(self.default_path_mapping) - set(self.inputs))
        if undeclared:
            raise ValueError(f"default path mapping names undeclared inputs: {undeclared}")
        if any(not path.strip() for path in self.default_path_mapping.values()):
            raise ValueError("default path mapping paths must not be empty")
        return self


def _get_template_variables(template: str) -> set[str]:
    formatter = FormatterFactory.auto_detect_and_create(template)
    return {
        re.split(r"[.\[]", variable, maxsplit=1)[0]
        for variable in formatter.extract_variables(template)
        if variable != "."
    }


CLASSIFICATION_EVALUATOR_CONFIG_FILE_TEMPLATE = """\
// This file is generated. Do not edit by hand.

import type { ClassificationEvaluatorConfig } from "../types";

export const {{ config_name }} = {
  name: "{{ evaluator_name }}",
  description: "{{ description }}",
  optimizationDirection: "{{ optimization_direction }}",
  template: [
    {
      role: "{{ role }}",
      content: `
{{ content }}
`,
    },
  ],
  choices: {{ choices_json }},
} satisfies ClassificationEvaluatorConfig;
"""

INDEX_TEMPLATE = """\
// This file is generated. Do not edit by hand.

{% for config_name in config_names -%}
export { {{ config_name }} } from "./{{ config_name }}";
{% endfor -%}
"""  # noqa: E501


def snake_to_camel(snake_str: str) -> str:
    """
    Convert snake_case string to camelCase.
    e.g., "document_text" -> "documentText"
    """
    components = snake_str.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


def convert_mustache_variables_to_camel_case(content: str) -> str:
    """
    Convert all mustache variables from snake_case to camelCase.
    e.g., "{{document_text}}" -> "{{documentText}}"
    """

    def replace_var(match: re.Match[str]) -> str:
        var_name = match.group(1)
        camel_case = snake_to_camel(var_name)
        return f"{{{{{camel_case}}}}}"

    return re.sub(r"\{\{(\w+)\}\}", replace_var, content)


def get_template_file_contents(config_name: str, config: ClassificationEvaluatorConfig) -> str:
    """
    Gets the TypeScript code contents for a classification evaluator config.
    """
    template = Template(CLASSIFICATION_EVALUATOR_CONFIG_FILE_TEMPLATE)
    evaluator_name = config.name
    description = config.description
    if isinstance(config.choices, list):
        choices_json = json.dumps(config.choices, indent=2)
    else:
        choices = {label: int(score) for label, score in config.choices.items()}
        choices_json = json.dumps(choices, indent=2)
    template_content = convert_mustache_variables_to_camel_case(config.messages[0].content.strip())
    optimization_direction = config.optimization_direction.upper()
    content = template.render(
        config_name=config_name,
        evaluator_name=evaluator_name,
        description=description,
        role=config.messages[0].role,
        content=template_content,
        choices_json=choices_json,
        optimization_direction=optimization_direction,
    )
    return content


def get_index_file_contents(config_names: list[str]) -> str:
    """
    Gets the index.ts file contents with exports for all configs.
    """
    template = Template(INDEX_TEMPLATE)
    content = template.render(config_names=config_names)
    return content


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compile YAML prompts to TypeScript code")
    parser.add_argument(
        "compiled_module_path",
        type=Path,
        help="Path to the compiled module",
    )

    args = parser.parse_args()

    output_dir = args.compiled_module_path
    prompts_dir = Path("prompts/classification_evaluator_configs")

    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)

    # Compile all YAML prompts to TypeScript
    yaml_files = list(prompts_dir.glob("*_CLASSIFICATION_EVALUATOR_CONFIG.yaml"))
    config_names = []

    for yaml_file in sorted(yaml_files):
        config_name = yaml_file.stem
        config_names.append(config_name)

        # Read and validate YAML
        with open(yaml_file, "r", encoding="utf-8") as f:
            raw_config = yaml.safe_load(f)
        config = ClassificationEvaluatorConfig.model_validate(raw_config)

        # Generate file for the config
        content = get_template_file_contents(config_name, config)
        output_path = output_dir / f"{config_name}.ts"
        output_path.write_text(content, encoding="utf-8")

    # Generate the index.ts file
    index_content = get_index_file_contents(config_names)
    index_path = output_dir / "index.ts"
    index_path.write_text(index_content, encoding="utf-8")
