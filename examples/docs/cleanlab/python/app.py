"""Score traced LLM responses with Cleanlab TLM and log the scores to Phoenix."""

# docs:start download
import os

from phoenix.client import Client

client = Client()
spans_df = client.spans.get_spans_dataframe(
    project_identifier=os.environ.get("PHOENIX_PROJECT_NAME", "default")
)
spans_df.head()
# docs:end download

# docs:start prep
import json
from typing import Any

# Create a new DataFrame with input and output columns
eval_df = spans_df[["context.span_id", "attributes.input.value", "attributes.output.value"]]
eval_df = eval_df.set_index("context.span_id")


# Combine system and user prompts from the traces
def get_prompt(input_value: Any) -> str:
    if isinstance(input_value, str):
        input_value = json.loads(input_value)
    system_prompt = input_value["messages"][0]["content"]
    user_prompt = input_value["messages"][1]["content"]
    return system_prompt + "\n" + user_prompt


# Get the responses from the traces
def get_response(output_value: Any) -> str:
    if isinstance(output_value, str):
        output_value = json.loads(output_value)
    return output_value["choices"][0]["message"]["content"]


# Create a list of prompts and associated responses
prompts = [get_prompt(input_value) for input_value in eval_df["attributes.input.value"]]
responses = [get_response(output_value) for output_value in eval_df["attributes.output.value"]]

eval_df["prompt"] = prompts
eval_df["response"] = responses
# docs:end prep

# docs:start tlm
from cleanlab_tlm import TLM

tlm = TLM(options={"log": ["explanation"]})

# Evaluate each of the prompt, response pairs using TLM
evaluations = tlm.get_trustworthiness_score(prompts, responses)
# A list of prompts returns a list of scores
assert isinstance(evaluations, list)

# Extract the trustworthiness scores and explanations from the evaluations
trust_scores = [entry["trustworthiness_score"] for entry in evaluations]
explanations = [entry.get("log", {}).get("explanation") for entry in evaluations]

# Add the trust scores and explanations to the DataFrame
eval_df["score"] = trust_scores
eval_df["explanation"] = explanations
# docs:end tlm

# docs:start upload
eval_df["score"] = eval_df["score"].astype(float)
eval_df["explanation"] = eval_df["explanation"].astype(str)

client.spans.log_span_annotations_dataframe(
    dataframe=eval_df,
    annotation_name="Trustworthiness",
    annotator_kind="LLM",
)
# docs:end upload
