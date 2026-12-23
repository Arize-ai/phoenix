"""Run Pydantic Evals over traces from Phoenix, then log the results to Phoenix."""

# docs:start setup
import os

from phoenix.otel import register

project_name = os.environ.get("PHOENIX_PROJECT_NAME", "pydantic-evals-tutorial")

tracer_provider = register(
    project_name=project_name,
    auto_instrument=True,  # Automatically instrument OpenAI calls
)
# docs:end setup

# docs:start traces
from openai import OpenAI

client = OpenAI()

inputs = [
    "What is the capital of France?",
    "Who wrote Romeo and Juliet?",
    "What is the largest planet in our solar system?",
]


def generate_trace(question: str) -> None:
    client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {
                "role": "system",
                "content": "You are a helpful assistant. Only respond with the answer to the question as a single word or proper noun.",
            },
            {"role": "user", "content": question},
        ],
    )


for question in inputs:
    generate_trace(question)
# docs:end traces

tracer_provider.force_flush()

# docs:start export
from phoenix.client import Client
from phoenix.client.types.spans import SpanQuery

query = SpanQuery().select(
    "llm.input_messages",
    "llm.output_messages",
)

# Query spans from Phoenix
phoenix_client = Client()
spans = phoenix_client.spans.get_spans_dataframe(query=query, project_identifier=project_name)
# docs:end export

# Phoenix writes spans in the background, so wait until the new spans are there.
import time

for _ in range(30):
    if len(spans) >= len(inputs):
        break
    time.sleep(1)
    spans = phoenix_client.spans.get_spans_dataframe(query=query, project_identifier=project_name)

# docs:start rename
spans = spans.rename(columns={"llm.input_messages": "input", "llm.output_messages": "output"})
spans["input"] = spans["input"].apply(lambda x: x[1].get("message").get("content"))
spans["output"] = spans["output"].apply(lambda x: x[0].get("message").get("content"))
# docs:end rename

# docs:start cases
from pydantic_evals import Case, Dataset

cases = [
    Case(
        name="capital of France",
        inputs="What is the capital of France?",
        expected_output="Paris",
    ),
    Case(
        name="author of Romeo and Juliet",
        inputs="Who wrote Romeo and Juliet?",
        expected_output="William Shakespeare",
    ),
    Case(
        name="largest planet",
        inputs="What is the largest planet in our solar system?",
        expected_output="Jupiter",
    ),
]
# docs:end cases

# docs:start evaluators
from difflib import SequenceMatcher

from pydantic_evals.evaluators import Evaluator, EvaluatorContext


class MatchesExpectedOutput(Evaluator[str, str]):
    def evaluate(self, ctx: EvaluatorContext[str, str]) -> bool:
        is_correct = ctx.expected_output == ctx.output
        return is_correct


class FuzzyMatchesOutput(Evaluator[str, str]):
    def evaluate(self, ctx: EvaluatorContext[str, str]) -> bool:
        def similarity_ratio(a: str, b: str) -> float:
            return SequenceMatcher(None, a, b).ratio()

        # Consider it correct if similarity is above 0.8 (80%)
        is_correct = similarity_ratio(ctx.expected_output or "", ctx.output) > 0.8
        return is_correct


# docs:end evaluators


# docs:start task
async def task(question: str) -> str:
    output = spans.loc[spans["input"] == question, "output"].iloc[0]
    return output


# Create dataset with evaluators
dataset = Dataset(
    name="pydantic-evals-tutorial",
    cases=cases,
    evaluators=[MatchesExpectedOutput(), FuzzyMatchesOutput()],
)
# docs:end task

# docs:start judge
from pydantic_evals.evaluators import LLMJudge

dataset.add_evaluator(
    LLMJudge(
        rubric="Output and Expected Output should represent the same answer, even if the text doesn't match exactly",
        include_input=True,
        include_expected_output=True,
        model="openai:gpt-4o-mini",
    ),
)
# docs:end judge

# docs:start evaluate
report = dataset.evaluate_sync(task)
print(report)
# docs:end evaluate

# docs:start upload
# Create dataframes for each evaluator
meo_spans = spans.copy()
fuzzy_label_spans = spans.copy()
llm_label_spans = spans.copy()

for case in report.cases:
    # Extract evaluation results
    meo_label = case.assertions["MatchesExpectedOutput"].value
    fuzzy_label = case.assertions["FuzzyMatchesOutput"].value
    llm_label = case.assertions["LLMJudge"].value

    # Update labels in dataframes
    meo_spans.loc[meo_spans["input"] == case.inputs, "label"] = str(meo_label)
    fuzzy_label_spans.loc[fuzzy_label_spans["input"] == case.inputs, "label"] = str(fuzzy_label)
    llm_label_spans.loc[llm_label_spans["input"] == case.inputs, "label"] = str(llm_label)

# Add scores for Phoenix metrics
meo_spans["score"] = meo_spans["label"].apply(lambda x: 1 if x == "True" else 0)
fuzzy_label_spans["score"] = fuzzy_label_spans["label"].apply(lambda x: 1 if x == "True" else 0)
llm_label_spans["score"] = llm_label_spans["label"].apply(lambda x: 1 if x == "True" else 0)

# Upload to Phoenix
phoenix_client.spans.log_span_annotations_dataframe(
    dataframe=meo_spans, annotation_name="Direct Match Eval", annotator_kind="CODE"
)
phoenix_client.spans.log_span_annotations_dataframe(
    dataframe=fuzzy_label_spans, annotation_name="Fuzzy Match Eval", annotator_kind="CODE"
)
phoenix_client.spans.log_span_annotations_dataframe(
    dataframe=llm_label_spans, annotation_name="LLM Match Eval", annotator_kind="LLM"
)
# docs:end upload
