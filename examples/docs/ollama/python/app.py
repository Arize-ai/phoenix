"""Trace a chat call through the Ollama Python client."""

# docs:start connect
import os

from openinference.instrumentation.ollama import OllamaInstrumentor
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "ollama-app"),
)
OllamaInstrumentor().instrument(tracer_provider=tracer_provider)
# docs:end connect

# docs:start run
import ollama

# The client reads OLLAMA_HOST from the environment (default http://localhost:11434).
response = ollama.chat(
    model="llama3.2:1b",
    messages=[
        {
            "role": "user",
            "content": "Explain the importance of running LLMs locally.",
        }
    ],
)
print(response.message.content)
# docs:end run

tracer_provider.force_flush()
