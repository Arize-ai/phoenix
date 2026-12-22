# /// script
# requires-python = ">=3.11"
# ///
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import docs_examples
from docs_examples import build_run_command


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


if __name__ == "__main__":
    unittest.main()
