# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "arize-phoenix-client",
#   "arize-phoenix-otel",
#   "beautifulsoup4",
#   "faker",
#   "huggingface-hub",
#   "lxml",
#   "openai",
#   "openinference-instrumentation-openai",
#   "pandas",
#   "pyarrow",
# ]
# ///
"""Build the "vision-fixture" spans: OpenAI calls with images, saved as a parquet file.

Sends image prompts from two public sources to OpenAI through a local Phoenix, then
exports the project's spans to ``vision-fixture.parquet`` with start times spread
over the last three days. Needs ``OPENAI_API_KEY``.

    uv run --script scripts/fixtures/vision_fixture.py
"""

import urllib.request
from base64 import b64encode
from io import StringIO

import bs4
import openai
import pandas as pd
from faker import Faker
from openai.types.chat import ChatCompletionUserMessageParam
from openinference.instrumentation import TraceConfig
from openinference.instrumentation.openai import OpenAIInstrumentor
from phoenix.client import Client
from phoenix.otel import register

PROJECT_NAME = "vision-fixture"
MODEL_NAME = "gpt-4o-mini"
CAPTION_CONTEST_URL = "https://nextml.github.io/caption-contest-data/"
CHART_MIMIC_URL = "hf://datasets/ChartMimic/ChartMimic/test.parquet"
NUM_CAPTION_REQUESTS = 25
MAX_CONSECUTIVE_ERRORS = 3


def list_top_captions() -> pd.DataFrame:
    """Return the caption contest's captions, most votes first, indexed by cartoon."""
    source = urllib.request.urlopen(CAPTION_CONTEST_URL).read()
    tables = bs4.BeautifulSoup(source, "lxml").find_all("table")
    captions = pd.read_html(StringIO(str(tables)))[0].iloc[:, [0, 2, -1]]
    captions = captions.sort_values("Number of votes", ascending=False)
    captions = (
        captions.set_index(captions.iloc[:, 0].apply(lambda contest: int(contest.split()[0])))
        .rename_axis(None, axis=0)
        .iloc[:, [1, 2]]
    )
    return captions.rename(dict(zip(captions.columns, ["caption", "votes"])), axis=1)


def build_caption_message(*, cartoon_id: int, caption: str) -> ChatCompletionUserMessageParam:
    url = f"{CAPTION_CONTEST_URL}cartoons/{cartoon_id}.jpg"
    text = f"Explain like I'm five. What's funny about this caption?\n\n{caption}\n"
    return {
        "role": "user",
        "content": [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": url, "detail": "low"}},
        ],
    }


def send_caption_requests(*, client: openai.OpenAI) -> None:
    num_remaining, num_consecutive_errors = NUM_CAPTION_REQUESTS, 0
    for cartoon_id, caption, _ in list_top_captions().itertuples():
        if num_remaining == 0 or num_consecutive_errors > MAX_CONSECUTIVE_ERRORS:
            break
        message = build_caption_message(cartoon_id=cartoon_id, caption=caption)
        try:
            client.chat.completions.create(model=MODEL_NAME, messages=[message], max_tokens=1000)
        except openai.OpenAIError:
            num_consecutive_errors += 1
        else:
            num_consecutive_errors = 0
            num_remaining -= 1


def send_chart_requests(*, client: openai.OpenAI) -> None:
    charts = pd.read_parquet(CHART_MIMIC_URL)
    charts = charts.loc[charts.Difficulty == "hard"].sort_values(
        by="Instruction", key=lambda instructions: instructions.apply(len), ascending=False
    )
    for _, instruction, input_figure in (
        charts.loc[:, ["Instruction", "InputFigurePreview"]].iloc[1:25].itertuples()
    ):
        encoded_figure = b64encode(input_figure["bytes"]).decode()
        message: ChatCompletionUserMessageParam = {
            "role": "user",
            "content": [
                {"type": "text", "text": instruction},
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{encoded_figure}",
                        "detail": "low",
                    },
                },
            ],
        }
        client.chat.completions.create(model=MODEL_NAME, messages=[message], max_tokens=1000)


def export_spans_over_last_three_days() -> None:
    spans = Client().spans.get_spans_dataframe(timeout=1000, project_name=PROJECT_NAME)
    fake = Faker()
    start_time = pd.Series(
        [fake.date_time_between("-3d") for _ in range(len(spans))], index=spans.index
    )
    duration = spans.end_time - spans.start_time
    spans["start_time"] = start_time
    spans["end_time"] = start_time + duration
    spans.to_parquet(f"{PROJECT_NAME}.parquet")
    print(f"Wrote {len(spans)} spans to {PROJECT_NAME}.parquet")


def main() -> None:
    tracer_provider = register(endpoint="http://127.0.0.1:4317", project_name=PROJECT_NAME)
    OpenAIInstrumentor().instrument(
        tracer_provider=tracer_provider,
        config=TraceConfig(base64_image_max_length=1_000_000_000),
    )
    client = openai.OpenAI()
    send_caption_requests(client=client)
    send_chart_requests(client=client)
    tracer_provider.force_flush()
    export_spans_over_last_three_days()


if __name__ == "__main__":
    main()
