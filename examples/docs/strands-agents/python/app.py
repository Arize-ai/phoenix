"""Trace a Strands agent by turning its native spans into OpenInference spans."""

# docs:start connect
import os

from openinference.instrumentation.strands_agents import StrandsAgentsToOpenInferenceProcessor
from phoenix.otel import HTTPSpanExporter, SimpleSpanProcessor, register

# Strands reads the global tracer provider, so start with register() to make
# Phoenix's provider the process-wide default.
tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "strands-agents"),
)

# This processor rewrites Strands' native spans into OpenInference spans, so it
# must run before the Phoenix exporter that sends spans to your collector.
tracer_provider.add_span_processor(StrandsAgentsToOpenInferenceProcessor())
tracer_provider.add_span_processor(
    SimpleSpanProcessor(HTTPSpanExporter()),
)
# docs:end connect

# docs:start run
from strands import Agent
from strands.models.openai import OpenAIModel

model = OpenAIModel(model_id="gpt-4o-mini")
agent = Agent(
    model=model,
    system_prompt="You are a helpful assistant.",
)

result = agent("Explain the theory of relativity in simple terms.")
# docs:end run

tracer_provider.force_flush()
