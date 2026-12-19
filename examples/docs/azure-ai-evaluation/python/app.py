"""Grade Phoenix traces and score a Phoenix experiment with Azure AI Evaluation."""

# docs:start evaluator
import json
import os
import time
from typing import Any

import pandas as pd
from azure.ai.evaluation import GroundednessEvaluator
from phoenix.client import Client

TIMESTAMP = int(time.time())

# Microsoft GroundednessEvaluator scores 1–5: higher means better grounded
# in the supplied context. 5 means fully supported; 1 means the response
# directly contradicts the context.
groundedness = GroundednessEvaluator(
    model_config={
        "type": "openai",
        "api_key": os.environ["OPENAI_API_KEY"],
        "model": "gpt-4.1-mini",
        "base_url": os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"),
    }
)

# Two-row dataset: row 0 is factual (the answer matches the reference),
# row 1 is hallucinated. Both flows grade these same rows.
ROWS = [
    {
        "input": "What is the capital of France?",
        "output": "Paris is the capital of France.",
        "reference": "Paris is the capital and most populous city of France.",
    },
    {
        "input": "What is the capital of France?",
        "output": "Berlin is the capital of France.",
        "reference": "Paris is the capital and most populous city of France.",
    },
]

px_client = Client()
# docs:end evaluator

# docs:start trace
from datetime import datetime, timezone

from openai import OpenAI
from phoenix.otel import register

PROJECT_NAME = os.environ.get(
    "PHOENIX_PROJECT_NAME", f"azure-ai-evaluation-tracing-example-{TIMESTAMP}"
)

# auto_instrument=True picks up the installed OpenInference OpenAI instrumentor.
tracer_provider = register(project_name=PROJECT_NAME, auto_instrument=True)

# Fetch only the spans that this run creates, even in a project that has older spans.
traced_after = datetime.now(timezone.utc)

oai = OpenAI()
for row in ROWS:
    oai.chat.completions.create(
        model="gpt-5.4-mini",
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a fact-recall assistant. The user states the "
                    "exact answer to use; reply with that verbatim."
                ),
            },
            {
                "role": "user",
                "content": (f"Question: {row['input']}\nAnswer (reply verbatim): {row['output']}"),
            },
        ],
    )

tracer_provider.force_flush()
print(f"Project: {PROJECT_NAME}")

spans_df = None
for _ in range(12):
    time.sleep(5)
    spans_df = px_client.spans.get_spans_dataframe(
        project_identifier=PROJECT_NAME, start_time=traced_after
    )
    if len(spans_df) >= len(ROWS):
        break
else:
    raise RuntimeError("Spans never appeared after 60s")

spans_df = spans_df.sort_values("start_time").reset_index(drop=True)
# docs:end trace

# docs:start evaluate
scores = []
labels = []
explanations = []
for row, output_value in zip(ROWS, spans_df["attributes.output.value"]):
    result = groundedness(
        query=row["input"],
        response=json.loads(output_value)["choices"][0]["message"]["content"],
        context=row["reference"],
    )
    passed = result["groundedness_result"] == "pass"
    scores.append(1.0 if passed else 0.0)
    labels.append("grounded" if passed else "ungrounded")
    explanations.append(result.get("groundedness_reason", ""))
# docs:end evaluate

# docs:start log
eval_df = pd.DataFrame(
    {
        "span_id": spans_df["context.span_id"],
        "score": scores,
        "label": labels,
        "explanation": explanations,
    }
).set_index("span_id")

px_client.spans.log_span_annotations_dataframe(
    dataframe=eval_df,
    annotation_name="groundedness",
    annotator_kind="LLM",
)

flow1_display = pd.DataFrame(
    {
        "input": [r["input"] for r in ROWS],
        "output": [r["output"] for r in ROWS],
        "score": scores,
    }
)
print("Flow 1 results:")
print(flow1_display.to_string())
# docs:end log

# docs:start dataset
DATASET_NAME = f"azure-ai-evaluation-experiment-example-ds-{TIMESTAMP}"
dataset = px_client.datasets.create_dataset(
    name=DATASET_NAME,
    dataframe=pd.DataFrame(ROWS),
    input_keys=["input"],
    output_keys=["output"],
    metadata_keys=["reference"],
)
print(f"Dataset: {DATASET_NAME}")
# docs:end dataset


# docs:start task
def task(input: dict[str, Any], expected: dict[str, Any]) -> str:
    return expected["output"]


# docs:end task


# docs:start wrap
def groundedness_eval(
    input: dict[str, Any], output: Any, metadata: dict[str, Any]
) -> dict[str, Any]:
    result = groundedness(
        query=input["input"],
        response=output if isinstance(output, str) else str(output),
        context=metadata["reference"],
    )
    passed = result["groundedness_result"] == "pass"
    return {
        "score": 1.0 if passed else 0.0,
        "label": "grounded" if passed else "ungrounded",
        "explanation": result.get("groundedness_reason", ""),
    }


# docs:end wrap


# docs:start experiment
from phoenix.client.experiments import run_experiment

EXPERIMENT_NAME = f"azure-ai-evaluation-experiment-example-{TIMESTAMP}"
experiment = run_experiment(
    dataset=dataset,
    task=task,
    evaluators={"groundedness": groundedness_eval},
    experiment_name=EXPERIMENT_NAME,
)
print(f"Experiment: {EXPERIMENT_NAME}")

outputs = {run["id"]: run["output"] for run in experiment["task_runs"]}
flow2_rows = []
for ev in experiment["evaluation_runs"]:
    if isinstance(ev.result, dict):
        flow2_rows.append(
            {
                "output": outputs[ev.experiment_run_id],
                "score": ev.result.get("score"),
                "label": ev.result.get("label"),
            }
        )
flow2_display = pd.DataFrame(flow2_rows).sort_values("score", ascending=False, ignore_index=True)
print("Flow 2 results:")
print(flow2_display.to_string())
# docs:end experiment

tracer_provider.force_flush()
