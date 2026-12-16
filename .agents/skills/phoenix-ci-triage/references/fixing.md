# Fixing a CI failure

How Phoenix's CI failures have been fixed, where a fix belongs, and what counts as evidence that it worked. Drawn from the Python CI fixes from May 2025 to November 2026, most of the timing and order ones by Roger Yang. Read [ci-suites.md](ci-suites.md) first for how the suites run.

## Fix where the cause is

A CI failure is a symptom. Find what makes it fail, then decide where that fault is, and fix it there:

- **In the product.** The code under test is wrong on that platform, backend or interleaving: a race, a POSIX-only call in code that runs on Windows, a regression from a merged PR. Fix the product, with a test that fails without the fix. The PR title is `fix(<area>): ...`, such as `fix(server)`. About 1 in 7 apparent flakes was this, and most deterministic breaks are.
- **In shared test setup.** A fixture, `conftest.py`, a test helper or the pytest options in `pyproject.toml` let tests depend on timing, order or each other. Fix the shared setup, so every test that uses it is safe, not only the one that failed. Starting a daemon in every app lifespan that a test enters, or a fixture that leaves process-wide state, are examples.
- **In this one test.** Only this test is wrong: its own deadline, its inputs, its own assumption about order. Fix the test.

Before you change anything, look for other tests with the same cause: the same fixture, the same `wait_for` around database work, the same leaked logger or cache, the same POSIX-only helper. Fix them in the same PR when the same change, or the same kind of change, fixes them. One cause is one PR, however many tests it breaks.

Some fixes are bigger than one PR should be: they change product behavior beyond the failure, or they need a maintainer's decision. Then fix what the failure needs, file one issue for the cause with what you found, and say at the top of the PR body that this PR treats the symptom and the cause is in that issue. A list of other problems at the end of a PR body is not a substitute: nobody acts on it.

A change that only makes the failing test pass while the cause stays is not a fix. Examples: moving an assertion so it runs before a race instead of removing the race; resetting, in one test's fixture, state that shared code leaks into every test; skipping a test on a platform where the code under test does run.

## Deterministic failures

A deterministic failure fails every time in its CI job. The usual causes are a platform specific (paths, encodings, POSIX-only modules), a dependency change, or a regression from a merged PR. Reproduce it the way the job runs before you fix it. The sandbox is Linux: emulate Windows or macOS for what the failure depends on (path flavor, encoding, a missing `os` function, clock resolution), as #17655 did, and say that it was emulated.

- **A platform specific.** Ask whether the code under test runs on that platform in production. If it does, fix the code. If it never does (it runs only inside a Linux container, say), a skip with that reason is right, and it belongs where the platform boundary is: on the module or the shared fixture, not repeated on each test.
- **A dependency change.** Fix the code to work with the new version. Pin the dependency only when the new version is broken upstream, with a link to the upstream issue.
- **A regression.** Fix forward in the code the merged PR changed, and keep the PR's intent. The issue names the PR and cc's its author.

The evidence is the failing test, run the way its job runs, failing on `main` and passing on the branch, plus its whole module once.

## Intermittent failures: find the mechanism

A fix removes the dependency on timing or order that the failure exposes. It starts from a mechanism you can point at: "the sweeper's first pass races the test body because the daemon starts in the lifespan and the test inserts before awaiting it" (`file.py:line`), not "the test is flaky". The categories, with the fixes that worked:

| Category | Signs | What fixed it |
|---|---|---|
| A sleep or poll budget that the CI machine doesn't meet | A timeout, a record not there yet, a count one short; worse on PostgreSQL and under `-n 16` | Make the test wait on the event itself. A controller that parks the daemon and lets the test step it one cycle at a time (#15830, #15893); an awaited event; every wait bounded, and a timed-out wait names the phase that stalled |
| A daemon or background task racing the test | Fails at setup or teardown, `PendingRollbackError`, a cancelled query | Don't start the daemon in tests that don't need it, or start it idle and opt in with a marker (#16193, #15864) |
| Clock resolution | An off-by-a-little comparison of elapsed time, mostly on Windows (~15.6 ms ticks) | Patch the clock the code reads with a stepped fake and drop the wall-clock wait (#17816) |
| Timestamp rounding by backend | Fails on `[sqlite]` about 1 run in hundreds | Choose inputs away from the rounding boundary (#15922: whole-second timestamps) |
| Test order and leaked state | Fails only with some `--randomly-seed` values, or only in the full module | Reset the leaked cache or latch in a fixture (#17103); give each test its own data (#8459) |
| A resource shared across xdist workers or tests | Port in use, a mock returning another test's data, a file another worker deleted | Partition it per worker (#12646), filter by the test's own key (#11056), make the mock thread-safe (#11611), write atomically (#15796) |
| Equal values the test assumed ordered | An ordering assertion that fails rarely | Make the inputs strictly ordered (#9195) |
| **A real race in the product** | Any of the above, where the code under test is wrong, not the test | Fix the code, with a deterministic test that forces the interleaving (#15832, #15796, #13637, #8458). About 1 in 7 flakes was this |

If the code and the logs don't show a mechanism, don't guess at a fix. Say what was ruled out, and what diagnostics would show it (better assertion messages, logging the phase that stalled, as #12253 and #15974 did).

## Intermittent failures: evidence a fix worked

- **A negative control**, wherever the mechanism allows one: a version of the test, or a temporary patch, that forces the bad interleaving or input and fails every time on the unchanged code. A pinned bad timestamp (#15922), a controller held at the racing step, a patched clock that lands on the boundary, a fixed `--randomly-seed` that orders the leaking test first. Run it on `main` and show it fails; run it with the fix and show it passes. Keep it in the PR as a regression test when it is a real test; a temporary patch stays out of the diff but its output goes in the PR body's Evidence block.
- **Repeated runs after the fix, in the failing configuration**: the same backend, and both `sqlite` and `postgresql` when the test is parametrized over `dialect` or ran in both integration cells; under xdist (`-n 4` or more) with random order. At least 50 runs of the test, plus one run of its whole module. Before the fix, measure the failure rate the same way when it reproduces at all, and report both counts. There is no `pytest-repeat` in the repo; loop in the shell, a fresh `--randomly-seed` each time, and count exit codes.
- **The backends and platforms you actually ran**, and what you emulated or couldn't run. A PostgreSQL-only failure needs PostgreSQL runs (#17290 shipped "not verified on postgres" for a postgres-only flake and never landed). A Windows-only failure can't run in a Linux sandbox: emulate it and say so, and suggest a maintainer dispatch the All Platforms workflow on the branch to confirm.

## Never

- Add `skip`, `xfail`, a flaky marker or `--reruns`, or lengthen a sleep, a timeout or a tolerance, as the fix. A skip is acceptable only as a platform guard with its reason, for code that never runs on that platform, such as a module that doesn't exist on Windows (`importorskip("vercel.sandbox")`). The repo removed unit-test reruns on purpose (#15794).
- Remove a timeout from a test to make it pass, unless the test isn't about time and you say what bounds a hang instead.
- Add a test of the test suite: a test that checks a skip marker skips, or that runs pytest in a subprocess under a faked platform to check the other tests. Emulate the platform to verify the fix, and leave the emulation out of the diff.
- Replace a sleep with a wall-clock poll that re-triggers the work. #11206 did, and it hid retries until #15830 redid it.
- Edit `.github/`. A workflow change (timeouts, `-n`, the matrix, reruns) is policy: recommend it in the PR body or the issue for a maintainer.
- Bundle unrelated fixes into one PR (#17290 mixed a data change with a flake fix).
- Cherry-pick a fix onto a `version-*` branch; merging `main` into it is the answer there.
- Assume the fix is test-only before you've read the code under test.
