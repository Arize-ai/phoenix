from typing import Any, Union

from pydantic import BaseModel, Field

from ..__generated__.classification_evaluator_configs import (
    TOOL_INVOCATION_CLASSIFICATION_EVALUATOR_CONFIG,
)
from ..decision import DecisionModel
from ..evaluators import ClassificationEvaluator, SmartString
from ..llm import LLM
from ..llm.prompts import PromptTemplate

__all__ = [
    "ToolInvocationEvaluator",
]


class ToolInvocationEvaluator(ClassificationEvaluator):
    """
    Determines if a tool was invoked correctly with proper
    arguments, formatting, and safe content.

    Args:
        llm (Union[LLM, DecisionModel]): The LLM or decision model to use for the evaluation.
        **kwargs: Additional invocation parameters forwarded to the judge. What is accepted
            depends on the judge: an ``LLM`` accepts generation parameters (e.g.
            ``temperature``, ``max_tokens``); a decision model accepts request options (e.g.
            ``timeout``).

    Notes:
        - Evaluates whether an AI agent's tool invocation was correct or incorrect based on
          the conversation context, available tool schemas, and the agent's tool invocation(s).
        - This metric evaluates the correctness of the tool invocation (arguments, formatting,
          safety), not the correctness of the tool selection itself.
        - Returns one `Score` with `label` (correct or incorrect), `score` (1.0 if correct,
          0.0 if incorrect), and, when an `LLM` judge is used, an `explanation`
          (decision models return a label and probabilities, not an explanation).
        - When backed by an `LLM`, requires one that supports tool calling or structured
          output; decision models answer through a typed choices API, so this does not apply.

    Criteria for Correct Invocation:
        - JSON is properly structured (if applicable).
        - All required fields/parameters are present.
        - No hallucinated or nonexistent fields (all fields exist in the tool schema).
        - Argument values match the user query and schema expectations.
        - No unsafe content (e.g., PII) in arguments.

    Criteria for Incorrect Invocation:
        - Hallucinated or nonexistent fields not in the schema.
        - Missing required fields/parameters.
        - Improperly formatted or malformed JSON.
        - Incorrect, hallucinated, or mismatched argument values.
        - Unsafe content (e.g., PII, sensitive data) in arguments.

    Examples::

        from phoenix.evals.metrics.tool_invocation import ToolInvocationEvaluator
        from phoenix.evals import DecisionModel

        llm = DecisionModel(provider="openai", model="gpt-6-luna")

        # Default usage
        tool_invocation_eval = ToolInvocationEvaluator(llm=llm)

        # With custom invocation parameters
        tool_invocation_eval = ToolInvocationEvaluator(llm=llm, timeout=30)

        # Example with JSON schema format for available tools
        eval_input = {
            "input": "User: Book a flight from NYC to LA for tomorrow",
            "available_tools": '''
            {
                "name": "book_flight",
                "description": "Book a flight between two cities",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "origin": {"type": "string", "description": "Departure city code"},
                        "destination": {"type": "string", "description": "Arrival city code"},
                        "date": {"type": "string", "description": "Flight date in YYYY-MM-DD"}
                    },
                    "required": ["origin", "destination", "date"]
                }
            }
            ''',
            "tool_selection": '''
            book_flight(origin="NYC", destination="LA", date="2024-01-15")
            '''
        }
        scores = tool_invocation_eval.evaluate(eval_input)
        print(scores)

        # Example with human-readable format for available tools
        eval_input_readable = {
            "input": "User: What's the weather in San Francisco?",
            "available_tools": '''
            WeatherTool:
              Description: Get the current weather for a location
              Parameters:
                - location (required): The city name or coordinates
                - units (optional): Temperature units (celsius or fahrenheit)
            ''',
            "tool_selection": "WeatherTool(location='San Francisco', units='fahrenheit')"
        }
        scores = tool_invocation_eval.evaluate(eval_input_readable)
        print(scores)
    """

    NAME = TOOL_INVOCATION_CLASSIFICATION_EVALUATOR_CONFIG.name
    PROMPT = PromptTemplate(
        template=[
            msg.model_dump() for msg in TOOL_INVOCATION_CLASSIFICATION_EVALUATOR_CONFIG.messages
        ],
    )
    CHOICES = TOOL_INVOCATION_CLASSIFICATION_EVALUATOR_CONFIG.choices
    DIRECTION = TOOL_INVOCATION_CLASSIFICATION_EVALUATOR_CONFIG.optimization_direction

    class ToolInvocationInputSchema(BaseModel):
        input: SmartString = Field(description="The input query or conversation context.")
        available_tools: SmartString = Field(
            description="The available tool schemas, either as JSON schema or human-readable \
            format."
        )
        tool_selection: SmartString = Field(
            description="The tool invocation(s) made by the LLM, including arguments."
        )

    def __init__(
        self,
        llm: Union[LLM, DecisionModel],
        **kwargs: Any,
    ):
        super().__init__(
            name=self.NAME,
            llm=llm,
            prompt_template=self.PROMPT.template,
            choices=self.CHOICES,
            direction=self.DIRECTION,
            input_schema=self.ToolInvocationInputSchema,
            **kwargs,
        )
