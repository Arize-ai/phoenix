# Animated diagrams

An animated diagram shows a mechanism that changes over time, such as a delay that restarts, a tag that moves, or a sample that grows. Each diagram is one HTML file in `assets/diagrams/`. `scripts/diagrams.mjs` builds it, publishes it to GCS, and prints the MDX that embeds it. Do not upload or embed diagrams by hand.

## When to draw one

Draw a diagram only when the page explains behavior that a reader must picture in time or in space, and the text alone is slow to follow. Good subjects are timing (an evaluation delay), scope (what a span, trace, or session evaluator reads), selection (sampling), and state that moves (a tag that moves to a new version).

Do not draw one:

- For a UI flow. Use a screenshot.
- For a list of options or fields. Use a table.
- To repeat a slide. A slide is read across a room in a few seconds. A docs diagram sits next to the text that explains it, at 680 px. Keep the one idea that the page needs, and drop the rest.

Put the diagram directly after the sentence that introduces the idea, before the details. The text must still carry every fact: the diagram shows it, it does not replace it.

## Design

The diagram reads as part of the page, not as a picture placed on it.

1. **One idea.** One mechanism and one loop. If a second idea needs a second animation, make a second diagram for the page that explains it.
2. **Transparent ground.** The page background shows through, so the diagram has no frame and no panel of its own. Containers inside it use the docs surface color.
3. **Docs tokens only.** `base.css` holds the docs colors for each theme. Use the variables, never raw colors.
4. **Color has a meaning.** Accent marks the thing to look at or the item that is active. Ink (`--mark`, drawn with `Diagram.marker`) marks a result: evaluated. It is a solid diamond, never a check or green, because a result is not a pass. Amber (`--wait`) is waiting: a delay. Gray is everything else. Use no other colors.
5. **Four type roles.** `.label` (14 px) names a thing, `.body` (13 px) explains it, `.kicker` (11 px mono capitals) heads a group, and `.chip-text` (10 px mono) labels a chip. No other sizes. Product names, such as span kinds, stay in mono.
6. **Real vocabulary.** Use the product terms in [terminology.md](terminology.md) and the shapes that the app uses: a tree of span rows with kind chips, an annotation chip, a tag. Use the same numbers and defaults as the page.
7. **Sized for the column.** The wide layout is 680 px wide and shows at 1:1 in the docs column. The narrow layout is 340 px wide, for phones. Text is never scaled below its role size. Each diagram declares both sizes.

## Motion

- Motion shows cause and effect: a playhead moves, a delay fills, a scope moves to the next target. Do not animate for decoration.
- One loop of 8 to 12 seconds, then a hold of about 2.5 seconds on the last frame. The last frame shows the complete idea, because readers with reduced motion see only that frame.
- `update(t)` must be a pure function of `t`. Do not use timers, CSS transitions, or state kept between frames. Stills then match what readers see.
- The runtime adds a pause control in the top-right corner. Keep that corner empty, and move content down in a layout where it would overlap.

## Accessibility

- `<title>` is the iframe's accessible name. Write it as what the diagram shows: "When project evaluators run on spans, traces, and sessions".
- `<meta name="description">` is the SVG's accessible description. Write the full mechanism, with the numbers, in plain sentences.
- The nearby text explains everything the diagram shows.

## Files

| File | Holds |
| --- | --- |
| `assets/diagrams/base.css` | Theme tokens, type roles, and the pause control. Shared by every diagram. |
| `assets/diagrams/runtime.js` | `Diagram.start({ duration, build })`, the helpers `el`, `seg`, `ease`, `lerp`, and `clamp`, the loop, and `window.__seek`. Shared by every diagram. |
| `assets/diagrams/<name>.html` | One diagram. It links `base.css` and `runtime.js`, so it opens from disk while you work. |
| `scripts/diagrams.mjs` | Builds, reviews, publishes, and embeds diagrams. |
| `docs/snippets/diagram.mdx` | The `<Diagram>` snippet. It loads one iframe per theme and per layout. |

A diagram declares itself in its `<head>`:

```html
<title>When project evaluators run on spans, traces, and sessions</title>
<meta name="description" content="A chat session with three turns …">
<meta name="diagram-wide" content="680x300">
<meta name="diagram-narrow" content="340x272">
<meta name="diagram-stills" content="1.2,4.6,10.5">
```

`build({ svg, width, height, layout })` draws the shapes for the layout, `wide` or `narrow`, and returns `update(t)`. Start from the existing diagram that is closest to the new one.

## Add a diagram

1. Write `assets/diagrams/<name>.html`. Use a kebab-case name for the idea, not for the page: `evaluation-delay`, not `overview-diagram-2`.
2. Run `node scripts/diagrams.mjs stills <name>`. It prints a review sheet with each theme, each layout, and each time in `diagram-stills`. Check each still against the rules above. Look for text that overlaps, text that is cut off, and content under the pause control.
3. Run `node scripts/diagrams.mjs push <name>`. A new path is safe to upload from a branch, because no live page uses it yet.
4. Run `node scripts/diagrams.mjs embed <name>` and paste its two lines into the page: the import after the frontmatter, and the `<Diagram>` tag where the diagram goes.
5. Check the page on the local docs server in both themes, at desktop width and at phone width.

## Change a published diagram

Diagram paths never change. Replacing a published file changes every live page that uses it, before your PR merges. The `version` on each `<Diagram>` tag is the build fingerprint, and it goes in the iframe URL. Browsers and the GCS edge cache keep a URL for an hour (`Cache-Control: public, max-age=3600`), so a page shows a change only when its tag has the new version. So:

1. Edit the source in a PR, and review the stills.
2. Run `node scripts/diagrams.mjs embed <name>` and update each `<Diagram>` tag for it in the same PR.
3. After the PR merges, run `node scripts/diagrams.mjs push --replace <name>`.

`push` without `--replace` never overwrites a published diagram.

## Check for drift

Run `node scripts/diagrams.mjs status --check` before you merge. It fails if a diagram changed since it was published, if a page embeds a diagram that does not exist or is not published, or if a `<Diagram>` tag has sizes or a version that do not match the diagram.
