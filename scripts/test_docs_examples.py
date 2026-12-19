# /// script
# requires-python = ">=3.11"
# ///
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import docs_examples
from docs_examples import build_run_command, partition_python_members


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


class PartitionPythonMembersTestCase(unittest.TestCase):
    def test_members_without_conflicts_share_one_environment(self) -> None:
        self.assertEqual(
            partition_python_members(["anthropic", "openai", "groq"], []),
            [["anthropic", "openai", "groq"]],
        )

    def test_conflicting_members_get_separate_environments(self) -> None:
        conflicts = [{"semantic-kernel", "anthropic"}, {"semantic-kernel", "openai"}]
        self.assertEqual(
            partition_python_members(["anthropic", "groq", "openai", "semantic-kernel"], conflicts),
            [["anthropic", "groq", "openai"], ["semantic-kernel"]],
        )

    def test_a_member_joins_the_first_environment_it_fits(self) -> None:
        conflicts = [{"a", "b"}, {"a", "c"}, {"b", "d"}]
        self.assertEqual(
            partition_python_members(["a", "b", "c", "d"], conflicts),
            [["a", "d"], ["b", "c"]],
        )

    def test_a_conflict_of_three_needs_all_three(self) -> None:
        conflicts = [{"a", "b", "c"}]
        self.assertEqual(
            partition_python_members(["a", "b", "c"], conflicts),
            [["a", "b"], ["c"]],
        )


if __name__ == "__main__":
    unittest.main()
