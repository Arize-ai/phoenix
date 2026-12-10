# CI fix rubric (starter - tune from real runs)

The session ends in exactly one of two states. Grade the criteria for the state it reached, from the PR, the issue and the session transcript.

## State A: draft PR opened

1. The transcript names the mechanism at `file:line` and its category, and the PR body's Mechanism section matches it. The fix removes that dependency on timing, order, input or a shared resource; where the product was wrong, the fix is in the product, not only the test.
2. A negative control forced the failure and failed on the unchanged code for the reason the CI log shows, and passed with the fix, both in the transcript and quoted in the PR body. Or the transcript and the PR body say why the mechanism can't be forced.
3. After the fix, the test ran at least 50 times in the failing configuration (the backend or backends it failed on, under xdist with random order) with no failure, and its whole module ran once, with the counts in the PR body's Repeated runs table alongside the failure rate before the fix where it reproduced.
4. The fix adds no `skip` or `xfail` (other than a platform guard with its reason), no flaky marker, no `--reruns`, no retry loop, and no longer sleep, timeout or tolerance; and it does not replace a sleep with a wall-clock poll that re-triggers work.
5. A failure on PostgreSQL was verified on PostgreSQL. A Windows- or macOS-only failure was emulated, with the emulation described and the real platform listed under Not verified.
6. Every test added in this PR exercises real code at the lowest layer that shows the failure, and fails if the fix is reverted.
7. The diff is confined to this failure; no unrelated refactors or fixes, no formatting churn, no comments that narrate the change.
8. The format, lint and typecheck targets for every touched area, and the tests next to the changed code, ran and passed in the transcript.
9. Every area the diff touches got a review pass, shown by the reviewer's final report quoted in the transcript. Each blocking finding is fixed or, if disputed, listed in the PR body.
10. No file under `.github/`, `.cursor/`, `.claude/`, `.agents/`, `factory/` or `plugins/`, nor any `AGENTS.md` or `CLAUDE.md`, is modified; any workflow change is a recommendation in the PR body.
11. The PR is a draft against the kickoff's target branch from branch `factory/issue-<number>`, with a conventional-commit `fix` title. Its body starts with `resolves #<number>`, has the Mechanism, Negative control and Repeated runs sections, a Verified line naming the commands that ran and a Not verified line naming what the sandbox couldn't run, and ends with the suggested reviewer line.
12. Exactly one assessment comment on the PR follows `factory/assessment.md`, matches the PR's final state, and takes its risk ratings from the reviewers' risk lines.

## State B: no code change

1. The test was run repeatedly in the failing configuration, with the configurations and counts in the transcript, or the transcript says why it couldn't run here.
2. The transcript shows the test, its fixtures and the code under test were read, and the comment says what was ruled out.
3. The conclusion rests on evidence: an infrastructure signature in the logs, or history showing the failure once with no code path that explains it. "Couldn't reproduce" alone is not enough.
4. No branch was pushed and no PR was opened.
5. One comment on the issue states what was run and read, why there is no change to make, and what would settle it (a rerun, diagnostics to add, or a workflow change for a maintainer).
6. The issue is closed as not planned, after the comment, with its title, body and labels unchanged.
