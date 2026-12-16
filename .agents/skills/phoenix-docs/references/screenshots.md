# Product screenshots and recordings

A screenshot shows the reader the state that a step produces, so that they can confirm they are in the right place. It is content, like a code block: it must match the current app and the text next to it. To start a server, seed it, and record, use the `phoenix-ui-capture` skill. This page covers what a docs capture must look like.

## When to use one

- Use a screenshot for a UI state that is hard to describe: a panel, a filter result, a comparison.
- Use a short video when the text depends on motion or a sequence of clicks: opening a trace, comparing runs, replaying a span.
- Do not add a capture that only repeats a click the text already gives. Cut it.
- Do not capture terminal output, logs, or code. Put them in a `text` or language code block.
- Do not use a screenshot for a concept. Draw a diagram ([diagrams.md](diagrams.md)).

## Standard

Every capture has the same size and shape, so that images in tabs and in consecutive steps do not shift the page.

| Property | Value |
| --- | --- |
| Viewport | 1440 × 900 CSS px (16:10), device scale factor 2 |
| Still | 2880 × 1800 `.webp`, quality about 85 |
| Video | 16:10 H.264 `.mp4`, `yuv420p`, `+faststart`, silent, about 10–25 s |
| Theme | Dark (set `localStorage["arize-phoenix-theme"] = "dark"` before the app loads) |

- Frame the state with the layout: resize panels, select the row, collapse the sidebar, widen a column. Do not crop to an odd size. If you must crop, crop to 16:10.
- Move the pointer out of the frame before a still. In a video, show the pointer so the reader can follow each click.
- Hold the final state of a video for about a second before the loop restarts.

## Data

The data in a capture is part of the example. A reader compares it with what they see.

- Use the names, numbers, and wording of the page's running example: the same project, dataset, prompt, evaluator, and labels. If the text says "6 test examples", the capture shows 6.
- Seed realistic data through public APIs (OTLP, REST, GraphQL) into a fresh Phoenix: varied inputs, a few errors, latencies and timestamps spread over days, more than one page of rows where a list is shown. Make sure the data is inside the default time range.
- When a step needs a model and no provider key is available, point a custom AI provider or the SDK base URL at a local mock that is compatible with OpenAI or Anthropic. The UI state is real; the model output is scripted. Record in the PR which captures use scripted output.
- When the text and the current UI disagree (a renamed button, a column that is now hidden by default), fix the text in the same change. Check the UI source in `js/app/src/` before you decide which one is wrong.

## Privacy

- Never show real API keys, secrets, tokens, email addresses, hostnames, local paths, or branch names.
- Use placeholders: `alice@example.com`, `phoenix.example.com`, masked keys.
- Stub counts that come from outside services, such as the GitHub star badge, so that rate limits do not show `NaN`.

## Publish and embed

Follow "Screenshots and videos" in [SKILL.md](../SKILL.md) for the bucket and upload flags. A recapture always gets a new name, such as `<name>-<yyyy>-<mm>.webp`, so no cache serves the old file.

```mdx
<Frame caption="What the reader should notice.">
  <img src="https://storage.googleapis.com/arize-phoenix-assets/assets/images/phoenix-docs-images/<page directory>/<name>.webp" alt="The state shown and why it matters." />
</Frame>

<Frame caption="What the recording shows.">
  <video controls autoPlay muted loop playsInline preload="metadata" aria-label="The interaction, step by step" style={{ width: "100%", aspectRatio: "16 / 10" }} src="https://storage.googleapis.com/arize-phoenix-assets/assets/videos/docs/<page directory>/<name>.mp4">
    The same steps in one sentence, for readers who cannot play video.
  </video>
</Frame>
```

## Review

- Open each capture at full size and check that it shows the state the step describes, with no loading spinners, empty panels, or error toasts.
- Check the page on the local docs server at 1280 px and 390 px, in both themes. Switch every tab that holds media and confirm that the page does not move.
- Check that alt text and captions name what is on screen. Do not mention mocks or seeding in them.
