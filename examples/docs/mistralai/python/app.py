"""Trace a chat completion through the Mistral AI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "mistralai-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from mistralai.client import Mistral

client = Mistral(api_key=os.environ["MISTRAL_API_KEY"])

chat_response = client.chat.complete(
    model="mistral-small-latest",
    messages=[{"role": "user", "content": "What is the best French cheese?"}],
)
message = chat_response.choices[0].message
if message is not None:
    print(message.content)
# docs:end run

tracer_provider.force_flush()
