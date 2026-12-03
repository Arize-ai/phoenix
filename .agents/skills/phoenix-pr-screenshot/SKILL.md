---
name: phoenix-pr-screenshot
description: Attach verified Phoenix UI screenshots or video to a GitHub pull request, capturing them first when needed.
user-invocable: true
metadata:
  internal: true
---

# Phoenix PR Screenshot

Use the [Phoenix UI Artifacts skill](../phoenix-ui-artifacts/SKILL.md) to capture and verify the media, or use verified files supplied by the caller. Use the caption and file paths it returns when publishing to the PR.

## Attach screenshots to the PR description

Use GitHub CLI 2.102 or later with access to the pull request.

`gh pr edit --attach` uploads an image to GitHub and rewrites any `./file` reference in the
body to the hosted URL. Name files `<PR_NUMBER>-<descriptive-name>.png` (e.g.
`11986-playground-loaded.png`). Read the current body first so nothing is lost:

```bash
gh pr view <PR_NUMBER> --json body -q .body > body.md
# Insert the media under the What sentence, with a bold caption stating what to notice:
#   **<what to notice>**
#
#   ![<alt text>](./<PR_NUMBER>-<name>.png)
gh pr edit <PR_NUMBER> --body-file body.md --attach './<PR_NUMBER>-<name>.png#<alt text>'
```

Run it from the directory holding the files, and pass `-R Arize-ai/phoenix` when that directory is
not a git checkout. For a static comparison, include both labeled PNG paths and pass one `--attach` flag per file.
Read back the updated PR body to verify the hosted image URLs and surrounding text.

## Post videos in a new PR comment

For each capture with new video, write a comment with the commit shown and a caption for each clip. Run this command from the directory holding the videos, with one `--attach` flag per clip. The command creates a new comment for this capture. Check that it shows the video.

```bash
gh pr comment <PR_NUMBER> -R Arize-ai/phoenix --body-file comment.md --attach ./change.mp4
```

## Removing screenshots

Read the body into a file as above, remove the caption and image reference, then apply it with `gh pr edit <PR_NUMBER> --body-file body.md`.
