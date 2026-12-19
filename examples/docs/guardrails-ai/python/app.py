"""Trace an LLM call that a Guardrails AI guard validates."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "guardrails-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import openai
from guardrails import Guard, OnFailAction
from guardrails_ai.two_words import TwoWords

# A validator raises ValidationError on a failed check unless you set on_fail.
# FIX replaces the reply with its first two words.
guard = Guard().use(
    TwoWords(on_fail=OnFailAction.FIX),
)
response = guard(
    llm_api=openai.chat.completions.create,
    messages=[{"role": "user", "content": "What is another name for America?"}],
    model="gpt-5.6-terra",
)

print(response)
# docs:end run

tracer_provider.force_flush()
