"""Trace an Agent Spec agent that runs on LangGraph."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "agentspec-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start agent
from pyagentspec.agent import Agent
from pyagentspec.llms import OpenAiConfig

agent = Agent(
    name="assistant",
    description="A general purpose agent without tools",
    llm_config=OpenAiConfig(name="openai-gpt-5-mini", model_id="gpt-5-mini"),
    system_prompt="You are a helpful assistant. Help the user answering politely.",
)
# docs:end agent

# docs:start run
from langgraph.graph.state import CompiledStateGraph
from pyagentspec.adapters.langgraph import AgentSpecLoader

# Transform the Agent Spec agent into an executable LangGraph component.
# An Agent loads as a compiled LangGraph graph.
langgraph_agent = AgentSpecLoader().load_component(agent)
assert isinstance(langgraph_agent, CompiledStateGraph)

response = langgraph_agent.invoke(
    input={"messages": [{"role": "user", "content": "What is one benefit of tracing AI agents?"}]},
    config={"configurable": {"thread_id": "1"}},
)
print("AGENT >>>", response["messages"][-1].content.strip())
# docs:end run

tracer_provider.force_flush()
