from __future__ import annotations

import string
from contextlib import AbstractContextManager, nullcontext
from enum import Enum
from secrets import token_hex
from typing import Any, Optional, Union
from urllib.parse import quote_plus

import httpx2
import pytest
from deepdiff.diff import DeepDiff
from faker import Faker
from fastapi import HTTPException
from openai import pydantic_function_tool
from openai.lib._pydantic import to_strict_json_schema
from pydantic import BaseModel, ValidationError, create_model
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from strawberry.relay import GlobalID
from typing_extensions import assert_never

from phoenix.db import models
from phoenix.db.types.identifier import Identifier
from phoenix.db.types.model_provider import ModelProvider
from phoenix.db.types.prompts import (
    PromptChatTemplate,
    PromptDeepSeekInvocationParameters,
    PromptDeepSeekInvocationParametersContent,
    PromptMessage,
    PromptOpenAIInvocationParameters,
    PromptOpenAIInvocationParametersContent,
    PromptResponseFormatJSONSchema,
    PromptResponseFormatJSONSchemaDefinition,
    PromptStringTemplate,
    PromptTemplateFormat,
    PromptTemplateType,
    PromptToolFunction,
    PromptTools,
    TextContentPart,
    ToolCallContentPart,
    ToolCallFunction,
    ToolResultContentPart,
)
from phoenix.server.api.helpers.prompt_version_tags import upsert_prompt_version_tag
from phoenix.server.api.routers.v1.prompt_models import PromptVersionData
from phoenix.server.api.types.node import from_global_id_with_expected_type
from phoenix.server.api.types.Prompt import Prompt
from phoenix.server.api.types.PromptVersion import PromptVersion
from phoenix.server.encryption import EncryptionService
from phoenix.server.types import DbSessionFactory

fake = Faker()


class TestPromptVersionData:
    @pytest.mark.parametrize("template_type", list(PromptTemplateType))
    @pytest.mark.parametrize(
        "template",
        [
            PromptChatTemplate(type="chat", messages=[PromptMessage(role="user", content="hi")]),
            PromptStringTemplate(type="string", template=""),
        ],
    )
    def test_template_type_mismatch(
        self,
        template_type: PromptTemplateType,
        template: Union[PromptChatTemplate, PromptStringTemplate],
    ) -> None:
        expectation: AbstractContextManager[Any] = pytest.raises(ValidationError)
        if template_type == PromptTemplateType.CHAT:
            if template.type == "chat":
                expectation = nullcontext()
        elif template_type == PromptTemplateType.STRING:
            if template.type == "string":
                expectation = nullcontext()
        else:
            assert_never(template_type)
        with expectation:
            PromptVersionData(
                template_type=template_type,
                template_format=PromptTemplateFormat.MUSTACHE,
                template=template,
                invocation_parameters=PromptOpenAIInvocationParameters(
                    type="openai",
                    openai=PromptOpenAIInvocationParametersContent(),
                ),
                model_provider=ModelProvider.OPENAI,
                model_name=token_hex(16),
            )

    def test_rest_body_normalizes_legacy_openai_discriminator(self) -> None:
        legacy = PromptDeepSeekInvocationParameters(
            type="deepseek",
            deepseek=PromptDeepSeekInvocationParametersContent(temperature=0.42),
        )
        pv = PromptVersionData(
            template_type=PromptTemplateType.CHAT,
            template_format=PromptTemplateFormat.MUSTACHE,
            template=PromptChatTemplate(
                type="chat", messages=[PromptMessage(role="user", content="hi")]
            ),
            invocation_parameters=legacy,
            model_provider=ModelProvider.DEEPSEEK,
            model_name=token_hex(16),
        )
        assert isinstance(pv.invocation_parameters, PromptOpenAIInvocationParameters)
        assert pv.invocation_parameters.type == "openai"
        assert pv.invocation_parameters.openai.temperature == 0.42


class TestPrompts:
    @pytest.mark.parametrize("is_new_prompt", [False, True])
    async def test_create_prompt_with_tags(
        self,
        is_new_prompt: bool,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        existing_prompt, versions = await self._insert_prompt_versions(db)
        prompt_name = token_hex(16) if is_new_prompt else existing_prompt.name.root
        await self._tag_prompt_version(db, versions[0], Identifier.model_validate("production"))
        response = await httpx_client.post(
            "v1/prompts",
            json={
                "prompt": {"name": prompt_name},
                "version": self._prompt_version_request_body(versions[0]),
                "tags": [
                    {"name": "production", "description": "Serves traffic"},
                    {"name": "staging"},
                    {"name": "production"},
                ],
            },
        )
        assert response.status_code == 201, response.text
        version_id = from_global_id_with_expected_type(
            GlobalID.from_id(response.json()["data"]["id"]), PromptVersion.__name__
        )
        async with db() as session:
            created_version = await session.get(models.PromptVersion, version_id)
            assert created_version is not None
            tags = (
                await session.scalars(
                    select(models.PromptVersionTag).where(
                        models.PromptVersionTag.prompt_version_id == version_id
                    )
                )
            ).all()
            assert {tag.name.root for tag in tags} == {"production", "staging"}
            assert len(tags) == 2
            production_tag = next(tag for tag in tags if tag.name.root == "production")
            assert production_tag.description == "Serves traffic"

    @pytest.mark.parametrize("is_new_prompt", [False, True])
    async def test_create_prompt_rolls_back_version_and_tags_on_tagging_failure(
        self,
        is_new_prompt: bool,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        existing_prompt, versions = await self._insert_prompt_versions(db)
        prompt_name = token_hex(16) if is_new_prompt else existing_prompt.name.root
        await self._tag_prompt_version(db, versions[0], Identifier.model_validate("production"))

        async def fail_second_tag(
            session: AsyncSession,
            prompt_id: int,
            prompt_version_id: int,
            name: Identifier,
            description: Optional[str] = None,
            user_id: Optional[int] = None,
        ) -> models.PromptVersionTag:
            if name.root == "staging":
                raise HTTPException(422, "Tagging failed")
            tag = await upsert_prompt_version_tag(
                session, prompt_id, prompt_version_id, name, description, user_id=user_id
            )
            await session.flush()
            return tag

        monkeypatch.setattr(
            "phoenix.server.api.routers.v1.prompts.upsert_prompt_version_tag", fail_second_tag
        )
        response = await httpx_client.post(
            "v1/prompts",
            json={
                "prompt": {"name": prompt_name},
                "version": self._prompt_version_request_body(versions[0]),
                "tags": [{"name": "production"}, {"name": "staging"}],
            },
        )
        assert response.status_code == 422, response.text
        async with db() as session:
            prompt = await session.scalar(
                select(models.Prompt).where(
                    models.Prompt.name == Identifier.model_validate(prompt_name)
                )
            )
            if is_new_prompt:
                assert prompt is None
            else:
                remaining_version_ids = (
                    await session.scalars(
                        select(models.PromptVersion.id).where(
                            models.PromptVersion.prompt_id == existing_prompt.id
                        )
                    )
                ).all()
                assert set(remaining_version_ids) == {version.id for version in versions}
            existing_tag = await session.scalar(
                select(models.PromptVersionTag).where(
                    models.PromptVersionTag.prompt_id == existing_prompt.id,
                    models.PromptVersionTag.name == Identifier.model_validate("production"),
                )
            )
            assert existing_tag is not None
            assert existing_tag.prompt_version_id == versions[0].id
            assert (
                await session.scalar(
                    select(models.PromptVersionTag).where(
                        models.PromptVersionTag.name == Identifier.model_validate("staging")
                    )
                )
                is None
            )

    @pytest.mark.parametrize("tag_name", ["", "Production", "invalid tag!"])
    async def test_create_prompt_rejects_invalid_tags_without_saving_prompt(
        self,
        tag_name: str,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, versions = await self._insert_prompt_versions(db)
        prompt_name = token_hex(16)
        response = await httpx_client.post(
            "v1/prompts",
            json={
                "prompt": {"name": prompt_name},
                "version": self._prompt_version_request_body(versions[0]),
                "tags": [{"name": "production"}, {"name": tag_name}],
            },
        )
        assert response.status_code == 422, response.text
        async with db() as session:
            assert (
                await session.scalar(
                    select(models.Prompt).where(
                        models.Prompt.name == Identifier.model_validate(prompt_name)
                    )
                )
                is None
            )

    async def test_list_prompt_versions(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        prompt_id = str(GlobalID(Prompt.__name__, str(prompt.id)))
        for prompt_identifier in prompt_id, prompt.name.root:
            url = f"v1/prompts/{quote_plus(prompt_identifier)}/versions"
            cursor = None
            for prompt_version in reversed(prompt_versions):
                params = {"limit": "1"}
                if cursor:
                    params["cursor"] = cursor
                response = await httpx_client.get(url, params=params)
                assert response.is_success
                body = response.json()
                assert len(body["data"]) == 1
                self._compare_prompt_version(body["data"][0], prompt_version)
                cursor = body.get("next_cursor")
            assert cursor is None

    async def test_custom_provider_round_trip(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, source_versions = await self._insert_prompt_versions(db, n=1)
        async with db() as session:
            provider = models.GenerativeModelCustomProvider(
                name=token_hex(16),
                provider="openai",
                sdk="openai",
                config=EncryptionService().encrypt(b"{}"),
            )
            session.add(provider)
            await session.flush()
        provider_id = str(GlobalID("GenerativeModelCustomProvider", str(provider.id)))
        prompt_name = token_hex(16)
        version_body = self._prompt_version_request_body(
            source_versions[0], custom_provider_id=provider_id
        )
        response = await httpx_client.post(
            "v1/prompts", json={"prompt": {"name": prompt_name}, "version": version_body}
        )
        assert response.status_code == 201, response.text
        first_version = response.json()["data"]
        assert first_version["custom_provider_id"] == provider_id

        response = await httpx_client.post(
            f"v1/prompts/{prompt_name}/versions",
            json={"version": version_body, "tags": [{"name": "production"}]},
        )
        assert response.status_code == 201, response.text
        second_version = response.json()["data"]
        assert second_version["custom_provider_id"] == provider_id
        assert second_version["id"] != first_version["id"]
        async with db() as session:
            for version in (first_version, second_version):
                stored = await session.get(
                    models.PromptVersion, int(GlobalID.from_id(version["id"]).node_id)
                )
                assert stored is not None
                assert stored.custom_provider_id == provider.id

        for route in (
            f"v1/prompt_versions/{second_version['id']}",
            f"v1/prompts/{prompt_name}/latest",
            f"v1/prompts/{prompt_name}/tags/production",
        ):
            response = await httpx_client.get(route)
            assert response.status_code == 200, response.text
            assert response.json()["data"] == second_version
        response = await httpx_client.get(f"v1/prompts/{prompt_name}/versions")
        assert response.status_code == 200, response.text
        assert [version["custom_provider_id"] for version in response.json()["data"]] == [
            provider_id,
            provider_id,
        ]

        for provider_fields in ({"custom_provider_id": None}, {}):
            builtin_body = self._prompt_version_request_body(source_versions[0])
            builtin_body.update(provider_fields)
            response = await httpx_client.post(
                f"v1/prompts/{prompt_name}/versions", json={"version": builtin_body}
            )
            assert response.status_code == 201, response.text
            data = response.json()["data"]
            assert "custom_provider_id" not in data
            async with db() as session:
                stored = await session.get(
                    models.PromptVersion, int(GlobalID.from_id(data["id"]).node_id)
                )
                assert stored is not None
                assert stored.custom_provider_id is None

    @pytest.mark.parametrize("new_prompt", [True, False])
    @pytest.mark.parametrize(
        "provider_id, expected_status",
        [
            ("invalid", 422),
            (str(GlobalID("Prompt", "1")), 422),
            (str(GlobalID("GenerativeModelCustomProvider", "not-an-integer")), 422),
            (str(GlobalID("GenerativeModelCustomProvider", "2147483647")), 404),
        ],
    )
    async def test_invalid_custom_provider_is_atomic(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        new_prompt: bool,
        provider_id: str,
        expected_status: int,
    ) -> None:
        prompt, versions = await self._insert_prompt_versions(db, n=1)
        version_body = self._prompt_version_request_body(versions[0])
        version_body["custom_provider_id"] = provider_id
        tables = (models.Prompt, models.PromptVersion, models.PromptVersionTag)
        async with db() as session:
            before = [
                await session.scalar(select(func.count()).select_from(table)) for table in tables
            ]
        if new_prompt:
            route = "v1/prompts"
            body: dict[str, Any] = {"prompt": {"name": token_hex(16)}, "version": version_body}
        else:
            route = f"v1/prompts/{prompt.name.root}/versions"
            body = {"version": version_body, "tags": [{"name": "production"}]}
        response = await httpx_client.post(route, json=body)
        assert response.status_code == expected_status, response.text
        async with db() as session:
            after = [
                await session.scalar(select(func.count()).select_from(table)) for table in tables
            ]
        assert after == before

    @pytest.mark.parametrize("new_prompt", [True, False])
    async def test_incompatible_custom_provider_is_rejected(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        new_prompt: bool,
    ) -> None:
        prompt, versions = await self._insert_prompt_versions(db, n=1)
        async with db() as session:
            provider = models.GenerativeModelCustomProvider(
                name=token_hex(16),
                provider="anthropic",
                sdk="anthropic",
                config=EncryptionService().encrypt(b"{}"),
            )
            session.add(provider)
            await session.flush()
        provider_id = str(GlobalID("GenerativeModelCustomProvider", str(provider.id)))
        version_body = self._prompt_version_request_body(
            versions[0], custom_provider_id=provider_id
        )
        assert version_body["model_provider"] == ModelProvider.OPENAI.value
        tables = (models.Prompt, models.PromptVersion, models.PromptVersionTag)
        async with db() as session:
            before = [
                await session.scalar(select(func.count()).select_from(table)) for table in tables
            ]
        if new_prompt:
            route = "v1/prompts"
            body: dict[str, Any] = {"prompt": {"name": token_hex(16)}, "version": version_body}
        else:
            route = f"v1/prompts/{prompt.name.root}/versions"
            body = {"version": version_body, "tags": [{"name": "production"}]}
        response = await httpx_client.post(route, json=body)
        assert response.status_code == 422, response.text
        assert "cannot serve model provider OPENAI" in response.text
        async with db() as session:
            after = [
                await session.scalar(select(func.count()).select_from(table)) for table in tables
            ]
        assert after == before

    async def test_create_prompt_rejects_mismatched_provider(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, versions = await self._insert_prompt_versions(db, n=1)
        prompt_name = token_hex(16)
        response = await httpx_client.post(
            "v1/prompts",
            json={
                "prompt": {"name": prompt_name},
                "version": self._prompt_version_request_body(
                    versions[0], model_provider=ModelProvider.ANTHROPIC
                ),
            },
        )
        assert response.status_code == 422, response.text
        assert "does not match" in response.text
        async with db() as session:
            assert (
                await session.scalar(
                    select(models.Prompt.id).filter_by(name=Identifier.model_validate(prompt_name))
                )
                is None
            )

    async def test_rest_rejects_decision_provider_on_chat_prompts(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        """TypeSafe decision models are not chat models; both REST creation
        endpoints must reject them the same way the GraphQL mutations do."""
        version = {
            "description": "probe",
            "model_provider": "TYPESAFE",
            "model_name": "jev-latest",
            "template": {"type": "chat", "messages": [{"role": "user", "content": "hi"}]},
            "template_type": "CHAT",
            "template_format": "MUSTACHE",
            "invocation_parameters": {"type": "openai", "openai": {}},
        }
        name = f"typesafe-{token_hex(4)}"
        response = await httpx_client.post(
            "v1/prompts", json={"prompt": {"name": name}, "version": version}
        )
        assert response.status_code == 422
        assert "TypeSafe" in response.text
        ok = await httpx_client.post(
            "v1/prompts",
            json={
                "prompt": {"name": name},
                "version": {**version, "model_provider": "OPENAI", "model_name": "gpt-6-luna"},
            },
        )
        assert ok.is_success
        response = await httpx_client.post(f"v1/prompts/{name}/versions", json={"version": version})
        assert response.status_code == 422
        assert "TypeSafe" in response.text

    async def test_get_latest_prompt_version(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        prompt_version = prompt_versions[-1]
        prompt_id = str(GlobalID(Prompt.__name__, str(prompt.id)))
        for prompts_identifier in prompt_id, prompt.name.root:
            url = f"v1/prompts/{quote_plus(prompts_identifier)}/latest"
            assert (response := await httpx_client.get(url)).is_success
            assert isinstance((data := response.json()["data"]), dict)
            self._compare_prompt_version(data, prompt_version)

    async def test_get_prompt_version_by_prompt_version_id(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        prompt_version = prompt_versions[1]
        prompt_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_version.id)))
        url = f"v1/prompt_versions/{quote_plus(prompt_version_id)}"
        assert (response := await httpx_client.get(url)).is_success
        assert isinstance((data := response.json()["data"]), dict)
        self._compare_prompt_version(data, prompt_version)

    async def test_get_prompt_version_by_tag_name(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        prompt_version = prompt_versions[1]
        tag_name: Identifier = await self._tag_prompt_version(db, prompt_version)
        prompt_id = str(GlobalID(Prompt.__name__, str(prompt.id)))
        for prompts_identifier in prompt_id, prompt.name.root:
            url = f"v1/prompts/{quote_plus(prompts_identifier)}/tags/{quote_plus(tag_name.root)}"
            assert (response := await httpx_client.get(url)).is_success
            assert isinstance((data := response.json()["data"]), dict)
            self._compare_prompt_version(data, prompt_version)

    async def test_delete_prompt_version_tag(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, prompt_versions = await self._insert_prompt_versions(db)
        prompt_version = prompt_versions[0]
        tag_name: Identifier = await self._tag_prompt_version(db, prompt_version)
        prompt_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_version.id)))
        url = f"v1/prompt_versions/{quote_plus(prompt_version_id)}/tags/{quote_plus(tag_name.root)}"
        assert (await httpx_client.delete(url)).status_code == 204
        assert (await httpx_client.delete(url)).status_code == 404

    async def test_delete_prompt_version_tag_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, prompt_versions = await self._insert_prompt_versions(db)
        prompt_version = prompt_versions[0]
        prompt_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_version.id)))
        url = f"v1/prompt_versions/{quote_plus(prompt_version_id)}/tags/nonexistent-tag"
        assert (await httpx_client.delete(url)).status_code == 404

    async def test_delete_prompt_version_tag_invalid_version_id(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        url = "v1/prompt_versions/invalid-id/tags/some-tag"
        assert (await httpx_client.delete(url)).status_code == 422

    async def test_delete_prompt_version_tag_invalid_tag_name(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, prompt_versions = await self._insert_prompt_versions(db)
        prompt_version = prompt_versions[0]
        prompt_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_version.id)))
        url = (
            f"v1/prompt_versions/{quote_plus(prompt_version_id)}/tags/{quote_plus('invalid tag!')}"
        )
        assert (await httpx_client.delete(url)).status_code == 422

    async def test_delete_prompt_by_name(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        url = f"v1/prompts/{quote_plus(prompt.name.root)}"
        response = await httpx_client.delete(url)
        assert response.status_code == 204
        async with db() as session:
            assert await session.scalar(select(models.Prompt).filter_by(id=prompt.id)) is None

    async def test_delete_prompt_by_id(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        prompt_id = str(GlobalID(Prompt.__name__, str(prompt.id)))
        url = f"v1/prompts/{quote_plus(prompt_id)}"
        response = await httpx_client.delete(url)
        assert response.status_code == 204
        async with db() as session:
            assert await session.scalar(select(models.Prompt).filter_by(id=prompt.id)) is None

    async def test_delete_prompt_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        url = "v1/prompts/nonexistent-prompt-name"
        response = await httpx_client.delete(url)
        assert response.status_code == 404

    @pytest.mark.parametrize("use_global_id", [False, True])
    async def test_clone_prompt_copies_all_versions(
        self,
        use_global_id: bool,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        source_prompt, source_versions = await self._insert_prompt_versions(db)
        async with db() as session:
            role_id = await session.scalar(
                select(models.UserRole.id).where(models.UserRole.name == "MEMBER")
            )
            assert role_id is not None
            user = models.User(
                user_role_id=role_id,
                username="prompt-author",
                email="prompt-author@example.com",
                password_hash=b"hash",
                password_salt=b"salt",
                reset_password=False,
                auth_method="LOCAL",
            )
            custom_provider = models.GenerativeModelCustomProvider(
                name="prompt-provider",
                provider="openai",
                sdk="openai",
                config=EncryptionService().encrypt(b"{}"),
            )
            session.add_all([user, custom_provider])
            await session.flush()
            source_prompt.description = "Source prompt"
            source_prompt.metadata_ = {"team": "support"}
            session.add(source_prompt)
            for version_index, source_version in enumerate(source_versions):
                source_version.description = f"Source version {version_index}"
                source_version.user_id = user.id
                source_version.custom_provider_id = custom_provider.id
                session.add(source_version)
        await self._tag_prompt_version(db, source_versions[0])
        identifier = (
            str(GlobalID(Prompt.__name__, str(source_prompt.id)))
            if use_global_id
            else source_prompt.name.root
        )

        response = await httpx_client.post(
            f"v1/prompts/{quote_plus(identifier)}/clone",
            json={"name": "cloned-prompt"},
        )

        assert response.status_code == 201, response.text
        data = response.json()["data"]
        assert data["name"] == "cloned-prompt"
        assert data["description"] == "Source prompt"
        assert data["metadata"] == {"team": "support"}
        assert data["source_prompt_id"] == str(GlobalID(Prompt.__name__, str(source_prompt.id)))
        cloned_prompt_id = from_global_id_with_expected_type(
            GlobalID.from_id(data["id"]), Prompt.__name__
        )
        async with db() as session:
            cloned_versions = list(
                await session.scalars(
                    select(models.PromptVersion)
                    .filter_by(prompt_id=cloned_prompt_id)
                    .order_by(models.PromptVersion.id)
                )
            )
            cloned_tags = list(
                await session.scalars(
                    select(models.PromptVersionTag).filter_by(prompt_id=cloned_prompt_id)
                )
            )
        assert len(cloned_versions) == len(source_versions)
        for cloned, source in zip(cloned_versions, source_versions):
            self._assert_version_content_matches(cloned, source)
            assert cloned.description == source.description
            assert cloned.user_id == user.id
            assert cloned.custom_provider_id == custom_provider.id
        assert not cloned_tags

    @pytest.mark.parametrize(
        "explicit_fields, expected_description, expected_metadata",
        [
            pytest.param(
                {"description": None, "metadata": None},
                None,
                {},
                id="nulls-clear-source-values",
            ),
            pytest.param(
                {"description": "  Forked for evaluation  ", "metadata": {"team": "evals"}},
                "Forked for evaluation",
                {"team": "evals"},
                id="values-override-source-values",
            ),
        ],
    )
    async def test_clone_prompt_uses_explicit_description_and_metadata(
        self,
        explicit_fields: dict[str, Any],
        expected_description: Optional[str],
        expected_metadata: dict[str, Any],
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        source_prompt, _ = await self._insert_prompt_versions(db)
        source_prompt.description = "Source prompt"
        source_prompt.metadata_ = {"team": "support"}
        async with db() as session:
            session.add(source_prompt)

        response = await httpx_client.post(
            f"v1/prompts/{quote_plus(source_prompt.name.root)}/clone",
            json={"name": "cloned-prompt", **explicit_fields},
        )

        assert response.status_code == 201, response.text
        data = response.json()["data"]
        assert data.get("description") == expected_description
        assert data["metadata"] == expected_metadata

    async def test_clone_prompt_rejects_duplicate_name(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        source_prompt, source_versions = await self._insert_prompt_versions(db)

        response = await httpx_client.post(
            f"v1/prompts/{quote_plus(source_prompt.name.root)}/clone",
            json={"name": source_prompt.name.root},
        )

        assert response.status_code == 409
        assert (
            response.json()["detail"]
            == f"A prompt named '{source_prompt.name.root}' already exists"
        )
        async with db() as session:
            prompt_ids = list(await session.scalars(select(models.Prompt.id)))
            num_versions = len(list(await session.scalars(select(models.PromptVersion.id))))
        assert prompt_ids == [source_prompt.id]
        assert num_versions == len(source_versions)

    async def test_clone_prompt_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        response = await httpx_client.post(
            "v1/prompts/nonexistent-prompt-name/clone",
            json={"name": "cloned-prompt"},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Prompt not found"

    async def test_clone_prompt_rejects_invalid_source_identifier(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        response = await httpx_client.post(
            f"v1/prompts/{quote_plus('invalid prompt!')}/clone",
            json={"name": "cloned-prompt"},
        )

        assert response.status_code == 422
        assert response.json()["detail"] == "Invalid prompt name"

    async def test_clone_prompt_rejects_invalid_name(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        response = await httpx_client.post(
            "v1/prompts/nonexistent-prompt-name/clone",
            json={"name": "invalid prompt!"},
        )

        assert response.status_code == 422

    async def test_delete_prompt_conflict_when_used_by_llm_evaluator(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        async with db() as session:
            session.add(
                models.LLMEvaluator(
                    name=Identifier("correctness-eval"),
                    prompt_id=prompt.id,
                    output_configs=[],
                )
            )
        url = f"v1/prompts/{quote_plus(prompt.name.root)}"
        response = await httpx_client.delete(url)
        assert response.status_code == 409
        assert (
            response.json()["detail"]
            == "Cannot delete prompt because it is used by LLM evaluator 'correctness-eval'"
        )
        async with db() as session:
            assert await session.scalar(select(models.Prompt).filter_by(id=prompt.id)) is not None

    async def test_delete_prompt_conflict_when_used_by_multiple_llm_evaluators(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        async with db() as session:
            session.add_all(
                [
                    models.LLMEvaluator(
                        name=Identifier("zeta-eval"),
                        prompt_id=prompt.id,
                        output_configs=[],
                    ),
                    models.LLMEvaluator(
                        name=Identifier("alpha-eval"),
                        prompt_id=prompt.id,
                        output_configs=[],
                    ),
                ]
            )
        prompt_id = str(GlobalID(Prompt.__name__, str(prompt.id)))
        url = f"v1/prompts/{quote_plus(prompt_id)}"
        response = await httpx_client.delete(url)
        assert response.status_code == 409
        assert (
            response.json()["detail"]
            == "Cannot delete prompt because it is used by LLM evaluators: 'alpha-eval', 'zeta-eval'"
        )
        async with db() as session:
            assert await session.scalar(select(models.Prompt).filter_by(id=prompt.id)) is not None

    async def test_delete_prompt_conflict_on_integrity_error_race(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        from phoenix.server.api.helpers.prompts.delete_helpers import (
            get_prompt_referencing_llm_evaluator_names,
        )

        prompt, _ = await self._insert_prompt_versions(db)
        async with db() as session:
            session.add(
                models.LLMEvaluator(
                    name=Identifier("race-eval"),
                    prompt_id=prompt.id,
                    output_configs=[],
                )
            )

        calls = 0

        async def _simulate_race(*, session: Any, prompt_id: int) -> list[str]:
            nonlocal calls
            calls += 1
            if calls == 1:
                return []
            return await get_prompt_referencing_llm_evaluator_names(
                session=session, prompt_id=prompt_id
            )

        monkeypatch.setattr(
            "phoenix.server.api.routers.v1.prompts.get_prompt_referencing_llm_evaluator_names",
            _simulate_race,
        )
        response = await httpx_client.delete(f"v1/prompts/{quote_plus(prompt.name.root)}")
        assert response.status_code == 409
        assert (
            response.json()["detail"]
            == "Cannot delete prompt because it is used by LLM evaluator 'race-eval'"
        )
        assert calls == 2

    async def test_patch_prompt_by_name(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        url = f"v1/prompts/{quote_plus(prompt.name.root)}"

        response = await httpx_client.patch(
            url,
            json={
                "description": "  Updated prompt  ",
                "metadata": {"team": "ml-ops", "workflow": "prompt-eval"},
            },
        )

        assert response.is_success
        data = response.json()["data"]
        assert (
            from_global_id_with_expected_type(GlobalID.from_id(data.pop("id")), Prompt.__name__)
            == prompt.id
        )
        assert data.pop("name") == prompt.name.root
        assert data.pop("description") == "Updated prompt"
        assert data.pop("metadata") == {"team": "ml-ops", "workflow": "prompt-eval"}
        assert not data
        async with db() as session:
            updated_prompt = await session.scalar(select(models.Prompt).filter_by(id=prompt.id))
            assert updated_prompt is not None
            assert updated_prompt.description == "Updated prompt"
            assert updated_prompt.metadata_ == {"team": "ml-ops", "workflow": "prompt-eval"}

    async def test_patch_prompt_by_id_can_clear_fields(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        prompt_id = str(GlobalID(Prompt.__name__, str(prompt.id)))
        url = f"v1/prompts/{quote_plus(prompt_id)}"

        response = await httpx_client.patch(url, json={"description": None, "metadata": {}})

        assert response.is_success
        data = response.json()["data"]
        assert "description" not in data
        assert data["metadata"] == {}
        async with db() as session:
            updated_prompt = await session.scalar(select(models.Prompt).filter_by(id=prompt.id))
            assert updated_prompt is not None
            assert updated_prompt.description is None
            assert updated_prompt.metadata_ == {}

    async def test_patch_prompt_rejects_null_metadata(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        url = f"v1/prompts/{quote_plus(prompt.name.root)}"

        assert (await httpx_client.patch(url, json={"metadata": {"team": "ml-ops"}})).is_success

        response = await httpx_client.patch(url, json={"metadata": None})

        assert response.status_code == 422
        async with db() as session:
            unchanged_prompt = await session.scalar(select(models.Prompt).filter_by(id=prompt.id))
            assert unchanged_prompt is not None
            assert unchanged_prompt.metadata_ == {"team": "ml-ops"}

    async def test_patch_prompt_omitted_fields_are_unchanged(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        url = f"v1/prompts/{quote_plus(prompt.name.root)}"

        assert (await httpx_client.patch(url, json={"metadata": {"team": "ml-ops"}})).is_success

        response = await httpx_client.patch(url, json={"description": "only description"})

        assert response.is_success
        async with db() as session:
            updated_prompt = await session.scalar(select(models.Prompt).filter_by(id=prompt.id))
            assert updated_prompt is not None
            assert updated_prompt.description == "only description"
            assert updated_prompt.metadata_ == {"team": "ml-ops"}

    async def test_patch_prompt_rejects_empty_body(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        url = f"v1/prompts/{quote_plus(prompt.name.root)}"

        response = await httpx_client.patch(url, json={})

        assert response.status_code == 422

    async def test_patch_prompt_not_found(
        self,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        url = "v1/prompts/nonexistent-prompt-name"

        response = await httpx_client.patch(url, json={"description": "new"})

        assert response.status_code == 404

    async def test_patch_prompt_requires_body(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, _ = await self._insert_prompt_versions(db)
        url = f"v1/prompts/{quote_plus(prompt.name.root)}"

        response = await httpx_client.patch(url)

        assert response.status_code == 422

    async def test_create_prompt_version_by_name(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        request_body = {
            "version": self._prompt_version_request_body(
                prompt_versions[0],
                description="Created by REST",
            )
        }
        url = f"v1/prompts/{quote_plus(prompt.name.root)}/versions"
        response = await httpx_client.post(url, json=request_body)

        assert response.status_code == 201, response.text
        assert isinstance((data := response.json()["data"]), dict)
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(data["id"]), PromptVersion.__name__
        )
        async with db() as session:
            created_version = await session.get(models.PromptVersion, id_)
        assert created_version is not None
        assert created_version.prompt_id == prompt.id
        assert created_version.description == "Created by REST"
        self._assert_version_content_matches(created_version, prompt_versions[0])
        self._compare_prompt_version(data, created_version)

    async def test_create_prompt_version_by_id(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        prompt_id = str(GlobalID(Prompt.__name__, str(prompt.id)))
        request_body = {
            "version": self._prompt_version_request_body(
                prompt_versions[1],
                description="Created by prompt ID",
            )
        }
        url = f"v1/prompts/{quote_plus(prompt_id)}/versions"
        response = await httpx_client.post(url, json=request_body)

        assert response.status_code == 201, response.text
        assert isinstance((data := response.json()["data"]), dict)
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(data["id"]), PromptVersion.__name__
        )
        async with db() as session:
            created_version = await session.get(models.PromptVersion, id_)
        assert created_version is not None
        assert created_version.prompt_id == prompt.id
        assert created_version.description == "Created by prompt ID"
        self._assert_version_content_matches(created_version, prompt_versions[1])
        self._compare_prompt_version(data, created_version)

    async def test_create_prompt_version_with_tags(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        tag_name = Identifier.model_validate("production")
        await self._tag_prompt_version(db, prompt_versions[0], tag_name)
        request_body = {
            "version": self._prompt_version_request_body(
                prompt_versions[1],
                description="Created with tags",
            ),
            "tags": [
                {
                    "name": tag_name.root,
                    "description": "Current production prompt",
                }
            ],
        }
        url = f"v1/prompts/{quote_plus(prompt.name.root)}/versions"
        response = await httpx_client.post(url, json=request_body)

        assert response.status_code == 201, response.text
        assert isinstance((data := response.json()["data"]), dict)
        created_id = from_global_id_with_expected_type(
            GlobalID.from_id(data["id"]), PromptVersion.__name__
        )
        async with db() as session:
            tag = await session.scalar(
                select(models.PromptVersionTag).where(
                    models.PromptVersionTag.prompt_id == prompt.id,
                    models.PromptVersionTag.name == tag_name,
                )
            )
        assert tag is not None
        assert tag.prompt_version_id == created_id
        assert tag.description == "Current production prompt"

    async def test_create_prompt_version_moves_tag_without_clearing_description(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        tag_name = Identifier.model_validate("production")
        async with db() as session:
            session.add(
                models.PromptVersionTag(
                    name=tag_name,
                    description="Serves prod traffic",
                    prompt_id=prompt.id,
                    prompt_version_id=prompt_versions[0].id,
                )
            )
        request_body = {
            "version": self._prompt_version_request_body(prompt_versions[1]),
            "tags": [{"name": tag_name.root}],
        }
        url = f"v1/prompts/{quote_plus(prompt.name.root)}/versions"
        response = await httpx_client.post(url, json=request_body)

        assert response.status_code == 201, response.text
        created_id = from_global_id_with_expected_type(
            GlobalID.from_id(response.json()["data"]["id"]), PromptVersion.__name__
        )
        async with db() as session:
            tag = await session.scalar(
                select(models.PromptVersionTag).where(
                    models.PromptVersionTag.prompt_id == prompt.id,
                    models.PromptVersionTag.name == tag_name,
                )
            )
        assert tag is not None
        assert tag.prompt_version_id == created_id
        assert tag.description == "Serves prod traffic"

    async def test_create_prompt_version_tag_without_description_preserves_existing(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        tag_name = Identifier.model_validate("production")
        await self._tag_prompt_version_with_description(
            db, prompt, prompt_versions[0], tag_name, "Serves prod traffic"
        )
        target_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_versions[1].id)))
        url = f"v1/prompt_versions/{quote_plus(target_version_id)}/tags"

        response = await httpx_client.post(url, json={"name": tag_name.root})

        assert response.status_code == 204, response.text
        async with db() as session:
            tag = await session.scalar(
                select(models.PromptVersionTag).where(
                    models.PromptVersionTag.prompt_id == prompt.id,
                    models.PromptVersionTag.name == tag_name,
                )
            )
        assert tag is not None
        assert tag.prompt_version_id == prompt_versions[1].id
        assert tag.description == "Serves prod traffic"

    async def test_create_prompt_version_tag_with_null_description_clears_existing(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        tag_name = Identifier.model_validate("production")
        await self._tag_prompt_version_with_description(
            db, prompt, prompt_versions[0], tag_name, "Serves prod traffic"
        )
        target_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_versions[1].id)))
        url = f"v1/prompt_versions/{quote_plus(target_version_id)}/tags"

        response = await httpx_client.post(url, json={"name": tag_name.root, "description": None})

        assert response.status_code == 204, response.text
        async with db() as session:
            tag = await session.scalar(
                select(models.PromptVersionTag).where(
                    models.PromptVersionTag.prompt_id == prompt.id,
                    models.PromptVersionTag.name == tag_name,
                )
            )
        assert tag is not None
        assert tag.prompt_version_id == prompt_versions[1].id
        assert tag.description is None

    async def test_create_prompt_version_tag_with_description_updates_existing(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        tag_name = Identifier.model_validate("production")
        await self._tag_prompt_version_with_description(
            db, prompt, prompt_versions[0], tag_name, "Serves prod traffic"
        )
        target_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_versions[1].id)))
        url = f"v1/prompt_versions/{quote_plus(target_version_id)}/tags"

        response = await httpx_client.post(
            url, json={"name": tag_name.root, "description": "Now on v2"}
        )

        assert response.status_code == 204, response.text
        async with db() as session:
            tag = await session.scalar(
                select(models.PromptVersionTag).where(
                    models.PromptVersionTag.prompt_id == prompt.id,
                    models.PromptVersionTag.name == tag_name,
                )
            )
        assert tag is not None
        assert tag.prompt_version_id == prompt_versions[1].id
        assert tag.description == "Now on v2"

    async def test_create_prompt_version_tag_without_description_on_new_tag(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        tag_name = Identifier.model_validate("staging")
        target_version_id = str(GlobalID(PromptVersion.__name__, str(prompt_versions[0].id)))
        url = f"v1/prompt_versions/{quote_plus(target_version_id)}/tags"

        response = await httpx_client.post(url, json={"name": tag_name.root})

        assert response.status_code == 204, response.text
        async with db() as session:
            tag = await session.scalar(
                select(models.PromptVersionTag).where(
                    models.PromptVersionTag.prompt_id == prompt.id,
                    models.PromptVersionTag.name == tag_name,
                )
            )
        assert tag is not None
        assert tag.prompt_version_id == prompt_versions[0].id
        assert tag.description is None

    async def test_create_prompt_version_rejects_mismatched_provider(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        request_body = {
            "version": self._prompt_version_request_body(
                prompt_versions[0],
                model_provider=ModelProvider.ANTHROPIC,
            )
        }
        url = f"v1/prompts/{quote_plus(prompt.name.root)}/versions"
        response = await httpx_client.post(url, json=request_body)
        assert response.status_code == 422, response.text
        assert "does not match" in response.text

    async def test_create_prompt_version_missing_prompt(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, prompt_versions = await self._insert_prompt_versions(db)
        request_body = {"version": self._prompt_version_request_body(prompt_versions[0])}
        response = await httpx_client.post(
            "v1/prompts/nonexistent-prompt-name/versions",
            json=request_body,
        )
        assert response.status_code == 404, response.text

    async def test_create_prompt_version_rejects_invalid_prompt_identifier(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        _, prompt_versions = await self._insert_prompt_versions(db)
        request_body = {"version": self._prompt_version_request_body(prompt_versions[0])}
        url = f"v1/prompts/{quote_plus('invalid prompt!')}/versions"
        response = await httpx_client.post(url, json=request_body)
        assert response.status_code == 422

    async def test_create_prompt_version_rejects_non_chat_template(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        request_body = {
            "version": self._prompt_version_request_body(
                prompt_versions[0],
                template=PromptStringTemplate(type="string", template="hi"),
                template_type=PromptTemplateType.STRING,
            )
        }
        url = f"v1/prompts/{quote_plus(prompt.name.root)}/versions"
        response = await httpx_client.post(url, json=request_body)
        assert response.status_code == 422

    async def test_create_prompt_version_rejects_invalid_tag_name(
        self,
        httpx_client: httpx2.AsyncClient,
        db: DbSessionFactory,
    ) -> None:
        prompt, prompt_versions = await self._insert_prompt_versions(db)
        request_body = {
            "version": self._prompt_version_request_body(prompt_versions[0]),
            "tags": [{"name": "invalid tag!"}],
        }
        url = f"v1/prompts/{quote_plus(prompt.name.root)}/versions"
        response = await httpx_client.post(url, json=request_body)
        assert response.status_code == 422

    @pytest.mark.parametrize(
        "name",
        [
            "a b c",
            "αβγ",
            *(p for p in string.punctuation if p not in (".", "/")),
            *(f"x{p}y" for p in string.punctuation if p not in ("_", "-", ".", "/")),
        ],
    )
    async def test_invalid_identifier(
        self,
        name: str,
        httpx_client: httpx2.AsyncClient,
    ) -> None:
        url = f"v1/prompts/{quote_plus(name)}/tags/production"
        assert (await httpx_client.get(url)).status_code == 422
        url = f"v1/prompts/abc/tags/{quote_plus(name)}"
        assert (await httpx_client.get(url)).status_code == 422

    @staticmethod
    def _compare_prompt_version(
        data: dict[str, Any],
        prompt_version: models.PromptVersion,
    ) -> None:
        data = data.copy()
        id_ = from_global_id_with_expected_type(
            GlobalID.from_id(data.pop("id")), PromptVersion.__name__
        )
        assert id_ == prompt_version.id
        assert data.pop("created_at") == prompt_version.created_at.isoformat()
        assert data.pop("prompt_id") == str(
            GlobalID(Prompt.__name__, str(prompt_version.prompt_id))
        )
        assert isinstance(data.pop("prompt_name"), str)
        assert data.pop("version_number") >= 1
        assert isinstance(data.pop("tag_names"), list)
        assert data.pop("description") == (prompt_version.description or "")
        assert not DeepDiff(
            data.pop("invocation_parameters"),
            prompt_version.invocation_parameters.model_dump(),
        )
        assert data.pop("model_name") == prompt_version.model_name
        assert data.pop("model_provider") == prompt_version.model_provider.value
        assert data.pop("metadata") == prompt_version.metadata_
        if prompt_version.response_format:
            assert not DeepDiff(
                data.pop("response_format"),
                prompt_version.response_format.model_dump(),
            )
        assert data.pop("template") == prompt_version.template.model_dump()
        assert data.pop("template_format") == prompt_version.template_format
        assert data.pop("template_type") == prompt_version.template_type
        if prompt_version.tools:
            assert not DeepDiff(
                data.pop("tools"),
                prompt_version.tools.model_dump(),
            )
        assert not data

    @staticmethod
    def _assert_version_content_matches(
        created: models.PromptVersion,
        source: models.PromptVersion,
    ) -> None:
        assert created.model_provider == source.model_provider
        assert created.model_name == source.model_name
        assert created.template == source.template
        assert created.template_type == source.template_type
        assert created.template_format == source.template_format
        assert created.invocation_parameters == source.invocation_parameters
        assert created.tools == source.tools
        assert created.response_format == source.response_format
        assert created.metadata_ == source.metadata_

    @staticmethod
    def _prompt_version_request_body(
        prompt_version: models.PromptVersion,
        **overrides: Any,
    ) -> dict[str, Any]:
        data = dict(
            description=prompt_version.description,
            model_provider=prompt_version.model_provider,
            model_name=prompt_version.model_name,
            template=prompt_version.template,
            template_type=prompt_version.template_type,
            template_format=prompt_version.template_format,
            invocation_parameters=prompt_version.invocation_parameters,
            tools=prompt_version.tools,
            response_format=prompt_version.response_format,
            metadata=prompt_version.metadata_,
        )
        data.update(overrides)
        return PromptVersionData(**data).model_dump(
            mode="json",
            by_alias=True,
            exclude_defaults=True,
            exclude_none=True,
        )

    @staticmethod
    async def _tag_prompt_version(
        db: DbSessionFactory,
        prompt_version: models.PromptVersion,
        tag_name: Optional[Identifier] = None,
    ) -> Identifier:
        tag_name = tag_name or Identifier.model_validate(token_hex(16))
        assert tag_name
        async with db() as session:
            prompt_version_tag = models.PromptVersionTag(
                prompt_id=prompt_version.prompt_id,
                prompt_version_id=prompt_version.id,
                name=tag_name,
            )
            session.add(prompt_version_tag)
        return tag_name

    @staticmethod
    async def _tag_prompt_version_with_description(
        db: DbSessionFactory,
        prompt: models.Prompt,
        prompt_version: models.PromptVersion,
        tag_name: Identifier,
        description: Optional[str],
    ) -> None:
        async with db() as session:
            session.add(
                models.PromptVersionTag(
                    name=tag_name,
                    description=description,
                    prompt_id=prompt.id,
                    prompt_version_id=prompt_version.id,
                )
            )

    @staticmethod
    async def _insert_prompt_versions(
        db: DbSessionFactory,
        prompt_name: Optional[Identifier] = None,
        n: int = 3,
    ) -> tuple[models.Prompt, list[models.PromptVersion]]:
        prompt_name = prompt_name or Identifier.model_validate(token_hex(16))
        assert prompt_name
        prompt_versions = []
        async with db() as session:
            prompt = models.Prompt(name=prompt_name)
            session.add(prompt)
            await session.flush()
            for version_index in range(n):
                template = PromptChatTemplate(
                    type="chat",
                    messages=[
                        PromptMessage(
                            role="user",
                            content=[
                                TextContentPart(
                                    type="text",
                                    text="hi",
                                ),
                                ToolCallContentPart(
                                    type="tool_call",
                                    tool_call_id="1234",
                                    tool_call=ToolCallFunction(
                                        type="function",
                                        name=token_hex(16),
                                        arguments=token_hex(16),
                                    ),
                                ),
                                ToolResultContentPart(
                                    type="tool_result",
                                    tool_call_id="1234",
                                    tool_result={"foo": "bar"},
                                ),
                            ],
                        )
                    ],
                )
                prompt_versions.append(
                    models.PromptVersion(
                        prompt_id=prompt.id,
                        template_type=PromptTemplateType.CHAT,
                        template_format=PromptTemplateFormat.MUSTACHE,
                        template=template,
                        invocation_parameters=PromptOpenAIInvocationParameters(
                            type="openai",
                            openai=PromptOpenAIInvocationParametersContent(
                                temperature=fake.pyfloat(min_value=0, max_value=1),
                                max_tokens=fake.pyint(min_value=1, max_value=1000),
                                top_p=fake.pyfloat(min_value=0, max_value=1),
                                frequency_penalty=fake.pyfloat(min_value=0, max_value=1),
                                presence_penalty=fake.pyfloat(min_value=0, max_value=1),
                            ),
                        ),
                        model_provider=ModelProvider.OPENAI,
                        model_name=token_hex(16),
                        metadata_={
                            "agent": "support",
                            "version": version_index,
                        },
                        tools=PromptTools(
                            type="tools",
                            tools=[
                                PromptToolFunction.model_validate(
                                    pydantic_function_tool(
                                        _GetWeather, name=token_hex(8), description=token_hex(8)
                                    )
                                )
                            ],
                        ),
                        response_format=PromptResponseFormatJSONSchema(
                            type="json_schema",
                            json_schema=PromptResponseFormatJSONSchemaDefinition(
                                name=token_hex(8),
                                schema=to_strict_json_schema(
                                    create_model("Response", ui=(_UI, ...))
                                ),
                            ),
                        ),
                    )
                )
            session.add_all(prompt_versions)
        return prompt, prompt_versions


class _GetWeather(BaseModel):
    city: str
    country: str


class _UIType(str, Enum):
    div = "div"
    button = "button"
    header = "header"
    section = "section"
    field = "field"
    form = "form"


class _Attribute(BaseModel):
    name: str
    value: str


class _UI(BaseModel):
    type: _UIType
    label: str
    children: list[_UI]
    attributes: list[_Attribute]


_UI.model_rebuild()


class TestPromptRestContract:
    """Prompts follow the same REST contract as decisions: 201 with Location for every
    create, versions that name their prompt, number, and tags, tag writes that return the
    tag, and rule errors that name the field."""

    @staticmethod
    def _version() -> dict[str, Any]:
        return {
            "model_provider": "OPENAI",
            "model_name": "gpt-4o",
            "template": {"type": "chat", "messages": [{"role": "user", "content": "{{q}}"}]},
            "template_type": "CHAT",
            "template_format": "MUSTACHE",
            "invocation_parameters": {"type": "openai", "openai": {}},
        }

    async def test_create_numbers_versions_and_sets_location(
        self, httpx_client: httpx2.AsyncClient
    ) -> None:
        body = {"prompt": {"name": "qa"}, "version": self._version()}
        response = await httpx_client.post("v1/prompts", json=body)
        assert response.status_code == 201, response.text
        first = response.json()["data"]
        assert response.headers["location"] == f"/v1/prompt_versions/{first['id']}"
        assert (first["prompt_name"], first["version_number"], first["tag_names"]) == ("qa", 1, [])
        # The same name appends; version_number tells the caller the prompt already existed.
        response = await httpx_client.post("v1/prompts", json=body)
        assert response.status_code == 201
        second = response.json()["data"]
        assert (second["prompt_id"], second["version_number"]) == (first["prompt_id"], 2)
        response = await httpx_client.post(
            "v1/prompts/qa/versions", json={"version": self._version(), "tags": [{"name": "prod"}]}
        )
        assert response.status_code == 201
        third = response.json()["data"]
        assert response.headers["location"] == f"/v1/prompt_versions/{third['id']}"
        assert (third["version_number"], third["tag_names"]) == (3, ["prod"])
        listed = (await httpx_client.get("v1/prompts/qa/versions")).json()["data"]
        assert [v["version_number"] for v in listed] == [3, 2, 1]

    async def test_tag_writes_return_the_tag(self, httpx_client: httpx2.AsyncClient) -> None:
        body = {"prompt": {"name": "qa"}, "version": self._version()}
        first = (await httpx_client.post("v1/prompts", json=body)).json()["data"]
        second = (await httpx_client.post("v1/prompts", json=body)).json()["data"]
        response = await httpx_client.post(
            f"v1/prompt_versions/{first['id']}/tags", json={"name": "prod", "description": "live"}
        )
        assert response.status_code == 201, response.text
        created = response.json()["data"]
        assert (created["name"], created["description"]) == ("prod", "live")
        assert created["prompt_version_id"] == first["id"]
        assert response.headers["location"] == f"/v1/prompts/{first['prompt_id']}/tags/prod"
        response = await httpx_client.post(
            f"v1/prompt_versions/{second['id']}/tags", json={"name": "prod"}
        )
        assert response.status_code == 200, response.text
        moved = response.json()["data"]
        assert moved["id"] == created["id"]
        assert moved["prompt_version_id"] == second["id"]
        tags = (await httpx_client.get(f"v1/prompt_versions/{second['id']}/tags")).json()["data"]
        assert [(t["name"], t["prompt_version_id"]) for t in tags] == [("prod", second["id"])]

    async def test_errors_are_problem_details_naming_the_field(
        self, httpx_client: httpx2.AsyncClient
    ) -> None:
        version = self._version()
        version["invocation_parameters"] = {"type": "anthropic", "anthropic": {"max_tokens": 1}}
        response = await httpx_client.post(
            "v1/prompts", json={"prompt": {"name": "qa"}, "version": version}
        )
        assert response.status_code == 422, response.text
        assert response.headers["content-type"].startswith("application/problem+json")
        problem = response.json()
        assert problem["code"] == "invalid_argument"
        assert [e["field"] for e in problem["errors"]] == ["body.version.invocation_parameters"]
        response = await httpx_client.get("v1/prompts/missing/latest")
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"
