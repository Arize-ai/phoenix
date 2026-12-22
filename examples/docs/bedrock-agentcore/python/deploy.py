"""Deploy strands_claude.py to AgentCore Runtime and invoke it once."""

# docs:start deploy
import os

from bedrock_agentcore_starter_toolkit import Runtime
from boto3.session import Session

region = Session().region_name

agentcore_runtime = Runtime()

agentcore_runtime.configure(
    entrypoint="strands_claude.py",
    auto_create_execution_role=True,
    auto_create_ecr=True,
    requirements_file="requirements.txt",
    region=region,
    agent_name="strands_agentcore_phoenix_observability",
    memory_mode="NO_MEMORY",
    # Disable AgentCore's built-in OpenTelemetry, because strands_claude.py
    # registers its own Phoenix tracer provider.
    disable_otel=True,
)

# Pass the Phoenix settings to the deployed container as environment variables.
agentcore_runtime.launch(
    env_vars={
        "PHOENIX_COLLECTOR_ENDPOINT": os.environ["PHOENIX_COLLECTOR_ENDPOINT"],
        "PHOENIX_API_KEY": os.environ["PHOENIX_API_KEY"],
        "PHOENIX_PROJECT_NAME": os.environ["PHOENIX_PROJECT_NAME"],
        # AWS recommends this when you use a non-AWS observability backend,
        # so AgentCore doesn't also export to CloudWatch.
        "DISABLE_ADOT_OBSERVABILITY": "true",
    },
)

# invoke() posts to the AgentCore Runtime endpoint and returns the response.
result = agentcore_runtime.invoke({"prompt": "Why is the ocean salty? Answer in two sentences."})
print(result)
# docs:end deploy
