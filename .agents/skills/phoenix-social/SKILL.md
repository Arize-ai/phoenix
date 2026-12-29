---
name: phoenix-social
description: >-
  Create Phoenix social posts, threads, and launch videos for releases, integrations,
  developer tips, or community news. Save or revise Typefully drafts, or audit the
  Phoenix queue. Use for social campaigns and individual posts on X, LinkedIn, or Bluesky.
metadata:
  internal: true
---

# Phoenix social

Default to **one idea, one asset, one private Typefully draft** for the Phoenix accounts
on X, LinkedIn, and Bluesky. Respect the requested platforms and scope. For queue reviews
and cleanup, follow [audit.md](references/audit.md). Never schedule or publish unless asked.

## Choose the story

- Read the relevant PR, code, docs and real output. Verify release status separately from
  merge status. Keep the sources, caveats, editable media and copy together under
  `<scratchpad>/social/<YYYY-MM-DD>-<slug>/`.
- For announcements, say what’s new and where to use it in one short sentence.
  Show that capability in the media. Skip the setup story and punchline. See
  [post types](references/post-types.md) for other formats.
- For integration launches, start with **both brands side by side** and make the connection
  visible through motion. Use [media.md](references/media.md) to design the shot, choose
  a different asset when warranted, and check the render. Reserve the docs explainer
  workflow for requests to teach.

## Write and review

- Check claims, labels and links against the source. Run snippets as written.
  Credit contributors by name or verified handle (`scripts/lookup-handles.sh <github-login>`)
  in the post or review notes.
- Check [voice](references/voice.md) and [platform limits](references/platforms.md).
  Run `python3 scripts/x_length.py` on each X post from this skill’s directory.
- Inspect the actual export muted at phone width. Include descriptive alt text. Remove
  private data and credentials from the media and copy.

## Deliver

Use [Typefully](references/typefully.md) for uploads, existing drafts and review notes.
Keep unreleased work private and note what blocks publication. Only stage media intended
for public use after release. Run `scripts/stage-media.sh <YYYY-MM-DD>-<slug> <files...>`
from this skill’s directory and include the public URLs in the notes.

Read the draft back. Check the platforms, text, attachments and status. Return the private
draft link, X copy, platforms, media and any outstanding release or verification issues.
