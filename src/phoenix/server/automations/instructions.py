"""Builds the prompt an automation run sends to its agent.

Agent instructions may reference a small set of run-time variables in
``{{variable}}`` form; everything else in the instructions is passed through
verbatim.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from phoenix.db import models

INSTRUCTION_VARIABLE_NAMES = ("project_name", "last_run_at", "now")

_VARIABLE_PATTERN = re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}")
_ALL_PROJECTS = "all projects"
_NEVER = "never"


class UnknownInstructionVariableError(ValueError):
    """Instructions reference a variable that automations do not provide."""


@dataclass(frozen=True)
class RunContext:
    """What one run knows about itself when its instructions are rendered."""

    automation_name: str
    triggered_by: models.AutomationRunTrigger
    project_name: Optional[str]
    project_gid: Optional[str]
    now: datetime
    last_run_at: Optional[datetime]
    read_only: bool


def validate_instructions(instructions: str) -> None:
    """Reject instructions that reference a variable automations do not provide.

    Raises:
        UnknownInstructionVariableError: Naming the first unknown variable.
    """
    for match in _VARIABLE_PATTERN.finditer(instructions):
        variable_name = match.group(1)
        if variable_name not in INSTRUCTION_VARIABLE_NAMES:
            supported_variables = ", ".join(
                f"{{{{{name}}}}}" for name in INSTRUCTION_VARIABLE_NAMES
            )
            raise UnknownInstructionVariableError(
                f"Unknown variable {{{{{variable_name}}}}}. Supported variables: "
                f"{supported_variables}."
            )


def render_instructions(instructions: str, *, context: RunContext) -> str:
    """Substitute run-time variables into an agent's instructions."""
    values = {
        "project_name": context.project_name or _ALL_PROJECTS,
        "last_run_at": context.last_run_at.isoformat() if context.last_run_at else _NEVER,
        "now": context.now.isoformat(),
    }
    return _VARIABLE_PATTERN.sub(
        lambda match: values.get(match.group(1), match.group(0)),
        instructions,
    )


def build_run_prompt(instructions: str, *, context: RunContext) -> str:
    """Build the user message that starts a run: a run briefing, then the instructions.

    The briefing tells the agent nobody is present to answer questions, what the
    run may touch, and the report format the run summary is read from.
    """
    if context.project_name is not None:
        scope = f'the project "{context.project_name}"'
        if context.project_gid is not None:
            scope += f" (ID: {context.project_gid})"
        scope += ". Stay within this project unless the instructions say otherwise."
    else:
        scope = "every project on this Phoenix instance."
    trigger = (
        "on its schedule"
        if context.triggered_by == "SCHEDULE"
        else "manually, outside its schedule"
    )
    access = (
        "Read-only. Do not create, change or delete anything in Phoenix."
        if context.read_only
        else "Read and write. You may create and update Phoenix data such as annotations "
        "when the instructions call for it; writes are not reviewed before they apply."
    )
    last_run_at = context.last_run_at.isoformat() if context.last_run_at else _NEVER
    briefing = "\n".join(
        [
            "<automation_run>",
            f'This is an unattended run of the automation "{context.automation_name}", '
            f"started {trigger}.",
            "Nobody is watching this conversation. Do not ask questions or wait for "
            "confirmation: make reasonable assumptions, state them, and finish the work.",
            f"Scope: {scope}",
            f"Access: {access}",
            f"Current time: {context.now.isoformat()}",
            f"Previous run: {last_run_at}",
            "Finish with a report in markdown that stands on its own. Start it with a "
            "single `## ` headline that states the most important finding, and keep the "
            "whole report under 400 words. If there is nothing notable, say so in one line.",
            "</automation_run>",
        ]
    )
    return f"{briefing}\n\n{render_instructions(instructions, context=context)}"
