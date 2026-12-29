"""Record a human approval on a LangGraph run that pauses on interrupt()."""

import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "langgraph-app"),
    auto_instrument=True,
)

# docs:start graph
from typing import TypedDict

from langchain_core.runnables import RunnableConfig
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

model = ChatOpenAI(model="gpt-4o-mini")


class ReportRequest(TypedDict):
    request: str
    recipients: list[str]


class ReportState(ReportRequest):
    draft: str


def draft_report(state: ReportState) -> dict[str, str]:
    return {"draft": str(model.invoke(state["request"]).content)}


def review_report(state: ReportState) -> Command:
    decision = interrupt({"draft": state["draft"], "recipients": state["recipients"]})
    if decision["label"] == "rejected":
        return Command(goto=END)
    return Command(
        goto="send_report",
        update={"recipients": decision.get("recipients", state["recipients"])},
    )


def send_report(state: ReportState) -> dict[str, str]:
    print(f"Sending the report to {', '.join(state['recipients'])}")
    return {}


builder = StateGraph(ReportState, input_schema=ReportRequest)
builder.add_node("draft_report", draft_report)
builder.add_node("review_report", review_report)
builder.add_node("send_report", send_report)
builder.add_edge(START, "draft_report")
builder.add_edge("draft_report", "review_report")
builder.add_edge("send_report", END)
graph = builder.compile(checkpointer=InMemorySaver())
# docs:end graph

# docs:start pause
from openinference.instrumentation import capture_span_context

config: RunnableConfig = {"configurable": {"thread_id": "weekly-report-1"}}

with capture_span_context() as capture:
    paused = graph.invoke(
        ReportRequest(
            request="Write a two-line weekly status report.",
            recipients=["me@example.com"],
        ),
        config=config,
        version="v2",
    )
    paused_span_id = capture.get_first_span_id()

print(paused.interrupts[0].value)
# docs:end pause

# docs:start annotate
from phoenix.client import Client

decision = {"label": "edited", "recipients": ["team@example.com"]}

if paused_span_id is not None:
    Client().spans.add_span_annotation(
        span_id=paused_span_id,
        annotation_name="approval",
        annotator_kind="HUMAN",
        label=decision["label"],
        explanation="Sent the report to the team list instead.",
        metadata={"recipients": decision["recipients"]},
    )
# docs:end annotate

# docs:start resume
graph.invoke(Command(resume=decision), config=config)
# docs:end resume

tracer_provider.force_flush()
