# pyright: reportPrivateUsage=false
from __future__ import annotations

import string
from secrets import token_hex

import pytest
from openinference.semconv.trace import SpanAttributes
from opentelemetry.sdk.trace.export import SpanExportResult
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import format_span_id

from .._helpers import (
    _admin_auth,
    _admin_bearer,
    _AppInfo,
    _await_or_return,
    _get,
    _get_existing_spans,
    _grpc_span_exporter,
    _httpx_client,
    _start_span,
)


class TestClientForProjectsAPI:
    """Integration tests for the Projects client REST endpoints."""

    name_and_description_test_cases = [
        pytest.param(
            f"Punctuations {string.punctuation.translate(str.maketrans('', '', '/?#'))}",
            "Punctuation characters excluding /, ?, # (not safe for URL)",
            id="punctuation_chars_with_exclusion",
        ),
        pytest.param(
            "项目名称",
            "Unicode characters (Chinese)",
            id="unicode_chars",
        ),
    ]

    @pytest.mark.parametrize("is_async", [True, False])
    @pytest.mark.parametrize("project_name,project_description", name_and_description_test_cases)
    async def test_crud_operations(
        self,
        is_async: bool,
        project_name: str,
        project_description: str,
        _app: _AppInfo,
    ) -> None:
        """Test CRUD operations for projects.

        This test verifies that:
        1. Projects can be created with a name and optional description
        2. Projects can be retrieved by ID
        3. Projects can be listed
        4. Projects can be updated (description only, not name)
        5. Projects can be deleted
        6. Project names must be unique
        7. Special characters in project names are handled correctly
        """
        # Set up test environment with admin secret
        api_key = _app.admin_secret

        from phoenix.client import AsyncClient
        from phoenix.client import Client as SyncClient

        Client = AsyncClient if is_async else SyncClient

        # Create a project with name suffix to ensure uniqueness
        name = f"{project_name}_{token_hex(16)}"
        description = f"A project with {project_description}"

        project = await _await_or_return(
            Client(base_url=_app.base_url, api_key=api_key).projects.create(
                name=name,
                description=description,
            )
        )

        # Verify project was created with correct attributes (CREATE operation)
        assert project["id"], "Project ID should be present after creation"
        assert project["name"] == name, "Project name should match input after creation"
        assert "description" in project, "Project should have a description field"
        assert project["description"] == description, (
            "Project description should match input after creation"
        )

        # Test project name uniqueness (CREATE operation)
        with pytest.raises(Exception):
            await _await_or_return(
                Client(base_url=_app.base_url, api_key=api_key).projects.create(
                    name=name,
                )
            )

        # Get the project by ID (READ operation)
        retrieved_project = await _await_or_return(
            Client(base_url=_app.base_url, api_key=api_key).projects.get(
                project_id=project["id"],
            )
        )

        # Verify retrieved project matches created project (READ operation)
        assert retrieved_project["id"] == project["id"], (
            "Retrieved project ID should match created project"
        )
        assert retrieved_project["name"] == name, (
            "Retrieved project name should match created project"
        )
        assert "description" in retrieved_project, (
            "Retrieved project should have a description field"
        )
        assert retrieved_project["description"] == description, (
            "Retrieved project description should match created project"
        )

        # List all projects (READ operation)
        all_projects = await _await_or_return(
            Client(base_url=_app.base_url, api_key=api_key).projects.list()
        )

        # Verify our project is in the list (READ operation)
        assert any(p["id"] == project["id"] for p in all_projects), (
            "Created project should be present in list of all projects"
        )

        # Update the project description (UPDATE operation)
        new_description = f"Updated description with {project_description}"
        updated_project = await _await_or_return(
            Client(base_url=_app.base_url, api_key=api_key).projects.update(
                project_id=project["id"],
                description=new_description,
            )
        )

        # Verify project was updated with new description (UPDATE operation)
        assert updated_project["id"] == project["id"], (
            "Updated project ID should match original project"
        )
        assert updated_project["name"] == name, "Project name should not change after update"
        assert "description" in updated_project, "Updated project should have a description field"
        assert updated_project["description"] == new_description, (
            "Project description should be updated"
        )

        # Delete the project (DELETE operation)
        # Test deleting by ID
        await _await_or_return(
            Client(base_url=_app.base_url, api_key=api_key).projects.delete(
                project_id=project["id"],
            )
        )

        # Verify project was deleted (DELETE operation)
        with pytest.raises(Exception):
            await _await_or_return(
                Client(base_url=_app.base_url, api_key=api_key).projects.get(
                    project_id=project["id"],
                )
            )

        # Create another project to test deleting by name
        another_project = await _await_or_return(
            Client(base_url=_app.base_url, api_key=api_key).projects.create(
                name=f"Another_{project_name}_{token_hex(8)}",
                description=f"Another project with {project_description}",
            )
        )

        # Test deleting by name
        await _await_or_return(
            Client(base_url=_app.base_url, api_key=api_key).projects.delete(
                project_name=another_project["name"],
            )
        )

        # Verify project was deleted by name
        with pytest.raises(Exception):
            await _await_or_return(
                Client(base_url=_app.base_url, api_key=api_key).projects.get(
                    project_id=another_project["id"],
                )
            )


async def test_project_costs_are_opt_in_and_paginated(_app: _AppInfo) -> None:
    prefix = f"cost-{token_hex(8)}"
    priced_project = f"{prefix}-priced"
    empty_project = f"{prefix}-empty"
    other_project = f"{prefix}-other"
    exporter = InMemorySpanExporter()
    for project_name, token_count in (
        (priced_project, 100),
        (priced_project, 200),
        (other_project, 900),
    ):
        _start_span(
            exporter=exporter,
            project_name=project_name,
            attributes={
                SpanAttributes.OPENINFERENCE_SPAN_KIND: "LLM",
                SpanAttributes.LLM_MODEL_NAME: "gpt-4o",
                SpanAttributes.LLM_TOKEN_COUNT_PROMPT: token_count,
                SpanAttributes.LLM_TOKEN_COUNT_COMPLETION: token_count,
                SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_CACHE_READ: token_count // 5,
                SpanAttributes.LLM_TOKEN_COUNT_PROMPT_DETAILS_AUDIO: token_count // 10,
                SpanAttributes.LLM_TOKEN_COUNT_COMPLETION_DETAILS_AUDIO: token_count // 10,
            },
        ).end()
    spans = exporter.get_finished_spans()
    span_ids = set()
    for span in spans:
        assert (context := span.get_span_context())
        span_ids.add(format_span_id(context.span_id))
    span_exporter = _grpc_span_exporter(
        _app, headers={"authorization": f"Bearer {_admin_bearer(_app)}"}
    )
    try:
        assert span_exporter.export(spans) is SpanExportResult.SUCCESS
    finally:
        span_exporter.shutdown()
    await _get(
        lambda: True if len(_get_existing_spans(_app, span_ids)) == len(spans) else None,
        error_msg="Project spans were not ingested",
    )

    with _httpx_client(_app, auth=_admin_auth(_app)) as client:
        client.post("v1/projects", json={"name": empty_project}).raise_for_status()
        try:
            project_path = f"v1/projects/{priced_project}"
            baseline = client.get(project_path).raise_for_status().json()["data"]
            assert set(baseline) == {"id", "name", "description"}
            assert (
                client.get(project_path, params={"include_cost": "false"})
                .raise_for_status()
                .json()["data"]
                == baseline
            )

            priced = (
                client.get(project_path, params={"include_cost": "true"})
                .raise_for_status()
                .json()["data"]
            )
            cost = priced.pop("cost")
            assert priced == baseline
            assert set(cost) == {"prompt", "completion", "total"}
            assert cost["prompt"]["tokens"] == 300
            assert cost["completion"]["tokens"] == 300
            assert cost["total"]["tokens"] == 600
            assert cost["prompt"]["cost"] > 0
            assert cost["completion"]["cost"] > 0
            assert cost["total"]["cost"] == pytest.approx(
                cost["prompt"]["cost"] + cost["completion"]["cost"]
            )

            detail_by_id = (
                client.get(f"v1/projects/{baseline['id']}", params={"include_cost_details": "true"})
                .raise_for_status()
                .json()["data"]
            )
            detailed_cost = detail_by_id.pop("cost")
            details = detailed_cost.pop("details")
            assert detail_by_id == baseline
            assert detailed_cost == cost
            assert len(details) == 5
            assert all(
                set(detail) == {"token_type", "is_prompt", "tokens", "cost"} for detail in details
            )
            tokens_by_type = {
                (detail["token_type"], detail["is_prompt"]): detail["tokens"] for detail in details
            }
            assert tokens_by_type == {
                ("input", True): 210,
                ("cache_read", True): 60,
                ("audio", True): 30,
                ("output", False): 270,
                ("audio", False): 30,
            }
            assert sum(detail["cost"] for detail in details if detail["is_prompt"]) == (
                pytest.approx(cost["prompt"]["cost"])
            )
            assert sum(detail["cost"] for detail in details if not detail["is_prompt"]) == (
                pytest.approx(cost["completion"]["cost"])
            )

            list_params = {"name_contains": prefix, "limit": "2"}
            baseline_page = client.get("v1/projects", params=list_params).raise_for_status().json()
            assert baseline_page["next_cursor"] is not None
            assert all("cost" not in project for project in baseline_page["data"])
            detailed_list_params = {
                **list_params,
                "include_cost": "true",
                "include_cost_details": "true",
            }
            first_page = (
                client.get("v1/projects", params=detailed_list_params).raise_for_status().json()
            )
            assert first_page["next_cursor"] == baseline_page["next_cursor"]
            next_page = (
                client.get(
                    "v1/projects",
                    params={
                        **detailed_list_params,
                        "cursor": first_page["next_cursor"],
                    },
                )
                .raise_for_status()
                .json()
            )
            assert next_page["next_cursor"] is None
            expected_names = {priced_project, empty_project, other_project}
            all_projects = first_page["data"] + next_page["data"]
            assert len(all_projects) == len(expected_names)
            costs = {project["name"]: project["cost"] for project in all_projects}
            assert costs.keys() == expected_names
            assert costs[priced_project] == {**cost, "details": details}
            assert costs[other_project]["total"]["tokens"] == 1800
            assert costs[other_project]["total"]["cost"] == pytest.approx(3 * cost["total"]["cost"])
            assert (
                next(
                    detail["tokens"]
                    for detail in costs[other_project]["details"]
                    if detail["token_type"] == "cache_read"
                )
                == 180
            )
            assert costs[empty_project] == {
                "prompt": {"tokens": None, "cost": None},
                "completion": {"tokens": None, "cost": None},
                "total": {"tokens": None, "cost": None},
                "details": [],
            }
        finally:
            for project_name in (empty_project, priced_project, other_project):
                client.delete(f"v1/projects/{project_name}").raise_for_status()
