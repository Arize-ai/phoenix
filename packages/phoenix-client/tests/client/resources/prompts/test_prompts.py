from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any, Literal, Mapping, Sequence

import httpx
import pytest

from phoenix.client.__generated__ import v1
from phoenix.client._constants._server_requirements import (
    CREATE_PROMPT_CUSTOM_PROVIDER,
    CREATE_PROMPT_VERSION_METADATA,
    DELETE_PROMPT,
    PATCH_PROMPT,
)
from phoenix.client.resources.prompts import AsyncPrompts, Prompts
from phoenix.client.types import NOT_GIVEN, PromptVersion


def _make_prompt(
    *,
    id: str = "prompt-1",
    name: str = "my-prompt",
    description: str | None = "hello",
    metadata: dict[str, object] | None = None,
) -> v1.Prompt:
    prompt: v1.Prompt = {"id": id, "name": name}
    if description is not None:
        prompt["description"] = description
    if metadata is not None:
        prompt["metadata"] = metadata
    return prompt


def _make_prompt_version(
    *,
    metadata: Mapping[str, Any] | None = None,
) -> v1.PromptVersion:
    version = v1.PromptVersion(
        id="version-1",
        created_at="2026-10-14T10:00:00+00:00",
        model_provider="OPENAI",
        model_name="gpt-4o",
        template={
            "type": "chat",
            "messages": [{"role": "user", "content": "Hello"}],
        },
        template_type="CHAT",
        template_format="MUSTACHE",
        invocation_parameters={"type": "openai", "openai": {}},
    )
    if metadata is not None:
        version["metadata"] = metadata
    return version


class _GuardSentinel(Exception):
    pass


class _SyncGuard:
    """Rejects the prompt version metadata requirement, as an old server would."""

    def require(self, requirement: object) -> None:
        if requirement is CREATE_PROMPT_VERSION_METADATA:
            raise _GuardSentinel


class _AsyncGuard:
    """Rejects the prompt version metadata requirement, as an old server would."""

    async def require(self, requirement: object) -> None:
        if requirement is CREATE_PROMPT_VERSION_METADATA:
            raise _GuardSentinel


def _created_version(*, custom_provider_id: str | None = None) -> dict[str, object]:
    version: dict[str, object] = {
        "id": "pv-1",
        "model_provider": "OPENAI",
        "model_name": "my-model",
        "template_type": "CHAT",
        "template_format": "MUSTACHE",
        "template": {"type": "chat", "messages": [{"role": "user", "content": "hi"}]},
        "invocation_parameters": {"type": "openai", "openai": {}},
    }
    if custom_provider_id is not None:
        version["custom_provider_id"] = custom_provider_id
    return {"data": version}


class _CustomProviderGuard:
    """Refuses only the custom-provider requirement; every other check passes."""

    def require(self, requirement: object) -> None:
        if requirement is CREATE_PROMPT_CUSTOM_PROVIDER:
            raise _GuardSentinel


class _AsyncCustomProviderGuard:
    async def require(self, requirement: object) -> None:
        if requirement is CREATE_PROMPT_CUSTOM_PROVIDER:
            raise _GuardSentinel


class TestPromptsCreate:
    def test_create_sends_and_returns_version_metadata(self) -> None:
        metadata = {"agent": "support", "dependencies": ["retriever", "answerer"]}
        created_version = _make_prompt_version(metadata=metadata)

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "POST"
            assert request.url.path == "/v1/prompts"
            assert json.loads(request.content)["version"]["metadata"] == metadata
            return httpx.Response(200, json={"data": created_version})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        version = PromptVersion(
            [{"role": "user", "content": "Hello"}],
            model_name="gpt-4o",
            metadata=metadata,
        )

        result = Prompts(client).create(version=version, name="my-prompt")

        assert result.metadata == metadata

    def test_create_omits_empty_version_metadata(self) -> None:
        created_version = _make_prompt_version()

        def handler(request: httpx.Request) -> httpx.Response:
            assert "metadata" not in json.loads(request.content)["version"]
            return httpx.Response(200, json={"data": created_version})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        version = PromptVersion([{"role": "user", "content": "Hello"}], model_name="gpt-4o")

        result = Prompts(client).create(version=version, name="my-prompt")

        assert result.metadata == {}

    def test_create_guards_version_metadata_against_old_servers(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        version = PromptVersion(
            [{"role": "user", "content": "Hello"}],
            model_name="gpt-4o",
            metadata={"agent": "support"},
        )
        with pytest.raises(_GuardSentinel):
            Prompts(client, _guard=_SyncGuard()).create(  # type: ignore[arg-type]
                version=version,
                name="my-prompt",
            )

    def test_create_skips_metadata_guard_without_version_metadata(self) -> None:
        created_version = _make_prompt_version()

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"data": created_version})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        version = PromptVersion([{"role": "user", "content": "Hello"}], model_name="gpt-4o")

        Prompts(client, _guard=_SyncGuard()).create(  # type: ignore[arg-type]
            version=version,
            name="my-prompt",
        )


class TestPromptsCreateCustomProviderGuard:
    def test_create_with_custom_provider_checks_server_before_request(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        with pytest.raises(_GuardSentinel):
            Prompts(client, _guard=_CustomProviderGuard()).create(  # type: ignore[arg-type]
                name="my-prompt",
                version=PromptVersion(
                    [{"role": "user", "content": "hi"}],
                    model_name="my-model",
                    custom_provider_id="R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6MQ==",
                ),
            )

    def test_create_without_custom_provider_skips_the_check(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert "custom_provider_id" not in json.loads(request.content)["version"]
            return httpx.Response(200, json=_created_version())

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        created = Prompts(client, _guard=_CustomProviderGuard()).create(  # type: ignore[arg-type]
            name="my-prompt",
            version=PromptVersion([{"role": "user", "content": "hi"}], model_name="my-model"),
        )
        assert created.custom_provider_id is None

    def test_create_sends_custom_provider_and_reads_it_back(self) -> None:
        provider_id = "R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6MQ=="

        def handler(request: httpx.Request) -> httpx.Response:
            assert json.loads(request.content)["version"]["custom_provider_id"] == provider_id
            return httpx.Response(200, json=_created_version(custom_provider_id=provider_id))

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        created = Prompts(client).create(
            name="my-prompt",
            version=PromptVersion(
                [{"role": "user", "content": "hi"}],
                model_name="my-model",
                custom_provider_id=provider_id,
            ),
        )
        assert created.custom_provider_id == provider_id


class TestAsyncPromptsCreate:
    @pytest.mark.asyncio
    async def test_create_sends_and_returns_version_metadata(self) -> None:
        metadata = {"agent": "support", "dependencies": ["retriever", "answerer"]}
        created_version = _make_prompt_version(metadata=metadata)

        async def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "POST"
            assert request.url.path == "/v1/prompts"
            assert json.loads(request.content)["version"]["metadata"] == metadata
            return httpx.Response(200, json={"data": created_version})

        client = httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            base_url="http://test",
        )
        version = PromptVersion(
            [{"role": "user", "content": "Hello"}],
            model_name="gpt-4o",
            metadata=metadata,
        )

        result = await AsyncPrompts(client).create(version=version, name="my-prompt")

        assert result.metadata == metadata

    @pytest.mark.asyncio
    async def test_create_guards_version_metadata_against_old_servers(self) -> None:
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        version = PromptVersion(
            [{"role": "user", "content": "Hello"}],
            model_name="gpt-4o",
            metadata={"agent": "support"},
        )
        with pytest.raises(_GuardSentinel):
            await AsyncPrompts(client, _guard=_AsyncGuard()).create(  # type: ignore[arg-type]
                version=version,
                name="my-prompt",
            )


@pytest.mark.parametrize("is_async", [False, True])
class TestPromptsCreateWithTags:
    @pytest.mark.parametrize(
        "tag_container",
        ["list", "tuple", "set", "generator", "dict_keys"],
    )
    @pytest.mark.parametrize(
        "tags", [None, [], ["production"], ("staging", "production"), ["production", "production"]]
    )
    @pytest.mark.asyncio
    async def test_create_assigns_tags_to_created_version(
        self,
        is_async: bool,
        tags: Sequence[str] | None,
        tag_container: Literal["list", "tuple", "set", "generator", "dict_keys"],
    ) -> None:
        created_version = _make_prompt_version()
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(200, json={"data": created_version})

        transport = httpx.MockTransport(handler)
        version = PromptVersion([{"role": "user", "content": "Hello"}], model_name="gpt-4o")
        tag_names: Iterable[str] | None
        if tags is None:
            tag_names = None
        elif tag_container == "list":
            tag_names = list(tags)
        elif tag_container == "tuple":
            tag_names = tuple(tags)
        elif tag_container == "set":
            tag_names = set(tags)
        elif tag_container == "generator":
            tag_names = (tag for tag in tags)
        else:
            tag_names = dict.fromkeys(tags).keys()
        if is_async:
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test"
            ) as async_client:
                result = await AsyncPrompts(async_client).create(
                    version=version, name="my-prompt", tags=tag_names
                )
        else:
            with httpx.Client(transport=transport, base_url="http://test") as client:
                result = Prompts(client).create(version=version, name="my-prompt", tags=tag_names)

        assert result.id == created_version["id"]
        assert [(request.method, request.url.path) for request in requests] == [
            ("POST", "/v1/prompts"),
        ]
        body = json.loads(requests[0].content)
        if tags:
            assert sorted(body["tags"], key=lambda tag: tag["name"]) == [
                {"name": tag} for tag in sorted(set(tags))
            ]
        else:
            assert "tags" not in body

    @pytest.mark.parametrize("tags", ["production", ""])
    @pytest.mark.asyncio
    async def test_create_rejects_bare_string_before_any_request(
        self, is_async: bool, tags: str
    ) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            pytest.fail(f"Unexpected request: {request.method} {request.url.path}")

        transport = httpx.MockTransport(handler)
        version = PromptVersion([{"role": "user", "content": "Hello"}], model_name="gpt-4o")
        with pytest.raises(TypeError, match="tags"):
            if is_async:
                async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
                    await AsyncPrompts(client).create(version=version, name="my-prompt", tags=tags)
            else:
                with httpx.Client(transport=transport, base_url="http://test") as sync_client:
                    Prompts(sync_client).create(version=version, name="my-prompt", tags=tags)

    @pytest.mark.asyncio
    async def test_create_does_not_tag_when_creation_fails(self, is_async: bool) -> None:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(500)

        transport = httpx.MockTransport(handler)
        version = PromptVersion([{"role": "user", "content": "Hello"}], model_name="gpt-4o")
        with pytest.raises(httpx.HTTPStatusError) as error:
            if is_async:
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://test"
                ) as async_client:
                    await AsyncPrompts(async_client).create(
                        version=version, name="my-prompt", tags=["production"]
                    )
            else:
                with httpx.Client(transport=transport, base_url="http://test") as client:
                    Prompts(client).create(version=version, name="my-prompt", tags=["production"])

        assert error.value.response.status_code == 500
        assert [request.url.path for request in requests] == ["/v1/prompts"]

    @pytest.mark.asyncio
    async def test_create_propagates_atomic_request_failure(self, is_async: bool) -> None:
        requests: list[httpx.Request] = []

        def handler(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return httpx.Response(422)

        transport = httpx.MockTransport(handler)
        version = PromptVersion([{"role": "user", "content": "Hello"}], model_name="gpt-4o")
        with pytest.raises(httpx.HTTPStatusError) as error:
            if is_async:
                async with httpx.AsyncClient(
                    transport=transport, base_url="http://test"
                ) as async_client:
                    await AsyncPrompts(async_client).create(
                        version=version, name="my-prompt", tags=["staging", "production"]
                    )
            else:
                with httpx.Client(transport=transport, base_url="http://test") as client:
                    Prompts(client).create(
                        version=version, name="my-prompt", tags=["staging", "production"]
                    )

        assert error.value.response.status_code == 422
        assert [request.url.path for request in requests] == ["/v1/prompts"]
        assert json.loads(requests[0].content)["tags"] == [
            {"name": "staging"},
            {"name": "production"},
        ]


class TestAsyncPromptsCreateCustomProviderGuard:
    @pytest.mark.asyncio
    async def test_create_with_custom_provider_checks_server_before_request(self) -> None:
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        with pytest.raises(_GuardSentinel):
            await AsyncPrompts(client, _guard=_AsyncCustomProviderGuard()).create(  # type: ignore[arg-type]
                name="my-prompt",
                version=PromptVersion(
                    [{"role": "user", "content": "hi"}],
                    model_name="my-model",
                    custom_provider_id="R2VuZXJhdGl2ZU1vZGVsQ3VzdG9tUHJvdmlkZXI6MQ==",
                ),
            )

    @pytest.mark.asyncio
    async def test_create_without_custom_provider_skips_the_check(self) -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=_created_version())

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test")
        created = await AsyncPrompts(client, _guard=_AsyncCustomProviderGuard()).create(  # type: ignore[arg-type]
            name="my-prompt",
            version=PromptVersion([{"role": "user", "content": "hi"}], model_name="my-model"),
        )
        assert created.custom_provider_id is None


class TestPromptsUpdate:
    def test_update_sends_description_and_metadata(self) -> None:
        updated = _make_prompt(
            description="updated",
            metadata={"team": "ml"},
        )

        def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "PATCH"
            assert request.url.path == "/v1/prompts/my-prompt"
            assert json.loads(request.content) == {
                "description": "updated",
                "metadata": {"team": "ml"},
            }
            return httpx.Response(200, json={"data": updated})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        result = Prompts(client).update(
            prompt_identifier="my-prompt",
            prompt_description="updated",
            prompt_metadata={"team": "ml"},
        )
        assert result == updated

    def test_update_omits_unset_fields(self) -> None:
        updated = _make_prompt(description="kept", metadata={"a": 1})

        def handler(request: httpx.Request) -> httpx.Response:
            assert json.loads(request.content) == {"metadata": {"a": 1}}
            return httpx.Response(200, json={"data": updated})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        result = Prompts(client).update(
            prompt_identifier="my-prompt",
            prompt_metadata={"a": 1},
        )
        assert result.get("metadata") == {"a": 1}

    def test_update_sends_null_description_to_clear(self) -> None:
        updated = _make_prompt(description=None)

        def handler(request: httpx.Request) -> httpx.Response:
            assert json.loads(request.content) == {"description": None}
            return httpx.Response(200, json={"data": updated})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        result = Prompts(client).update(
            prompt_identifier="my-prompt",
            prompt_description=None,
        )
        assert result == updated
        assert "description" not in result

    def test_update_treats_explicit_not_given_as_omission(self) -> None:
        updated = _make_prompt(description="kept", metadata={"a": 1})

        def handler(request: httpx.Request) -> httpx.Response:
            assert json.loads(request.content) == {"metadata": {"a": 1}}
            return httpx.Response(200, json={"data": updated})

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        result = Prompts(client).update(
            prompt_identifier="my-prompt",
            prompt_description=NOT_GIVEN,
            prompt_metadata={"a": 1},
        )
        assert result == updated

    def test_update_requires_at_least_one_field(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        with pytest.raises(
            ValueError, match="At least one of prompt_description or prompt_metadata"
        ):
            Prompts(client).update(prompt_identifier="my-prompt")

    def test_update_maps_404_to_value_error(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(404, text="Prompt not found")

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        with pytest.raises(ValueError, match="Prompt not found: missing"):
            Prompts(client).update(
                prompt_identifier="missing",
                prompt_description="x",
            )

    def test_update_calls_guard_before_request(self) -> None:
        class _Guard:
            def require(self, requirement: object) -> None:
                if requirement is PATCH_PROMPT:
                    raise _GuardSentinel

        client = httpx.Client(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        with pytest.raises(_GuardSentinel):
            Prompts(client, _guard=_Guard()).update(  # type: ignore[arg-type]
                prompt_identifier="my-prompt",
                prompt_description="x",
            )


class TestAsyncPromptsUpdate:
    @pytest.mark.asyncio
    async def test_update_sends_description_and_metadata(self) -> None:
        updated = _make_prompt(
            description="updated",
            metadata={"team": "ml"},
        )

        async def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "PATCH"
            assert request.url.path == "/v1/prompts/my-prompt"
            assert json.loads(request.content) == {
                "description": "updated",
                "metadata": {"team": "ml"},
            }
            return httpx.Response(200, json={"data": updated})

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test")
        result = await AsyncPrompts(client).update(
            prompt_identifier="my-prompt",
            prompt_description="updated",
            prompt_metadata={"team": "ml"},
        )
        assert result == updated

    @pytest.mark.asyncio
    async def test_update_calls_guard_before_request(self) -> None:
        class _Guard:
            async def require(self, requirement: object) -> None:
                if requirement is PATCH_PROMPT:
                    raise _GuardSentinel

        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        with pytest.raises(_GuardSentinel):
            await AsyncPrompts(client, _guard=_Guard()).update(  # type: ignore[arg-type]
                prompt_identifier="my-prompt",
                prompt_description="x",
            )


class TestPromptsDelete:
    def test_delete_by_name_returns_none_on_204(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "DELETE"
            assert request.url.path == "/v1/prompts/my-prompt"
            return httpx.Response(204)

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        Prompts(client).delete(prompt_identifier="my-prompt")

    def test_delete_safely_encodes_global_id(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.raw_path == b"/v1/prompts/UHJvbXB0OjE%3D"
            return httpx.Response(204)

        client = httpx.Client(transport=httpx.MockTransport(handler), base_url="http://test")
        Prompts(client).delete(prompt_identifier="UHJvbXB0OjE=")

    def test_delete_maps_404_to_value_error(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(404)),
            base_url="http://test",
        )
        with pytest.raises(ValueError, match="Prompt not found: missing"):
            Prompts(client).delete(prompt_identifier="missing")

    def test_delete_propagates_permission_error(self) -> None:
        client = httpx.Client(
            transport=httpx.MockTransport(lambda request: httpx.Response(403)),
            base_url="http://test",
        )
        with pytest.raises(httpx.HTTPStatusError) as exc_info:
            Prompts(client).delete(prompt_identifier="my-prompt")
        assert exc_info.value.response.status_code == 403

    def test_delete_calls_guard_before_request(self) -> None:
        class _Guard:
            def require(self, requirement: object) -> None:
                if requirement is DELETE_PROMPT:
                    raise _GuardSentinel

        client = httpx.Client(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        with pytest.raises(_GuardSentinel):
            Prompts(client, _guard=_Guard()).delete(  # type: ignore[arg-type]
                prompt_identifier="my-prompt"
            )


class TestAsyncPromptsDelete:
    @pytest.mark.asyncio
    async def test_delete_by_global_id_returns_none_on_204(self) -> None:
        async def handler(request: httpx.Request) -> httpx.Response:
            assert request.method == "DELETE"
            assert request.url.raw_path == b"/v1/prompts/UHJvbXB0OjE%3D"
            return httpx.Response(204)

        client = httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test")
        await AsyncPrompts(client).delete(prompt_identifier="UHJvbXB0OjE=")

    @pytest.mark.asyncio
    async def test_delete_maps_404_to_value_error(self) -> None:
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda request: httpx.Response(404)),
            base_url="http://test",
        )
        with pytest.raises(ValueError, match="Prompt not found: missing"):
            await AsyncPrompts(client).delete(prompt_identifier="missing")

    @pytest.mark.asyncio
    async def test_delete_propagates_permission_error(self) -> None:
        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda request: httpx.Response(403)),
            base_url="http://test",
        )
        with pytest.raises(httpx.HTTPStatusError) as exc_info:
            await AsyncPrompts(client).delete(prompt_identifier="my-prompt")
        assert exc_info.value.response.status_code == 403

    @pytest.mark.asyncio
    async def test_delete_calls_guard_before_request(self) -> None:
        class _Guard:
            async def require(self, requirement: object) -> None:
                if requirement is DELETE_PROMPT:
                    raise _GuardSentinel

        client = httpx.AsyncClient(
            transport=httpx.MockTransport(lambda r: pytest.fail("transport must not be reached")),
            base_url="http://test",
        )
        with pytest.raises(_GuardSentinel):
            await AsyncPrompts(client, _guard=_Guard()).delete(  # type: ignore[arg-type]
                prompt_identifier="my-prompt"
            )
