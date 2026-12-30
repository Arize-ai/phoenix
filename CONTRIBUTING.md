# Contributing to Arize-Phoenix

## Read This First

We are not actively accepting feature contributions right now.

You can still open an issue or PR, but please do so knowing there is a good chance we close it or never get to it.

We appreciate the impulse to contribute. This project is used by many people and we are trying to keep scope, quality, and direction tightly controlled. Limiting what we accept is how we do that.

## The Golden Rule

We follow [Ghostty's](https://github.com/ghostty-org/ghostty/blob/main/CONTRIBUTING.md) golden rule: **you must understand the code you contribute.** Use coding agents as much as you like, but you are responsible for showing that you understand what they produced.

You show that understanding when you:

- Write the PR description yourself.
- Explain the approaches you considered and the tradeoffs you made.
- Propose clean code with good abstractions. Coding agents rarely produce it without close direction.
- Fill in the **How this PR was made** section of the PR template: which agent you used, how you steered it, and what you verified.

If you cannot explain a change in your PR when a reviewer asks about it, the PR is not ready.

As models improve, we may relax this rule. Today, we cannot trust agent output that nobody has understood.

### Writing

Agents can write code. People write issues, PR descriptions, and review comments, with AI assistance. **You write the first draft and the last draft. Agents can help in between.**

## What We Are Most Likely To Accept

- Small, focused bug fixes.
- Small reliability fixes.
- Small performance improvements.
- Tightly scoped maintenance work that clearly improves the project without changing its direction.

## What We Are Least Likely To Accept

- Large PRs.
- Drive-by feature work.
- PRs that fix problems no user can hit. See [Real Bugs Only](#real-bugs-only).
- Opinionated rewrites.
- Anything that expands product scope without us asking for it first.

A 1,000+ line PR full of new features is very likely to be closed without review. Please don't put yourself through that.

## Real Bugs Only

A PR from outside the team must fix a real bug that a user of Phoenix can hit, unless it is maintenance work with a clear benefit, such as fixing a flaky test or a broken build, or a maintainer agreed to the work on an issue first. Errors, wrong results, noticeable slowdowns, accessibility problems and wrong or broken docs all count. Say in the PR description who hits the bug, how they reach it through the UI, API, CLI, a package's public API or the docs, and what goes wrong.

A bug you found by reading the code is welcome if a user can reach it, but please do not scan the codebase for code that could be stricter. We close PRs that harden internal helpers against input they never receive, guard against cases that cannot occur, or tidy code for its own sake, even when the change is correct and tested. Each one still takes a maintainer's time to review.

## Opening A PR

- Keep it small.
- Explain exactly what changed.
- Explain exactly why the change should exist.
- Do not mix unrelated fixes together.
- If the PR changes the UI, include image or video evidence. See [UI Changes](#ui-changes).
- If we have to guess what changed, we are much less likely to review it.

## UI Changes

A PR that changes what a user sees or how they interact with the app must include image or video evidence in the PR description. Evidence is how maintainers come to trust work they did not watch being built. Without it, we have to check out your branch and reproduce the change ourselves before we can begin to review it.

- Include before and after screenshots of every view the change affects.
- Include a short video when the change depends on motion, timing, transitions, or interaction.
- Capture the evidence from the app running on your branch. Mockups and design files do not count.
- Show the states the change touches, such as empty, loading, and error states, and both the light and dark themes when colors change.
- Add a caption to each image or video that says what to notice.

A substantive UI change is one that adds or rearranges a view, changes a layout, changes a component's appearance, or changes an interaction. We do not review a substantive UI PR that has no visual evidence, and we may close it. A change with no visible effect, such as a refactor, does not need evidence, but the PR description must say that nothing visible changed.

## Issues First

If you are thinking about a non-trivial change, open an issue first.

That does not guarantee we will want the PR, but it gives us a chance to align before you invest the effort.

An issue must show that you understand the problem. It does not need to propose a solution. Now that implementation is cheap, a clear issue is often more useful to us than a PR.

A change to a public API, the database schema, or core logic needs a design that a maintainer agrees to on the issue before you write code.

An open issue is not an invitation to submit a PR. Even if an issue is labeled or acknowledged, please wait for explicit confirmation from a maintainer before starting work on it. We track many issues we are not yet ready to address, and unsolicited PRs for them will likely be closed.

If someone else is assigned to an issue, or has asked on it to work on it, leave it to them and do not open a PR for it. Pick another issue, or, if the earlier contributor has gone quiet, ask on the issue whether they are still working on it and wait for a maintainer to reassign it. We close PRs for an issue that another contributor claimed first.

### Integration Documentation

We do not accept documentation for a new third-party integration, such as a model provider, a gateway or a framework, unless an issue proposes it and a maintainer has confirmed on that issue that we will support the integration's documentation. Open an issue that proposes the integration, show that users ask for it (for example, a user comment on the issue), and wait for that confirmation before you open a PR.

## Expectations

Opening a PR does not create an obligation on our side. We may close it, ask you to shrink it, or reimplement the idea ourselves later.

We know that can be frustrating. We would rather be upfront about it than waste your time with false encouragement.

### PRs We Close Without Comment

Maintainer time is the scarcest resource on this project, so we reserve the right to close a PR without comment in these cases:

- **The PR will take longer to review than it took to produce.** A change that costs you minutes to generate and costs us hours to verify moves the work onto the maintainers.
- **The PR looks like the unattended output of a coding agent.** You are welcome to use coding agents, but [the golden rule](#the-golden-rule) applies. If a PR shows no sign that a person read the diff, ran the code, and cared about the result, and we judge it too sloppy, we close it. Common signs are changes unrelated to the stated goal, a description that does not match the diff, tests that do not test the change, and code that was never run.

## Code of Conduct

This project has adopted the [Contributor Covenant Code of Conduct](./CODE_OF_CONDUCT.md). By participating, you are expected to uphold this code and actions that violate it will not be tolerated.

## Branch Organization

Submit all changes to `main`.

Feature branches, meaning any long-lived branch other than `main`, are owned by the core maintainers. Community PRs must not target a feature branch or change one. We close PRs that do.

We reserve work on ongoing feature branches and milestones for the Phoenix team. Their umbrella issues and GitHub sub-issues carry the `feature-branch` label. We close community PRs linked to those issues, even when the PR targets `main`.

Code that lands in `main` must be compatible with the latest stable release. It may contain additional features but no breaking changes. We should be able to release a new minor version from the tip of `main` at any time.

## Bugs

We use GitHub issues to track bugs. We keep a close eye on this and try to make it clear when we have an internal fix in progress. Before filing a new task, try to make sure your problem doesn't already exist.

## Pull Requests

Before submitting a pull request, please make sure the following is done:

- Fork the repository and create your branch from `main`. Open the PR against `main`, never against a feature branch.
- Enable **Allow edits by maintainers** on the PR. We can then push small fixes directly, so your PR merges sooner.
- Follow the [development guide](./DEVELOPMENT.md) to setup your local environment.
- If you've fixed a bug or added code that should be tested, add tests!
- Ensure test suite passes (`make test-python` and `npm run test` for app changes)
- Make sure your code is formatted with `make format-python` and `pnpm --dir js/app run fmt` for app changes.
- Make sure your code lints with `pnpm lint` for app changes.
- Run type checking with `make typecheck-python` and `npm run typecheck` for app changes.

### Pull Request (PR) Descriptions

A PR description is a public record of what change is being made and why it was made. It will become a permanent part of our version control history, and will possibly be read by many people other than your reviewers over the years. Follow the following guidelines when writing a PR description:

- Title: The title must conform to [conventional commit](https://www.conventionalcommits.org/en/v1.0.0/#summary) format and must sufficiently describe the change. Since PR titles are used to form release notes, titles with generic or non-descriptive content ("Fix build.", "Add patch.") are not allowed. Use release-triggering commit types such as `feat` and `fix` only for shipped, user-facing changes; use `chore` for internal work such as Factory automation.
- Issue: The first line of the description should contain a reference to the issue that the PR is solving. For example, `fixes #1234` or `resolves #1234`. While this is not required for urgent fixes, it is required for all other PRs so that the issue is clearly tracked and triaged by a core team member.
- Description: The first line should be a short, focused summary, while the rest of the description should fill in the details and include any supplemental information a reader needs to understand the change holistically. It might include a brief description of the problem that's being solved, and why this is the best approach. If there are any shortcomings to the approach, they should be mentioned.
- Videos and screenshots: Required for UI changes, as [UI Changes](#ui-changes) describes. These should be supplemental to the text description, not a replacement for it.
- Code Snippets: If the PR is changing an API, include code snippets to highlight the changes. This will expedite a reader's ability to construct the right API calls if they are interested in doing so. These should be supplemental to the text description, not a replacement for it.

### Small Simple Pull Requests

Small, simple pull requests are important because they are:

- Reviewed more quickly
- Reviewed more thoroughly
- Less likely to introduce bugs
- Easier to merge.
- Easier to design well
- Less blocking on reviews
- Simpler to roll back

Note that reviewers have discretion to reject your change outright for the sole reason of it being too large. Usually they will thank you for your contribution but request that you somehow make it into a series of smaller changes. It can be a lot of work to split up a change after you've already written it, or require lots of time arguing about why the reviewer should accept your large change. It's easier to just write small PRs in the first place.

For a comprehensive guide on how to write small PRs, see this [guide](https://github.com/google/eng-practices/blob/master/review/developer/small-cls.md)

## Code Reviews

A code review is a process where someone other than the author(s) of a piece of code examines that code. Code committed to the codebase is both the responsibility of the author and the reviewer. Code reviews should look at:

- Design: Is the code well-designed and appropriate for your system?
- Functionality: Does the code behave as the author likely intended? Is the way the code behaves good for its users?
- Complexity: Could the code be made simpler? Would another developer be able to easily understand and use this code when they come across it in the future? Beware of over-engineering. The code should solve problems that need to be solved _now_, and not problems that the code author speculates _might_ need to be solved in the future.
- Tests: Does the code have correct and well-designed automated tests?
- Naming: Did the developer choose clear names for variables, classes, methods, etc.?
- Comments: Are the comments clear and useful? Note that comments are most useful when they explain _why_ the code exists.
- Style: Does the code follow our style guides? Note, in most cases, style nits should be avoided and be enforced entirely by automated tooling. However some stylistic decisions can be discussed if it impacts readability and complexity.
- Documentation: Did the developer also update relevant documentation?
- Visual evidence: For a substantive UI change, does the PR description show the change running, in every view and state it affects? A reviewer should not approve a substantive UI change they have only read as a diff.

All of the above are grounds for a reviewer to request changes in a PR. Consensus should be reached to the best of the abilities of the author(s) and reviewer. However, if consensus cannot be reached between the two parties, the review should be escalated to the technical lead.

### Code Review Conduct

- Be kind.
- Explain your reasoning.
- Balance giving explicit directions with just pointing out problems and letting the developer decide.
- Encourage developers to simplify code or add code comments instead of just explaining the complexity to you.

Remember that you are both on the same team and are working towards the same goal. The goal is not to make the code perfect, but to make it better. Make sure your review comments are constructive and actionable. Treat the code contribution as a communal artifact under construction rather than a personal creation under evaluation. For a comprehensive guide on how to provide effective PR feedback, see this [guide](https://google.github.io/eng-practices/review/reviewer/comments.html).

## Contributor License Agreement (CLA)

In order to accept your pull request, we need you to submit a CLA. You only need to do this once. Simply reply to your first pull request with `I have read the CLA Document and I hereby sign the CLA`. Your signature will be recorded automatically in the `cla` branch.
