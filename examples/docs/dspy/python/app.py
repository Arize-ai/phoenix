"""Trace a DSPy predictor."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "dspy-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import dspy
from phoenix.otel import using_attributes


class BasicQA(dspy.Signature):
    """Answer questions with short factoid answers."""

    question = dspy.InputField()
    answer = dspy.OutputField(desc="often between 1 and 5 words")


lm = dspy.LM("openai/gpt-5.6-terra")
dspy.configure(lm=lm)

with using_attributes(
    session_id="my-test-session",
    user_id="my-test-user",
    metadata={
        "test-int": 1,
        "test-str": "string",
        "test-list": [1, 2, 3],
        "test-dict": {
            "key-1": "val-1",
            "key-2": "val-2",
        },
    },
    tags=["tag-1", "tag-2"],
    prompt_template_version="v1.0",
    prompt_template_variables={
        "city": "Johannesburg",
        "date": "July 11th",
    },
):
    # Define the predictor.
    generate_answer = dspy.Predict(BasicQA)

    # Call the predictor on a particular input.
    pred = generate_answer(question="What is the capital of the united states?")
    print(f"Predicted Answer: {pred.answer}")
# docs:end run

tracer_provider.force_flush()
