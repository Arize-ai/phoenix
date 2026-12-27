# /// script
# requires-python = ">=3.11"
# ///
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import sync_docs_snippets
from sync_docs_snippets import process


class SyncTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = mock.patch.object(sync_docs_snippets, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        sync_docs_snippets.regions.cache_clear()

    def write(self, path: str, text: str) -> Path:
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(textwrap.dedent(text).lstrip("\n"))
        return target

    def sync_block(self, marker: str, *, fence: str = "bash", indent: str = "") -> list[str]:
        """Sync one marked block in a page and return the lines inside its fence."""
        doc = self.root / "docs/page.mdx"
        doc.parent.mkdir(parents=True, exist_ok=True)
        doc.write_text(f"{indent}{marker}\n{indent}```{fence}\n{indent}stale\n{indent}```\n")
        count, problems = process(doc, check=False)
        self.assertEqual((count, problems), (1, []))
        return doc.read_text().splitlines()[2:-1]


class TestInstallPython(SyncTestCase):
    def test_renders_workspace_sources_bare_and_quotes_tight_pins_and_extras(self) -> None:
        self.write(
            "examples/docs/pyproject.toml",
            """
            [tool.uv.workspace]
            members = ["*/python"]

            [tool.uv.sources]
            arize-phoenix-otel = { path = "../../packages/phoenix-otel", editable = true }
            """,
        )
        self.write(
            "examples/docs/anthropic/python/pyproject.toml",
            """
            [project]
            name = "docs-example-anthropic"
            version = "0.0.0"
            dependencies = [
              "arize-phoenix-otel>=0.17",
              "openinference-instrumentation-anthropic",
              "anthropic>=1.14.0",
              "langchain[anthropic]>=1.0",
              "numpy<3",
              "pandas>=2,<3",
            ]
            """,
        )

        block = self.sync_block("{/* install: examples/docs/anthropic/python/pyproject.toml */}")

        self.assertEqual(
            block,
            [
                "pip install arize-phoenix-otel openinference-instrumentation-anthropic"
                " anthropic 'langchain[anthropic]' 'numpy<3' 'pandas>=2,<3'"
            ],
        )

    def test_member_sources_count_as_workspace_packages(self) -> None:
        self.write(
            "examples/docs/demo/python/pyproject.toml",
            """
            [project]
            name = "demo"
            version = "0.0.0"
            dependencies = ["arize-phoenix-client==5.0.0"]

            [tool.uv.sources]
            arize-phoenix-client = { path = "../../../../packages/phoenix-client" }
            """,
        )

        block = self.sync_block("{/* install: examples/docs/demo/python/pyproject.toml */}")

        self.assertEqual(block, ["pip install arize-phoenix-client"])

    def test_excluded_projects_get_no_workspace_sources(self) -> None:
        self.write(
            "examples/docs/pyproject.toml",
            """
            [tool.uv.workspace]
            members = ["*/python"]
            exclude = ["demo/python"]

            [tool.uv.sources]
            arize-phoenix-evals = { path = "../../packages/phoenix-evals", editable = true }
            """,
        )
        self.write(
            "examples/docs/demo/python/pyproject.toml",
            """
            [project]
            name = "demo"
            version = "0.0.0"
            dependencies = ["arize-phoenix-evals<3"]
            """,
        )

        block = self.sync_block("{/* install: examples/docs/demo/python/pyproject.toml */}")

        self.assertEqual(block, ["pip install 'arize-phoenix-evals<3'"])

    def test_renders_a_dependency_group(self) -> None:
        self.write(
            "examples/docs/demo/python/pyproject.toml",
            """
            [project]
            name = "demo"
            version = "0.0.0"
            dependencies = ["openai"]

            [dependency-groups]
            evals = ["arize-phoenix-evals", "anthropic>=1.14.0"]
            """,
        )

        block = self.sync_block("{/* install: examples/docs/demo/python/pyproject.toml#evals */}")

        self.assertEqual(block, ["pip install arize-phoenix-evals anthropic"])


class TestInstallNpm(SyncTestCase):
    def test_renders_workspace_catalog_and_caret_bare_and_quotes_other_specs(self) -> None:
        self.write(
            "js/examples/docs/openai/package.json",
            """
            {
              "dependencies": {
                "@arizeai/phoenix-otel": "workspace:*",
                "openai": "catalog:",
                "@langchain/core": "catalog:langchain",
                "zod": "^4.0.0",
                "@opentelemetry/api": "~1.9.0",
                "@opentelemetry/sdk-trace-node": "2.12.0"
              },
              "devDependencies": { "typescript": "catalog:" }
            }
            """,
        )

        block = self.sync_block(
            "{/* install: js/examples/docs/openai/package.json */}", indent="    "
        )

        self.assertEqual(
            block,
            [
                "    npm install @arizeai/phoenix-otel openai @langchain/core zod"
                " '@opentelemetry/api@~1.9.0' @opentelemetry/sdk-trace-node@2.12.0"
            ],
        )


class TestInstallGo(SyncTestCase):
    def test_renders_one_go_get_per_direct_requirement(self) -> None:
        self.write(
            "examples/docs/openai/go/go.mod",
            """
            module example.com/docs/openai

            go 1.25

            require github.com/openai/openai-go/v3 v3.73.0

            require (
                go.opentelemetry.io/otel v1.40.0
                go.opentelemetry.io/otel/sdk v1.40.0 // indirect
            )

            require (
                github.com/tidwall/gjson v1.18.0 // indirect
            )
            """,
        )

        block = self.sync_block("{/* install: examples/docs/openai/go/go.mod */}")

        self.assertEqual(
            block, ["go get github.com/openai/openai-go/v3", "go get go.opentelemetry.io/otel"]
        )


class TestMarkers(SyncTestCase):
    def test_snippet_markers_still_copy_regions(self) -> None:
        self.write(
            "examples/docs/demo/python/app.py",
            """
            import os
            # docs:start call
            print(os.getcwd())
            # docs:end call
            """,
        )

        block = self.sync_block(
            "{/* snippet: examples/docs/demo/python/app.py#call */}", fence="python", indent="  "
        )

        self.assertEqual(block, ["  print(os.getcwd())"])

    def test_check_reports_a_stale_install_block(self) -> None:
        self.write("js/examples/docs/demo/package.json", '{"dependencies": {"openai": "catalog:"}}')
        doc = self.write(
            "docs/page.mdx",
            """
            {/* install: js/examples/docs/demo/package.json */}
            ```bash
            npm install openai @anthropic-ai/sdk
            ```
            """,
        )

        count, problems = process(doc, check=True)

        self.assertEqual(count, 1)
        self.assertEqual(
            problems, ["docs/page.mdx:2: block differs from js/examples/docs/demo/package.json"]
        )

    def test_rejects_unknown_manifests_and_regions(self) -> None:
        self.write("examples/docs/demo/requirements.txt", "openai\n")
        self.write("examples/docs/demo/go.mod", "module demo\n\nrequire example.com/a v1.0.0\n")
        doc = self.write(
            "docs/page.mdx",
            """
            {/* install: examples/docs/demo/requirements.txt */}
            ```bash
            ```

            {/* install: examples/docs/demo/go.mod#deps */}
            ```bash
            ```
            """,
        )

        _, problems = process(doc, check=True)

        self.assertEqual(len(problems), 2)
        self.assertIn("need a pyproject.toml, package.json or go.mod", problems[0])
        self.assertIn("only a pyproject.toml install marker takes a #group", problems[1])


if __name__ == "__main__":
    unittest.main()
