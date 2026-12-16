# Factory PR body

Coordinators write their PR body to this guide. It follows the repository's template (`.github/pull_request_template.md`), and the lane's prompt says what goes in each part.

## Who reads it

A Phoenix maintainer who opens the PR from a notification or the PR list, every few days, to decide whether to merge it, ask for a change or close it. They know the Phoenix code. They have not read the issue, the CI logs or the session, and they have never opened `factory/` or the skills the agents follow. They give the PR a few minutes.

Write for that reader:

- Use words a Phoenix engineer already knows. Don't use terms that are defined only in `factory/` or in an agent's skill, such as "negative control", "cell", "lane", "kickoff", "reproducer", "acceptance test", "admission", "sandbox" or a skill's category names. Say what the term means instead: "a test run that forces the race", "the macOS, Python 3.11, SQLite unit-test job", "the factory's Linux test environment".
- Refer only to things the reader can open: files on the PR's branch at `path:line`, issues, PRs, CI runs. Never cite a sandbox path (`/tmp/...`, `/workspace/...`), a script that isn't committed, a subagent, or a conversation with a reviewer that happened in the session.
- Say how sure you are, plainly: what you saw happen, and what you inferred.
- Keep everything above the Evidence block to about 20 lines, and each bullet to one sentence. If it is longer, it holds detail that belongs in the Evidence block.
- Add no reviewer line; maintainers assign reviewers.

## Layout

```markdown
resolves #<issue>

## What

<One sentence: what was broken, as a user or a CI run sees it, and what this PR changes.>

- **Cause:** <where the fault is: in the product, in shared test setup (a fixture, `conftest.py`, pytest options), or in this one test only, and why, in one or two sentences>
- **Fix:** <the change, as behavior, not a list of files>
- **Also fixed:** <other tests with the same cause that this PR fixes too; leave the bullet out if none>
- **Not fixed:** <a related problem this PR leaves, and the issue filed for it, or a change only a maintainer can make, such as a CI workflow setting; one bullet each; leave the bullet out if none>

## Try it

<Only when one command on a developer's machine shows the problem on main and its absence on this branch. Leave the section out otherwise.>

## How this PR was made

**Agent:** Phoenix factory, from issue #<issue>
**Steering:** none
**Abandoned:** <an approach tried and dropped, and why> or none
**Verified:** <one sentence: what ran and what it showed>. Not verified: <what couldn't run, such as a platform or a backend> or none
**Look hardest at:** <the hunks you are least sure of, or that the session's reviewers questioned>

<details>
<summary>Evidence</summary>

<Commands, outputs before and after, run counts and any other detail the lane's prompt asks for.>

</details>
```

The cause is the code whose fix would also stop the next test from failing the same way. If this PR makes only the failing test robust while the code that broke it stays, it treats a symptom. When the fix treats a symptom and leaves the cause for another issue, say so in the What sentence ("This PR stops the test failing; the cause is tracked in #<issue>"), not only under **Not fixed**.

The Evidence block is for a reader who wants to check the claims above it. Each claim in What or **Verified** has its proof in the block; nothing in the block is needed to decide on the PR. Trim each output to the lines that show the failure and its absence.

Machine-read lines the lane needs, such as the bug lane's preview settings, go in their own collapsed block after Evidence.
