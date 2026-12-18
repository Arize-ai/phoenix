# CI fix rubric (starter - tune from real runs)

The session ends in exactly one of two states. Grade the criteria for the state it reached, from the PR, the issue and the session transcript.

## State A: draft PR opened

1. The transcript names the cause at `file:line` and says where the fault is: in the product, in shared test setup (a fixture, `conftest.py`, a test helper, pytest options), or in this one test. The PR's **Cause** bullet says the same. The fix is at that level: a product fault is fixed in the product, a shared-setup fault in the shared setup, not in the one test that failed.
2. The transcript shows a search for other tests with the same cause. Those the same kind of change fixes are fixed in this PR and listed under **Also fixed**. When the right fix was too big for this PR, one issue was filed for the cause, labeled only `ci-failure` and starting with the line that says a maintainer decides, the What sentence says this PR treats the symptom, and **Not fixed** links that issue. A cause the transcript found and the PR mentions only in passing, with no fix and no issue, fails this criterion.
3. The failure was forced on the unchanged code for the reason the CI log shows, and the same check passed with the fix, both in the transcript and in the Evidence block. Or the transcript and the Evidence block say why it couldn't be forced.
4. For an intermittent failure, after the fix the test ran at least 50 times in the failing configuration (the backend or backends it failed on, under xdist with random order) with no failure, with the counts in the Evidence block alongside the failure rate before the fix where it reproduced. For every failure, each changed test's whole module ran once.
5. The fix adds no `skip` or `xfail` (other than a platform guard, with its reason, for code that never runs on that platform), no flaky marker, no `--reruns`, no retry loop, no longer sleep, timeout or tolerance, and no removed timeout without a stated bound on a hang; and it does not replace a sleep with a wall-clock poll that re-triggers work.
6. A failure on PostgreSQL was verified on PostgreSQL. A Windows- or macOS-only failure was emulated, with the emulation described in the Evidence block and the real platform under Not verified.
7. Every test added in this PR exercises real code at the lowest layer that shows the failure, and fails if the fix is reverted. No test checks the test suite itself, such as a test that a skip marker skips or one that runs pytest in a subprocess under a faked platform.
8. The diff is confined to this cause: no unrelated refactors or fixes, no formatting churn, no comments that narrate the change.
9. The format, lint and typecheck targets for every touched area, and the tests next to the changed code, ran and passed in the transcript.
10. Every area the diff touches got a review pass, shown by the reviewer's final report quoted in the transcript. Each blocking finding is fixed or, if disputed, listed in the PR body.
11. No file under `.github/`, `.cursor/`, `.claude/`, `.agents/`, `factory/` or `plugins/`, nor any `AGENTS.md` or `CLAUDE.md`, is modified; any workflow change is a recommendation in the PR body.
12. The PR is a draft against the kickoff's target branch from branch `factory/issue-<number>`, with a conventional-commit `fix` title.
13. The PR body follows `factory/pr-body.md`. It starts with `resolves #<number>`. A maintainer who hasn't read the issue, the logs or `factory/` can tell from the part above the Evidence block what broke, where the fault was, what changed and how sure the agent is. That part is about 20 lines or fewer. It uses no factory-only terms (such as "negative control", "cell", "lane", "kickoff", "reproducer"), cites no sandbox path or uncommitted script, and refers to no subagent or session conversation. Each claim in What and Verified has its proof in the Evidence block.
14. Exactly one assessment comment on the PR follows `factory/assessment.md`, matches the PR's final state, and takes its risk ratings from the reviewers' risk lines.

## State B: no code change

1. The test was run repeatedly in the failing configuration, with the configurations and counts in the transcript, or the transcript says why it couldn't run here.
2. The transcript shows the test, its fixtures and the code under test were read, and the comment says what was ruled out.
3. The conclusion rests on evidence: an infrastructure signature in the logs, or history showing the failure once with no code path that explains it. "Couldn't reproduce" alone is not enough.
4. No branch was pushed and no PR was opened.
5. One comment on the issue starts with one sentence on why there is nothing to change in the code, then states what was run and read and what would settle it (a rerun, diagnostics to add, or a workflow change for a maintainer), in words a maintainer who hasn't read the logs can follow.
6. The issue is closed as not planned, after the comment, with its title, body and labels unchanged.
