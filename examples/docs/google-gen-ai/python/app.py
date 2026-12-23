"""Trace a multi-turn chat with Gemini through the Google Gen AI SDK."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "google-genai-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import google.genai as genai


def send_message_multi_turn() -> tuple[str, str]:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    chat = client.chats.create(model="gemini-3.6-flash")
    response1 = chat.send_message("What is the capital of France?")
    response2 = chat.send_message("Why is the sky blue?")

    return response1.text or "", response2.text or ""


print(*send_message_multi_turn(), sep="\n")
# docs:end run

tracer_provider.force_flush()
