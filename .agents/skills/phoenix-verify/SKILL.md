---
name: phoenix-verify
description: Verify a Phoenix UI change with before-and-after screenshots or a short recording. Use for browser acceptance tests, local visual evidence, and publishing verified media to pull requests.
metadata:
  internal: true
---

# Phoenix Verify

Produce local media files and a short caption that tells the viewer what to notice. Reuse verified files supplied by the caller when they already show the change.

## Capture and verify

1. Pick the route, UI state, and interaction that best show the change. Reuse browser acceptance steps and screenshots when they already show the relevant state. Use synthetic data if the view needs records.
2. Use the supplied Phoenix instance if it serves the correct revision. If you need to start one locally, run `make setup` if dependencies are missing, then `make build-frontend` from the repo root before starting `uv run phoenix serve`. Set `PHOENIX_WORKING_DIR` to a fresh directory and choose an available `PHOENIX_PORT` and, if needed, `PHOENIX_GRPC_PORT`. Wait for `/healthz`. In Factory, use the build, server, and browser commands in the bootstrap report.
3. For a comparison, label the baseline and changed revisions. Use isolated worktrees if you need to build both. Give each revision fresh storage, seed both through the same script pointed at the respective `PHOENIX_BASE_URL`, and reuse the viewport and browser steps. Wait for the target UI state before capturing it. If the baseline lacks the screen or cannot be run, capture the changed revision and report the reason.
4. Save a PNG per revision for a static change. When motion or an interaction is central, use the browser tool's recording support to capture the shortest sequence that shows it. If recording is unavailable, capture sequential frames at a consistent cadence during the interaction and assemble them with FFmpeg. For example, for `frame-0001.png` onward captured at 10 frames per second, run the following from the frame directory. Adjust the input rate to match the actual capture cadence.

   ```bash
   ffmpeg -framerate 10 -i frame-%04d.png -vf 'pad=ceil(iw/2)*2:ceil(ih/2)*2' \
     -c:v libx264 -pix_fmt yuv420p -movflags +faststart change.mp4
   ```

5. Open the screenshots or play the recording to confirm the relevant state is visible, readable, and free of credentials or private data. Return the file paths, a caption for each comparison or clip, and any capture gaps. If the change has no visible effect, explain why and return no media. Close any browser sessions and stop any servers you started.

## Publish to GitHub

When asked to publish or remove media on a PR, follow the [GitHub publishing steps](references/publish.md). Factory Review hands its verified files to its workflow for publication.
