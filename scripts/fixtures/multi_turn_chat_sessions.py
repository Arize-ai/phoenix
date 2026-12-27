# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "arize-phoenix-client",
#   "datasets",
#   "faker",
#   "numpy",
#   "openai",
#   "openai-responses",
#   "openinference-instrumentation>=0.1.38",
#   "openinference-instrumentation-openai",
#   "openinference-semantic-conventions",
#   "opentelemetry-exporter-otlp-proto-grpc",
#   "opentelemetry-sdk",
#   "pandas",
#   "tiktoken",
# ]
# ///
"""Send multi-turn chat sessions, with human annotations, to a local Phoenix.

The OpenAI calls are mocked, so no API key is needed. ``demo`` sends a few clean
sessions to the "Sessions-Fixtures" project. ``development`` sends messy sessions,
with odd session and user IDs, nested span trees and exported out of order, to test
the span receiver.

    uv run --script scripts/fixtures/multi_turn_chat_sessions.py demo
"""

import argparse
from collections.abc import Iterator
from contextlib import ExitStack, contextmanager
from random import choice, choices, randint, random, shuffle
from typing import Any, Literal
from uuid import uuid4

import numpy as np
import openai
import pandas as pd
from datasets import load_dataset
from faker import Faker
from openai_responses import OpenAIMock
from openinference.instrumentation import dangerously_using_project, using_session, using_user
from openinference.instrumentation.openai import OpenAIInstrumentor
from openinference.semconv.trace import OpenInferenceSpanKindValues, SpanAttributes
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import ReadableSpan, SpanLimits, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode, Tracer, format_span_id
from phoenix.client import Client
from tiktoken import encoding_for_model

COLLECTOR_ENDPOINT = "http://127.0.0.1:4317"
DEMO_PROJECT_NAME = "Sessions-Fixtures"
MODEL_NAME = "gpt-4o-mini"
TREE_COMPLEXITY = 4  # set to 0 for a single span under the root
PROBABILITY_OF_DROPPING_ROOT = 0.0

fake = Faker(["ja_JP", "vi_VN", "ko_KR", "zh_CN", "th_TH", "bn_BD"])
tracer_provider = TracerProvider(span_limits=SpanLimits(max_attributes=1_000_000))
in_memory_span_exporter = InMemorySpanExporter()
tracer_provider.add_span_processor(SimpleSpanProcessor(in_memory_span_exporter))
otlp_span_exporter = OTLPSpanExporter(endpoint=COLLECTOR_ENDPOINT)


def generate_session_id() -> str | int:
    probability = random()
    if probability < 0.1:
        return ":" * randint(1, 5)
    if probability < 0.9:
        return fake.address()
    return int(abs(random()) * 1_000_000_000)


def generate_user_id() -> str | int:
    probability = random()
    if probability < 0.1:
        return ":" * randint(1, 5)
    if probability < 0.9:
        return fake.name()
    return int(abs(random()) * 1_000_000_000)


def export_spans(*, probability_of_dropping_root: float) -> list[ReadableSpan]:
    """Export the finished spans in random order, to test the receiver."""
    spans = list(in_memory_span_exporter.get_finished_spans())
    shuffle(spans)
    for span in spans:
        if span.parent is None and random() < probability_of_dropping_root:
            continue
        otlp_span_exporter.export([span])
    in_memory_span_exporter.clear()
    num_sessions = len(
        {
            str(session_id)
            for span in spans
            if (session_id := (span.attributes or {}).get("session.id"))
        }
    )
    num_traces = len({span.context.trace_id for span in spans if span.context})
    print(f"Exported {num_sessions} sessions, {num_traces} traces, {len(spans)} spans")
    return spans


def generate_span_kind_attributes() -> dict[str, str]:
    span_kind = choice(list(OpenInferenceSpanKindValues)).value
    return {SpanAttributes.OPENINFERENCE_SPAN_KIND: span_kind}


def choose_status_code() -> StatusCode:
    return choices(
        [StatusCode.OK, StatusCode.ERROR, StatusCode.UNSET], k=1, weights=[0.98, 0.01, 0.01]
    )[0]


@contextmanager
def generate_trace_tree(tracer: Tracer, depth: int = 5) -> Iterator[None]:
    """Wrap the body in a random tree of spans, at a random place in the tree."""
    if depth <= 0:
        yield
        return
    has_yielded = False
    with tracer.start_as_current_span(
        fake.city(),
        attributes=generate_span_kind_attributes(),
        end_on_exit=False,
    ) as root:
        for _ in range(randint(0, depth)):
            with generate_trace_tree(tracer, randint(0, depth - 1)):
                if not has_yielded and random() < 0.5:
                    yield
                    has_yielded = True
        if not has_yielded:
            yield
            has_yielded = True
        for _ in range(randint(0, depth)):
            with generate_trace_tree(tracer, randint(0, depth - 1)):
                pass
    root.set_status(choose_status_code())
    root.end(int(fake.future_datetime("+5s").timestamp() * 10**9))


def simulate_session(*, conversations: pd.Series, purpose: Literal["demo", "development"]) -> None:
    """Replay a sampled conversation as one session of mocked OpenAI calls."""
    if purpose == "demo":
        user_id: str | int = Faker().user_name()
        session_id: str | int = str(uuid4())
    else:
        user_id = generate_user_id() if random() < 0.9 else " "
        session_id = generate_session_id()
    client = openai.Client(api_key="sk-")
    encoding = encoding_for_model(MODEL_NAME)
    messages = np.concatenate(conversations.sample(randint(1, 10)).values)
    token_counts = [len(encoding.encode(message["content"])) for message in messages]
    openai_mock = OpenAIMock()
    tracer = tracer_provider.get_tracer(__name__)
    with openai_mock.router:
        for index in range(1, len(messages), 2):
            # The mock fills in the fields that this partial completion leaves out.
            openai_mock.chat.completions.create.response = dict(  # pyright: ignore[reportAttributeAccessIssue]
                choices=[dict(index=0, finish_reason="stop", message=messages[index])],
                usage=dict(
                    prompt_tokens=sum(token_counts[:index]),
                    completion_tokens=token_counts[index],
                    total_tokens=sum(token_counts[: index + 1]),
                ),
            )
            with ExitStack() as stack:
                attributes: dict[str, Any] = {
                    "input.value": messages[index - 1]["content"],
                    "output.value": messages[index]["content"],
                }
                if purpose == "demo" or random() < 0.5:
                    attributes["session.id"] = session_id
                    attributes["user.id"] = user_id
                else:
                    stack.enter_context(using_session(str(session_id)))
                    stack.enter_context(using_user(str(user_id)))
                root = stack.enter_context(
                    tracer.start_as_current_span(
                        "root", attributes=attributes, end_on_exit=purpose == "demo"
                    )
                )
                if purpose == "demo":
                    client.chat.completions.create(model=MODEL_NAME, messages=messages[:index])
                    root.set_status(StatusCode.OK)
                else:
                    with generate_trace_tree(tracer, TREE_COMPLEXITY):
                        client.chat.completions.create(model=MODEL_NAME, messages=messages[:index])
            if purpose == "development":
                root.set_status(choose_status_code())
                root.end(int(fake.future_datetime("+5s").timestamp() * 10**9))


def annotate_root_spans(
    *, spans: list[ReadableSpan], annotation_names: list[str], has_explanations: bool
) -> None:
    root_span_ids = pd.Series(
        [
            format_span_id(span.context.span_id)
            for span in spans
            if span.parent is None and span.context
        ]
    )
    for annotation_name in annotation_names:
        span_ids = root_span_ids.sample(frac=0.5)
        annotations: dict[str, Any] = {
            "context.span_id": span_ids,
            "score": np.random.rand(len(span_ids)),
            "label": np.random.choice(["👍", "👎"], len(span_ids)),
        }
        if has_explanations:
            annotations["explanation"] = [fake.paragraph(10) for _ in range(len(span_ids))]
        Client().spans.log_span_annotations_dataframe(
            dataframe=pd.DataFrame(annotations).set_index("context.span_id"),
            annotation_name=annotation_name,
            annotator_kind="HUMAN",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Send multi-turn chat sessions to Phoenix.")
    parser.add_argument("purpose", choices=["demo", "development"])
    purpose: Literal["demo", "development"] = parser.parse_args().purpose
    dataset = load_dataset("GitBag/ultrainteract_multiturn_1_iter_processed_harvard", split="test")
    conversations = dataset.to_pandas()
    assert isinstance(conversations, pd.DataFrame)
    num_sessions = randint(5, 10)
    OpenAIInstrumentor().instrument(tracer_provider=tracer_provider)
    try:
        with ExitStack() as stack:
            if purpose == "demo":
                stack.enter_context(dangerously_using_project(DEMO_PROJECT_NAME))
            for _ in range(num_sessions):
                simulate_session(conversations=conversations.chosen, purpose=purpose)
    finally:
        OpenAIInstrumentor().uninstrument()
    if purpose == "demo":
        spans = export_spans(probability_of_dropping_root=0.0)
        annotate_root_spans(
            spans=spans,
            annotation_names=["Helpfulness", "Relevance", "Engagement"],
            has_explanations=False,
        )
    else:
        spans = export_spans(probability_of_dropping_root=PROBABILITY_OF_DROPPING_ROOT)
        annotate_root_spans(spans=spans, annotation_names=["A", "B", "C"], has_explanations=True)


if __name__ == "__main__":
    main()
