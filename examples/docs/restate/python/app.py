"""Serve a Restate agent whose OpenAI Agents SDK spans nest under Restate's spans."""

# docs:start connect
import os

from openinference.instrumentation.openai_agents import OpenAIAgentsInstrumentor
from phoenix.otel import register
from restate.ext.tracing import RestateTracerProvider

# Initialize Phoenix (sets up the global OTel tracer provider + exporter)
tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "restate-app"),
)

# Nest the OpenAI Agents SDK spans under Restate's spans
OpenAIAgentsInstrumentor().instrument(
    tracer_provider=RestateTracerProvider(tracer_provider),
)
# docs:end connect

# docs:start run
import asyncio

import restate
from agents import Agent
from restate.ext.openai import DurableRunner, durable_function_tool, restate_context


# Durable tool — retried and recovered on failure
@durable_function_tool
async def get_weather(city: str) -> dict:
    """Get the current weather for a given city."""

    # Do durable steps using the Restate context
    async def call_weather_api(city: str) -> dict:
        return {"temperature": 23, "description": "Sunny and warm."}

    return await restate_context().run_typed("Get weather", call_weather_api, city=city)


weather_agent = Agent(
    name="WeatherAgent",
    instructions="You are a helpful agent that provides weather updates.",
    tools=[get_weather],
)

agent_service = restate.Service("agent")


# Serve your agent as an HTTP handler
@agent_service.handler()
async def run(_ctx: restate.Context, message: str) -> str:
    result = await DurableRunner.run(weather_agent, message)
    return result.final_output


# Run the agent as an ASGI app
app = restate.app(services=[agent_service])

if __name__ == "__main__":
    try:
        # Serves on port 9080 (or $PORT) until you stop it
        asyncio.run(restate.serve(app))
    finally:
        tracer_provider.force_flush()
# docs:end run
