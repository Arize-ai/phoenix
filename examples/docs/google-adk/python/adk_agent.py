"""The agent module that Vertex AI Agent Engine imports and serves."""

import os

from google.adk.agents import Agent
from openinference.instrumentation.google_adk import GoogleADKInstrumentor
from phoenix.otel import register
from vertexai.agent_engines import AdkApp

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "adk-agent"),
    batch=False,  # Use sync export because Agent Engine pauses CPU after requests
    set_global_tracer_provider=False,  # Required: avoids conflict with Agent Engine's global provider
    protocol="http/protobuf",  # Export over HTTPS — Agent Engine cannot reach a self-hosted gRPC port
)
GoogleADKInstrumentor().instrument(tracer_provider=tracer_provider)

root_agent = Agent(
    name="adk_agent",
    model="gemini-3.6-flash",
    instruction="Answer the user's question in one short sentence.",
)
app = AdkApp(agent=root_agent)
