"""The agent runtime file that AgentCore packages into its container."""

# docs:start agent
import os
from typing import Any

from bedrock_agentcore.runtime import BedrockAgentCoreApp
from openinference.instrumentation.strands_agents import (
    StrandsAgentsToOpenInferenceProcessor,
)
from phoenix.otel import BatchSpanProcessor, HTTPSpanExporter, register
from strands import Agent
from strands.models.bedrock import BedrockModel

# register() reads PHOENIX_PROJECT_NAME, PHOENIX_COLLECTOR_ENDPOINT, and
# PHOENIX_API_KEY from the environment, and makes Phoenix the global tracer
# provider so Strands' internal tracer finds it.
tracer_provider = register()

# This processor rewrites Strands' native spans into OpenInference spans, so it
# must run before the Phoenix exporter that sends spans to your collector.
tracer_provider.add_span_processor(StrandsAgentsToOpenInferenceProcessor())
tracer_provider.add_span_processor(BatchSpanProcessor(HTTPSpanExporter()))

# AgentCore calls strands_agent_bedrock for every /invocations request.
app = BedrockAgentCoreApp()


@app.entrypoint
def strands_agent_bedrock(payload: dict[str, Any], context: Any = None) -> str:
    agent = Agent(
        name="OceanAssistant",
        model=BedrockModel(
            model_id="us.anthropic.claude-sonnet-4-6",
            region_name=os.environ.get("AWS_REGION", "us-west-2"),
        ),
        system_prompt="Answer concisely in two sentences.",
    )
    response = agent(payload.get("prompt", ""))
    # Export this invocation's spans now, not on the batch timer.
    tracer_provider.force_flush()
    return str(response)


if __name__ == "__main__":
    app.run()
# docs:end agent
