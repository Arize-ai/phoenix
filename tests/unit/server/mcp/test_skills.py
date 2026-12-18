"""Tests for the skills the MCP server serves.

Which skills a consumer sees is decided by the roots its server is built with:
the mount receives the MCP root alone; the in-process agent receives the public
skills that target PXI, then its own.
"""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastmcp import Client, FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.skills import SkillsClientExtension
from mcp.shared.exceptions import MCPError
from mcp_types import TextResourceContents

from phoenix.server.mcp.skills import (
    MCP_SKILLS_ROOT,
    PXI_PUBLIC_SKILLS_ROOT,
    PXI_SKILLS_ROOT,
    PXI_SKILLS_ROOTS,
    Skill,
    load_external_skills,
    load_skills,
    merge_skills,
)
from phoenix.server.mcp_server import build_phoenix_mcp_server
from phoenix.server.monty_runtime import MontyRuntime
from phoenix.server.types import DbSessionFactory

_GRAPHQL_SKILL_DIR = PXI_SKILLS_ROOT / "phoenix-graphql"


def _unused_db() -> DbSessionFactory:
    def _never(*_: object, **__: object) -> Any:
        raise AssertionError("this test must not open a database session")

    return DbSessionFactory(db=_never, dialect="sqlite")


def _server(*roots: Path, **kwargs: Any) -> FastMCP:
    mcp, _ = build_phoenix_mcp_server(
        FastAPI(), code_mode=False, read_only=True, db=_unused_db(), skills_roots=roots, **kwargs
    )
    return mcp


async def _text(client: Client[Any], tool: str, **arguments: Any) -> str:
    result = await client.call_tool(tool, arguments)
    return "".join(getattr(block, "text", "") for block in result.content)


class TestAdvertisedInstructions:
    async def test_lists_every_skill_with_its_trigger_guidance(self) -> None:
        async with Client(_server(*PXI_SKILLS_ROOTS)) as client:
            instructions = client.instructions or ""

        assert "<available_skills>" in instructions
        for skill in load_skills(PXI_SKILLS_ROOTS):
            assert f"<name>{skill.name}</name>" in instructions
            assert f"<description>{skill.description}</description>" in instructions
        assert "`load_skill`" in instructions
        assert "`load_skill_reference`" in instructions

    async def test_no_roots_means_no_skills(self) -> None:
        mcp, _ = build_phoenix_mcp_server(
            FastAPI(), code_mode=False, read_only=True, db=_unused_db()
        )
        async with Client(mcp) as client:
            assert client.instructions is None
            names = {tool.name for tool in await client.list_tools()}
            assert names.isdisjoint({"load_skill", "load_skill_reference"})


class TestTools:
    async def test_load_skill_returns_the_file_verbatim(self) -> None:
        async with Client(_server(PXI_SKILLS_ROOT)) as client:
            loaded = await _text(client, "load_skill", skill_name="phoenix-graphql")

        assert loaded == (_GRAPHQL_SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")

    def test_skill_files_link_to_their_references(self) -> None:
        for skill in load_skills(PXI_SKILLS_ROOTS):
            for reference in skill.references:
                assert f"]({reference.name})" in skill.text

    async def test_load_skill_reference_returns_the_file(self) -> None:
        async with Client(_server(PXI_SKILLS_ROOT)) as client:
            content = await _text(
                client,
                "load_skill_reference",
                skill_name="phoenix-graphql",
                reference_name="references/datasets.md",
            )

        expected = (_GRAPHQL_SKILL_DIR / "references" / "datasets.md").read_text(encoding="utf-8")
        assert content == expected

    async def test_unknown_names_are_errors_that_say_what_exists(self) -> None:
        async with Client(_server(PXI_SKILLS_ROOT)) as client:
            with pytest.raises(ToolError, match="phoenix-graphql"):
                await client.call_tool("load_skill", {"skill_name": "nope"})
            with pytest.raises(ToolError, match="references/datasets.md"):
                await client.call_tool(
                    "load_skill_reference",
                    {"skill_name": "phoenix-graphql", "reference_name": "nope"},
                )

    async def test_the_parameter_schemas_enumerate_the_catalog(self) -> None:
        async with Client(_server(*PXI_SKILLS_ROOTS)) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}

        skills = load_skills(PXI_SKILLS_ROOTS)
        skill_names = [skill.name for skill in skills]
        load_params = tools["load_skill"].input_schema["properties"]
        read_params = tools["load_skill_reference"].input_schema["properties"]
        assert load_params["skill_name"]["enum"] == skill_names
        assert read_params["skill_name"]["enum"] == skill_names
        assert read_params["reference_name"]["enum"] == sorted(
            {r.name for skill in skills for r in skill.references}
        )
        assert "references/datasets.md" in read_params["reference_name"]["enum"]
        for tool in ("load_skill", "load_skill_reference"):
            assert tools[tool].annotations is not None
            assert tools[tool].annotations.read_only_hint is True

    async def test_a_catalog_without_references_leaves_the_reference_name_open(
        self, tmp_path: Path
    ) -> None:
        _write_skill(tmp_path / "a-skill")
        async with Client(_server(tmp_path)) as client:
            tools = {tool.name: tool for tool in await client.list_tools()}

        read_params = tools["load_skill_reference"].input_schema["properties"]
        assert read_params["skill_name"]["enum"] == ["a-skill"]
        assert "enum" not in read_params["reference_name"]

    async def test_the_skill_tools_stay_direct_under_code_mode(self) -> None:
        """Code mode folds the catalog behind ``execute``; the skill tools are
        the exception, and in exchange leave the catalog ``execute`` reaches."""
        runtime = MontyRuntime()
        try:
            mcp, _ = build_phoenix_mcp_server(
                FastAPI(),
                monty_runtime=runtime,
                code_mode=True,
                read_only=True,
                db=_unused_db(),
                skills_roots=PXI_SKILLS_ROOTS,
            )
            async with Client(mcp) as client:
                tools = {tool.name: tool for tool in await client.list_tools()}
                catalog = await _text(client, "list_tools")
                loaded = await _text(client, "load_skill", skill_name="datasets")
        finally:
            await runtime.aclose()

        names = set(tools)
        assert {"execute", "search", "load_skill", "load_skill_reference"} <= names
        assert "load_skill" not in catalog
        assert "load_skill_reference" not in catalog
        assert loaded.startswith("---\nname: datasets")
        execute = tools["execute"].description or ""
        for direct in names - {"execute"}:
            assert f"`{direct}`" in execute, direct

    async def test_execute_names_no_skill_tools_when_there_are_none(self) -> None:
        runtime = MontyRuntime()
        try:
            mcp, _ = build_phoenix_mcp_server(
                FastAPI(), monty_runtime=runtime, code_mode=True, read_only=True, db=_unused_db()
            )
            async with Client(mcp) as client:
                tools = {tool.name: tool for tool in await client.list_tools()}
        finally:
            await runtime.aclose()

        execute = tools["execute"].description or ""
        assert "`list_tools`" in execute
        assert "load_skill" not in execute


class TestLoadSkills:
    def test_pxi_skills_are_the_public_ones_then_its_own(self) -> None:
        names = [skill.name for skill in load_skills(PXI_SKILLS_ROOTS)]
        public = [skill.name for skill in load_skills((PXI_PUBLIC_SKILLS_ROOT,))]
        pxi = [skill.name for skill in load_skills((PXI_SKILLS_ROOT,))]

        assert names == public + pxi
        assert public == sorted(public)
        assert pxi == sorted(pxi)
        assert {"phoenix-graphql", "datasets"} <= set(pxi)
        assert not set(public) & set(pxi)

    def test_references_are_named_by_their_path_from_the_skill_root(self, tmp_path: Path) -> None:
        _write_skill(tmp_path / "a-skill")
        (tmp_path / "a-skill" / "references" / "nested").mkdir(parents=True)
        (tmp_path / "a-skill" / "references" / "top.md").write_text("top")
        (tmp_path / "a-skill" / "references" / "nested" / "deep.md").write_text("deep")
        (tmp_path / "a-skill" / "scripts").mkdir()
        (tmp_path / "a-skill" / "scripts" / "run.py").write_text("print()")

        skill = Skill.from_directory(tmp_path / "a-skill")

        assert [reference.name for reference in skill.references] == [
            "references/nested/deep.md",
            "references/top.md",
        ]
        assert skill.get_reference("references/nested/deep.md") is not None
        assert skill.get_reference("references/nested/deep.md").read() == "deep"  # type: ignore[union-attr]

    def test_a_directory_without_a_skill_file_is_not_a_skill(self, tmp_path: Path) -> None:
        _write_skill(tmp_path / "a-skill")
        (tmp_path / "notes").mkdir()
        (tmp_path / "README.md").write_text("about these skills")

        assert [skill.name for skill in load_skills((tmp_path,))] == ["a-skill"]

    def test_a_root_with_no_skills_yields_none(self, tmp_path: Path) -> None:
        (tmp_path / "notes").mkdir()

        assert load_skills((tmp_path,)) == ()

    def test_a_missing_root_is_refused(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="is not a directory"):
            load_skills((tmp_path / "nope",))

    def test_a_name_defined_in_two_roots_is_refused(self, tmp_path: Path) -> None:
        _write_skill(tmp_path / "one" / "a-skill")
        _write_skill(tmp_path / "two" / "a-skill")

        with pytest.raises(ValueError, match="'a-skill' is defined in both"):
            load_skills((tmp_path / "one", tmp_path / "two"))

    @pytest.mark.parametrize(
        "text, message",
        [
            pytest.param("# no frontmatter\n", "must open with", id="no-frontmatter"),
            pytest.param("---\nname: a-skill\n", "never closed", id="unclosed-fence"),
            pytest.param("---\n- a list\n---\n", "must be a mapping", id="not-a-mapping"),
            pytest.param(
                "---\nname: other\ndescription: d\n---\n",
                "does not match its directory",
                id="name-mismatch",
            ),
            pytest.param("---\nname: a-skill\n---\n", "non-empty 'description'", id="no-desc"),
        ],
    )
    def test_malformed_frontmatter_is_refused(
        self, tmp_path: Path, text: str, message: str
    ) -> None:
        directory = tmp_path / "a-skill"
        directory.mkdir()
        (directory / "SKILL.md").write_text(text)

        with pytest.raises(ValueError, match=message):
            Skill.from_directory(directory)

    def test_summary_is_the_description_when_it_fits(self, tmp_path: Path) -> None:
        directory = tmp_path / "a-skill"
        directory.mkdir()
        (directory / "SKILL.md").write_text(
            "---\nname: a-skill\ndescription: Short enough to stand as its own summary.\n---\n"
        )

        skill = Skill.from_directory(directory)

        assert skill.summary == "Short enough to stand as its own summary."

    def test_summary_truncates_a_long_description_at_a_word(self, tmp_path: Path) -> None:
        directory = tmp_path / "a-skill"
        directory.mkdir()
        description = " ".join(f"word{i}," for i in range(40))
        (directory / "SKILL.md").write_text(
            f"---\nname: a-skill\ndescription: {description}\n---\n"
        )

        skill = Skill.from_directory(directory)

        assert len(skill.summary) <= 140
        assert skill.summary.endswith("…")
        assert not skill.summary.endswith(",…")
        assert skill.summary[:-1] in description
        assert skill.description == description

    def test_summary_is_the_first_sentence_when_it_fits(self, tmp_path: Path) -> None:
        directory = tmp_path / "a-skill"
        directory.mkdir()
        (directory / "SKILL.md").write_text(
            "---\nname: a-skill\ndescription: Score traces with evaluators. Use for "
            '"is my agent any good", or code that calls run_evals.\nsummary: ignored\n---\n'
        )

        assert Skill.from_directory(directory).summary == "Score traces with evaluators."

    def test_a_cut_summary_does_not_end_inside_parentheses(self, tmp_path: Path) -> None:
        directory = tmp_path / "a-skill"
        directory.mkdir()
        words = " ".join(["word"] * 24)
        (directory / "SKILL.md").write_text(
            f"---\nname: a-skill\ndescription: {words} notes (open coding and more words), then\n---\n"
        )

        summary = Skill.from_directory(directory).summary

        assert summary.endswith("notes…")

    def test_a_folded_description_collapses_to_one_line(self, tmp_path: Path) -> None:
        directory = tmp_path / "a-skill"
        directory.mkdir()
        (directory / "SKILL.md").write_text(
            "---\nname: a-skill\ndescription: >\n  first line\n  second line\n---\n\nbody\n"
        )

        skill = Skill.from_directory(directory)

        assert skill.description == "first line second line"


def _write_skill(directory: Path, *, name: str | None = None, description: str = "d") -> None:
    directory.mkdir(parents=True)
    (directory / "SKILL.md").write_text(
        f"---\nname: {name or directory.name}\ndescription: {description}\n---\n\nbody\n"
    )


async def test_external_skills_reach_instructions_and_tools(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ["first-skill", "second-skill"]:
        _write_skill(tmp_path / name)
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path))
    skills = load_external_skills()
    assert {skill.name for skill in skills} == {"first-skill", "second-skill"}
    async with Client(_server(MCP_SKILLS_ROOT, external_skills=skills)) as client:
        for skill in skills:
            assert f"<name>{skill.name}</name>" in (client.instructions or "")
            assert f"name: {skill.name}" in await _text(client, "load_skill", skill_name=skill.name)
        for skill in load_skills((MCP_SKILLS_ROOT,)):
            assert f"<name>{skill.name}</name>" in (client.instructions or "")


def test_individual_skill_symlink_and_relative_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _write_skill(tmp_path / "installed" / "a-skill")
    (tmp_path / "a-skill").symlink_to(tmp_path / "installed" / "a-skill", target_is_directory=True)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", "./a-skill")
    assert [skill.name for skill in load_external_skills()] == ["a-skill"]


def test_external_skill_cannot_override_builtin_skill(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _write_skill(tmp_path / "datasets")
    _write_skill(tmp_path / "a-skill")
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path))

    with caplog.at_level(logging.ERROR, logger="phoenix.server.mcp.skills"):
        skills = load_external_skills()

    assert [skill.name for skill in skills] == ["a-skill"]
    assert "Ignoring external skill 'datasets'" in caplog.text
    assert "taken by a built-in skill" in caplog.text
    merge_skills(load_skills(PXI_SKILLS_ROOTS), skills)


def test_external_skill_duplicates_keep_the_first_and_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _write_skill(tmp_path / "one" / "a-skill")
    _write_skill(tmp_path / "two" / "a-skill")
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", f"{tmp_path / 'one'},{tmp_path / 'two'}")

    with caplog.at_level(logging.ERROR, logger="phoenix.server.mcp.skills"):
        skills = load_external_skills()

    assert [skill.path for skill in skills] == [tmp_path / "one" / "a-skill"]
    assert "Ignoring external skill 'a-skill'" in caplog.text
    assert str(tmp_path / "two" / "a-skill") in caplog.text


def test_unparseable_external_skill_is_skipped_and_logged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _write_skill(tmp_path / "a-skill")
    (tmp_path / "broken").mkdir()
    (tmp_path / "broken" / "SKILL.md").write_text("---\nname: broken\n---\nno description\n")
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path))

    with caplog.at_level(logging.ERROR, logger="phoenix.server.mcp.skills"):
        skills = load_external_skills()

    assert [skill.name for skill in skills] == ["a-skill"]
    assert f"Ignoring external skill at {tmp_path / 'broken'}" in caplog.text
    assert "non-empty 'description'" in caplog.text


def test_external_root_without_skills_warns(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path))

    with caplog.at_level(logging.WARNING, logger="phoenix.server.mcp.skills"):
        assert load_external_skills() == ()

    assert f"Skills root {tmp_path} contains no skill directories" in caplog.text


def test_missing_external_root_still_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path / "nowhere"))
    with pytest.raises(ValueError, match="not a directory"):
        load_external_skills()


def test_external_skill_cannot_override_a_skill_only_the_mount_serves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pxi = {skill.name for skill in load_skills(PXI_SKILLS_ROOTS)}
    mount_only = next(s.name for s in load_skills((MCP_SKILLS_ROOT,)) if s.name not in pxi)
    _write_skill(tmp_path / mount_only)
    monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path))

    skills = load_external_skills()

    assert skills == ()
    merge_skills(load_skills((MCP_SKILLS_ROOT,)), skills)


_SKILLS_EXTENSION_ID = "io.modelcontextprotocol/skills"


def _skills_client(mcp: FastMCP) -> Client[Any]:
    return Client(mcp, extensions=[SkillsClientExtension()])


async def _list_skill_names(client: Client[Any]) -> list[str]:
    result = await client.list_skills_mcp()
    return [skill.frontmatter.name for skill in result.skills]


async def _loadable_skill_names(client: Client[Any]) -> list[str]:
    tools = {tool.name: tool for tool in await client.list_tools()}
    names: list[str] = tools["load_skill"].input_schema["properties"]["skill_name"]["enum"]
    return names


class TestSkillsExtension:
    @pytest.mark.parametrize("code_mode", [False, True])
    async def test_skills_list_serves_the_mcp_skills(self, code_mode: bool) -> None:
        runtime = MontyRuntime()
        try:
            mcp, _ = build_phoenix_mcp_server(
                FastAPI(),
                monty_runtime=runtime,
                code_mode=code_mode,
                read_only=True,
                db=_unused_db(),
                skills_roots=(MCP_SKILLS_ROOT,),
                skills_extension=True,
            )
            async with _skills_client(mcp) as client:
                capabilities = client.server_capabilities
                names = await _list_skill_names(client)
                tool_names = {tool.name for tool in await client.list_tools()}
        finally:
            await runtime.aclose()

        assert capabilities is not None
        assert capabilities.resources is not None
        assert _SKILLS_EXTENSION_ID in (capabilities.extensions or {})
        assert names == [skill.name for skill in load_skills((MCP_SKILLS_ROOT,))]
        assert {"load_skill", "load_skill_reference"} <= tool_names

    async def test_instructions_fit_within_what_claude_code_keeps(self) -> None:
        """Claude Code keeps the first 4096 characters of server instructions."""
        async with _skills_client(_server(MCP_SKILLS_ROOT, skills_extension=True)) as client:
            instructions = client.instructions or ""

        assert len(instructions) < 4096
        for skill in load_skills((MCP_SKILLS_ROOT,)):
            assert f"<name>{skill.name}</name>" in instructions

    async def test_listings_stay_fresh_until_restart_and_private(self) -> None:
        async with _skills_client(_server(MCP_SKILLS_ROOT, skills_extension=True)) as client:
            listing = await client.list_skills_mcp()
            entry = await client.get_skill_mcp(listing.skills[0].uri)

        for result in (listing, entry):
            assert result.ttl_ms > 0
            assert result.cache_scope == "private"

    async def test_skills_get_finds_every_skill_the_instructions_list(self) -> None:
        mcp = _server(MCP_SKILLS_ROOT, skills_extension=True)
        async with _skills_client(mcp) as client:
            instructions = client.instructions or ""
            assert "skill://<name>/SKILL.md" in instructions
            listed = re.findall(r"<name>([^<]+)</name>", instructions)
            assert listed == [skill.name for skill in load_skills((MCP_SKILLS_ROOT,))]
            for name in listed:
                result = await client.get_skill_mcp(f"skill://{name}/SKILL.md")
                assert result.skill.frontmatter.name == name
            with pytest.raises(MCPError, match="Unknown skill URI"):
                await client.get_skill_mcp("skill://no-such-skill/SKILL.md")

    async def test_manifests_serve_exactly_what_the_skill_tools_serve(self) -> None:
        async with _skills_client(_server(MCP_SKILLS_ROOT, skills_extension=True)) as client:
            for skill in load_skills((MCP_SKILLS_ROOT,)):
                entry = (await client.get_skill_mcp(f"skill://{skill.name}/SKILL.md")).skill
                assert isinstance(entry.resources, list)
                served = {}
                for resource in entry.resources:
                    (content,) = await client.read_resource(resource.uri)
                    assert isinstance(content, TextResourceContents)
                    data = content.text.encode()
                    assert f"sha256:{hashlib.sha256(data).hexdigest()}" == resource.digest
                    assert len(data) == resource.size
                    served[str(resource.uri).removeprefix(f"skill://{skill.name}/")] = content.text

                expected = {"SKILL.md": await _text(client, "load_skill", skill_name=skill.name)}
                for reference in skill.references:
                    expected[reference.name] = await _text(
                        client,
                        "load_skill_reference",
                        skill_name=skill.name,
                        reference_name=reference.name,
                    )
                assert served == expected

    async def test_external_skills_are_served_and_collisions_are_not(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        builtin = load_skills((MCP_SKILLS_ROOT,))[0].name
        for name in ["team-skill", builtin]:
            _write_skill(tmp_path / name)
        (tmp_path / "no-description").mkdir()
        (tmp_path / "no-description" / "SKILL.md").write_text("---\nname: no-description\n---\n")
        monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path))

        mcp = _server(
            MCP_SKILLS_ROOT, external_skills=load_external_skills(), skills_extension=True
        )
        async with _skills_client(mcp) as client:
            listed = await _list_skill_names(client)
            loadable = await _loadable_skill_names(client)

        assert listed == loadable
        assert "team-skill" in listed
        assert listed.count(builtin) == 1
        assert "no-description" not in listed

    async def test_symlinked_external_skills_are_served_by_both_paths(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        root = tmp_path / "skills"
        # A Kubernetes ConfigMap mount: each key is a symlink into ``..data``.
        mounted = root / "mounted-skill"
        _write_skill(mounted / "..2026_12_02_00_00_00.000000000", name="mounted-skill")
        (mounted / "..data").symlink_to("..2026_12_02_00_00_00.000000000")
        # A Path, so the relative target uses the OS separator: Windows doesn't resolve "/".
        (mounted / "SKILL.md").symlink_to(Path("..data", "SKILL.md"))
        # A skill folder linked to a target with another name.
        _write_skill(tmp_path / "store" / "linked-skill-v2", name="linked-skill")
        (tmp_path / "store" / "linked-skill-v2" / "references").mkdir()
        (tmp_path / "store" / "linked-skill-v2" / "references" / "notes.md").write_text("notes\n")
        (root / "linked-skill").symlink_to(tmp_path / "store" / "linked-skill-v2")
        monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(root))

        mcp = _server(
            MCP_SKILLS_ROOT, external_skills=load_external_skills(), skills_extension=True
        )
        async with _skills_client(mcp) as client:
            assert {"mounted-skill", "linked-skill"} <= set(await _loadable_skill_names(client))
            listing = {skill.frontmatter.name: skill for skill in await client.list_skills()}
            for name in ["mounted-skill", "linked-skill"]:
                loaded = await _text(client, "load_skill", skill_name=name)
                resources = listing[name].resources
                assert isinstance(resources, list)
                for resource in resources:
                    (content,) = await client.read_resource(resource.uri)
                    assert isinstance(content, TextResourceContents)
                    data = content.text.encode()
                    assert f"sha256:{hashlib.sha256(data).hexdigest()}" == resource.digest
                    if str(resource.uri).endswith("/SKILL.md"):
                        assert content.text == loaded
            linked_uris = {str(resource.uri) for resource in listing["linked-skill"].resources}

        assert linked_uris == {
            "skill://linked-skill/SKILL.md",
            "skill://linked-skill/references/notes.md",
        }

    async def test_an_external_skill_the_extension_rejects_stays_loadable(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
    ) -> None:
        _write_skill(tmp_path / "long-description", description="d" * 1025)
        _write_skill(tmp_path / "Not_A_Skill_Name")
        monkeypatch.setenv("PHOENIX_SKILLS_PATHS", str(tmp_path))

        with caplog.at_level(logging.WARNING, logger="phoenix.server.mcp.skills"):
            mcp = _server(
                MCP_SKILLS_ROOT, external_skills=load_external_skills(), skills_extension=True
            )
        async with _skills_client(mcp) as client:
            listed = await _list_skill_names(client)
            loadable = await _loadable_skill_names(client)
            loaded = await _text(client, "load_skill", skill_name="long-description")
            instructions = client.instructions or ""
            resource_uris = {str(resource.uri) for resource in await client.list_resources()}

        for name in ["long-description", "Not_A_Skill_Name"]:
            assert name in loadable
            assert name not in listed
            assert f"<name>{name}</name>" in instructions
            assert f"skill://{name}/SKILL.md" not in resource_uris
            assert f"External skill {name!r}" in caplog.text
        assert "not offered through skills/list" in caplog.text
        assert "name: long-description" in loaded

    async def test_off_by_default(self) -> None:
        async with _skills_client(_server(*PXI_SKILLS_ROOTS)) as client:
            capabilities = client.server_capabilities
            instructions = client.instructions or ""

        assert capabilities is not None
        assert _SKILLS_EXTENSION_ID not in (capabilities.extensions or {})
        assert "skill://" not in instructions
