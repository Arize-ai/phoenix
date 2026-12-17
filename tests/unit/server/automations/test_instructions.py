from dataclasses import replace
from datetime import datetime, timezone

import pytest

from phoenix.server.automations.instructions import (
    INSTRUCTION_VARIABLE_NAMES,
    RunContext,
    UnknownInstructionVariableError,
    build_run_prompt,
    render_instructions,
    validate_instructions,
)

_NOW = datetime(2026, 6, 2, 9, 0, tzinfo=timezone.utc)
_LAST_RUN_AT = datetime(2026, 6, 1, 9, 0, 12, tzinfo=timezone.utc)

_PROJECT_RUN = RunContext(
    automation_name="Morning error digest",
    triggered_by="SCHEDULE",
    project_name="checkout-service",
    project_gid="UHJvamVjdDo3",
    now=_NOW,
    last_run_at=_LAST_RUN_AT,
    read_only=True,
)
_FIRST_ALL_PROJECTS_RUN = replace(
    _PROJECT_RUN,
    project_name=None,
    project_gid=None,
    last_run_at=None,
)


class TestRenderInstructions:
    def test_substitutes_every_supported_variable(self) -> None:
        rendered_instructions = render_instructions(
            "Review {{project_name}} from {{last_run_at}} to {{now}}.",
            context=_PROJECT_RUN,
        )
        assert rendered_instructions == (
            "Review checkout-service from 2026-06-01T09:00:12+00:00 to 2026-06-02T09:00:00+00:00."
        )

    def test_describes_a_run_with_no_project_and_no_previous_run(self) -> None:
        rendered_instructions = render_instructions(
            "Review {{project_name}} since {{last_run_at}}.",
            context=_FIRST_ALL_PROJECTS_RUN,
        )
        assert rendered_instructions == "Review all projects since never."

    def test_substitutes_a_variable_written_with_inner_whitespace(self) -> None:
        assert (
            render_instructions("Review {{ project_name }}.", context=_PROJECT_RUN)
            == "Review checkout-service."
        )

    def test_substitutes_each_use_of_a_repeated_variable(self) -> None:
        assert (
            render_instructions("{{project_name}}, {{project_name}}", context=_PROJECT_RUN)
            == "checkout-service, checkout-service"
        )

    @pytest.mark.parametrize(
        "instructions",
        [
            pytest.param('Return JSON such as {"count": 3}.', id="single-braces"),
            pytest.param("Filter on {project_name}.", id="single-braced-variable-name"),
            pytest.param("Match the template {{ }} literally.", id="empty-double-braces"),
            pytest.param("Use the {{span.kind}} attribute.", id="dotted-path"),
        ],
    )
    def test_passes_text_that_is_not_a_variable_through_verbatim(self, instructions: str) -> None:
        validate_instructions(instructions)
        assert render_instructions(instructions, context=_PROJECT_RUN) == instructions

    def test_does_not_expand_variable_syntax_inside_a_substituted_value(self) -> None:
        context = replace(_PROJECT_RUN, project_name="{{now}}")
        assert render_instructions("Review {{project_name}}.", context=context) == (
            "Review {{now}}."
        )


class TestValidateInstructions:
    def test_accepts_every_supported_variable(self) -> None:
        instructions = " ".join(f"{{{{{name}}}}}" for name in INSTRUCTION_VARIABLE_NAMES)
        validate_instructions(instructions)
        rendered_instructions = render_instructions(instructions, context=_PROJECT_RUN)
        assert "{{" not in rendered_instructions

    def test_accepts_instructions_without_variables(self) -> None:
        validate_instructions("Summarize yesterday's errors.")

    @pytest.mark.parametrize(
        "instructions, unknown_variable",
        [
            pytest.param("Review {{project}}.", "{{project}}", id="unknown-name"),
            pytest.param("Review {{ Project_Name }}.", "{{Project_Name}}", id="wrong-case"),
            pytest.param(
                "Review {{project_name}} for {{user_email}}.",
                "{{user_email}}",
                id="after-a-supported-variable",
            ),
        ],
    )
    def test_rejects_an_unknown_variable_and_names_it(
        self,
        instructions: str,
        unknown_variable: str,
    ) -> None:
        with pytest.raises(UnknownInstructionVariableError) as exc_info:
            validate_instructions(instructions)
        message = str(exc_info.value)
        assert f"Unknown variable {unknown_variable}" in message
        for name in INSTRUCTION_VARIABLE_NAMES:
            assert f"{{{{{name}}}}}" in message


class TestBuildRunPrompt:
    _INSTRUCTIONS = "Summarize the errors in {{project_name}} since {{last_run_at}}."

    def test_ends_with_the_rendered_instructions(self) -> None:
        prompt = build_run_prompt(self._INSTRUCTIONS, context=_PROJECT_RUN)
        assert prompt.endswith(
            "\n\nSummarize the errors in checkout-service since 2026-06-01T09:00:12+00:00."
        )

    def test_scopes_a_project_run_to_the_project_name_and_id(self) -> None:
        prompt = build_run_prompt(self._INSTRUCTIONS, context=_PROJECT_RUN)
        assert 'Scope: the project "checkout-service" (ID: UHJvamVjdDo3).' in prompt

    def test_scopes_an_all_projects_run_to_every_project(self) -> None:
        prompt = build_run_prompt(self._INSTRUCTIONS, context=_FIRST_ALL_PROJECTS_RUN)
        assert "Scope: every project on this Phoenix instance." in prompt
        assert "checkout-service" not in prompt

    def test_states_the_current_time_and_the_previous_run_time(self) -> None:
        prompt = build_run_prompt(self._INSTRUCTIONS, context=_PROJECT_RUN)
        assert "Current time: 2026-06-02T09:00:00+00:00" in prompt
        assert "Previous run: 2026-06-01T09:00:12+00:00" in prompt

    def test_states_that_a_first_run_has_no_previous_run(self) -> None:
        prompt = build_run_prompt(self._INSTRUCTIONS, context=_FIRST_ALL_PROJECTS_RUN)
        assert "Previous run: never" in prompt

    def test_names_the_automation(self) -> None:
        prompt = build_run_prompt(self._INSTRUCTIONS, context=_PROJECT_RUN)
        assert 'the automation "Morning error digest"' in prompt

    def test_tells_a_read_only_run_not_to_change_data(self) -> None:
        read_only_prompt = build_run_prompt(self._INSTRUCTIONS, context=_PROJECT_RUN)
        read_write_prompt = build_run_prompt(
            self._INSTRUCTIONS,
            context=replace(_PROJECT_RUN, read_only=False),
        )
        assert "Access: Read-only." in read_only_prompt
        assert "Access: Read and write." in read_write_prompt
        assert "Read-only" not in read_write_prompt

    def test_tells_the_agent_how_the_run_was_triggered(self) -> None:
        scheduled_prompt = build_run_prompt(self._INSTRUCTIONS, context=_PROJECT_RUN)
        manual_prompt = build_run_prompt(
            self._INSTRUCTIONS,
            context=replace(_PROJECT_RUN, triggered_by="MANUAL"),
        )
        assert "started on its schedule." in scheduled_prompt
        assert "started manually, outside its schedule." in manual_prompt
