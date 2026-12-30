"""Score the confidence of LLM responses from a Phoenix experiment with UQLM."""

# docs:start connect
from phoenix.client import Client

client = Client()
# docs:end connect

# docs:start dataset
import pandas as pd

simple_dataset = [
    {
        "input": "What is the capital of France?",
        "output": "Paris is the capital of France.",
    },
    {
        "input": "Explain quantum entanglement in one sentence.",
        "output": "Quantum entanglement is when particles share a state no matter the distance, showing instant correlations.",
    },
    {
        "input": "Who won the 2023 Wimbledon men's singles?",
        "output": "Carlos Alcaraz won the 2023 Wimbledon men's singles title.",
    },
    {
        "input": "Give me three uses of sodium chloride in medicine.",
        "output": "Sodium chloride is used for IV fluids, nasal irrigation, and as a wound-cleaning solution.",
    },
]
simple_df = pd.DataFrame(simple_dataset)

dataset = client.datasets.create_dataset(
    dataframe=simple_df,
    name="cvs_evals",
    input_keys=["input"],
    output_keys=["output"],
)
# docs:end dataset

# docs:start task
from typing import Any, Optional

from openai import OpenAI
from phoenix.client.experiments import run_experiment

openai_client = OpenAI()


def my_task(input: dict[str, Any]) -> Optional[str]:
    prompt = f"""
    You will be given a question. I want 5 sampled responses to the question.
    You will return a list of 5 responses.
    Here is your question: {input["input"]}
    This is the expected output:
    [
        "response 1",
        "response 2",
        "response 3",
        "response 4",
        "response 5"
    ]
    """
    response = openai_client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
    )
    return response.choices[0].message.content


experiment = run_experiment(
    dataset=dataset,
    task=my_task,
    experiment_name="my-experiment",
)
# docs:end task

# docs:start dataframe
import json

questions_by_example_id = {example["id"]: example["input"]["input"] for example in dataset.examples}
sampled_responses_by_question = {
    questions_by_example_id[run["dataset_example_id"]]: run["output"]
    for run in experiment["task_runs"]
}
df = simple_df.copy()
df["sampled_responses"] = [
    json.loads(sampled_responses_by_question[question]) for question in df["input"]
]
print(df)
# docs:end dataframe

# docs:start adapter
from typing import Dict, List, Literal

from langchain_core.language_models.chat_models import BaseChatModel
from uqlm import BlackBoxUQ, WhiteBoxUQ


async def compute_uqlm_confidence(
    dataframe: pd.DataFrame,
    prompt_col: str = "input",
    response_col: Optional[str] = None,
    sampled_responses_col: Optional[str] = None,
    blackbox_scorers: Optional[List[str]] = None,
    ensemble: Literal["mean", "median", "weighted_mean"] = "mean",
    ensemble_weights: Optional[Dict[str, float]] = None,
    risk_threshold: Optional[float] = None,
    mode: Literal["black_box", "white_box", "auto"] = "black_box",
    llm: Optional[BaseChatModel] = None,
    num_responses: int = 5,
    whitebox_scorers: Optional[List[str]] = None,
    verbose: bool = False,
) -> pd.DataFrame:
    """Compute per-scorer and ensemble confidence with UQLM and return merged dataframe.
    Adds columns:
      - uqlm_confidence [0,1]
      - uqlm_risk [0,1] = 1 - confidence
      - uqlm_high_risk (optional bool) if risk_threshold provided
      - uqlm_<scorer>_conf (per-scorer, if available)
    """
    blackbox_scorers = blackbox_scorers or ["noncontradiction"]
    whitebox_scorers = whitebox_scorers or ["min_probability"]
    df = dataframe.copy()
    per_scorer_cols: List[str] = []

    def _ensemble(row: pd.Series) -> float:
        vals = [row[c] for c in per_scorer_cols if bool(pd.notnull(row.get(c)))]
        if not vals:
            return float("nan")
        if ensemble == "mean":
            return float(sum(vals) / len(vals))
        if ensemble == "median":
            s = sorted(vals)
            n = len(s)
            return float((s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2))
        if ensemble == "weighted_mean" and ensemble_weights:
            num = 0.0
            den = 0.0
            for c in per_scorer_cols:
                sc = c.replace("uqlm_", "").replace("_conf", "")
                w = float(ensemble_weights.get(sc, 0.0))
                if sc in ensemble_weights and bool(pd.notnull(row.get(c))):
                    num += w * float(row[c])
                    den += w
            return float(num / den) if den > 0 else float("nan")
        return float(sum(vals) / len(vals))

    prompts = df[prompt_col].tolist()
    responses = (
        df[response_col].tolist()
        if response_col is not None and response_col in df.columns
        else None
    )
    sampled = (
        df[sampled_responses_col].tolist()
        if sampled_responses_col is not None and sampled_responses_col in df.columns
        else None
    )

    if mode == "auto":
        mode_to_run = "black_box"
        if llm:
            if hasattr(llm, "logprobs"):
                mode_to_run = "white_box"
    else:
        mode_to_run = mode

    if mode_to_run == "black_box":
        bbuq = BlackBoxUQ(llm=llm, scorers=blackbox_scorers)
        if responses is not None and sampled is not None:
            results = bbuq.score(
                responses=responses, sampled_responses=sampled, show_progress_bars=False
            )
        else:
            results = await bbuq.generate_and_score(
                prompts=prompts, num_responses=num_responses, show_progress_bars=False
            )

        for sc_name, scores in (results.data or {}).items():
            if sc_name in blackbox_scorers:
                per_scorer_cols.append(f"uqlm_{sc_name}_conf")
                df[f"uqlm_{sc_name}_conf"] = scores

    elif mode_to_run == "white_box":
        wbuq = WhiteBoxUQ(llm=llm, scorers=whitebox_scorers)
        if verbose:
            print("WhiteBoxUQ.generate_and_score ...")
        results = await wbuq.generate_and_score(prompts=prompts, show_progress_bars=False)

        for sc_name, scores in (results.data or {}).items():
            if sc_name in whitebox_scorers:
                per_scorer_cols.append(f"uqlm_{sc_name}_conf")
                df[f"uqlm_{sc_name}_conf"] = scores
    else:
        raise ValueError("mode must be one of {'black_box', 'white_box', 'auto'}.")

    df["uqlm_confidence"] = df.apply(_ensemble, axis=1)
    df["uqlm_risk"] = 1.0 - df["uqlm_confidence"]
    if risk_threshold is not None:
        df["uqlm_high_risk"] = df["uqlm_risk"] >= float(risk_threshold)

    return df


# docs:end adapter

# docs:start blackbox
import asyncio

uqlm_df = asyncio.run(
    compute_uqlm_confidence(
        dataframe=df,
        prompt_col="input",
        response_col="output",
        sampled_responses_col="sampled_responses",
        blackbox_scorers=["noncontradiction", "exact_match"],
        ensemble="mean",
        risk_threshold=0.3,
        mode="black_box",
        llm=None,
        num_responses=5,
        verbose=True,
    )
)
print(uqlm_df)
# docs:end blackbox

# docs:start generate
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-5.6-luna", temperature=1)

uqlm_gen_df = asyncio.run(
    compute_uqlm_confidence(
        dataframe=df,
        mode="black_box",
        llm=llm,
        num_responses=5,
        blackbox_scorers=["noncontradiction", "cosine_sim"],
        ensemble="mean",
        risk_threshold=0.5,
        verbose=True,
    )
)
print(uqlm_gen_df)
# docs:end generate

# docs:start whitebox
llm_logprobs = llm
uqlm_whitebox_df = asyncio.run(
    compute_uqlm_confidence(
        dataframe=df,
        mode="white_box",
        llm=llm_logprobs,
        whitebox_scorers=["min_probability", "sequence_probability"],
        risk_threshold=0.5,
        verbose=True,
    )
)
print(uqlm_whitebox_df)
# docs:end whitebox
