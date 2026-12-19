# /// script
# requires-python = ">=3.11"
# ///
"""Type-check the docs examples, or run one against a running Phoenix.

The examples live in three places, one per toolchain:

- ``examples/docs/<page>/python/``: members of the uv workspace in ``examples/docs``,
  or uv projects of their own when the workspace excludes them.
- ``js/examples/docs/<page>/``: members of the pnpm workspace in ``js``, with the
  code of a page's Evaluate section in ``js/examples/docs/<page>/evals/``.
- ``examples/docs/<page>/go/``: plain Go modules.

``typecheck`` runs pyright over the uv workspace's members, and over each
example that the workspace excludes in that example's own environment;
``tsc --noEmit`` in each TypeScript example after building the Phoenix packages
they use; and ``go vet`` in each Go module, once per build tag that its files
declare.

``lock`` locks the uv workspace and each example that it excludes.

``run PATH`` runs one example. PATH is an example directory or one of its
files: a Python file, ``app.py`` for a Python directory, a TypeScript file or
the package's ``start`` script, and ``go run`` for Go, with the build tag of the
file when it declares one. The example reads ``PHOENIX_COLLECTOR_ENDPOINT``,
``PHOENIX_API_KEY`` and its provider's key from the environment.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Literal

REPO_ROOT = Path(__file__).resolve().parents[1]
PYTHON_ROOT = REPO_ROOT / "examples" / "docs"
JS_ROOT = REPO_ROOT / "js"
TYPESCRIPT_ROOT = JS_ROOT / "examples" / "docs"
UV = str(REPO_ROOT / "scripts" / "uv.sh")
PNPM = os.environ.get("PNPM", "pnpm")
GO_BUILD_LINE = re.compile(r"^//go:build\s+(?P<expression>.+)$", re.MULTILINE)
GO_TAG = re.compile(r"(?P<negation>!?)\s*(?P<tag>[A-Za-z_][A-Za-z0-9_.]*)")

Language = Literal["python", "typescript", "go"]
LANGUAGES: tuple[Language, ...] = ("python", "typescript", "go")


class ExampleError(Exception):
    pass


def run_command(command: list[str], *, cwd: Path) -> bool:
    print(f"$ (cd {cwd.relative_to(REPO_ROOT)} && {' '.join(command)})", flush=True)
    return subprocess.run(command, cwd=cwd).returncode == 0


def list_go_modules() -> list[Path]:
    return sorted(path.parent for path in PYTHON_ROOT.glob("*/go/go.mod"))


def read_go_build_tags(source: Path) -> list[str]:
    """Return the tags that the file's ``//go:build`` line requires, leaving out negated tags."""
    match = GO_BUILD_LINE.search(source.read_text())
    if not match:
        return []
    return [
        tag.group("tag")
        for tag in GO_TAG.finditer(match.group("expression"))
        if not tag.group("negation")
    ]


def list_go_build_tags(module: Path) -> list[str]:
    """Return each tag that a file in the module builds under, in order."""
    tags = [tag for source in sorted(module.rglob("*.go")) for tag in read_go_build_tags(source)]
    return list(dict.fromkeys(tags))


def list_standalone_python_projects() -> list[Path]:
    """Return the examples that the uv workspace excludes, each a uv project of its own."""
    workspace = tomllib.loads((PYTHON_ROOT / "pyproject.toml").read_text())
    excluded = workspace["tool"]["uv"]["workspace"].get("exclude", [])
    return sorted(PYTHON_ROOT / pattern for pattern in excluded)


def list_python_members() -> list[Path]:
    """Return the examples that are members of the uv workspace."""
    standalone = set(list_standalone_python_projects())
    return [
        manifest.parent
        for manifest in sorted(PYTHON_ROOT.glob("*/python/pyproject.toml"))
        if manifest.parent not in standalone
    ]


def typecheck_python() -> bool:
    members = [str(member.relative_to(PYTHON_ROOT)) for member in list_python_members()]
    is_clean = run_command(
        [UV, "sync", "--locked", "--all-packages", "--all-groups"], cwd=PYTHON_ROOT
    ) and run_command([UV, "run", "--no-sync", "pyright", *members], cwd=PYTHON_ROOT)
    for project in list_standalone_python_projects():
        interpreter = project / ".venv" / "bin" / "python"
        is_clean = (
            run_command([UV, "sync", "--locked", "--all-groups"], cwd=project)
            and run_command(
                [
                    UV,
                    "run",
                    "--no-sync",
                    "pyright",
                    "--pythonpath",
                    str(interpreter),
                    str(project.relative_to(PYTHON_ROOT)),
                ],
                cwd=PYTHON_ROOT,
            )
            and is_clean
        )
    return is_clean


def lock_python() -> int:
    """Lock the uv workspace and each standalone example."""
    projects = [PYTHON_ROOT, *list_standalone_python_projects()]
    is_locked = all([run_command([UV, "lock"], cwd=project) for project in projects])
    return 0 if is_locked else 1


def typecheck_typescript() -> bool:
    examples = ["{./examples/docs/*}", "{./examples/docs/*/evals}"]
    build_filters = [part for example in examples for part in ("--filter", f"{example}^...")]
    typecheck_filters = [part for example in examples for part in ("--filter", example)]
    return run_command([PNPM, *build_filters, "run", "build"], cwd=JS_ROOT) and run_command(
        [PNPM, *typecheck_filters, "run", "typecheck"], cwd=JS_ROOT
    )


def typecheck_go() -> bool:
    is_clean = True
    for module in list_go_modules():
        is_clean = run_command(["go", "vet", "./..."], cwd=module) and is_clean
        for tag in list_go_build_tags(module):
            is_clean = run_command(["go", "vet", f"-tags={tag}", "./..."], cwd=module) and is_clean
    return is_clean


def typecheck(languages: list[Language]) -> int:
    checks = {"python": typecheck_python, "typescript": typecheck_typescript, "go": typecheck_go}
    failed = [language for language in languages if not checks[language]()]
    if failed:
        print(f"\nDocs examples failed to type-check: {', '.join(failed)}", file=sys.stderr)
        return 1
    print("\nDocs examples type-check.")
    return 0


def build_run_command(path: Path) -> tuple[list[str], Path]:
    """Return the command that runs the example at ``path`` and its working directory."""
    if path.is_relative_to(TYPESCRIPT_ROOT):
        package = next(
            (
                directory
                for directory in (path if path.is_dir() else path.parent, *path.parents)
                if (directory / "package.json").exists()
            ),
            None,
        )
        if package is None or package == TYPESCRIPT_ROOT:
            raise ExampleError(f"{path} is not inside a TypeScript example")
        if path.is_dir():
            return [PNPM, "run", "start"], package
        return [PNPM, "exec", "tsx", str(path.relative_to(package))], package
    if not path.is_relative_to(PYTHON_ROOT):
        raise ExampleError(f"{path} is not under examples/docs or js/examples/docs")
    if path.suffix == ".go" or (path / "go.mod").exists():
        module = path if path.is_dir() else path.parent
        tags = [] if path.is_dir() else read_go_build_tags(path)
        return ["go", "run", *([f"-tags={','.join(tags)}"] if tags else []), "."], module
    script = path / "app.py" if path.is_dir() else path
    if script.suffix != ".py" or not script.exists():
        raise ExampleError(f"{path} has no app.py; pass the file to run")
    project = next(
        (
            directory
            for directory in (script.parent, *script.parents)
            if (directory / "pyproject.toml").exists()
        ),
        None,
    )
    if project is None or project == PYTHON_ROOT:
        raise ExampleError(f"{path} is not inside a Python example")
    command = [UV, "run", "--locked", "--all-groups", "python"]
    return [*command, str(script.relative_to(project))], project


def run_example(path: Path) -> int:
    command, cwd = build_run_command(path.resolve())
    if command[0] == PNPM:
        package = (cwd / "package.json").relative_to(JS_ROOT).parent
        if not run_command([PNPM, "--filter", f"{{./{package}}}^...", "run", "build"], cwd=JS_ROOT):
            return 1
    return 0 if run_command(command, cwd=cwd) else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)
    typecheck_parser = commands.add_parser("typecheck", help="type-check every example")
    typecheck_parser.add_argument(
        "--language",
        action="append",
        choices=LANGUAGES,
        help="check only this language (repeatable); default: all",
    )
    commands.add_parser("lock", help="lock the Python examples' dependencies")
    run_parser = commands.add_parser("run", help="run one example")
    run_parser.add_argument("path", type=Path, help="an example directory or file")
    args = parser.parse_args()

    if args.command == "typecheck":
        if "go" in (args.language or LANGUAGES) and shutil.which("go") is None:
            print("error: go is not installed", file=sys.stderr)
            return 1
        return typecheck(args.language or list(LANGUAGES))
    if args.command == "lock":
        return lock_python()
    try:
        return run_example(args.path)
    except ExampleError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
