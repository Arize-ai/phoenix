"""Trace a model call to Amazon Bedrock through the boto3 bedrock-runtime client."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "bedrock-app"),
    auto_instrument=True,
)
# docs:end connect

# docs:start run
import json

import boto3

session = boto3.Session()
client = session.client("bedrock-runtime")

body = json.dumps(
    {
        "anthropic_version": "bedrock-2023-05-31",
        "max_tokens": 1024,
        "messages": [{"role": "user", "content": "Hello there, how are you?"}],
    }
)
response = client.invoke_model(modelId="us.anthropic.claude-sonnet-4-6", body=body)
response_body = json.loads(response["body"].read())
print(response_body["content"][0]["text"])
# docs:end run

tracer_provider.force_flush()
