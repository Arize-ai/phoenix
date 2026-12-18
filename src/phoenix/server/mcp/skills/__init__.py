"""Skills the Phoenix MCP server serves."""

from __future__ import annotations

import dataclasses
import logging
import re
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Optional

import yaml
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.server.extensions import ExtensionRequestHandler, MethodBinding
from fastmcp.skills import Skill as ExtensionSkill
from fastmcp.skills.extension import SkillsExtension
from fastmcp.skills.provider import SkillCatalogProvider
from fastmcp.tools.base import Tool
from mcp.server.context import ServerRequestContext
from mcp_types import CacheableResult, ToolAnnotations
from pydantic import BaseModel, Field

from phoenix.config import get_env_skills_paths
from phoenix.server.agents.prompts.templating import get_template

logger = logging.getLogger(__name__)

_SERVER_DIR = Path(__file__).resolve().parents[2]

# The public skills in the repository's skills/ folder that target the MCP server and
# PXI are copied here by `make skills`; edit them there, not here.
MCP_SKILLS_ROOT = Path(__file__).resolve().parent
PXI_PUBLIC_SKILLS_ROOT = _SERVER_DIR / "agents" / "prompts" / "public_skills"
# PXI's own skills, which no other surface loads.
PXI_SKILLS_ROOT = _SERVER_DIR / "agents" / "prompts" / "skills"
PXI_SKILLS_ROOTS: tuple[Path, ...] = (PXI_PUBLIC_SKILLS_ROOT, PXI_SKILLS_ROOT)

SKILL_TOOLS_TAG = "phoenix-mcp-skills"
LOAD_SKILL_TOOL_NAME = "load_skill"
LOAD_SKILL_REFERENCE_TOOL_NAME = "load_skill_reference"
SKILL_TOOL_NAMES: tuple[str, ...] = (LOAD_SKILL_TOOL_NAME, LOAD_SKILL_REFERENCE_TOOL_NAME)

_INSTRUCTIONS_TEMPLATE = get_template("skills/SKILLS_INSTRUCTIONS.xml.j2")

_SKILL_FILE = "SKILL.md"
_REFERENCES_DIR = "references"
_SUMMARY_MAX_CHARS = 140
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])")
# The spec's own example freshness. The catalog only changes on restart, and a
# host that holds a stale listing recovers through digest verification.
_SKILLS_TTL_MS = 300_000

_READ_ONLY = ToolAnnotations(
    read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False
)


@dataclass(frozen=True)
class SkillReference:
    """A file read on demand, named by its path from the skill root (``references/...``)."""

    name: str
    path: Path

    def read(self) -> str:
        return self.path.read_text(encoding="utf-8")


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    summary: str
    text: str
    path: Path
    references: tuple[SkillReference, ...] = ()

    @classmethod
    def from_directory(cls, directory: Path) -> Skill:
        """Read a skill laid out per https://agentskills.io/specification.

        A ``SKILL.md`` whose frontmatter names the skill and describes when to
        use it, plus an optional ``references/`` directory of files read on
        demand. Phoenix does not read ``scripts/`` or ``assets/``. The
        ``summary`` is a short UI label derived from the description.
        """
        skill_file = directory / _SKILL_FILE
        text = skill_file.read_text(encoding="utf-8")
        frontmatter = _parse_frontmatter(text, skill_file)
        if frontmatter.name != directory.name:
            raise ValueError(
                f"{skill_file}: name {frontmatter.name!r} does not match "
                f"its directory {directory.name!r}"
            )
        return cls(
            name=frontmatter.name,
            description=frontmatter.description,
            summary=_summarize_description(frontmatter.description),
            text=text,
            path=directory,
            references=_scan_references(directory),
        )

    def get_reference(self, name: str) -> Optional[SkillReference]:
        return next((r for r in self.references if r.name == name), None)


@dataclass(frozen=True)
class _Frontmatter:
    """A ``SKILL.md`` frontmatter, validated and normalized."""

    name: str
    description: str


def _parse_frontmatter(text: str, source: Path) -> _Frontmatter:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"{source}: must open with a '---' frontmatter fence")
    closing = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if closing is None:
        raise ValueError(f"{source}: frontmatter fence is never closed")
    mapping = yaml.safe_load("\n".join(lines[1:closing])) or {}
    if not isinstance(mapping, dict):
        raise ValueError(f"{source}: frontmatter must be a mapping")
    return _Frontmatter(
        name=_required_string(mapping, "name", source),
        description=" ".join(_required_string(mapping, "description", source).split()),
    )


def _required_string(frontmatter: dict[str, Any], key: str, source: Path) -> str:
    value = frontmatter.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{source}: frontmatter needs a non-empty {key!r}")
    return value


def _summarize_description(description: str, max_chars: int = _SUMMARY_MAX_CHARS) -> str:
    """A short label for ``description``: its first sentence when that fits in
    ``max_chars``, otherwise the description cut at a word boundary with an ellipsis."""
    first_sentence = _SENTENCE_END.split(description, maxsplit=1)[0]
    if len(first_sentence) <= max_chars:
        return first_sentence
    cut = description.rfind(" ", 0, max_chars)
    if cut <= 0:
        cut = max_chars - 1
    head = description[:cut]
    if head.count("(") > head.count(")"):
        head = head[: head.rfind("(")]
    return head.rstrip(" ,;:.—-") + "…"


def _scan_references(skill_dir: Path) -> tuple[SkillReference, ...]:
    directory = skill_dir / _REFERENCES_DIR
    if not directory.is_dir():
        return ()
    return tuple(
        SkillReference(name=path.relative_to(skill_dir).as_posix(), path=path)
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    )


def _is_skill_directory(path: Path) -> bool:
    return (path / _SKILL_FILE).is_file()


def _skill_directories(root: Path) -> list[Path]:
    """``root`` itself when it is a skill, otherwise its skill children by name."""
    if _is_skill_directory(root):
        return [root]
    return sorted(filter(_is_skill_directory, root.iterdir()))


def _load_root(root: Path) -> Iterator[Skill]:
    if not root.is_dir():
        raise ValueError(f"Skills root {root} is not a directory")
    for directory in _skill_directories(root):
        yield Skill.from_directory(directory)


@lru_cache(maxsize=None)
def load_skills(roots: tuple[Path, ...]) -> tuple[Skill, ...]:
    """Every skill under ``roots``: root order first, name order within a root."""
    skills: dict[str, Skill] = {}
    for root in roots:
        for skill in _load_root(root):
            if skill.name in skills:
                raise ValueError(
                    f"Skill {skill.name!r} is defined in both "
                    f"{skills[skill.name].path} and {skill.path}"
                )
            skills[skill.name] = skill
    return tuple(skills.values())


def _load_external_root(root: Path) -> Iterator[Skill]:
    if not root.is_dir():
        raise ValueError(f"Skills root {root} is not a directory")
    directories = _skill_directories(root)
    if not directories:
        logger.warning("Skills root %s contains no skill directories", root)
    for directory in directories:
        try:
            yield Skill.from_directory(directory)
        except ValueError as error:
            logger.error("Ignoring external skill at %s: %s", directory, error)


def load_external_skills() -> tuple[Skill, ...]:
    builtin_skills = {
        skill.name
        for roots in ((MCP_SKILLS_ROOT,), PXI_SKILLS_ROOTS)
        for skill in load_skills(roots)
    }
    skills: dict[str, Skill] = {}
    for root in get_env_skills_paths():
        for skill in _load_external_root(root):
            if skill.name in builtin_skills:
                logger.error(
                    "Ignoring external skill %r at %s: the name is taken by a built-in skill",
                    skill.name,
                    skill.path,
                )
            elif skill.name in skills:
                logger.error(
                    "Ignoring external skill %r at %s: already defined at %s",
                    skill.name,
                    skill.path,
                    skills[skill.name].path,
                )
            else:
                skills[skill.name] = skill
    return tuple(skills.values())


def merge_skills(*skill_sets: Sequence[Skill]) -> tuple[Skill, ...]:
    skills: dict[str, Skill] = {}
    for skill_set in skill_sets:
        for skill in skill_set:
            if skill.name in skills:
                raise ValueError(
                    f"Skill {skill.name!r} is defined in both "
                    f"{skills[skill.name].path} and {skill.path}"
                )
            skills[skill.name] = skill
    return tuple(skills.values())


def get_skill_instructions(skills: Sequence[Skill], *, skills_extension: bool = False) -> str:
    """The ``initialize`` instructions: what exists, and how to use it.

    A client that honors instructions folds them into the model's system prompt,
    which is the one place a skill's trigger guidance can reach a model before
    the skill is loaded. With ``skills_extension``, they also say where each
    skill is served as ``skill://`` resources and to prefer the host's own MCP
    skill loading.
    """
    return _INSTRUCTIONS_TEMPLATE.render(skills=skills, skills_extension=skills_extension)


def build_skill_catalog(
    builtin_skills: Sequence[Skill], external_skills: Sequence[Skill]
) -> SkillCatalogProvider:
    """A provider serving the given skills through the MCP Skills extension.

    Each skill is served from the files Phoenix already read: its ``SKILL.md``
    and the files under ``references/``, with symlinks followed as Phoenix's
    loader follows them. ``skills/list`` therefore offers exactly what
    ``load_skill`` and ``load_skill_reference`` return.

    The extension is stricter than Phoenix's loader: a description of at most
    1024 characters, a lowercase hyphenated name, at most 512 files and 16 MiB.
    An external skill that breaks those rules stays available through
    ``load_skill`` and is left out of ``skills/list``, with a warning. A
    built-in skill that breaks them is a packaging bug, so that raises.
    """
    catalog = {skill.name: _to_extension_skill(skill) for skill in builtin_skills}
    for skill in external_skills:
        try:
            catalog[skill.name] = _to_extension_skill(skill)
        except (OSError, ValueError) as error:
            logger.warning(
                "External skill %r at %s is not offered through skills/list, only "
                "through load_skill: the MCP Skills extension cannot serve it: %s",
                skill.name,
                skill.path,
                error,
            )
    return SkillCatalogProvider(catalog)


def _to_extension_skill(skill: Skill) -> ExtensionSkill:
    return ExtensionSkill.from_files(
        {
            _SKILL_FILE: skill.text,
            **{reference.name: reference.read() for reference in skill.references},
        }
    )


class _FixedCatalogSkillsExtension(SkillsExtension):
    """The Skills extension, with a freshness hint on ``skills/list`` and ``skills/get``.

    FastMCP leaves ``ttlMs`` at 0, which has hosts re-list on every use; the
    catalog is read once at startup, so a listing stays current until restart.
    """

    def methods(self) -> Sequence[MethodBinding]:
        return tuple(
            dataclasses.replace(binding, handler=_with_ttl(binding.handler))
            for binding in super().methods()
        )


def _with_ttl(handler: ExtensionRequestHandler) -> ExtensionRequestHandler:
    async def handle(
        context: ServerRequestContext[Any, Any], params: Any
    ) -> BaseModel | dict[str, Any] | None:
        result = await handler(context, params)
        if isinstance(result, CacheableResult):
            return result.model_copy(update={"ttl_ms": _SKILLS_TTL_MS})
        return result

    return handle


def register_skill_catalog(mcp: FastMCP, catalog: SkillCatalogProvider) -> None:
    """Serve ``catalog`` on ``mcp`` through the MCP Skills extension."""
    mcp.add_provider(catalog)
    mcp.add_extension(_FixedCatalogSkillsExtension(providers=[catalog]))


def register_skill_tools(mcp: FastMCP, skills: Sequence[Skill]) -> None:
    """Add ``load_skill`` and ``load_skill_reference`` over ``skills`` to ``mcp``."""
    by_name = {skill.name: skill for skill in skills}
    reference_names = sorted({r.name for skill in skills for r in skill.references})

    def _skill(skill_name: str) -> Skill:
        skill = by_name.get(skill_name)
        if skill is None:
            raise ToolError(
                f"Unknown skill {skill_name!r}. Available skills: {', '.join(by_name)}."
            )
        return skill

    async def load_skill(
        skill_name: Annotated[str, Field(description="Exact name of the skill to load.")],
    ) -> str:
        return _skill(skill_name).text

    async def load_skill_reference(
        skill_name: Annotated[str, Field(description="Skill the reference belongs to.")],
        reference_name: Annotated[
            str, Field(description="Reference name exactly as listed by `load_skill`.")
        ],
    ) -> str:
        skill = _skill(skill_name)
        reference = skill.get_reference(reference_name)
        if reference is None:
            available = ", ".join(r.name for r in skill.references) or "none"
            raise ToolError(
                f"Skill {skill.name!r} has no reference {reference_name!r}. "
                f"Available references: {available}."
            )
        return reference.read()

    load = Tool.from_function(
        load_skill,
        name=LOAD_SKILL_TOOL_NAME,
        description=(
            "Load a Phoenix skill's instructions. Call this before working in a skill's "
            "domain, once per skill per conversation, and follow what it returns."
        ),
        tags={SKILL_TOOLS_TAG},
        annotations=_READ_ONLY,
        output_schema=None,
    )
    read = Tool.from_function(
        load_skill_reference,
        name=LOAD_SKILL_REFERENCE_TOOL_NAME,
        description=(
            "Load a reference file of a skill already loaded with `load_skill`, "
            "using the exact skill and reference names that load listed."
        ),
        tags={SKILL_TOOLS_TAG},
        annotations=_READ_ONLY,
        output_schema=None,
    )
    mcp.add_tool(_set_parameter_enums(load, skill_name=list(by_name)))
    mcp.add_tool(
        _set_parameter_enums(read, skill_name=list(by_name), reference_name=reference_names)
    )


def _set_parameter_enums(tool: Tool, **values: Sequence[str]) -> Tool:
    """Constrain ``tool``'s named string parameters to ``values`` in its schema.

    A parameter with no values is left open: an empty ``enum`` is invalid.
    """
    for name, allowed in values.items():
        if allowed:
            tool.parameters["properties"][name]["enum"] = list(allowed)
    return tool


__all__ = [
    "MCP_SKILLS_ROOT",
    "PXI_PUBLIC_SKILLS_ROOT",
    "PXI_SKILLS_ROOT",
    "PXI_SKILLS_ROOTS",
    "SKILL_TOOLS_TAG",
    "SKILL_TOOL_NAMES",
    "Skill",
    "SkillReference",
    "build_skill_catalog",
    "register_skill_catalog",
    "load_skills",
    "load_external_skills",
    "merge_skills",
    "register_skill_tools",
    "get_skill_instructions",
]
