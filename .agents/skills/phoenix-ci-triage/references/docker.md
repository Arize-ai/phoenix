# Phoenix's nightly Docker publish

How the image publish runs in CI, how to read its log, and what an issue for it holds. This is the reference for a **Publish nightly Docker image** run; the steps and the issue template in `SKILL.md` apply, with the differences below. Paths are relative to the repository root. The details this file doesn't repeat (the tags, the build arguments, the registry logins) are in `.github/workflows/docker-build-nightly.yml`, `.github/actions/docker-build-image/action.yml` and `.github/actions/docker-publish-image/action.yml`; read them there when a failure turns on one.

## How it runs

- `docker-build-nightly.yml` runs on every push to `main`, and on the `version-*` branches. The scan triages a run on `main`; a `version-*` run is its branch's business. It publishes the `nightly`, `nightly-nonroot` and `nightly-debug` tags, and `commit-<sha>` on the root image, to Docker Hub and to GHCR. It runs no tests.
- **The jobs**, in order, and the scan triages the first three kinds:
  - `Build linux/amd64` and `Build linux/arm64` build the `root`, `nonroot` and `debug` variants for one platform and upload them as OCI archives. The arm64 job runs on a native ARM runner.
  - `Publish <variant> to Docker Hub` and `Publish <variant> to GHCR` (one job per variant and registry, six in all) download both platforms' archives, copy them to the registry with `skopeo`, create the multi-platform manifest and verify it. Each registry publishes on its own, so one registry failing leaves the other's tags published.
  - `Prepare image tags` computes the tag list, and `Slack notification` posts the alert. Neither is triaged.
- A failed build job makes every publish job fail at `Download platform images` or at the check that it found both platforms' digests (`expected 2 platform images, found 1`): the cause is the build, and those publish jobs belong in the same issue.
- One push supersedes the previous one: the workflow cancels the run in progress on `main`, so a **cancelled** run is not a failure. For the same reason the scan never reruns this workflow. A rerun of an older push's run would publish its commit over the `nightly` tags of a newer one, so a person reruns only the latest commit's run.

## Reading the log

A job's failing step is the first step marked failed, with its `##[error]` line; the steps after it show as skipped. Read that step's tail. A failed build reports its variants' errors after the upload step, because `docker-build-image` records each variant's failure rather than stopping at the first.

Signs of **infrastructure**, which gets no issue: a runner that was lost or never started; a Docker Hub, GHCR or Actions-cache outage or rate limit (`429`, `toomanyrequests`, `502`/`503` from a registry, a `skopeo` or `docker login` timeout) with nothing in the code behind it; the `wasm-runtime` stage failing to download its release asset, which the action's comments say drops connections. Say, as `SKILL.md` asks, that rerunning the latest commit's failed jobs is the remedy, and whether earlier runs failed the same way.

A failure in the build's own steps (a `Dockerfile` stage, a lockfile or dependency that no longer resolves, a frontend or backend build error) is a deterministic break of the image build; the log names the stage.

## The issue

- Cells is each failed job's key, `Publish nightly Docker image / <job>`, exactly as the kickoff gives it (see Job keys in `SKILL.md`). The jobs one cause fails are one issue: both build jobs when the `Dockerfile` breaks, and the publish jobs that failed behind a failed build.
- There are no tests. Under Tests write each failed step, `<job> › <step name>`, with the first error line, in place of test IDs.
- Title: `[ci] `, the stage or step and what happened, and the platform or registry, e.g. `[ci] Nightly Docker build fails at the frontend stage on linux/arm64`.
- **deterministic**: the same step failed in every run since some commit or upstream change (a base image tag, a dependency release, a registry policy). **intermittent**: it failed here and passed in earlier runs on commits that changed nothing relevant; name the mechanism (a download that drops connections, a rate limit, a race between the two platforms' uploads and a publish job).
- Cause says where the fault looks to be: the `Dockerfile` or a build input, the build or publish action, the workflow, or a registry or credential setting a maintainer controls. A missing or expired `DOCKERHUB_*` secret shows as a failed login on every Docker Hub job and not on GHCR; say so rather than guessing at the code.
- No factory lane takes Docker issues, so the issue is for a person. Reproduce the build from the repository root with `docker buildx build --target application --platform linux/amd64 .`; a publish step can't be reproduced without registry credentials, so name the step and the log line.
