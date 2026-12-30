"""Trace a Claude Managed Agents session inside a span of your own."""

# docs:start connect
import os

from phoenix.otel import register

tracer_provider = register(
    project_name=os.environ.get("PHOENIX_PROJECT_NAME", "claude-managed-agents-example"),
)
# docs:end connect

# docs:start run
import anthropic

# The client reads ANTHROPIC_API_KEY from the environment.
client = anthropic.Anthropic()
tracer = tracer_provider.get_tracer("claude-managed-agents-example")

REQUEST = (
    "Use bash to compute the first 10 Fibonacci numbers. "
    "Reply with only the numbers, comma-separated."
)

environment = client.beta.environments.create(
    name="phoenix-tracing-example",
    config={"type": "cloud", "networking": {"type": "limited"}},
)

agent = client.beta.agents.create(
    name="Fibonacci Agent",
    model="claude-opus-5-5",
    system="You are a concise assistant. Use bash to compute answers.",
    tools=[
        {
            "type": "agent_toolset_20260401",
            "default_config": {
                "permission_policy": {"type": "always_allow"},
            },
            "configs": [
                {"name": "web_fetch", "enabled": False},
                {"name": "web_search", "enabled": False},
            ],
        },
    ],
)


@tracer.chain(name="fibonacci-agent")
def run_agent(request: str) -> str:
    session = client.beta.sessions.create(
        agent={"type": "agent", "id": agent.id, "version": agent.version},
        environment_id=environment.id,
    )
    replies: list[str] = []

    # Open the stream before sending the message so no events are missed.
    with client.beta.sessions.events.stream(session_id=session.id) as stream:
        client.beta.sessions.events.send(
            session_id=session.id,
            events=[
                {
                    "type": "user.message",
                    "content": [{"type": "text", "text": request}],
                },
            ],
        )

        for event in stream:
            if event.type == "agent.message":
                for block in event.content:
                    if block.type == "text":
                        replies.append(block.text)
            elif event.type == "session.status_idle":
                if event.stop_reason.type != "requires_action":
                    break
            elif event.type == "session.status_terminated":
                break

    return "\n".join(replies)


print(run_agent(REQUEST))
# docs:end run

tracer_provider.force_flush()
