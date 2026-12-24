"""Deploy the agent module in adk_agent.py to Vertex AI Agent Engine."""

# docs:start deploy
import os

import vertexai
from vertexai import agent_engines

vertexai.init(
    project=os.environ["GOOGLE_CLOUD_PROJECT"],
    location=os.environ["GOOGLE_CLOUD_LOCATION"],
    staging_bucket=os.environ["GOOGLE_CLOUD_STAGING_BUCKET"],
)

remote_agent = agent_engines.create(
    agent_engine=agent_engines.ModuleAgent(
        module_name="adk_agent",
        agent_name="app",
        # The operations that AdkApp serves, by API mode.
        register_operations={
            "": ["get_session", "list_sessions", "create_session", "delete_session"],
            "async": [
                "async_get_session",
                "async_list_sessions",
                "async_create_session",
                "async_delete_session",
                "async_add_session_to_memory",
                "async_search_memory",
            ],
            "stream": ["stream_query"],
            "async_stream": ["async_stream_query", "streaming_agent_run_with_events"],
        },
    ),
    requirements=[
        "google-cloud-aiplatform[agent_engines,adk]",
        "arize-phoenix-otel",
        "openinference-instrumentation-google-adk",
    ],
    extra_packages=["adk_agent.py"],
    env_vars={
        # Agent Engine reaches this URL, not your machine, so localhost will not work here.
        # Full OTLP traces URL, including the /v1/traces path
        "PHOENIX_COLLECTOR_ENDPOINT": os.environ["PHOENIX_COLLECTOR_ENDPOINT"],
        "PHOENIX_API_KEY": os.environ["PHOENIX_API_KEY"],
    },
)
# docs:end deploy
print(remote_agent.resource_name)
