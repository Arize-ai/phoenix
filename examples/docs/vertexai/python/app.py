"""Trace a call to Gemini through the Vertex AI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "vertexai-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import vertexai
from vertexai.generative_models import GenerativeModel

vertexai.init(location="us-central1")
model = GenerativeModel("gemini-3.6-flash")

print(model.generate_content("Why is sky blue?").text)
# docs:end run

tracer_provider.force_flush()
