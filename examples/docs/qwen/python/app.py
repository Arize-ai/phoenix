"""Trace a Qwen chat completion through the OpenAI SDK and Alibaba Cloud Model Studio."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "qwen-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get(
        "QWEN_BASE_URL", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    ),
    api_key=os.environ["DASHSCOPE_API_KEY"],
)

response = client.chat.completions.create(
    model="qwen-plus",
    messages=[
        {
            "role": "user",
            "content": "Why should AI agent traces include tool-call context?",
        },
    ],
)

print(response.choices[0].message.content)
# docs:end run

tracer_provider.force_flush()
