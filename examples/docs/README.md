# Docs examples

The runnable code behind the code blocks in the Phoenix docs. Each page that shows code has an example, one per language:

| Language | Where | Toolchain |
| --- | --- | --- |
| Python | `examples/docs/<page>/python/` | A member of the uv workspace in this directory, which shares one `uv.lock` |
| TypeScript | `js/examples/docs/<page>/`, and `js/examples/docs/<page>/evals/` for the page's Evaluate section | Members of the pnpm workspace in `js/` |
| Go | `examples/docs/<page>/go/` | A plain Go module |

The examples use the Phoenix packages from this checkout: Python through the path sources in `pyproject.toml`, TypeScript through `workspace:*`. Third-party versions come from `uv.lock`, the pnpm catalog in `js/pnpm-workspace.yaml`, and each Go module's `go.sum`.

| Page | Python | TypeScript |
| --- | --- | --- |
| [Set up tracing](https://arize.com/docs/phoenix/get-started/get-started-tracing) | `quickstarts/python/observe.py` | `js/examples/docs/quickstarts/instrumentation.ts`, `app.ts` |
| [Run experiments](https://arize.com/docs/phoenix/get-started/get-started-experiments) | `quickstarts/python/evaluate.py` | `js/examples/docs/quickstarts/evaluate.ts` |
| [Evaluate a Prompt Change in Code](https://arize.com/docs/phoenix/datasets-and-experiments/how-to-experiments/evaluate-a-prompt-change) | `quickstarts/python/experiment.py` | `js/examples/docs/quickstarts/experiment.ts` |

## Run an example

Start Phoenix (`uvx arize-phoenix serve`) and export the provider key that the example uses, such as `OPENAI_API_KEY`. Then run:

```bash
make run-docs-example EXAMPLE=examples/docs/quickstarts/python/observe.py
make run-docs-example EXAMPLE=js/examples/docs/quickstarts/app.ts
```

`EXAMPLE` is an example's file or directory. A directory runs `app.py` (Python), the `start` script (TypeScript) or `go run .` (Go). The examples read `PHOENIX_COLLECTOR_ENDPOINT` (default `http://localhost:6006`), `PHOENIX_API_KEY` and `PHOENIX_PROJECT_NAME` from the environment, and flush their spans before they exit. The quickstarts set `http://localhost:6006` in code, because their guides teach that line.

## Change an example

1. Edit the example, then type-check every example: `make typecheck-docs-examples`.
2. Run it once against a local Phoenix and look at its spans.
3. Mark the lines a page shows with `docs:start <name>` and `docs:end <name>` comments.
4. Copy the code and install commands into the pages: `make sync-docs-snippets`. CI runs `make check-docs-snippets` and fails when a page drifts from its example.

If a new Python example needs versions that another example cannot install with, declare the two members as conflicting in `[tool.uv] conflicts` in `pyproject.toml`, with a comment that says why. uv then resolves them apart, and the type-check checks them in separate environments.

`uv run --script scripts/sync_docs_snippets.py --help` explains the page markers. The phoenix-docs skill has the integration page template.
