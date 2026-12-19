# /// script
# requires-python = ">=3.11"
# ///
"""Keep fenced code blocks in the docs identical to the runnable docs examples.

A fenced block in an ``.mdx`` file is pinned to a source file by a marker
comment on the line directly before the fence::

    {/* snippet: examples/docs/quickstarts/python/observe.py#register */}
    ```python
    ...
    ```

The path is repo-relative. ``#name`` selects the lines between a
``docs:start name`` and a ``docs:end name`` comment (``#`` or ``//``) in that
file; without ``#name`` the whole file is used. The region is dedented, then
indented to match the fence, so blocks nested inside ``<Tab>`` or ``<Step>``
render correctly.

An ``install`` marker renders the install command for an example from its
manifest instead::

    {/* install: examples/docs/anthropic/python/pyproject.toml */}
    ```bash
    pip install arize-phoenix-otel openinference-instrumentation-anthropic anthropic
    ```

The manifest's file name picks the command: ``pyproject.toml`` renders
``pip install`` with its ``[project] dependencies``, or with the dependency
group that ``#name`` selects, ``package.json`` renders
``npm install`` with its ``dependencies``, and ``go.mod`` renders one
``go get`` per direct requirement. Phoenix packages (a ``[tool.uv.sources]``
entry, ``workspace:`` or ``catalog:``) render as bare names, so readers get the
latest release. A third-party requirement renders bare when it only sets a
lower bound (``>=``, npm's ``^``, every Go requirement), which is what the
package manager installs by default, and as written when it pins tighter.

Run with no arguments to rewrite the docs from the examples (``make
sync-docs-snippets``). Run with ``--check`` to exit non-zero listing every
block that differs (``make check-docs-snippets``). The examples live in
``examples/docs/`` and ``js/examples/docs/``; edit and run them there, then
sync.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import textwrap
import tomllib
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS_ROOT = REPO_ROOT / "docs"

MARKER = re.compile(
    r"^\s*\{/\*\s*(?P<kind>snippet|install):\s*(?P<path>[^#\s]+)(?:#(?P<region>[\w-]+))?\s*\*/\}\s*$"
)
REGION_LINE = re.compile(r"^\s*(?:#|//)\s*docs:(?P<kind>start|end)\s+(?P<name>[\w-]+)\s*$")
FENCE_OPEN = re.compile(r"^(?P<indent>\s*)```\S")
FENCE_CLOSE = re.compile(r"^\s*```\s*$")
PYTHON_REQUIREMENT = re.compile(
    r"^(?P<name>[A-Za-z0-9][A-Za-z0-9._-]*)\s*(?P<extras>\[[^\]]*\])?\s*(?P<rest>.*)$"
)
GO_REQUIRE_BLOCK_OPEN = re.compile(r"^require\s*\($")
GO_REQUIRE_LINE = re.compile(r"^require\s+(?P<body>[^(\s].*)$")
NPM_BARE_SPECS = re.compile(r"^(workspace:.*|catalog:.*|\^.*|\*|latest|)$")


class SnippetError(Exception):
    pass


@lru_cache(maxsize=None)
def regions(path: str) -> dict[str | None, list[str]]:
    """Map each region name in the file to its lines; ``None`` is the whole file."""
    source = REPO_ROOT / path
    if not source.exists():
        raise SnippetError(f"{path}: file not found")
    lines = source.read_text().splitlines()
    found: dict[str | None, list[str]] = {None: lines}
    open_at: dict[str, int] = {}
    for index, line in enumerate(lines):
        match = REGION_LINE.match(line)
        if not match:
            continue
        name = match.group("name")
        if match.group("kind") == "start":
            open_at[name] = index + 1
        elif name in open_at:
            found[name] = lines[open_at.pop(name) : index]
    return found


def load_region(path: str, region: str | None) -> list[str]:
    body = regions(path).get(region)
    if body is None:
        raise SnippetError(
            f"{path}: region '{region}' needs matching docs:start and docs:end lines"
        )
    return textwrap.dedent("\n".join(body)).strip("\n").splitlines()


def normalize_python_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def find_uv_sources(manifest: Path) -> set[str]:
    """Return the normalized names that a ``[tool.uv.sources]`` entry resolves.

    uv applies the workspace root's sources to every member, so this reads the
    manifest's own table and the one of each enclosing workspace root. A project
    that the root's ``exclude`` lists is not a member and gets none of its sources.
    """
    names: set[str] = set()
    for directory in (manifest.parent, *manifest.parent.parents):
        candidate = directory / "pyproject.toml"
        if not candidate.exists():
            continue
        uv_table = tomllib.loads(candidate.read_text()).get("tool", {}).get("uv", {})
        workspace = uv_table.get("workspace")
        if workspace is not None and directory != manifest.parent:
            excluded = {
                path for pattern in workspace.get("exclude", []) for path in directory.glob(pattern)
            }
            if manifest.parent in excluded:
                break
        names.update(normalize_python_name(name) for name in uv_table.get("sources", {}))
        if workspace is not None:
            break
        if directory == REPO_ROOT:
            break
    return names


def format_python_requirement(requirement: str, sourced: set[str]) -> str:
    match = PYTHON_REQUIREMENT.match(requirement.strip())
    if not match:
        raise SnippetError(f"cannot parse requirement {requirement!r}")
    extras = match.group("extras") or ""
    name = match.group("name") + extras
    rest = match.group("rest").strip()
    is_lower_bound = ";" not in rest and all(
        clause.strip().startswith(">=") for clause in rest.split(",")
    )
    if normalize_python_name(match.group("name")) in sourced or not rest or is_lower_bound:
        # Shells such as zsh expand the brackets of an unquoted extra as a glob.
        return f'"{name}"' if extras else name
    return f'"{name}{rest}"'


def render_pip_install(manifest: Path, group: str | None) -> list[str]:
    document = tomllib.loads(manifest.read_text())
    if group is None:
        dependencies = document.get("project", {}).get("dependencies", [])
    else:
        dependencies = document.get("dependency-groups", {}).get(group, [])
    if not dependencies or not all(isinstance(item, str) for item in dependencies):
        table = "[project] dependencies" if group is None else f"dependency group '{group}'"
        raise SnippetError(f"pyproject.toml has no {table} to install")
    sourced = find_uv_sources(manifest)
    packages = [format_python_requirement(requirement, sourced) for requirement in dependencies]
    return ["pip install " + " ".join(packages)]


def render_npm_install(manifest: Path) -> list[str]:
    dependencies: dict[str, str] = json.loads(manifest.read_text()).get("dependencies", {})
    if not dependencies:
        raise SnippetError("package.json has no dependencies")
    packages = [
        name if NPM_BARE_SPECS.match(spec.strip()) else f"{name}@{spec.strip()}"
        for name, spec in dependencies.items()
    ]
    return ["npm install " + " ".join(packages)]


def render_go_get(manifest: Path) -> list[str]:
    requirement_lines: list[str] = []
    is_in_require_block = False
    for line in manifest.read_text().splitlines():
        stripped = line.strip()
        if is_in_require_block:
            if stripped == ")":
                is_in_require_block = False
            else:
                requirement_lines.append(stripped)
        elif GO_REQUIRE_BLOCK_OPEN.match(stripped):
            is_in_require_block = True
        elif match := GO_REQUIRE_LINE.match(stripped):
            requirement_lines.append(match.group("body"))
    modules = [
        line.split()[0]
        for line in requirement_lines
        if line and not line.startswith("//") and "// indirect" not in line
    ]
    if not modules:
        raise SnippetError("go.mod has no direct requirements")
    return [f"go get {module}" for module in modules]


def render_install(path: str, group: str | None) -> list[str]:
    manifest = REPO_ROOT / path
    if not manifest.exists():
        raise SnippetError(f"{path}: file not found")
    if manifest.name not in ("pyproject.toml", "package.json", "go.mod"):
        raise SnippetError(f"{path}: install markers need a pyproject.toml, package.json or go.mod")
    if group is not None and manifest.name != "pyproject.toml":
        raise SnippetError(f"{path}: only a pyproject.toml install marker takes a #group")
    try:
        if manifest.name == "pyproject.toml":
            return render_pip_install(manifest, group)
        if manifest.name == "package.json":
            return render_npm_install(manifest)
        return render_go_get(manifest)
    except (SnippetError, ValueError) as error:
        raise SnippetError(f"{path}: {error}") from error


def render_marker(marker: re.Match[str]) -> list[str]:
    if marker.group("kind") == "install":
        return render_install(marker.group("path"), marker.group("region"))
    return load_region(marker.group("path"), marker.group("region"))


def process(doc: Path, check: bool) -> tuple[int, list[str]]:
    """Return (markers seen, problems). In sync mode, also rewrite the file."""
    rel = doc.relative_to(REPO_ROOT)
    problems: list[str] = []
    lines = doc.read_text().splitlines()
    out: list[str] = []
    count = 0
    index = 0
    while index < len(lines):
        marker = MARKER.match(lines[index])
        out.append(lines[index])
        index += 1
        if not marker:
            continue
        count += 1
        fence_line = index + 1  # 1-based line the fence should be on
        opener = FENCE_OPEN.match(lines[index]) if index < len(lines) else None
        if not opener:
            problems.append(f"{rel}:{fence_line}: marker is not followed by a fenced code block")
            continue
        out.append(lines[index])
        index += 1
        body_start = index
        while index < len(lines) and not FENCE_CLOSE.match(lines[index]):
            index += 1
        if index >= len(lines):
            problems.append(f"{rel}:{fence_line}: fenced block never closes")
            break
        current = lines[body_start:index]
        try:
            region = render_marker(marker)
        except SnippetError as error:
            problems.append(f"{rel}:{fence_line}: {error}")
            out.extend(current)
            continue
        indent = opener.group("indent")
        expected = [indent + text if text.strip() else "" for text in region]
        if check and current != expected:
            problems.append(f"{rel}:{fence_line}: block differs from {marker.group('path')}")
        out.extend(expected)
    if not check and not problems and out != lines:
        doc.write_text("\n".join(out) + "\n")
    return count, problems


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--check", action="store_true", help="report drift instead of rewriting the docs"
    )
    args = parser.parse_args()

    total = 0
    problems: list[str] = []
    for doc in sorted(DOCS_ROOT.rglob("*.mdx")):
        count, doc_problems = process(doc, check=args.check)
        total += count
        problems.extend(doc_problems)

    if problems:
        print("\n".join(problems), file=sys.stderr)
        if args.check:
            print(
                f"\n{len(problems)} snippet block(s) out of sync. Run `make sync-docs-snippets`.",
                file=sys.stderr,
            )
        return 1
    print(f"{'checked' if args.check else 'synced'} {total} snippet block(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
