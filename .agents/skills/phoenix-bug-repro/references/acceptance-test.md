# Acceptance test

A script that shows a behavior the way a user meets it: it drives a real entry point against a running Phoenix server and reads back what the user would see. Run it once before the change and once after, unchanged. The difference between the two outputs is the evidence.

## Pick the entry point

Use the entry point the report describes:

- An OTLP export of spans, through `phoenix.otel` or OpenTelemetry directly.
- A REST or GraphQL request.
- A `px` command.
- A Python or TypeScript client call.
- The UI.

All of these talk to a server, so start one. A client or `px` change only shows that it works through what the server ends up holding, so read the result back through the REST API, GraphQL or `px`.

The one exception is code that never reaches a server, such as an evaluator template in `phoenix-evals`. Test it with a script that calls the package's public API from the working tree, and start no server.

## Run the working tree, not a published package

- **Python packages** under `packages/` are editable installs in the project environment. Run scripts with `uv run python <script>` from the repo root.
- **TypeScript packages and `px`**: build the package first, then use that build, not a globally installed copy.

  ```bash
  pnpm -C js/packages/<package> build
  node js/packages/phoenix-cli/build/index.js <args>   # in place of px
  ```

- **The UI**: the server mounts the frontend only if the build exists when the server starts. Run `make build-frontend` before starting the server.

## Start a server

Give the server its own storage and ports, so it can't collide with another server on the machine or read data from an earlier run. Run `make setup` first if the dependencies are missing.

```bash
export PHOENIX_WORKING_DIR=$(mktemp -d)
export PHOENIX_PORT=6016 PHOENIX_GRPC_PORT=4327   # any free ports
uv run phoenix serve &
until curl -sf "http://127.0.0.1:$PHOENIX_PORT/healthz"; do sleep 1; done
```

Use SQLite unless the report is about PostgreSQL. For PostgreSQL, set `PHOENIX_SQL_DATABASE_URL` to a new, empty database. Stop the server when the run is done.

## Write the script

Put it in a scratch directory outside the checkout, such as `$(mktemp -d)/acceptance-<issue>/`, so it never joins the test suite and still exists for the rerun. Point it at the server through `PHOENIX_BASE_URL` or the port variables, never a hard-coded address, so it runs unchanged against both trees.

- **For the UI**: drive the page with the browser automation you have, and use the `phoenix-ui-capture` skill for the media. Take the output path as an argument (`before.png` now, `after.png` later). End with a screenshot and the page's visible text, so the output can be quoted, then close the browser session. If no browser is available, exercise the behavior through the REST or GraphQL API, and report the UI steps as not verified.
- **For everything else**: a Python or shell script that drives the entry point and prints what it reads back.

Seed the data the script needs inside the script, through the same public entry points a user would use. Don't write to the database directly.

## Run before the change

Run the script on the unchanged tree and keep the output that shows the behavior, or its absence. If the server or the script can't run, keep the error: it goes in the report as not verified.

## Rerun after the change

1. Stop the server and give the rerun fresh storage: a new `PHOENIX_WORKING_DIR` for SQLite, or a new empty database for PostgreSQL. Otherwise the after output can contain rows the old server wrote.
2. Rebuild what the change touched: `make build-frontend` when it touches `js/app/`, and the TypeScript package the script runs when it touches that package under `js/packages/`.
3. Start the server from the changed tree and run the same script, unchanged. Stop the server.

If the script turns out to be wrong, say so; don't edit it to make it pass. A script edited after the change no longer compares the same thing.
