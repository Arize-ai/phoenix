"""Trace an invocation of an Amazon Bedrock Agent through the boto3 client."""

# docs:start agent
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "bedrock-agent-app"),
    auto_instrument=True,
)

import time

import boto3

session = boto3.Session()
client = session.client("bedrock-agent-runtime")

response = client.invoke_agent(
    inputText="What can you help me with?",
    agentId=os.environ["BEDROCK_AGENT_ID"],
    agentAliasId=os.environ["BEDROCK_AGENT_ALIAS_ID"],
    sessionId=f"default-session1_{int(time.time())}",
    enableTrace=True,
)
for event in response["completion"]:
    if "chunk" in event:
        print(event["chunk"]["bytes"].decode())
# docs:end agent

tracer_provider.force_flush()
