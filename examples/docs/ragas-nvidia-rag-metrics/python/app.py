"""Grade Phoenix traces and score a Phoenix experiment with NVIDIA's ResponseGroundedness."""

# docs:start connect
import os
import time

from phoenix.otel import register

TIMESTAMP = int(time.time())
PROJECT_NAME = os.environ.get("PHOENIX_PROJECT_NAME", f"nv-ragas-tracing-example-{TIMESTAMP}")

# auto_instrument=True picks up the installed OpenInference OpenAI instrumentor.
tracer_provider = register(project_name=PROJECT_NAME, auto_instrument=True)
# docs:end connect

# docs:start setup
import asyncio
import json
from typing import Any

import pandas as pd
from openai import AsyncOpenAI
from phoenix.client import Client
from ragas.llms import llm_factory
from ragas.metrics.collections import ResponseGroundedness

# NVIDIA ResponseGroundedness scores 0.0–1.0: 1.0 means the response is
# fully supported by the retrieved context, 0.0 means it isn't.
ragas_llm = llm_factory(
    "gpt-4.1",
    client=AsyncOpenAI(),
    temperature=0,  # gpt-4.1 is non-reasoning: deterministic judging, accepts max_tokens
)
response_groundedness = ResponseGroundedness(llm=ragas_llm)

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
# docs:end setup

# docs:start trace
from datetime import datetime, timezone

from openai import OpenAI

# Fetch only the spans of this run, even if the project already has spans.
started_at = datetime.now(timezone.utc)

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

spans_df = pd.DataFrame()
for _ in range(12):
    time.sleep(5)
    spans_df = px_client.spans.get_spans_dataframe(
        project_identifier=PROJECT_NAME, start_time=started_at
    )
    if len(spans_df) >= len(ROWS):
        break
else:
    raise RuntimeError("Spans never appeared after 60s")

spans_df = spans_df.sort_values("start_time").reset_index(drop=True)
# docs:end trace

# docs:start score
scores = []
labels = []
for i, output_value in enumerate(spans_df["attributes.output.value"]):
    response = json.loads(output_value)
    result = asyncio.run(
        response_groundedness.ascore(
            response=response["choices"][0]["message"]["content"],
            retrieved_contexts=[ROWS[i]["reference"]],
        )
    )
    score = float(result.value)
    scores.append(score)
    labels.append("grounded" if score >= 0.5 else "ungrounded")
# docs:end score

# docs:start log
eval_df = pd.DataFrame(
    {
        "span_id": spans_df["context.span_id"],
        "score": scores,
        "label": labels,
    }
).set_index("span_id")

px_client.spans.log_span_annotations_dataframe(
    dataframe=eval_df,
    annotation_name="nv_response_groundedness",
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
DATASET_NAME = f"nv-ragas-experiment-example-ds-{TIMESTAMP}"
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


# docs:start evaluator
def nv_response_groundedness_eval(output: Any, metadata: dict[str, Any]) -> dict[str, Any]:
    result = asyncio.run(
        response_groundedness.ascore(
            response=output if isinstance(output, str) else str(output),
            retrieved_contexts=[metadata["reference"]],
        )
    )
    score = float(result.value)
    return {
        "score": score,
        "label": "grounded" if score >= 0.5 else "ungrounded",
    }


# docs:end evaluator

# docs:start experiment
from phoenix.client.experiments import run_experiment

EXPERIMENT_NAME = f"nv-ragas-experiment-example-{TIMESTAMP}"
experiment = run_experiment(
    dataset=dataset,
    task=task,
    evaluators={"nv_response_groundedness": nv_response_groundedness_eval},
    experiment_name=EXPERIMENT_NAME,
)
print(f"Experiment: {EXPERIMENT_NAME}")

outputs = {run["id"]: run["output"] for run in experiment["task_runs"]}
flow2_display = pd.DataFrame(
    [
        {
            "output": outputs[ev.experiment_run_id],
            "score": ev.result.get("score"),
            "label": ev.result.get("label"),
        }
        for ev in experiment["evaluation_runs"]
        if isinstance(ev.result, dict)
    ]
).sort_values("score", ascending=False, ignore_index=True)
print("Flow 2 results:")
print(flow2_display.to_string())
# docs:end experiment

tracer_provider.force_flush()
