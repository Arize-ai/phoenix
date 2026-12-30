# Integration pages

An integration has one page, one level deep in the nav. The page covers every language the integration supports, one `<Tab>` per language. Every code block and install command on the page comes from an example in the repo that CI type-checks.

## Write the page

1. **Write the example.** Add one example per language. Each example reads `PHOENIX_COLLECTOR_ENDPOINT`, `PHOENIX_API_KEY`, `PHOENIX_PROJECT_NAME` and the provider's key from the environment, runs with no edits, and flushes its spans before it exits.
   - Python: `examples/docs/<page>/python/`, with a `pyproject.toml` whose `[project] dependencies` are what the reader installs. Name the project `docs-example-<page>`. The uv workspace in `examples/docs/` includes every `*/python` directory that its `pyproject.toml` does not `exclude`. An example whose dependencies clash with the others is a uv project of its own, as `examples/docs/README.md` describes. Run `python scripts/docs_examples.py lock` to lock the workspace and each excluded example.
   - TypeScript: `js/examples/docs/<page>/`, with a `package.json` named `docs-example-<page>`, a `typecheck` script (`tsc --noEmit`) and a `start` script. The code of the Evaluate section goes in `js/examples/docs/<page>/evals/`, a package named `docs-example-<page>-evals`. Use `workspace:*` for `@arizeai/phoenix-*` and `catalog:` for a third-party package that another example also uses. Run `pnpm install` in `js/`.
   - Go: `examples/docs/<page>/go/`, a module with `go.mod` and `go.sum`. If the page shows two programs, put the second one in its own file behind a `//go:build <name>` line, and the first behind `//go:build !<name>`.
2. **Type-check it**: `make typecheck-docs-examples`.
3. **Run it once** against a local Phoenix: `make run-docs-example EXAMPLE=<file or directory>`. Open the project in Phoenix and check that the spans the page promises are there.
4. **Mark the regions** the page shows with `# docs:start <name>` and `# docs:end <name>` (`//` in TypeScript and Go). Show whole files when the reader saves them as files, such as `instrumentation.ts`.
5. **Sync**: put a marker on the line before each fence, then run `make sync-docs-snippets`.
   - Code: `{/* snippet: <repo path>#<region> */}`.
   - Install command: `{/* install: <path to pyproject.toml, package.json or go.mod> */}`. Phoenix packages render without a version. Third-party packages render with a version only when the manifest pins one tighter than a lower bound.

## Page template

The page starts with its frontmatter and a one-sentence description of what the integration traces. Then a facts table, then the tabs. Each tab holds the same four steps with the same titles. Notes about versions go in the step they apply to, before the code.

````mdx
---
title: "Anthropic"
description: "Trace calls to Claude through the Anthropic SDK, and use Claude as the model for your evaluators."
---

| Languages | Traces | Instrumentation |
| --- | --- | --- |
| Python · TypeScript · Go | LLM spans | [OpenInference](https://github.com/Arize-ai/openinference) |

<Tabs>
  <Tab title="Python" icon="python">
    <Steps>
      <Step title="Install">
        {/* install: examples/docs/anthropic/python/pyproject.toml */}
        ```bash
        ```
      </Step>
      <Step title="Connect to Phoenix">
        One sentence on what the code does and which environment variables it reads.

        {/* snippet: examples/docs/anthropic/python/app.py#connect */}
        ```python
        ```
      </Step>
      <Step title="Run your app">
        {/* snippet: examples/docs/anthropic/python/app.py#run */}
        ```python
        ```
      </Step>
      <Step title="See the trace">
        What the reader finds in Phoenix: the span kinds and the attributes that matter.
      </Step>
    </Steps>
  </Tab>
  <Tab title="TypeScript" icon="js">
    ...
  </Tab>
  <Tab title="Go" icon="golang">
    ...
  </Tab>
</Tabs>

## Evaluate with Anthropic

## Related

<Columns cols={2}>
  <Card title="Claude Agent SDK" href="/docs/phoenix/integrations/..." img="https://storage.googleapis.com/arize-phoenix-assets/assets/images/docs-cards/integrations/..." />
</Columns>
````

- **Tabs**: one per language, in the order Python, TypeScript, Go, then others. Leave out a language the integration does not support.
- **Steps**: Install, Connect to Phoenix, Run your app, See the trace. Use these titles in every tab.
- **Further sections in a tab**: a feature that only some readers use, such as a second API, goes after `</Steps>` in the tab, as a `###` heading with its own code from the example.
- **Evaluate with &lt;provider&gt;**: only for a provider that `phoenix.evals` or `@arizeai/phoenix-evals` can use as a judge model. Give it a Python tab and a TypeScript tab, each with its install command and code from an example. The TypeScript code has its own package, so that its install command lists only the evals packages.
- **Related**: other integrations a reader of this page is likely to need, as `<Card>`s in `<Columns>`. Use the card art that `cards.py` generates (see [card-images.md](card-images.md)).
- **Resources**: leave out. Link the instrumentation package from the facts table and the SDK from the description.
- Use only Mintlify's built-in components.

## When you merge or move a page

- Update `docs.json`. An integration is one page entry, not a group.
- Add a redirect in `docs.json` from every removed URL to the new page.
- Update the links to the old URLs across `docs/`, and the entries in `docs/phoenix/llms.txt`.
- Repoint the page's entries in `scripts/testing/integration_docs/integrations.json`. Give each entry the `tab` it tests; its sections are then the step titles in that tab.
