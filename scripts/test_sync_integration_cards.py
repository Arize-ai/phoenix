# /// script
# requires-python = ">=3.11"
# ///
import json
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

import sync_integration_cards
from sync_integration_cards import (
    CARD_MANIFEST,
    END,
    START,
    CardsError,
    Section,
    build_sections,
    render_page,
)

FACTS_TABLE = """
| Languages | Traces | Instrumentation |
| --- | --- | --- |
| {languages} | LLM spans | OpenInference |
"""


class BuildSectionsTestCase(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        patcher = mock.patch.object(sync_integration_cards, "REPO_ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.write_card_manifest(["cursor", "dify", "mistral", "openai"])

    def write_card_manifest(self, logos: list[str]) -> None:
        manifest = self.root / CARD_MANIFEST
        manifest.parent.mkdir(parents=True, exist_ok=True)
        manifest.write_text(
            "".join(f'[integrations.{logo}]\nlogo = "{logo}"\n\n' for logo in logos)
        )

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

    def test_groups_become_sections_of_cards_in_alphabetical_order(self) -> None:
        self.write_docs_json(
            [
                "docs/integrations",
                {"group": "LLM Providers", "pages": ["docs/openai", "docs/mistralai"]},
                {"group": "Coding Agents", "pages": ["docs/cursor"]},
            ]
        )
        self.write_page(
            "docs/openai",
            '---\ntitle: "OpenAI tracing"\nsidebarTitle: "OpenAI"\n---\n'
            + FACTS_TABLE.format(languages="Python · TypeScript · Go"),
        )
        self.write_page(
            "docs/mistralai",
            '---\ntitle: "Mistral AI"\n---\n' + FACTS_TABLE.format(languages="Python"),
        )
        self.write_page("docs/cursor", '---\ntitle: "Cursor"\n---\nSet it up.\n')

        self.assertEqual(
            build_sections(),
            [
                {
                    "label": "LLM Providers",
                    "cards": [
                        {
                            "title": "Mistral AI",
                            "href": "/docs/mistralai",
                            "logo": "mistral",
                            "languages": ["Python"],
                        },
                        {
                            "title": "OpenAI",
                            "href": "/docs/openai",
                            "logo": "openai",
                            "languages": ["Python", "TypeScript", "Go"],
                        },
                    ],
                },
                {
                    "label": "Coding Agents",
                    "cards": [
                        {
                            "title": "Cursor",
                            "href": "/docs/cursor",
                            "logo": "cursor",
                            "languages": [],
                        }
                    ],
                },
            ],
        )

    def test_languages_come_from_the_facts_table_not_from_tabs(self) -> None:
        self.write_docs_json([{"group": "Coding Agents", "pages": ["docs/cursor", "docs/dify"]}])
        self.write_page(
            "docs/cursor",
            """
            ---
            title: "Cursor"
            ---
            ## Agent SDK setup

            <Tabs>
              <Tab title="Python">x</Tab>
              <Tab title="TypeScript">y</Tab>
            </Tabs>
            """,
        )
        self.write_page(
            "docs/dify", '---\ntitle: "Dify"\n---\n' + FACTS_TABLE.format(languages="No code")
        )

        cards = build_sections()[0]["cards"]

        self.assertEqual([card["languages"] for card in cards], [[], []])

    def test_nested_groups_flatten_into_their_section(self) -> None:
        self.write_docs_json(
            [{"group": "Platforms", "pages": [{"group": "Dify", "pages": ["docs/dify"]}]}]
        )
        self.write_page("docs/dify", '---\ntitle: "Dify"\n---\n')

        self.assertEqual(build_sections()[0]["cards"][0]["href"], "/docs/dify")

    def test_a_page_without_a_brand_mark_is_an_error(self) -> None:
        self.write_docs_json([{"group": "Platforms", "pages": ["docs/langflow"]}])
        self.write_page("docs/langflow", '---\ntitle: "Langflow"\n---\n')

        with self.assertRaisesRegex(CardsError, r"\[integrations\.langflow\]"):
            build_sections()

    def test_a_listed_page_without_a_file_is_an_error(self) -> None:
        self.write_docs_json([{"group": "LLM Providers", "pages": ["docs/missing"]}])

        with self.assertRaises(CardsError):
            build_sections()


class RenderPageTestCase(unittest.TestCase):
    def test_writes_a_heading_and_a_card_group_per_section_between_the_markers(self) -> None:
        text = "before\n" + START + "stale\n" + END + "after\n"
        sections: list[Section] = [
            {
                "label": "LLM Providers",
                "cards": [
                    {
                        "title": "OpenAI",
                        "href": "/docs/openai",
                        "logo": "openai",
                        "languages": ["Python", "Go"],
                    },
                    {"title": "Cursor", "href": "/docs/cursor", "logo": "cursor", "languages": []},
                ],
            }
        ]

        rendered = render_page(text=text, sections=sections)

        self.assertTrue(rendered.startswith("before\n" + START))
        self.assertTrue(rendered.endswith(END + "after\n"))
        self.assertNotIn("stale", rendered)
        self.assertIn("## LLM Providers\n\n<CardGroup cols={3}>\n", rendered)
        self.assertIn(
            '  <Card title="OpenAI" img="https://storage.googleapis.com/arize-phoenix-assets/'
            'assets/images/docs-cards/integrations/openai.avif" href="/docs/openai">\n'
            "    Python · Go\n  </Card>\n",
            rendered,
        )
        self.assertIn('href="/docs/cursor" />\n', rendered)

    def test_a_page_without_markers_is_an_error(self) -> None:
        with self.assertRaises(CardsError):
            render_page(text="no markers\n", sections=[])


if __name__ == "__main__":
    unittest.main()
