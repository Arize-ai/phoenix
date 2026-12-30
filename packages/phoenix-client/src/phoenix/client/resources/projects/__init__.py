from __future__ import annotations

import logging
from typing import Optional, cast

import httpx

from phoenix.client.__generated__ import v1
from phoenix.client.utils._encode_path_param import encode_path_param
from phoenix.client.utils._server_requirements import (
    AsyncServerVersionGuard,
    ServerVersionGuard,
)

__all__ = [
    "Projects",
    "AsyncProjects",
]


logger = logging.getLogger(__name__)


class Projects:
    """Client for interacting with the Projects API endpoints.

    This class provides synchronous methods for creating, retrieving, updating,
    and deleting projects.

    Examples:
        Basic project operations::

            from phoenix.client import Client
            client = Client()

            # List all projects
            projects = client.projects.list()
            for project in projects:
                print(f"Project: {project['name']}")

            # Get a specific project
            project = client.projects.get(project_id="UHJvamVjdDoy")
            print(f"Project name: {project['name']}")

            # Create a new project
            new_project = client.projects.create(
                name="My Project",
                description="A description of my project"
            )

            # Update a project
            updated_project = client.projects.update(
                project_id=new_project["id"],
                description="Updated description"
            )

            # Delete a project
            client.projects.delete(project_id=new_project["id"])
    """

    def __init__(
        self,
        client: httpx.Client,
        *,
        _guard: ServerVersionGuard | None = None,
    ) -> None:
        """Initialize the Projects client.

        Args:
            client (httpx.Client): The httpx client to use for making requests.
        """
        self._client = client
        self._guard = _guard or ServerVersionGuard(client)

    def get(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
    ) -> v1.Project:
        """Get a project by ID or name.

        Args:
            project_id (Optional[str]): The ID of the project to retrieve.
            project_name (Optional[str]): The name of the project to retrieve.

        Returns:
            The project with the specified ID or name.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if neither project_id nor project_name is provided.

        Example::

            from phoenix.client import Client
            client = Client()

            # Get by ID
            project = client.projects.get(project_id="UHJvamVjdDoy")

            # Get by name
            project = client.projects.get(project_name="My Project")
            print(f"Project name: {project['name']}")
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}"
        response = self._client.get(url)
        response.raise_for_status()
        return cast(v1.GetProjectResponseBody, response.json())["data"]

    def list(
        self,
        *,
        name_contains: Optional[str] = None,
    ) -> list[v1.Project]:
        """List all projects.

        Args:
            name_contains (Optional[str]): If provided, only return projects whose
                name contains this substring (case-insensitive).

        Returns:
            A list of all projects.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid.

        Example::

            from phoenix.client import Client
            client = Client()

            projects = client.projects.list()
            for project in projects:
                print(f"Project name: {project['name']}")

            # Filter by a substring of the project name
            projects = client.projects.list(name_contains="agent")
        """  # noqa: E501
        all_projects: list[v1.Project] = []
        next_cursor: Optional[str] = None
        while True:
            url = "v1/projects"
            params: dict[str, str] = {}
            if next_cursor:
                params["cursor"] = next_cursor
            if name_contains:
                params["name_contains"] = name_contains
            response = self._client.get(url, params=params)
            response.raise_for_status()
            data = cast(v1.GetProjectsResponseBody, response.json())
            all_projects.extend(data["data"])
            if not (next_cursor := data.get("next_cursor")):
                break
        return all_projects

    def create(
        self,
        *,
        name: str,
        description: Optional[str] = None,
    ) -> v1.Project:
        """Create a new project.

        Args:
            name (str): The name of the project.
            description (Optional[str]): An optional description of the project.

        Returns:
            The newly created project.

        Raises:
            httpx.HTTPError: If the request fails.
            httpx.HTTPStatusError: With status 409 if a project with this name already exists.
            ValueError: If the response is invalid.

        Example::

            from phoenix.client import Client
            client = Client()

            project = client.projects.create(
                name="My Project",
                description="A description of my project",
            )
            print(f"Created project with ID: {project['id']}")
        """  # noqa: E501
        url = "v1/projects"
        json_ = v1.CreateProjectRequestBody(name=name)
        if description:
            json_["description"] = description
        response = self._client.post(url=url, json=json_)
        response.raise_for_status()
        return cast(v1.CreateProjectResponseBody, response.json())["data"]

    def update(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> v1.Project:
        """Update a project by ID or name.

        Note:
            Project names cannot be changed. If a name is provided, it will be ignored.

        Args:
            project_id (Optional[str]): The ID of the project to update.
            project_name (Optional[str]): The name of the project to update.
            description (Optional[str]): The new description for the project.

        Returns:
            The updated project.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if neither project_id nor project_name is provided.

        Example::

            from phoenix.client import Client
            client = Client()

            # Update by ID
            project = client.projects.update(
                project_id="UHJvamVjdDoy",
                description="Updated project description",
            )

            # Update by name
            project = client.projects.update(
                project_name="My Project",
                description="Updated project description",
            )
            print(f"Updated project description: {project['description']}")
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}"
        if description is None:
            raise ValueError("description must be provided.")
        json_ = v1.UpdateProjectRequestBody(description=description)
        response = self._client.put(url=url, json=json_)
        response.raise_for_status()
        return cast(v1.UpdateProjectResponseBody, response.json())["data"]

    def delete(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
    ) -> None:
        """Delete a project by ID or name.

        Args:
            project_id (Optional[str]): The ID of the project to delete.
            project_name (Optional[str]): The name of the project to delete.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If neither project_id nor project_name is provided.

        Example::

            from phoenix.client import Client
            client = Client()

            # Delete by ID
            client.projects.delete(project_id="UHJvamVjdDoy")

            # Delete by name
            client.projects.delete(project_name="My Project")
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}"
        response = self._client.delete(url)
        response.raise_for_status()

    def set_retention_policy(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
        policy_id: Optional[str],
    ) -> v1.ProjectRetentionPolicyData:
        """Assign a trace retention policy to a project, or reset it to the default.

        This method only changes which existing retention policy the project points
        at. It never creates, edits, or deletes a retention policy.

        Args:
            project_id (Optional[str]): The ID of the project to update.
            project_name (Optional[str]): The name of the project to update.
            policy_id (Optional[str]): The GlobalID of an existing retention policy to
                assign, or ``None`` to reset the project to the default policy.

        Returns:
            The project's retention policy assignment. ``policy_id`` is ``None`` when
            the project falls back to the default policy.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If neither project_id nor project_name is provided, or if both
                are provided.

        Example::

            from phoenix.client import Client
            client = Client()

            assignment = client.projects.set_retention_policy(
                project_name="My Project",
                policy_id="UHJvamVjdFRyYWNlUmV0ZW50aW9uUG9saWN5OjI=",
            )
            print(assignment["policy_id"])

            # Reset the project to the default policy
            client.projects.set_retention_policy(
                project_name="My Project",
                policy_id=None,
            )
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}/retention"
        json_ = v1.SetProjectRetentionPolicyRequestBody(policy_id=policy_id)
        response = self._client.patch(url=url, json=json_)
        response.raise_for_status()
        return cast(v1.SetProjectRetentionPolicyResponseBody, response.json())["data"]


class AsyncProjects:
    """Asynchronous client for interacting with the Projects API endpoints.

    This class provides asynchronous methods for creating, retrieving, updating,
    and deleting projects.

    Examples:
        Basic project operations::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            # List all projects
            projects = await async_client.projects.list()
            for project in projects:
                print(f"Project: {project['name']}")

            # Get a specific project
            project = await async_client.projects.get(project_id="UHJvamVjdDoy")
            print(f"Project name: {project['name']}")

            # Create a new project
            new_project = await async_client.projects.create(
                name="My Project",
                description="A description of my project"
            )

            # Update a project
            updated_project = await async_client.projects.update(
                project_id=new_project["id"],
                description="Updated description"
            )

            # Delete a project
            await async_client.projects.delete(project_id=new_project["id"])
    """

    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        _guard: AsyncServerVersionGuard | None = None,
    ) -> None:
        """Initialize the AsyncProjects client.

        Args:
            client (httpx.AsyncClient): The httpx async client to use for making requests.
        """
        self._client = client
        self._guard = _guard or AsyncServerVersionGuard(client)

    async def get(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
    ) -> v1.Project:
        """Get a project by ID or name.

        Args:
            project_id (Optional[str]): The ID of the project to retrieve.
            project_name (Optional[str]): The name of the project to retrieve.

        Returns:
            The project with the specified ID or name.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if neither project_id nor project_name is provided.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            # Get by ID
            project = await async_client.projects.get(project_id="UHJvamVjdDoy")
            print(f"Project name: {project['name']}")

            # Get by name
            project = await async_client.projects.get(project_name="My Project")
            print(f"Project name: {project['name']}")
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}"
        response = await self._client.get(url)
        response.raise_for_status()
        return cast(v1.GetProjectResponseBody, response.json())["data"]

    async def list(
        self,
        *,
        name_contains: Optional[str] = None,
    ) -> list[v1.Project]:
        """List all projects.

        Args:
            name_contains (Optional[str]): If provided, only return projects whose
                name contains this substring (case-insensitive).

        Returns:
            A list of all projects.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            projects = await async_client.projects.list()
            for project in projects:
                print(f"Project name: {project['name']}")

            # Filter by a substring of the project name
            projects = await async_client.projects.list(name_contains="agent")
        """  # noqa: E501
        all_projects: list[v1.Project] = []
        next_cursor: Optional[str] = None
        while True:
            url = "v1/projects"
            params: dict[str, str] = {}
            if next_cursor:
                params["cursor"] = next_cursor
            if name_contains:
                params["name_contains"] = name_contains
            response = await self._client.get(url, params=params)
            response.raise_for_status()
            data = cast(v1.GetProjectsResponseBody, response.json())
            all_projects.extend(data["data"])
            if not (next_cursor := data.get("next_cursor")):
                break
        return all_projects

    async def create(
        self,
        *,
        name: str,
        description: Optional[str] = None,
    ) -> v1.Project:
        """Create a new project.

        Args:
            name (str): The name of the project.
            description (Optional[str]): An optional description of the project.

        Returns:
            The newly created project.

        Raises:
            httpx.HTTPError: If the request fails.
            httpx.HTTPStatusError: With status 409 if a project with this name already exists.
            ValueError: If the response is invalid.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            project = await async_client.projects.create(
                name="My Project",
                description="A description of my project",
            )
            print(f"Created project with ID: {project['id']}")
        """  # noqa: E501
        url = "v1/projects"
        json_ = v1.CreateProjectRequestBody(name=name)
        if description:
            json_["description"] = description
        response = await self._client.post(url=url, json=json_)
        response.raise_for_status()
        return cast(v1.CreateProjectResponseBody, response.json())["data"]

    async def update(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
        description: Optional[str] = None,
    ) -> v1.Project:
        """Update a project by ID or name.

        Note:
            Project names cannot be changed. If a name is provided, it will be ignored.

        Args:
            project_id (Optional[str]): The ID of the project to update.
            project_name (Optional[str]): The name of the project to update.
            description (Optional[str]): The new description for the project.

        Returns:
            The updated project.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If the response is invalid or if neither project_id nor project_name is provided.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            # Update by ID
            project = await async_client.projects.update(
                project_id="UHJvamVjdDoy",
                description="Updated project description",
            )

            # Update by name
            project = await async_client.projects.update(
                project_name="My Project",
                description="Updated project description",
            )
            print(f"Updated project description: {project['description']}")
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}"
        if description is None:
            raise ValueError("description must be provided.")
        json_ = v1.UpdateProjectRequestBody(description=description)
        response = await self._client.put(url=url, json=json_)
        response.raise_for_status()
        return cast(v1.UpdateProjectResponseBody, response.json())["data"]

    async def delete(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
    ) -> None:
        """Delete a project by ID or name.

        Args:
            project_id (Optional[str]): The ID of the project to delete.
            project_name (Optional[str]): The name of the project to delete.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If neither project_id nor project_name is provided.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            # Delete by ID
            await async_client.projects.delete(project_id="UHJvamVjdDoy")

            # Delete by name
            await async_client.projects.delete(project_name="My Project")
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}"
        response = await self._client.delete(url)
        response.raise_for_status()

    async def set_retention_policy(
        self,
        *,
        project_id: Optional[str] = None,
        project_name: Optional[str] = None,
        policy_id: Optional[str],
    ) -> v1.ProjectRetentionPolicyData:
        """Assign a trace retention policy to a project, or reset it to the default.

        This method only changes which existing retention policy the project points
        at. It never creates, edits, or deletes a retention policy.

        Args:
            project_id (Optional[str]): The ID of the project to update.
            project_name (Optional[str]): The name of the project to update.
            policy_id (Optional[str]): The GlobalID of an existing retention policy to
                assign, or ``None`` to reset the project to the default policy.

        Returns:
            The project's retention policy assignment. ``policy_id`` is ``None`` when
            the project falls back to the default policy.

        Raises:
            httpx.HTTPError: If the request fails.
            ValueError: If neither project_id nor project_name is provided, or if both
                are provided.

        Example::

            from phoenix.client import AsyncClient
            async_client = AsyncClient()

            assignment = await async_client.projects.set_retention_policy(
                project_name="My Project",
                policy_id="UHJvamVjdFRyYWNlUmV0ZW50aW9uUG9saWN5OjI=",
            )
            print(assignment["policy_id"])

            # Reset the project to the default policy
            await async_client.projects.set_retention_policy(
                project_name="My Project",
                policy_id=None,
            )
        """  # noqa: E501
        if not project_id and not project_name:
            raise ValueError("Either project_id or project_name must be provided.")
        if project_id and project_name:
            raise ValueError("Only one of project_id or project_name can be provided.")
        if project_name:
            project_identifier = project_name
        else:
            assert project_id
            project_identifier = project_id
        url = f"v1/projects/{encode_path_param(project_identifier)}/retention"
        json_ = v1.SetProjectRetentionPolicyRequestBody(policy_id=policy_id)
        response = await self._client.patch(url=url, json=json_)
        response.raise_for_status()
        return cast(v1.SetProjectRetentionPolicyResponseBody, response.json())["data"]
