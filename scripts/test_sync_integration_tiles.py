# /// script
# requires-python = ">=3.11"
# ///
import json
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import sync_integration_tiles
from sync_integration_tiles import (
    END,
    START,
    Section,
    TilesError,
    build_sections,
    render_snippet,
)


class BuildSectionsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = mock.patch.object(sync_integration_tiles, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write_docs_json(self, pages: list[object]) -> None:
        navigation = {
            "tabs": [
                {"tab": "Documentation", "pages": [{"group": "Tracing", "pages": ["docs/a"]}]},
                {"tab": "Integrations", "pages": pages},
            ]
        }
        (self.root / "docs.json").write_text(json.dumps({"navigation": navigation}))

    def write_page(self, path: str, text: str) -> None:
        target = self.root / f"{path}.mdx"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(textwrap.dedent(text).lstrip("\n"))

    def test_groups_become_sections_with_tile_names_and_languages(self) -> None:
        self.write_docs_json(
            [
                "docs/integrations",
                {"group": "LLM Providers", "pages": ["docs/openai"]},
                {"group": "Coding Agents", "pages": ["docs/cursor"]},
            ]
        )
        self.write_page(
            "docs/openai",
            """
            ---
            title: "OpenAI tracing"
            sidebarTitle: "OpenAI"
            ---
            <Tabs>
              <Tab title="Python">
                <Tabs><Tab title="uv">x</Tab><Tab title="Python">y</Tab></Tabs>
              </Tab>
              <Tab title="TypeScript" icon="js">z</Tab>
              <Tab title="Go">w</Tab>
            </Tabs>
            """,
        )
        self.write_page("docs/cursor", '---\ntitle: "Cursor"\n---\nSet it up.\n')

        self.assertEqual(
            build_sections(),
            [
                {
                    "label": "LLM Providers",
                    "tiles": [
                        {
                            "name": "OpenAI",
                            "href": "/docs/openai",
                            "languages": ["Python", "TypeScript", "Go"],
                        }
                    ],
                },
                {
                    "label": "Coding Agents",
                    "tiles": [{"name": "Cursor", "href": "/docs/cursor", "languages": []}],
                },
            ],
        )

    def test_languages_come_from_the_first_tabs_only(self) -> None:
        self.write_docs_json([{"group": "LLM Providers", "pages": ["docs/mistral"]}])
        self.write_page(
            "docs/mistral",
            """
            ---
            title: "Mistral"
            ---
            <Tabs>
              <Tab title="Python">x</Tab>
            </Tabs>

            ## Evaluate with Mistral

            <Tabs>
              <Tab title="Python">y</Tab>
              <Tab title="TypeScript">z</Tab>
            </Tabs>
            """,
        )

        self.assertEqual(build_sections()[0]["tiles"][0]["languages"], ["Python"])

    def test_nested_groups_flatten_into_their_section(self) -> None:
        self.write_docs_json(
            [{"group": "Platforms", "pages": [{"group": "Dify", "pages": ["docs/dify"]}]}]
        )
        self.write_page("docs/dify", '---\ntitle: "Dify"\n---\n')

        self.assertEqual(build_sections()[0]["tiles"][0]["href"], "/docs/dify")

    def test_a_listed_page_without_a_file_is_an_error(self) -> None:
        self.write_docs_json([{"group": "LLM Providers", "pages": ["docs/missing"]}])

        with self.assertRaises(TilesError):
            build_sections()


class RenderSnippetTestCase(unittest.TestCase):
    def test_replaces_only_the_data_between_the_markers(self) -> None:
        text = "before\n" + START + "  const sections = [];\n" + END + "after\n"
        sections: list[Section] = [{"label": "Sandboxes", "tiles": []}]

        rendered = render_snippet(text=text, sections=sections)

        self.assertTrue(rendered.startswith("before\n" + START))
        self.assertTrue(rendered.endswith(END + "after\n"))
        self.assertIn('"label": "Sandboxes"', rendered)

    def test_a_snippet_without_markers_is_an_error(self) -> None:
        with self.assertRaises(TilesError):
            render_snippet(text="export const IntegrationTiles = () => null;\n", sections=[])


if __name__ == "__main__":
    unittest.main()
