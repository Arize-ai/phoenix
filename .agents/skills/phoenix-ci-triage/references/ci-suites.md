# Phoenix's Python CI suites

How the suites that run after a merge are set up, what each matrix cell is, what to read in a job's log, and how to run a failing test the way its cell does. Paths are relative to the repository root.

The runs are the **Python All Platforms** nightly (`.github/workflows/python-all-platforms.yml`, weekdays at 19:00 UTC, the only place Windows, macOS and Python 3.15 run) and **Python CI** on a push to `main` (`.github/workflows/python-CI.yml`).

**What the scan leaves out.** Of the nightly, only the `main` cells are triaged: a `version-*` cell tests another branch, which has its own open PR into `main`. Of Python CI, only the `Integration Tests` jobs are triaged.

## Reading a job's log

In the log tail, note:

- the `short test summary info` lines (`FAILED` / `ERROR` with the test ID and the error),
- rerun markers (`RERUN`, or `R` in the progress line) and the `--randomly-seed` pytest printed,
- pytest-timeout failures and faulthandler stack dumps, and `--durations` lines.

Infrastructure looks like `Docker pull failed`, `setup-uv` or `uv sync` failing to download, or `The runner has received a shutdown signal`, before pytest starts. The Phoenix Client, Evals and OTel jobs run `pyright` or `mypy` before pytest; a failure there is a break of that check, not infrastructure.

## Where each suite runs

| Suite | Python CI, push to `main` | Python All Platforms nightly |
|---|---|---|
| Unit tests (`tests/unit/`) | No: the job runs only on pull requests | `Unit Tests (<branch>, <os>, <db>, <py>)`: Windows and macOS on SQLite with 3.11 and 3.15; Ubuntu with 3.15 on SQLite and PostgreSQL. `-n 4 --dist loadscope --timeout 360`, no reruns |
| Integration tests (`tests/integration/`) | `Integration Tests (3.11, <db>, oss-4-core-runner)`: SQLite and PostgreSQL, `-n 16 --reruns 5 --timeout 360` | `Integration Tests (<branch>, <os>, <db>, <py>)`: Windows on SQLite with 3.11 and 3.15; Ubuntu with 3.15 on SQLite and PostgreSQL. `-n 4 --reruns 5 --timeout 360` |
| Phoenix Client (`packages/phoenix-client`) | Its own job, on changes | `Phoenix Client (<branch>, <os>, <py>)`: Windows and macOS, 3.11, 3.14 and 3.15. Runs `pyright`, then `mypy --strict`, then `pytest -ra -x tests/client` |
| Phoenix Evals, Phoenix OTel | Their own jobs, on changes | `Phoenix Evals (…)`, `Phoenix OTel (…)`: Windows and macOS, 3.11 and 3.15. `mypy`, then `pytest -ra -x` |

- The nightly runs `main` and every `version-*` branch that heads an open non-draft PR; the branch is the first value in the job name. A `version-*` cell that fails for a reason `main` already fixed needs a merge of `main` into the branch, not a fix of its own (#17719 and #17720 were closed for that reason).
- **Only the nightly runs Windows, macOS and Python 3.15**, so a break there is invisible to PR CI and stays red until someone reads the nightly. Windows runs SQLite only.
- Unit tests have had no reruns since #15794, so one unit failure is one failure. Integration tests rerun a failing test up to 5 times, and `tests/integration/pytest.ini` sets `--exitfirst`, so an integration job reports only the first test that failed all 6 attempts.
- pytest-randomly shuffles the order; the log's `Using --randomly-seed=<n>` line gives the seed to replay it with `-p randomly --randomly-seed=<n>`.
- faulthandler dumps every thread's stack once a test has run 300 seconds, and pytest-timeout fails it at 360, so a hang shows as a stack dump followed by a `Timeout` failure. `--durations=20` lists the slowest tests.
- Both workflows rewrite `src/phoenix/version.py` to the next major version before the integration run.
- CI runs `uv sync --frozen`, so dependencies come from `uv.lock` on the commit under test. A dependency break lands with the commit that changed `uv.lock`, often the daily dependency upgrade PR.

## How the suites work

- **Unit tests** (`tests/unit/conftest.py`): the `db` fixture runs each test in one connection under a savepoint; the `dialect` parameter runs a test on `sqlite` and, with `--db postgresql`, on `postgresql`, where each worker clones a template database. App fixtures start no DML event daemon, keep the session sweeper idle unless a test opts in with a marker, stub the WASM prefetch, and give the lifespan 30-second budgets. These stubs exist because each one raced the tests (#16193, #15864, #15796).
- **Integration tests** (`tests/integration/`): `_helpers.py` `_server` starts a `python -m phoenix.server.main serve` subprocess per test package and drains its stdout on a thread; `_get` polls with backoff until a record is visible. `conftest.py` gives each xdist worker its own port window in `[20000, 32768)` (`_ports`), points the server at the database (`_env_database`: `PHOENIX_SQL_DATABASE_URL`, plus a per-package `PHOENIX_SQL_DATABASE_SCHEMA` on PostgreSQL), and shares an SMTP mock (`_smtpd`) and a mock LLM server (`_mock_llm_server.py`) across tests. `CI_TEST_DB_BACKEND` picks the backend; PostgreSQL is expected at `127.0.0.1:5432`, user `postgres`, password `phoenix`, with `max_connections=300` in Python CI.

## Reproducing a cell in the factory sandbox

The sandbox is Linux. `factory/bootstrap.sh` prints how to run pytest on PostgreSQL there; use its command.

- Unit, SQLite: `cd tests && uv run --no-sync pytest -n 4 --dist loadscope --timeout 360 -p randomly --randomly-seed=<seed> unit/<path>::<test>`
- Unit, PostgreSQL: the bootstrap report's `pytest on PostgreSQL` command with `--db postgresql` and the same test path.
- Integration: `cd tests/integration && CI_TEST_DB_BACKEND=<sqlite|postgresql> uv run --no-sync pytest -n 4 --timeout 360 -p no:rerunfailures <path>::<test>`. Leave reruns off so every failure shows. PostgreSQL needs a server on port 5432 as above.
- Phoenix Client, Evals, OTel: `cd packages/<package> && uv run --no-sync pytest -ra <path>::<test>`.
- **Windows and macOS can't run here.** Emulate what the failure depends on and say it was emulated: render paths with `PureWindowsPath`, block a POSIX-only import such as `termios` with a `sys.modules` entry or an import hook, set `PYTHONIOENCODING=cp1252` or `PYTHONUTF8=0` with a cp1252 locale for encoding bugs, and patch the clock to Windows' ~15.6 ms resolution for timing bugs. #17655 reproduced a Windows-only failure this way: 5 failures on `main`, none on the fix. Then reason from the code and say plainly that the real platform was not run; the nightly confirms the fix.
