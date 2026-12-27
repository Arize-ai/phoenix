# Import instrumentation first so Traceloop.init() activates OpenLLMetry's
# instrumentation before the OpenAI client is used.
from instrumentation import tracer_provider
from openai import OpenAI

# The client reads OPENAI_API_KEY from the environment.
client = OpenAI()

response = client.chat.completions.create(
    model="gpt-5.4-mini",
    messages=[
        {"role": "user", "content": "Write a haiku about observability."},
    ],
)

print(response.choices[0].message.content)
tracer_provider.force_flush()
