#!/usr/bin/env python3
"""Run configured Phoenix integration documentation examples.

Each entry in ``integrations.json`` describes a documentation page, its
language, the code sections to assemble, required credentials, and its
verification criteria. The harness parses every selected page before checking
credentials, runs examples in disposable environments, verifies their result
against Phoenix, and writes aggregate JSON and Markdown reports.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import textwrap
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
CONFIG_PATH = Path(__file__).with_name("integrations.json")
SKIP_CONFIG_PATH = REPO_ROOT / ".agents/skills/test-integration/scripts/skip_config.json"
DEFAULT_ENDPOINT = "http://127.0.0.1:6006"
# Current OpenTelemetry instrumentation still imports ``pkg_resources``.
# Setuptools removed that module in 82.0.0, so keep the disposable harness
# environments on the last compatible release line until OTel drops the import.
PYTHON_BASE_PACKAGES = ("arize-phoenix-otel", "setuptools<82")
FENCE = re.compile(r"^```(?P<language>[\w+-]+)[^\n]*\n(?P<body>[\s\S]*?)^```", re.MULTILINE)
IMPORT = re.compile(
    r'^import\s+(?P<name>[A-Za-z_]\w*)\s+from\s+["\'](?P<path>[^"\']+)["\'];?',
    re.MULTILINE,
)
JSX_COMPONENT = re.compile(r"<(?P<name>[A-Za-z_]\w*)\b(?P<props>[^>]*)/?>", re.DOTALL)
JSX_ATTRIBUTE = re.compile(r"(?P<name>[A-Za-z_]\w*)=[\"'](?P<value>[^\"']*)[\"']")
EMBEDDED_CODE = re.compile(
    r'<CodeBlock\s+language=["\'](?P<language>[\w+-]+)["\'][^>]*>\s*'
    r"\{`(?P<body>[\s\S]*?)`\}\s*</CodeBlock>",
    re.MULTILINE,
)
PIP_COMMAND = re.compile(r"(?:^|\s)(?:python\s+-m\s+)?pip3?\s+install\b(?P<args>.*)$")
NPM_COMMAND = re.compile(r"(?:^|\s)npm\s+(?:install|i)\b(?P<args>.*)$")
GO_GET_COMMAND = re.compile(r"(?:^|\s)go\s+get\b(?P<args>.*)$")
GRADLE_DEPENDENCY = re.compile(
    r"(?m)^\s*(?:implementation|api|runtimeOnly|compileOnly)\s+[\'\"](?P<coordinate>[^\'\"]+)[\'\"]"
)
DOTNET_ADD_PACKAGE = re.compile(r"(?:^|\s)dotnet\s+add\s+package\s+(?P<args>.*)$")
GO_IMPORT_BLOCK = re.compile(r"(?m)^import\s*\((.*?)^\)", re.DOTALL)
GO_IMPORT_PATH = re.compile(r'^(?:[A-Za-z_]\w*\s+)?"(?P<path>[^"]+)"$')
JSX_TAB = re.compile(r'<Tab\s+title="(?P<title>[^"]+)"[^>]*>(?P<body>.*?)</Tab>', re.DOTALL)
JSX_STEP = re.compile(r'<Step\s+title="(?P<title>[^"]+)"[^>]*>(?P<body>.*?)</Step>', re.DOTALL)


class HarnessError(RuntimeError):
    """An integration page or harness configuration cannot be executed."""


@dataclass(frozen=True)
class IntegrationSpec:
    id: str
    document: Path
    language: str
    install_section: str
    run_section: str
    setup_section: str
    required_env: tuple[str, ...]
    python_version: str
    npm_install_flags: tuple[str, ...]
    setup: dict[str, Any]
    output: dict[str, Any]
    verification: dict[str, Any]
    additional_sections: tuple[dict[str, str], ...]
    tab: str | None = None
    section_tab: str | None = None


def load_specs(config_path: Path = CONFIG_PATH) -> list[IntegrationSpec]:
    """Load and validate configured examples, keeping paths inside this repo."""
    try:
        config = json.loads(config_path.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise HarnessError(f"Could not read integration config {config_path}: {exc}") from exc
    if config.get("schema_version") != 1 or not isinstance(config.get("integrations"), list):
        raise HarnessError(f"Unsupported integration config schema in {config_path}")
    if not config["integrations"]:
        raise HarnessError(f"No integration docs are enabled in {config_path}")

    specs: list[IntegrationSpec] = []
    seen_ids: set[str] = set()
    for raw in config["integrations"]:
        try:
            relative = Path(raw["document"])
            document = (REPO_ROOT / relative).resolve()
            document.relative_to(REPO_ROOT)
            integration_id = str(raw["id"])
            language = str(raw["language"]).lower()
            if integration_id in seen_ids:
                raise HarnessError(f"Duplicate integration id or document: {integration_id}")
            if language not in {"python", "javascript", "go", "dotnet", "java", "skip"}:
                raise HarnessError(
                    f"Integration {integration_id} uses unsupported language {language!r}; "
                    "supported languages are Python, JavaScript, Go, .NET, Java, and skip-only"
                )
            setup = raw["setup"]
            verification = raw["verification"]
            setup_source = setup.get("source")
            if setup_source not in {"referenced_components", "section_code", "skip_only"}:
                raise HarnessError(
                    f"Integration {integration_id} has unsupported setup source {setup_source!r}"
                )
            if language == "skip" and setup_source != "skip_only":
                raise HarnessError(
                    f"Integration {integration_id} with language 'skip' must use skip_only setup"
                )
            if language != "skip" and setup_source == "skip_only":
                raise HarnessError(
                    f"Integration {integration_id} can use skip_only setup only with "
                    "language 'skip'"
                )
            if language not in {"python", "skip"} and setup_source != "section_code":
                raise HarnessError(
                    f"Integration {integration_id} {language} setup must use section_code"
                )
            code_language = str(setup.get("language", language)).lower()
            if language != "skip" and code_language != language:
                raise HarnessError(
                    f"Integration {integration_id} setup language {code_language!r} "
                    f"must match {language!r}"
                )
            if verification.get("kind") != "phoenix_spans":
                raise HarnessError(
                    f"Integration {integration_id} has unsupported verifier "
                    f"{verification.get('kind')!r}"
                )
            if not document.is_file():
                raise HarnessError(f"Integration document does not exist: {relative}")
            specs.append(
                IntegrationSpec(
                    id=integration_id,
                    document=document,
                    language=language,
                    install_section=str(raw["install_section"]),
                    run_section=str(raw["run_section"]),
                    setup_section=str(raw.get("setup_section", "Setup")),
                    required_env=tuple(raw.get("required_env", [])),
                    python_version=str(raw.get("python_version", "3.11")),
                    npm_install_flags=tuple(str(flag) for flag in raw.get("npm_install_flags", [])),
                    setup={str(key): value for key, value in setup.items()},
                    output=dict(raw.get("output", {})),
                    verification=dict(verification),
                    additional_sections=tuple(
                        {str(key): str(value) for key, value in section.items()}
                        for section in raw.get("additional_sections", [])
                    ),
                    tab=str(raw["tab"]) if "tab" in raw else None,
                    section_tab=str(raw["section_tab"]) if "section_tab" in raw else None,
                )
            )
            seen_ids.add(integration_id)
        except (KeyError, TypeError, ValueError) as exc:
            raise HarnessError(f"Invalid integration config entry {raw!r}: {exc}") from exc
    return specs


def skip_route(spec: IntegrationSpec) -> tuple[str, dict[str, Any]] | None:
    """Look up optional AX-style routing for a configured document."""
    try:
        config = json.loads(SKIP_CONFIG_PATH.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise HarnessError(f"Could not read skip configuration: {exc}") from exc
    document = spec.document.relative_to(REPO_ROOT).as_posix()
    for category in ("always_skip", "lint_only", "skip_if_missing_env"):
        for entry in config.get(category, []):
            if entry.get("doc") == document:
                return category, entry
    return None


def tab_body(document_text: str, title: str) -> str:
    """Return the body of the page's ``<Tab title="...">``."""
    for tab in JSX_TAB.finditer(document_text):
        if tab.group("title") == title:
            return textwrap.dedent(tab.group("body"))
    raise HarnessError(f"Missing <Tab title={title!r}>")


def section_body(document_text: str, heading: str) -> str:
    """Return the body of a ``<Step title="...">``, or else under a Markdown heading."""
    for step in JSX_STEP.finditer(document_text):
        if step.group("title") == heading:
            return textwrap.dedent(step.group("body"))
    heading_pattern = re.compile(r"^(?P<level>#{1,6})\s+(?P<title>.+?)\s*#*\s*$")
    offsets: list[tuple[int, re.Match[str]]] = []
    in_fence = False
    offset = 0
    for line in document_text.splitlines(keepends=True):
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
        elif not in_fence and (match := heading_pattern.match(line.rstrip("\r\n"))):
            offsets.append((offset, match))
        offset += len(line)
    selected = next(
        ((position, match) for position, match in offsets if match.group("title") == heading),
        None,
    )
    if selected is None:
        raise HarnessError(f"Missing Markdown section {heading!r}")
    start, match = selected
    content_start = start + len(document_text[start:].splitlines(keepends=True)[0])
    level = len(match.group("level"))
    end = next(
        (
            position
            for position, next_match in offsets
            if position > start and len(next_match.group("level")) <= level
        ),
        len(document_text),
    )
    return document_text[content_start:end]


def code_fence(section: str, language: str, context: str, index: int = 0) -> str:
    aliases = {"javascript": {"javascript", "js", "typescript", "ts"}}
    aliases["python"] = {"python", "py"}
    aliases["dotnet"] = {"csharp", "cs", "dotnet"}
    accepted_languages = aliases.get(language, {language})
    matches = []
    for block in FENCE.finditer(section):
        if block.group("language").lower() in accepted_languages:
            matches.append(block.group("body").strip())
    if 0 <= index < len(matches):
        return matches[index]
    raise HarnessError(f"No {language} code block found in {context}")


def package_names(section: str, language: str) -> list[str]:
    """Read package requirements without executing commands from the page."""
    normalized = section.replace("\\\r\n", " ").replace("\\\n", " ")
    commands = {
        "python": PIP_COMMAND,
        "javascript": NPM_COMMAND,
        "go": GO_GET_COMMAND,
    }
    if language == "java":
        packages = [c for c in GRADLE_DEPENDENCY.findall(normalized) if c.count(":") >= 2]
        if not packages:
            raise HarnessError("Install section must contain Gradle dependency coordinates")
        return list(dict.fromkeys(packages))
    if language == "dotnet":
        packages = []
        for line in normalized.splitlines():
            match = DOTNET_ADD_PACKAGE.search(line.strip())
            if not match:
                continue
            tokens = shlex.split(match.group("args"))
            if not tokens:
                raise HarnessError("dotnet add package command is missing a package name")
            package = tokens[0]
            version = None
            for index, token in enumerate(tokens[1:], start=1):
                if token in {"--version", "-v"}:
                    if index + 1 >= len(tokens):
                        raise HarnessError(f"Package {package} has no version after {token}")
                    version = tokens[index + 1]
                    break
            packages.append(f"{package}@{version}" if version else package)
        unique = list(dict.fromkeys(packages))
        if not unique:
            raise HarnessError("Install section must contain a dotnet add package command")
        return unique
    install_command = commands[language]
    packages: list[str] = []
    for line in normalized.splitlines():
        command = line.strip()
        if not command or command.startswith("#"):
            continue
        match = install_command.search(command)
        if not match:
            continue
        for token in shlex.split(match.group("args")):
            if token.startswith("-"):
                continue
            # Index URLs and editable paths are not package names; requiring
            # explicit future adapters is safer than executing shell syntax.
            if token.startswith(("http://", "https://", "git+", ".", "/")):
                raise HarnessError(f"Unsupported pip requirement in docs install block: {token}")
            packages.append(token)
    unique = list(dict.fromkeys(packages))
    if not unique:
        raise HarnessError(f"Install section must contain a {language} dependency command")
    return unique


def component_setup(spec: IntegrationSpec, document_text: str, project: str) -> str:
    """Resolve Python setup snippets imported and rendered by the MDX page."""
    imported = {
        match.group("name"): match.group("path") for match in IMPORT.finditer(document_text)
    }
    snippets: list[str] = []
    for component in JSX_COMPONENT.finditer(document_text):
        name = component.group("name")
        if name not in imported:
            continue
        component_path = (spec.document.parent / imported[name]).resolve()
        try:
            component_path.relative_to(REPO_ROOT)
            component_text = component_path.read_text()
        except (ValueError, OSError) as exc:
            raise HarnessError(
                f"Could not resolve imported MDX component {imported[name]}: {exc}"
            ) from exc

        props = {
            item.group("name"): item.group("value")
            for item in JSX_ATTRIBUTE.finditer(component.group("props"))
        }
        project_name_prop = spec.setup.get("project_name_prop")
        if project_name_prop and project_name_prop in props:
            props[project_name_prop] = project
        elif project_name_prop and "${" + project_name_prop + "}" in component_text:
            raise HarnessError(
                f"Setup component is missing configured project name prop {project_name_prop!r}"
            )
        for block in EMBEDDED_CODE.finditer(component_text):
            if block.group("language").lower() != spec.setup.get("language", "python").lower():
                continue
            snippet = block.group("body")
            for prop, value in props.items():
                snippet = snippet.replace("${" + prop + "}", value)
            snippets.append(snippet.strip())
    if not snippets:
        raise HarnessError("No Python setup snippet was found in imported MDX components")
    return "\n\n".join(snippets)


def combine_go_files(setup: str, run: str) -> str:
    """Combine setup and run snippets into one Go file with one import block."""
    imports: list[str] = []
    bodies: list[str] = []
    for source in (setup, run):
        source = re.sub(r"(?m)^package\s+\w+\s*$", "", source)

        def collect_imports(match: re.Match[str]) -> str:
            for line in match.group(1).splitlines():
                import_line = line.strip()
                if import_line and import_line not in imports:
                    imports.append(import_line)
            return ""

        source = GO_IMPORT_BLOCK.sub(collect_imports, source)
        bodies.append(source.strip())

    for import_line in imports:
        if not GO_IMPORT_PATH.match(import_line):
            raise HarnessError(f"Unsupported Go import declaration: {import_line}")
    imports_block = "import (\n\t" + "\n\t".join(imports) + "\n)"
    return "package main\n\n" + imports_block + "\n\n" + "\n\n".join(bodies) + "\n"


def read_section(spec: IntegrationSpec, text: str, heading: str) -> str:
    """Return the section, narrowed to the spec's ``section_tab`` when it has one."""
    section = section_body(text, heading)
    if spec.section_tab is None:
        return section
    return tab_body(section, spec.section_tab)


def extract_example(spec: IntegrationSpec, project: str) -> tuple[list[str], dict[str, str]]:
    text = spec.document.read_text()
    if spec.tab is not None:
        text = tab_body(text, spec.tab)
    packages = package_names(read_section(spec, text, spec.install_section), spec.language)
    if spec.language == "python":
        packages = list(dict.fromkeys((*PYTHON_BASE_PACKAGES, *packages)))
    if spec.language == "java":
        java_files = spec.setup.get("java_files", [])
        if not java_files:
            raise HarnessError(f"Java integration {spec.id} must configure java_files")
        program = {}
        for file_spec in java_files:
            filename = file_spec["filename"]
            if (
                Path(filename).is_absolute()
                or ".." in Path(filename).parts
                or not filename.endswith(".java")
            ):
                raise HarnessError(f"Java filename must be a safe .java path: {filename!r}")
            section_names = file_spec.get("sections") or [file_spec["section"]]
            sections = [
                code_fence(section_body(text, section), "java", f"## {section}")
                for section in section_names
            ]
            source = "\n\n".join(sections)
            if file_spec.get("compose") == "main":
                imports, bodies = [], []
                for part in sections:
                    imports.extend(re.findall(r"(?m)^import\s+[^;]+;", part))
                    body = re.sub(r"(?m)^import\s+[^;]+;\s*", "", part)
                    body = re.sub(r"(?m)^package\s+[\w.]+;\s*", "", body)
                    bodies.append(body.strip())
                setup_body, run_body = bodies
                source = (
                    "\n".join(dict.fromkeys(imports))
                    + "\n\npublic class Main {\n"
                    + setup_body
                    + "\n\npublic static void main(String[] args) throws Exception {\n"
                    + run_body
                    + "\n}\n}\n"
                )
            program[filename] = source + "\n"
        return packages, program
    if spec.setup["source"] == "referenced_components":
        setup = component_setup(spec, text, project)
    else:
        setup = code_fence(
            read_section(spec, text, spec.setup_section),
            spec.language,
            f"## {spec.setup_section}",
            int(spec.setup.get("code_block_index", 0)),
        )
    run = (
        ""
        if spec.language == "dotnet"
        else code_fence(
            read_section(spec, text, spec.run_section),
            spec.language,
            f"## {spec.run_section}",
            int(spec.setup.get("run_code_block_index", 0)),
        )
    )

    if spec.language == "python":
        program: dict[str, str] = {}
        setup_filename = spec.setup.get("filename")
        if setup_filename:
            if Path(setup_filename).name != setup_filename:
                raise HarnessError(f"Setup filename must be a basename: {setup_filename!r}")
            program[setup_filename] = setup + "\n"
            sections = [run]
        else:
            sections = [setup, run]
        flush_code = spec.setup.get("flush_code", "").strip()
        if flush_code:
            sections.append(flush_code)
        program["example.py"] = "\n\n".join(sections)
    elif spec.language == "javascript":
        setup_filename = spec.setup.get("filename", "instrumentation.js")
        run_filename = spec.setup.get("run_filename", "example.js")
        if Path(setup_filename).name != setup_filename or Path(run_filename).name != run_filename:
            raise HarnessError("JavaScript filenames must be basenames")
        program = {setup_filename: setup, run_filename: run}
    elif spec.language == "go":
        program = {"main.go": combine_go_files(setup, run)}
    else:
        setup_filename = spec.setup.get("filename", "Program.cs")
        if Path(setup_filename).name != setup_filename:
            raise HarnessError(f"Setup filename must be a basename: {setup_filename!r}")
        program = {setup_filename: setup}
    for extra in spec.additional_sections:
        section = read_section(spec, text, extra["section"])
        filename = extra["filename"]
        if Path(filename).name != filename:
            raise HarnessError(f"Additional example filename must be a basename: {filename!r}")
        program[filename] = code_fence(
            section,
            extra.get("language", spec.language),
            extra["section"],
            int(extra.get("code_block_index", 0)),
        )
    return packages, program


def request_json(url: str, api_key: str | None) -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request, timeout=10) as response:
        payload = json.loads(response.read())
    if not isinstance(payload, dict):
        raise HarnessError(f"Expected a JSON object from {url}")
    return payload


def verify_phoenix_spans(
    spec: IntegrationSpec,
    endpoint: str,
    api_key: str | None,
    start_time: datetime,
    project: str,
) -> dict[str, Any]:
    """Poll the Phoenix spans API until a span satisfies the configured rules."""
    project_path = urllib.parse.quote(project, safe="")
    query = urllib.parse.urlencode(
        {
            "start_time": start_time.isoformat(),
            "limit": "100",
            "sort": "start_time",
            "order": "desc",
        }
    )
    url = f"{endpoint.rstrip('/')}/v1/projects/{project_path}/spans?{query}"
    rules = spec.verification
    required_kind = str(rules.get("span_kind", ""))
    required_attributes = tuple(rules.get("required_attributes", []))
    non_empty_attributes = tuple(rules.get("non_empty_attributes", []))
    expected_attributes = dict(rules.get("attributes", {}))
    deadline = time.monotonic() + float(rules.get("timeout_seconds", 45))
    last_error = "No matching span found yet"
    while time.monotonic() < deadline:
        try:
            payload = request_json(url, api_key)
            spans = payload.get("data", [])
            if not isinstance(spans, list):
                raise HarnessError("Phoenix spans response did not contain a data list")
            for span in spans:
                attrs = span.get("attributes", {})
                if required_kind and span.get("span_kind") != required_kind:
                    continue
                if not all(key in attrs for key in required_attributes):
                    continue
                if not all(attrs.get(key) for key in non_empty_attributes):
                    continue
                if any(attrs.get(key) != value for key, value in expected_attributes.items()):
                    continue
                return span
        except HarnessError:
            raise
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_error = str(exc)
        time.sleep(2)
    raise HarnessError(f"Timed out waiting for a matching Phoenix span: {last_error}")


def validate_output(spec: IntegrationSpec, stdout: str) -> None:
    if spec.output.get("require_non_empty") and not stdout.strip():
        raise HarnessError("Documented example produced no response text")
    required = spec.output.get("contains", [])
    missing = [value for value in required if value not in stdout]
    if missing:
        raise HarnessError(f"Example output did not contain required text: {missing!r}")
    patterns = spec.output.get("regex", [])
    invalid = [pattern for pattern in patterns if re.search(pattern, stdout, re.MULTILINE) is None]
    if invalid:
        raise HarnessError(f"Example output did not match required patterns: {invalid!r}")


def python_executable(venv: Path) -> Path:
    return venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run_example(
    spec: IntegrationSpec,
    packages: list[str],
    program: dict[str, str],
    endpoint: str,
    project: str,
    lint_only: bool = False,
) -> str:
    with tempfile.TemporaryDirectory(prefix=f"phoenix-doc-{spec.id}-") as temp_dir:
        temp = Path(temp_dir)
        env = os.environ.copy()
        env["PHOENIX_COLLECTOR_ENDPOINT"] = endpoint
        env["PHOENIX_PROJECT_NAME"] = project
        if api_key := env.get("PHOENIX_API_KEY"):
            # Phoenix-aware exporters read PHOENIX_API_KEY, while generic OTLP
            # exporters need the standard OTEL headers variable.
            encoded_api_key = urllib.parse.quote(api_key, safe="")
            env["OTEL_EXPORTER_OTLP_HEADERS"] = f"authorization=Bearer%20{encoded_api_key}"
            env["PHOENIX_CLIENT_HEADERS"] = f"authorization=Bearer%20{encoded_api_key}"
        if spec.id == "mastra-typescript":
            # Mastra's ArizeExporter expects the complete OTLP HTTP URL.
            env["PHOENIX_COLLECTOR_ENDPOINT"] = endpoint.rstrip("/") + "/v1/traces"
        if spec.id == "crewai-python":
            # CrewAI stores app data under the user's platform data directory.
            # Isolate that storage inside this disposable example environment.
            env["HOME"] = str(temp)
            env["CREWAI_STORAGE_DIR"] = "crewai-test"
        if spec.language == "python":
            uv = REPO_ROOT / "scripts/uv.sh"
            if not uv.is_file():
                raise HarnessError(f"Repository uv wrapper not found: {uv}")
            venv = temp / ".venv"
            subprocess.run(
                [uv, "venv", "--seed", "--python", spec.python_version, str(venv)],
                check=True,
                cwd=REPO_ROOT,
            )
            subprocess.run(
                [uv, "pip", "install", "--python", str(python_executable(venv)), *packages],
                check=True,
                cwd=temp,
            )
            for filename, source in program.items():
                (temp / filename).write_text(source)
            sample = temp / "example.py"
            command = (
                [str(python_executable(venv)), "-m", "py_compile", str(sample)]
                if lint_only
                else [str(python_executable(venv)), str(sample)]
            )
        elif spec.language == "javascript":
            (temp / "package.json").write_text('{"private":true,"type":"module"}\n')
            for filename, source in program.items():
                (temp / filename).write_text(source)
            env["npm_config_cache"] = os.environ.get(
                "NPM_CONFIG_CACHE", os.environ.get("npm_config_cache", str(temp / ".npm-cache"))
            )
            is_typescript = any(Path(filename).suffix in {".ts", ".tsx"} for filename in program)
            lint_packages = ["typescript", "@types/node"] if lint_only and is_typescript else []
            subprocess.run(
                [
                    "npm",
                    "install",
                    "--no-audit",
                    "--no-fund",
                    "--no-save",
                    *spec.npm_install_flags,
                    *packages,
                    *lint_packages,
                ],
                check=True,
                cwd=temp,
                env=env,
                timeout=600,
            )
            if lint_only:
                if is_typescript:
                    subprocess.run(
                        [
                            "npx",
                            "tsc",
                            "--noEmit",
                            "--skipLibCheck",
                            "--target",
                            "ES2022",
                            "--module",
                            "NodeNext",
                            "--moduleResolution",
                            "NodeNext",
                            "--types",
                            "node",
                            *program,
                        ],
                        check=True,
                        cwd=temp,
                        env=env,
                    )
                else:
                    for filename in program:
                        subprocess.run(["node", "--check", filename], check=True, cwd=temp, env=env)
                return ""
            command = ["node", "example.js"]
        elif spec.language == "java":
            source_root = temp / "src/main/java"
            source_root.mkdir(parents=True)
            for filename, source in program.items():
                target = source_root / filename
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_text(source)
            main_class = spec.setup.get("main_class")
            if not main_class:
                raise HarnessError(f"Java integration {spec.id} must configure main_class")
            java_agent_dependency = spec.setup.get("java_agent_dependency")
            if java_agent_dependency:
                packages = [package for package in packages if package != java_agent_dependency]
            dependencies = "\n".join(f'    implementation("{package}")' for package in packages)
            agent_configuration = (
                "configurations { javaAgent { transitive = false } }"
                if java_agent_dependency
                else ""
            )
            agent_dependency = (
                f'    javaAgent("{java_agent_dependency}")' if java_agent_dependency else ""
            )
            agent_task = (
                'tasks.named("run", JavaExec) {\n'
                '    doFirst { jvmArgs "-javaagent:${configurations.javaAgent.singleFile}" }\n'
                "}\n"
                if java_agent_dependency
                else ""
            )
            build_file = f"""plugins {{
    id "application"
}}

repositories {{
    mavenCentral()
}}

{agent_configuration}

dependencies {{
{dependencies}
{agent_dependency}
}}

tasks.withType(JavaCompile).configureEach {{
    options.compilerArgs += "-parameters"
}}

application {{
    mainClass = "{main_class}"
}}

{agent_task}
"""
            (temp / "build.gradle").write_text(build_file)
            (temp / "settings.gradle").write_text('rootProject.name = "integration-docs-test"\n')
            env["GRADLE_USER_HOME"] = os.environ.get(
                "GRADLE_USER_HOME", str(Path.home() / ".gradle")
            )
            command = (
                ["gradle", "--no-daemon", "--console=plain", "compileJava"]
                if lint_only
                else ["gradle", "--no-daemon", "--console=plain", "run"]
            )
        elif spec.language == "go":
            (temp / "main.go").write_text(program["main.go"])
            env["GOPATH"] = os.environ.get("GOPATH", str(temp / ".go-path"))
            env["GOMODCACHE"] = os.environ.get("GOMODCACHE", str(temp / ".go-mod-cache"))
            env["GOCACHE"] = os.environ.get("GOCACHE", str(temp / ".go-build-cache"))
            subprocess.run(["go", "mod", "init", "integration-docs-test"], check=True, cwd=temp)
            subprocess.run(
                ["go", "get", *packages],
                check=True,
                cwd=temp,
                env=env,
                timeout=600,
            )
            command = ["go", "vet", "./..."] if lint_only else ["go", "run", "."]
        else:
            env["DOTNET_CLI_HOME"] = str(temp / ".dotnet")
            env["NUGET_PACKAGES"] = str(temp / ".nuget" / "packages")
            env["NUGET_HTTP_CACHE_PATH"] = str(temp / ".nuget" / "http-cache")
            env["DOTNET_NOLOGO"] = "1"
            env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
            env["DOTNET_SKIP_FIRST_TIME_EXPERIENCE"] = "1"
            subprocess.run(
                ["dotnet", "new", "console", "--framework", "net10.0", "--no-restore"],
                check=True,
                cwd=temp,
                env=env,
                capture_output=True,
                text=True,
                timeout=120,
            )
            for filename, source in program.items():
                (temp / filename).write_text(source)
            for package in packages:
                name, separator, version = package.partition("@")
                command = ["dotnet", "add", "package", name]
                if separator:
                    command.extend(["--version", version])
                subprocess.run(
                    command,
                    check=True,
                    cwd=temp,
                    env=env,
                    capture_output=True,
                    text=True,
                    timeout=600,
                )
            command = ["dotnet", "build", "--no-restore"] if lint_only else ["dotnet", "run"]
        completed = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=300,
            env=env,
            cwd=temp,
        )
        return completed.stdout


def check_health(endpoint: str) -> None:
    request = urllib.request.Request(f"{endpoint.rstrip('/')}/healthz")
    with urllib.request.urlopen(request, timeout=10) as response:
        if response.status != 200:
            raise HarnessError(f"Phoenix health check returned HTTP {response.status}")


def project_name(spec: IntegrationSpec) -> str:
    suffix = os.environ.get("GITHUB_RUN_ID") or str(time.time_ns())
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT", "local")
    return f"integration-docs-{spec.id}-{suffix}-{attempt}"


def run_one(spec: IntegrationSpec, endpoint: str) -> dict[str, Any]:
    started = datetime.now(timezone.utc)
    project = project_name(spec)
    result: dict[str, Any] = {
        "id": spec.id,
        "document": str(spec.document.relative_to(REPO_ROOT)),
        "language": spec.language,
        "started_at": started.isoformat(),
        "phoenix_endpoint": endpoint,
        "project": project,
        "status": "fail",
    }
    route = skip_route(spec)
    if spec.language == "skip" and (not route or route[0] != "always_skip"):
        result.update(
            status="fail",
            error="Skip-only integration specs require an always_skip route",
            ended_at=datetime.now(timezone.utc).isoformat(),
        )
        return result
    if route and route[0] == "always_skip":
        result.update(
            status="skipped",
            reason=route[1].get("reason", "Configured to skip"),
            ended_at=datetime.now(timezone.utc).isoformat(),
        )
        return result
    try:
        packages, program = extract_example(spec, project)
        result["packages"] = packages
    except (HarnessError, OSError) as exc:
        result.update(status="fail", error=str(exc))
        result["ended_at"] = datetime.now(timezone.utc).isoformat()
        return result

    lint_only = bool(route and route[0] == "lint_only")
    env_requirements = list(spec.required_env)
    if route and route[0] == "skip_if_missing_env":
        env_requirements.extend(route[1].get("env_vars", []))
    env_requirements = list(dict.fromkeys(env_requirements))
    missing = [] if lint_only else [name for name in env_requirements if not os.environ.get(name)]
    if missing:
        result.update(
            status="skipped",
            reason=(
                route[1].get("reason", "Required credentials are not configured")
                if route and route[0] == "skip_if_missing_env"
                else f"Missing required environment variable(s): {', '.join(missing)}"
            ),
            ended_at=datetime.now(timezone.utc).isoformat(),
        )
        return result

    try:
        if not lint_only:
            check_health(endpoint)
        stdout = run_example(spec, packages, program, endpoint, project, lint_only=lint_only)
        if lint_only:
            result.update(
                status="skipped",
                reason=route[1].get("reason", "Lint-only: end-to-end execution is skipped"),
                ended_at=datetime.now(timezone.utc).isoformat(),
            )
            return result
        result["stdout"] = stdout.strip()
        validate_output(spec, stdout)
        span = verify_phoenix_spans(
            spec,
            endpoint,
            os.environ.get("PHOENIX_API_KEY"),
            started,
            project,
        )
        result.update(status="pass", span=span)
    except (
        HarnessError,
        OSError,
        subprocess.CalledProcessError,
        subprocess.TimeoutExpired,
    ) as exc:
        result["error"] = str(exc)
        if isinstance(exc, subprocess.CalledProcessError):
            result.update(
                command=str(exc.cmd),
                returncode=exc.returncode,
                stdout=exc.stdout,
                stderr=exc.stderr,
            )
    result["ended_at"] = datetime.now(timezone.utc).isoformat()
    return result


def summarize(records: list[dict[str, Any]], started: datetime) -> dict[str, Any]:
    statuses = {record["status"] for record in records}
    if "fail" in statuses:
        status = "fail"
    elif statuses == {"skipped"}:
        status = "skipped"
    else:
        status = "pass"
    return {
        "schema_version": 1,
        "started_at": started.isoformat(),
        "ended_at": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "counts": {
            name: sum(record["status"] == name for record in records)
            for name in ("pass", "fail", "skipped")
        },
        "integrations": records,
    }


def write_report(output_dir: Path, summary: dict[str, Any]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "integration-docs.json").write_text(json.dumps(summary, indent=2) + "\n")
    lines = [
        "# Integration documentation checks",
        "",
        f"Overall status: **{summary['status']}**",
        "",
        "| Integration | Document | Language | Status | Result |",
        "|---|---|---|---|---|",
    ]
    for record in summary["integrations"]:
        span = record.get("span", {})
        result = record.get("reason") or record.get("error")
        if span:
            result = f"{span.get('span_kind')} span `{span.get('name')}`"
            model = span.get("attributes", {}).get("llm.model_name")
            if model:
                result += f"; model `{model}`"
        result = str(result or "—").replace("|", "\\|").replace("\n", " ")
        lines.append(
            f"| `{record['id']}` | `{record['document']}` | {record['language']} "
            f"| **{record['status']}** | {result} |"
        )
    lines.append("")
    (output_dir / "integration-docs.md").write_text("\n".join(lines))


def select_specs(specs: list[IntegrationSpec], document: str | None) -> list[IntegrationSpec]:
    if document is None:
        return specs
    normalized = Path(document)
    if normalized.is_absolute():
        try:
            normalized = normalized.resolve().relative_to(REPO_ROOT)
        except ValueError as exc:
            raise HarnessError(f"Document {document!r} is outside the repository") from exc
    selected = [spec for spec in specs if spec.document.relative_to(REPO_ROOT) == normalized]
    if not selected:
        choices = ", ".join(str(spec.document.relative_to(REPO_ROOT)) for spec in specs)
        raise HarnessError(
            f"Document {document!r} is not enabled in integrations.json. "
            f"Configured documents: {choices}"
        )
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--doc", help="Run one configured integration document")
    selection.add_argument(
        "--docs-file", type=Path, help="JSON file containing configured document paths to run"
    )
    selection.add_argument("--list", action="store_true", help="List configured documents")
    parser.add_argument(
        "--shard", help="Run one deterministic shard, formatted as INDEX/TOTAL (1-based)"
    )
    parser.add_argument("--endpoint", default=os.environ.get("PHOENIX_ENDPOINT", DEFAULT_ENDPOINT))
    parser.add_argument(
        "--output-dir", type=Path, default=REPO_ROOT / "ci-results/integration-docs"
    )
    args = parser.parse_args()
    try:
        specs = load_specs()
        if args.doc:
            specs = select_specs(specs, args.doc)
        elif args.docs_file:
            try:
                documents = json.loads(args.docs_file.read_text())
            except (OSError, json.JSONDecodeError) as exc:
                raise HarnessError(f"Could not read docs file {args.docs_file}: {exc}") from exc
            if not isinstance(documents, list) or not all(
                isinstance(doc, str) for doc in documents
            ):
                raise HarnessError("Docs file must contain a JSON array of document paths")
            selected: list[IntegrationSpec] = []
            for document in documents:
                selected.extend(select_specs(specs, document))
            specs = list({spec.id: spec for spec in selected}.values())
        if args.list:
            for spec in specs:
                print(f"{spec.id}\t{spec.document.relative_to(REPO_ROOT)}\t{spec.language}")
            return 0
        if args.shard:
            try:
                index_text, total_text = args.shard.split("/", maxsplit=1)
                shard_index, shard_total = int(index_text), int(total_text)
            except (ValueError, TypeError) as exc:
                raise HarnessError("Shard must be formatted as INDEX/TOTAL") from exc
            if shard_total < 1 or shard_index < 1 or shard_index > shard_total:
                raise HarnessError("Shard index must be between 1 and the positive shard total")
            specs = [
                spec for index, spec in enumerate(specs) if index % shard_total == shard_index - 1
            ]
        start = datetime.now(timezone.utc)
        records = [run_one(spec, args.endpoint) for spec in specs]
        summary = summarize(records, start)
        write_report(args.output_dir, summary)
        print((args.output_dir / "integration-docs.md").read_text())
        return 1 if summary["status"] == "fail" else 0
    except HarnessError as exc:
        print(f"integration-docs: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
