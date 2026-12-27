# Phoenix's Playwright nightly

How the end-to-end suite runs in CI, how to read its log, and what an issue for it holds. This is the reference for a **Playwright Tests** run; the steps and the issue template in `SKILL.md` apply, with the differences below. Paths are relative to the repository root. The details this file doesn't repeat (the schedule, the job's matrix and steps, the projects, timeouts and retries, how the test servers start) are in `.github/workflows/playwright.yaml`, `js/app/playwright.config.ts` and `js/app/tests/utils/testServer.mjs`; read them there when a failure turns on one.

## How it runs

- `.github/workflows/playwright.yaml` has one test job, `e2e-test`, named with its matrix values, which runs `pnpm test:e2e` in `js/app`. The scan triages that job in a scheduled or manually dispatched run. It leaves out push and pull request runs, which belong to their authors, and the workflow's other jobs, which run no tests.
- **The nightly differs from a push or pull request run in two ways**, so it can fail on a commit whose other runs passed. The workflow file's environment and install steps say how.
  - It adds the **Firefox** project; the others run Chromium only.
  - It installs Python dependencies at the newest versions `pyproject.toml` allows, not from `uv.lock`. A dependency released upstream can break it with no commit to blame. JavaScript dependencies always come from the lockfile.
- The projects, and which depend on which, are in `js/app/playwright.config.ts`. Setup projects log in first; when one fails, the projects that depend on it don't run.
- In CI, Playwright retries a failing test (`retries` in `js/app/playwright.config.ts`). A test listed as **failed** failed every attempt in that run. One listed as **flaky** failed and then passed on a retry, and does not fail the job: it gets no issue of its own, but counts as evidence when the same test fails outright in another run. One that **did not run** was not attempted, usually because a project it depends on failed.
- Playwright starts the test servers itself (`js/app/tests/utils/testServer.mjs`). Their output is in the job log, each line prefixed `[WebServer]`.

## Reading the log

The log can be megabytes long. The summary is in its last few hundred lines: the tests under `N failed` and `N flaky`, then counts for `skipped`, `did not run` and `passed`. Each failed or flaky test also has a numbered section further up, `  3) [firefox] › tests/playground.spec.ts:62:3 › Playground › <title>`, with the error of each attempt. You can't open the `playwright-report-*` artifact or its traces; link the run so a person can.

A job that failed before the tests ran is infrastructure: a lost runner, or one of the install or download steps before the tests failing.

## Many failures are usually one cause

When many tests fail across unrelated specs and projects, all with timeouts or missing elements, look for one cause on the server before reading any test. A failed job's `Show test server exceptions` step, near the log's tail, prints the first distinct exceptions the servers raised; further up, the `[WebServer]` lines have each one's traceback. Dozens of tests failing with UI timeouts while the server logs the same database error on every request is one cause, so one issue, not dozens. Failures confined to one project usually belong to it: Firefox-only to a browser-specific timing, `app-frame`-only to the second server or the assistant. In step 2, search the issues for the server error's text as well as the spec's name.

## The issue

- Cells is the job's key, `Playwright Tests / e2e-test (…)`, exactly as the kickoff gives it (see Job keys in `SKILL.md`). Under Tests, name each failed test as the summary does, without the line and column: `[firefox] › tests/playground.spec.ts › Playground › <title>`.
- Title: `[ci] `, the cause or the spec, and the project, e.g. `[ci] Playwright nightly: playground.spec.ts drag tests time out on Firefox`.
- Cause says where the fault looks to be, as the template asks: in the product (the server or the app), in shared test setup (a setup project, a fixture, the test servers) or in the one spec, and names the other tests that share it. `references/fixing.md` is written for the Python suites; its "Fix where the cause is" section applies here, its pytest commands don't.
- **deterministic**: failed every attempt here and in each earlier run since some commit or upstream dependency release. **intermittent**: failed here but passed in earlier runs with no relevant change in between (nightlies rarely share a commit, so that stands in for the skill's "same commit"), or is listed as flaky in other runs; name the mechanism (a race between the UI and the server, a locator that matches before the page settles, state shared between parallel tests on one server).
- No factory lane takes Playwright issues, so the issue is for a person. Reproduce, from `js/app` after `pnpm install` in `js/`: `CI=1 pnpm test:e2e --project=<project> tests/<file>.spec.ts -g "<title>"`, which builds the app first as CI does; running the nightly's `uv sync` step from `playwright.yaml` first reproduces its Python dependencies.
