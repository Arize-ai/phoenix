# Phoenix's Playwright nightly

How the end-to-end suite runs in CI, how to read its log, and what an issue for it holds. This is the reference for a **Playwright Tests** run; the steps and the issue template in `SKILL.md` apply, with the differences below. Paths are relative to the repository root.

## How it runs

- `.github/workflows/playwright.yaml` has one test job, `e2e-test (<python>, <runner>)`, which runs `pnpm test:e2e` in `js/app`. The scan triages that job in the scheduled run (weekdays at 16:00 UTC) and in a manual dispatch. It leaves out push and pull request runs, which belong to their authors, and the workflow's other jobs, which run no tests.
- **The nightly differs from a push or pull request run in two ways**, so it can fail on a commit whose other runs passed:
  - It adds the **Firefox** project; the others run Chromium only (`CI_PLAYWRIGHT_SKIP_FIREFOX`). WebKit never runs in CI.
  - It installs Python dependencies with `uv sync --upgrade --extra container`: the newest versions `pyproject.toml` allows, not `uv.lock`. A dependency released upstream can break it with no commit to blame. JavaScript dependencies always come from the lockfile.
- Projects, from `js/app/playwright.config.ts`: `setup` logs in; `chromium` and `firefox` depend on it; `app-frame` runs two specs in Chromium against a second server with the PXI assistant enabled, after its own `app-frame-setup` login; `rate limit` runs last.
- In CI a test has 90 seconds, each `expect` and navigation 30, and **`retries: 2`**. A test listed as **failed** failed three times in that run. One listed as **flaky** failed and then passed on a retry, and does not fail the job: it gets no issue of its own, but counts as evidence when the same test fails outright in another run. One that **did not run** was not attempted, usually because a project it depends on failed.
- Playwright starts the test servers (`js/app/tests/utils/testServer.mjs`): auth on, rate limiting off, a SQLite file in a fresh temporary directory. Their output is in the job log, each line prefixed `[WebServer]`.

## Reading the log

The log can be megabytes long. The summary is in its last few hundred lines: the tests under `N failed` and `N flaky`, then counts for `skipped`, `did not run` and `passed`. Each failed or flaky test also has a numbered section further up, `  3) [firefox] › tests/playground.spec.ts:62:3 › Playground › <title>`, with the error of each attempt. You can't open the `playwright-report-*` artifact or its traces; link the run so a person can.

A job that failed before the tests ran is infrastructure: a lost runner, or `pnpm install`, `playwright install --with-deps`, `uv sync`, the Deno setup or the CPython WASM download failing.

## Many failures are usually one cause

When many tests fail across unrelated specs and projects, all with timeouts or missing elements, look for one cause on the server before reading any test. A failed job's `Show test server exceptions` step, near the log's tail, prints the first distinct exceptions the servers raised; further up, the `[WebServer]` lines have each one's traceback. In run 48102008245, 64 tests failed with UI timeouts while the server logged `OperationalError: no such table: ...` for every table: one cause, so one issue, not 64. Failures confined to one project usually belong to it: Firefox-only to a browser-specific timing, `app-frame`-only to the second server or the assistant. In step 2, search the issues for the server error's text as well as the spec's name.

## The issue

- Cells is the job's key, `Playwright Tests / e2e-test (…)` (see Job keys in `SKILL.md`). Under Tests, name each failed test as the summary does, without the line and column: `[firefox] › tests/playground.spec.ts › Playground › <title>`.
- Title: `[ci] `, the cause or the spec, and the project, e.g. `[ci] Playwright nightly: playground.spec.ts drag tests time out on Firefox`.
- **deterministic**: failed all three attempts here and in each earlier run since some commit or upstream dependency release. **intermittent**: failed here but passed in earlier runs with no relevant change in between (nightlies rarely share a commit, so that stands in for the skill's "same commit"), or is listed as flaky in other runs; name the mechanism (a race between the UI and the server, a locator that matches before the page settles, state shared between parallel tests on one server).
- No factory lane takes Playwright issues, so the issue is for a person. Reproduce, from `js/app` after `pnpm install` in `js/`: `CI=1 pnpm test:e2e --project=<project> tests/<file>.spec.ts -g "<title>"`, which builds the app first as CI does; `uv sync --upgrade --extra container` first reproduces the nightly's dependencies.
