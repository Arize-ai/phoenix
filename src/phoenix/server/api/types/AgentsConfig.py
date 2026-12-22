from typing import Optional

import strawberry


@strawberry.type
class AgentsConfig:
    collector_endpoint: Optional[str] = strawberry.field(
        description=(
            "The collector endpoint used by the server-side agents to export traces. "
            "Resolved from the PHOENIX_AGENTS_COLLECTOR_ENDPOINT environment variable."
        ),
    )
    assistant_project_name: str = strawberry.field(
        description=(
            "The project name used for assistant agent traces. "
            "Resolved from the PHOENIX_AGENTS_ASSISTANT_PROJECT_NAME environment variable."
        ),
    )
    force_tracing: bool = strawberry.field(
        description=(
            "Whether PXI tracing and remote export are forced for all users by the "
            "PHOENIX_AGENTS_FORCE_TRACING environment variable."
        ),
    )
    web_access_enabled: bool = strawberry.field(
        description=(
            "Whether PXI can expose native web search and web fetch capabilities. "
            "False when external resources are disabled or PHOENIX_AGENTS_DISABLE_WEB_ACCESS "
            "is true."
        ),
    )
    assistant_enabled: bool = strawberry.field(
        description=(
            "Admin ceiling for the agent assistant feature. Sourced from the "
            "`agent.assistant.enabled` system setting. When False, agent chat is "
            "disabled for the entire workspace regardless of individual user preferences."
        ),
    )
    github_server_enabled: bool = strawberry.field(
        description=(
            "Deploy-time ceiling for the PXI GitHub tools: true when external "
            "resources are allowed and PHOENIX_AGENTS_DISABLE_GITHUB is unset. "
            "When false, the GitHub settings UI is hidden entirely."
        ),
    )
    github_enabled: bool = strawberry.field(
        description=(
            "Whether the PXI GitHub tools are effectively enabled: requires the "
            "`agent.assistant.github` system setting to be on (default on), "
            "PHOENIX_AGENTS_DISABLE_GITHUB to be unset, and external resources "
            "to be allowed."
        ),
    )
    github_workspace_token_configured: bool = strawberry.field(
        description=(
            "Whether a workspace-wide GitHub token is configured (the "
            "GITHUB_PERSONAL_ACCESS_TOKEN secret or environment variable). "
            "When false, each user must supply their own personal access token."
        ),
    )
    excalidraw_server_enabled: bool = strawberry.field(
        description=(
            "Deploy-time ceiling for the PXI Excalidraw diagram tools: true when "
            "external resources are allowed and PHOENIX_AGENTS_DISABLE_EXCALIDRAW "
            "is unset. When false, the Excalidraw setting is hidden entirely."
        ),
    )
    excalidraw_enabled: bool = strawberry.field(
        description=(
            "Whether the PXI Excalidraw diagram tools are effectively enabled: "
            "requires the `agent.assistant.excalidraw` system setting to be on "
            "(default off), PHOENIX_AGENTS_DISABLE_EXCALIDRAW to be unset, and "
            "external resources to be allowed."
        ),
    )
    allow_local_traces: bool = strawberry.field(
        description=(
            "Admin ceiling for persisting PXI traces in this Phoenix instance. "
            "Sourced from the `agent.assistant.trace_recording` system setting. When False, "
            "users cannot turn on local trace recording for themselves."
        ),
    )
    allow_remote_export: bool = strawberry.field(
        description=(
            "Admin ceiling for exporting PXI traces to the remote collector. "
            "Sourced from the `agent.assistant.trace_recording` system setting. When False, "
            "users cannot turn on remote trace export for themselves."
        ),
    )
    session_retention_max_idle_days: Optional[int] = strawberry.field(
        description=(
            "Number of idle days after which agent sessions "
            "are deleted. Null means idle sessions are never deleted."
        ),
    )
    session_retention_max_count_per_user: Optional[int] = strawberry.field(
        description=(
            "Maximum number of agent sessions kept per user; "
            "the most recently active sessions are retained. Null means no cap."
        ),
    )
