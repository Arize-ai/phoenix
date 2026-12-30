import tempfile
import textwrap
import unittest
from pathlib import Path

from run import HarnessError, IntegrationSpec, extract_example, section_body

PAGE = textwrap.dedent(
    """
    ---
    title: "Demo"
    ---

    <Tabs>
      <Tab title="Python" icon="python">
        <Steps>
          <Step title="Install">
            ```bash
            pip install demo-python
            ```
          </Step>
          <Step title="Connect to Phoenix">
            ```python
            from phoenix.otel import register

            tracer_provider = register()
            ```
          </Step>
          <Step title="Run your app">
            ```python
            print("python")
            ```
          </Step>
        </Steps>
      </Tab>
      <Tab title="TypeScript" icon="js">
        <Steps>
          <Step title="Install">
            ```bash
            npm install demo-typescript
            ```
          </Step>
          <Step title="Connect to Phoenix">
            ```typescript
            export const provider = 1;
            ```
          </Step>
          <Step title="Run your app">
            ```typescript
            console.log("typescript");
            ```
          </Step>
        </Steps>
      </Tab>
    </Tabs>
    """
)


def build_spec(
    *, document: Path, language: str, tab: str | None, section_tab: str | None = None
) -> IntegrationSpec:
    return IntegrationSpec(
        id="demo",
        document=document,
        language=language,
        install_section="Install",
        run_section="Run your app",
        setup_section="Connect to Phoenix",
        required_env=(),
        python_version="3.11",
        npm_install_flags=(),
        setup={"source": "section_code", "language": language},
        output={},
        verification={"kind": "phoenix_spans"},
        additional_sections=(),
        tab=tab,
        section_tab=section_tab,
    )


class TestTabbedPages(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.document = Path(directory.name) / "page.mdx"
        self.document.write_text(PAGE)

    def test_extracts_each_tab_from_its_steps(self) -> None:
        python_packages, python_program = extract_example(
            build_spec(document=self.document, language="python", tab="Python"), "project"
        )
        javascript_packages, javascript_program = extract_example(
            build_spec(document=self.document, language="javascript", tab="TypeScript"),
            "project",
        )

        self.assertIn("demo-python", python_packages)
        self.assertEqual(
            python_program["example.py"],
            'from phoenix.otel import register\n\ntracer_provider = register()\n\nprint("python")',
        )
        self.assertEqual(javascript_packages, ["demo-typescript"])
        self.assertEqual(
            javascript_program,
            {
                "instrumentation.js": "export const provider = 1;",
                "example.js": 'console.log("typescript");',
            },
        )

    def test_reports_a_missing_tab(self) -> None:
        with self.assertRaisesRegex(HarnessError, "Missing <Tab title='Go'>"):
            extract_example(build_spec(document=self.document, language="go", tab="Go"), "p")

    def test_section_tab_reads_one_tab_inside_each_section(self) -> None:
        document = self.document.with_name("evaluate.mdx")
        document.write_text(
            textwrap.dedent(
                """
                ## Install

                <Tabs>
                  <Tab title="Python" icon="python">
                    ```bash
                    pip install demo-evals
                    ```
                  </Tab>
                  <Tab title="TypeScript" icon="js">
                    ```bash
                    npm install demo-evals
                    ```
                  </Tab>
                </Tabs>

                ## Connect to Phoenix

                <Tabs>
                  <Tab title="Python" icon="python">
                    ```python
                    judge = "python"
                    ```
                  </Tab>
                  <Tab title="TypeScript" icon="js">
                    ```typescript
                    const judge = "typescript";
                    ```
                  </Tab>
                </Tabs>

                ## Run your app

                <Tabs>
                  <Tab title="Python" icon="python">
                    ```python
                    print(judge)
                    ```
                  </Tab>
                </Tabs>
                """
            )
        )

        packages, program = extract_example(
            build_spec(document=document, language="python", tab=None, section_tab="Python"),
            "project",
        )

        self.assertIn("demo-evals", packages)
        self.assertEqual(program["example.py"], 'judge = "python"\n\nprint(judge)')

    def test_headings_still_select_sections(self) -> None:
        text = "## Install\n\n```bash\npip install demo\n```\n\n## Run\n\nbody\n"

        self.assertEqual(section_body(text, "Install"), "\n```bash\npip install demo\n```\n\n")


if __name__ == "__main__":
    unittest.main()
