---
name: phoenix-docs
description: Write and restructure Phoenix documentation in docs/ using the Diátaxis framework, with ASD-STE100 Simplified Technical English for technical content. Use when adding, editing, or reviewing any docs page.
metadata:
  internal: true
---

# Phoenix Docs

## Diátaxis

Each page has one type. Do not mix types. Link to other types instead.

| Type | Serves | Rules |
| --- | --- | --- |
| Tutorial | Learning | A lesson. One safe path to a working result. No choices, no theory. |
| How-to guide | A task | Steps to reach a goal. Assume competence. Start with the goal. |
| Reference | Information | Describe the machinery: APIs, config, attributes. Neutral, complete, structured like the code. |
| Explanation | Understanding | Why and how it fits. Context, design, trade-offs. No steps. |

Before you write, identify the type with two questions: action or cognition? Study or work?
Action + study = tutorial. Action + work = how-to. Cognition + work = reference. Cognition + study = explanation.
If content does not fit the type, move it. Details: https://diataxis.fr/

## ASD-STE100 (technical content)

Use for how-to guides and reference.

- One instruction per sentence. Max 20 words in procedures, 25 in descriptions.
- Use the imperative for instructions: "Set the variable."
- Use active voice. Use simple tenses.
- One word, one meaning. Use the same term for the same thing.
- Put conditions before the instruction: "If X, do Y."
- Write warnings before the step they apply to.
- No idioms, no "please", no "simply/just/easily".

## Voice (all pages)

Teach the subject, not the document. Do not describe the page, guide, section, or tutorial ("This page lists…", "In this guide, you'll…", "This section covers…", "On this page, we'll focus on…"). Start with the idea or the task itself: what it is, why it matters, and what to do. Link to another page by what the reader gets there, not by "see this page".

- Not: "This page lists the OpenInference span kinds and the attributes of each."
- Yes: "Each span has a kind that says what the step did: a model call, a tool call, a retrieval. The kind sets the icon and the details view that Phoenix shows."

## Terminology

Use the product terms in [references/terminology.md](references/terminology.md). For example, write "project evaluator", not "online eval".

## Code blocks and integration pages

A new or changed code block comes from an example in the repo that CI type-checks, not from code typed into the page. [references/integration-pages.md](references/integration-pages.md) gives the workflow (write the example, type-check it, run it once, mark the regions, sync) and the integration page template. Read it before you add or change a code block or an integration page.

## Accessible images and videos

- Give informative images meaningful alt text that describes their purpose in the surrounding content. Inspect the image before describing it.
- For an image that is the only content of a link, describe the link's action or destination.
- Use `alt=""` for purely decorative images when nearby text already supplies their meaning. Do not use filenames as descriptions.
- Explain the essential information from complex diagrams in nearby text; alt text alone must not carry the full explanation.
- Give videos an accessible label and playback controls. Keep the demonstrated steps available in text, and provide captions for spoken audio.

## Every screen, both themes

Readers open the docs on phones and desktops, in the light and the dark theme. A page is not done until it works on all of them.

- Run the docs locally (`npx mint dev`) and open each page you changed at 390 px and 1280 px, in both themes. The page must not scroll sideways, and no text, image or diagram may be cut off.
- Give custom HTML and JSX in a page the color tokens in `docs/style.css` (`--px-*`), never raw colors, so it follows the theme. Art that must follow the theme is generated in both themes or drawn in HTML or SVG with tokens. Do not add an image that works in only one theme.
- Put markup that two pages share in one snippet in `docs/snippets/`, and import it. Do not copy it. Mintlify does not resolve one export of a JSX snippet from inside another, so a snippet that renders its own parts keeps them in one exported component. Check the browser console for "Expected component … to be defined".
- Keep the layout rules in `docs/style.css` that keep pages inside a phone screen: wide tables scroll inside the column, and long names in text wrap.


Never commit images or videos to `docs/`: binary files stay in git history after they are deleted. Upload them to the `arize-phoenix-assets` GCS bucket and link the public URL.

- Screenshots go to `assets/images/phoenix-docs-images/<page directory>/<name>.webp`.
- Videos go to `assets/videos/docs/<page directory>/<name>.mp4`.
- Upload with `gcloud storage cp --no-clobber --cache-control="public, max-age=3600"`. To change a published file, upload it under a new name and update the link, so that no cache serves the old file.
- Link it as `https://storage.googleapis.com/arize-phoenix-assets/<path>`.

[references/screenshots.md](references/screenshots.md) gives the capture standard (size, theme, data, privacy, embed markup and review). Read it before you add or recapture product media.

## Card images and page banners

Card art (`<Card img>`) and page banners (the image that opens a page) are generated, never hand-made.

- [references/card-images.md](references/card-images.md): names, URLs, publishing to GCS and linking from MDX.
- [references/card-design.md](references/card-design.md): the design language. Read it before you change how a card or banner looks.
- Every card and banner has an image for each docs theme. Pages link the dark one, and `docs/card-themes.css`, generated by `cards.py css`, swaps in the light one. Never link a `.light.avif` from MDX.
- For a row of brand marks that scrolls, use `<PartsMarquee>` from `docs/snippets/parts-marquee.jsx`: `set="integrations"`, `set="deployments"`, or your own `rows`. Do not copy the markup into a page.

## Animated diagrams

A mechanism that changes over time, such as a delay, a scope, a sample, or a tag that moves, can get an animated diagram. Diagrams are generated by `scripts/diagrams.mjs`, published to GCS, and embedded with the `<Diagram>` snippet, never made or uploaded by hand.

- [references/diagrams.md](references/diagrams.md): when to draw one, the design, layout, border and motion rules, and how to add, publish and embed one.
- Every diagram must work on every screen, from a 320 px phone to a 1440 px desktop, in both themes. Before you publish one, run `diagrams.mjs check` (nothing leaves the canvas in any frame) and `diagrams.mjs screens` against the local docs server (each page at each width and theme), and review the sheets. [references/diagrams.md#screens](references/diagrams.md#screens) gives the widths and the rules.
