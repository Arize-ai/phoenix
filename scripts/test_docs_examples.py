# /// script
# requires-python = ">=3.11"
# ///
import re
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import docs_examples
from docs_examples import build_run_command, list_python_members, list_standalone_python_projects


class GoBuildTagsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = mock.patch.object(docs_examples, "PYTHON_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.module = self.root / "demo" / "go"
        self.module.mkdir(parents=True)
        (self.module / "go.mod").write_text("module demo\n")
        for name, constraint in (("main.go", "!stream"), ("stream.go", "stream")):
            (self.module / name).write_text(
                textwrap.dedent(
                    f"""
                    //go:build {constraint}

                    package main
                    """
                ).lstrip()
            )

    def test_runs_the_file_behind_a_negated_tag_without_tags(self) -> None:
        command, cwd = build_run_command(self.module / "main.go")
        self.assertEqual((command, cwd), (["go", "run", "."], self.module))

    def test_runs_the_file_behind_a_tag_with_that_tag(self) -> None:
        command, cwd = build_run_command(self.module / "stream.go")
        self.assertEqual((command, cwd), (["go", "run", "-tags=stream", "."], self.module))


class PythonProjectsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = mock.patch.object(docs_examples, "PYTHON_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.root / "pyproject.toml").write_text(
            textwrap.dedent(
                """
                [tool.uv.workspace]
                members = ["*/python"]
                exclude = ["crewai/python"]
                """
            )
        )
        for page in ("anthropic", "crewai", "openai"):
            project = self.root / page / "python"
            project.mkdir(parents=True)
            (project / "pyproject.toml").write_text(f'[project]\nname = "docs-example-{page}"\n')
            (project / "app.py").write_text("")

    def test_excluded_examples_are_standalone_projects(self) -> None:
        self.assertEqual(list_standalone_python_projects(), [self.root / "crewai" / "python"])

    def test_members_leave_out_the_standalone_projects(self) -> None:
        self.assertEqual(
            list_python_members(),
            [self.root / "anthropic" / "python", self.root / "openai" / "python"],
        )

    def test_runs_an_example_in_its_own_project(self) -> None:
        command, cwd = build_run_command(self.root / "crewai" / "python")
        self.assertEqual(cwd, self.root / "crewai" / "python")
        self.assertEqual(command[-2:], ["python", "app.py"])


class DependabotTestCase(unittest.TestCase):
    def test_dependabot_bumps_every_python_lock(self) -> None:
        config = (docs_examples.REPO_ROOT / ".github" / "dependabot.yml").read_text()
        uv_entry = config.split('package-ecosystem: "uv"', 1)[1].split("package-ecosystem", 1)[0]
        directories = set(re.findall(r'- "(/examples/docs[^"]*)"', uv_entry))
        projects = [docs_examples.PYTHON_ROOT, *list_standalone_python_projects()]
        expected = {"/" + str(project.relative_to(docs_examples.REPO_ROOT)) for project in projects}
        self.assertEqual(directories, expected)


if __name__ == "__main__":
    unittest.main()
