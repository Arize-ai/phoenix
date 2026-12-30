"""Trace a chat call through the Cohere v2 client."""

# docs:start connect
import os

from openinference.instrumentation.cohere import CohereInstrumentor
from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "cohere-app"),
)

CohereInstrumentor().instrument(tracer_provider=tracer_provider)
# docs:end connect

# docs:start run
import cohere

co = cohere.ClientV2()
response = co.chat(
    model="command-a-03-2025",
    messages=[cohere.UserChatMessageV2(content="Why is the sky blue?")],
)
for item in response.message.content or []:
    if isinstance(item, cohere.TextAssistantMessageResponseContentItem):
        print(item.text)
# docs:end run

tracer_provider.force_flush()
