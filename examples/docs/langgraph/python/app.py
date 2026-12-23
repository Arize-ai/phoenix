"""Trace a LangGraph graph."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "langgraph-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import START, MessagesState, StateGraph

model = ChatOpenAI(model="gpt-4o-mini")


def call_model(state: MessagesState) -> MessagesState:
    system_message = SystemMessage("You are a helpful assistant.")
    return {"messages": [model.invoke([system_message, *state["messages"]])]}


builder = StateGraph(MessagesState)
builder.add_node("call_model", call_model)
builder.add_edge(START, "call_model")
graph = builder.compile()

result = graph.invoke({"messages": [HumanMessage("Say hello.")]})
print(result["messages"][-1].content)
# docs:end run

tracer_provider.force_flush()
