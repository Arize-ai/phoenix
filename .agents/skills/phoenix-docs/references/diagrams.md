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
7. **Sized for the column.** The wide layout is 680 px wide and shows at 1:1 in the docs column. The narrow layout is 340 px wide, for phones. Text is never drawn below its role size at the declared width; the column then scales the whole drawing, as [Screens](#screens) shows. Each diagram declares both sizes.

## Screens

A diagram shows in an iframe that cuts off everything outside its canvas. The docs column changes width with the screen, so the iframe scales the drawing:

| Window | Column | Layout | Scale |
| --- | --- | --- | --- |
| 320 to 430 px (phones) | 280 to 390 px | narrow | 0.82 to 1.15 |
| 480 to 639 px | 440 to 599 px | narrow, capped at 425 px | 1.25 |
| 640 to 1023 px | 600 to 728 px | wide | 0.88 to 1.07 |
| 1024 px and wider | 529 to 721 px | wide | 0.78 to 1.06 |

Every diagram must work at every width in this table, in both themes. A diagram that looks right in its stills can still fail on a phone:

- **Nothing leaves the canvas.** Every shape and every frame of the motion stays inside the declared size, strokes included. A row that slides out of a list, an arrow that overshoots, or a box that is 1 px too tall is cut off. Clip a list that scrolls to its own region, and make the declared height hold the tallest frame.
- **Text keeps a margin from the right and bottom edges.** Text can start at x = 0 to line up with the page, but it must not end at the edge: a wider font fallback on a phone then cuts the last glyph.
- **The sizes on the tag match the diagram.** A stale `wide` or `narrow` on a `<Diagram>` tag gives the iframe the wrong aspect ratio, so the drawing is letterboxed or cut.

`check` and `screens` test these. Run both before you publish a diagram, and fix every problem that they report.

## Layout

Space is part of the design. A diagram that is correct but cramped looks unfinished next to the page text.

- **Padding.** Keep at least 16 px between content and the edge of a container, on every side. A row keeps 16 px at its sides and is about 28 px high, like the span rows in the app. A chip keeps at least 8 px on each side of its text. Size chips and columns from the text that they hold: measure it with `getComputedTextLength()`, and use the widest value that the shape holds at any time. Never use a fixed width for text that changes.
- **Edges.** The ground is transparent, so content can start at the left edge of the canvas and line up with the page text. Use the same left edge for every column of content, and the same margin on the right. Put a 1 px stroke at x = 0.5 so that it is not cut.
- **Gutters.** Keep at least 24 px between containers that sit side by side. A connector in a gutter is at least 20 px long and uses `--line`, not the faintest token. Its arrowhead stops 4 px from the target, and every connector in the diagram ends the same way.
- **Size to content.** A container is as large as its content and padding, and no larger. Containers in one row share their top and bottom edges. A kicker sits about 10 px above its container.
- **Balanced columns.** When containers in one row hold different amounts of content, make each as tall as the tallest one, and share the extra height among its cells, so each cell grows and the gaps between cells stay the same size in every container. Don't widen the gaps, and don't leave the extra height under the last cell. A one-line cell, such as a footer row, keeps its height. A connector between two of them meets both at their shared vertical center.
- **No dead zones.** Do not leave an empty quadrant or a container with an empty half. If the layout leaves a hole, move or resize a container, or reduce the declared height.
- **Short connectors.** Each connector has a clear start and end and touches what it connects. Do not route a long line through empty space to go back to an earlier container. Change the layout so that the flow reads left to right or top to bottom.
- **Grid lines stop at text.** A grid line, a playhead or a lifeline never runs through a label. Break the line around the text.
- **Sequences.** Order the lifelines so that each message joins two lifelines that are next to each other. If a participant takes part in only one phase, draw its lifeline only in that phase. Then messages in the other phases do not cross it.
- **Marks.** Logos and icons have one size in the whole diagram: about 14 px high, in a fixed-width slot, in `--t2`, monochrome. A wide logo fits the slot width instead. Each mark has its name as a `<title>`, so a reader can find out what it is. Put each item in one place only: if a column lists a surface, no other column lists it again.
- **Narrow layout.** The same rules apply at 340 px. Stack the containers at full width. Do not draw lines along the edge of the canvas.

## Borders and emphasis

- **One border per shape.** Do not draw a stroked shape just inside another stroked shape. Inner parts, such as rows, cells and slots, use a fill and no stroke. Use a fill that is one step from the container, such as `--chip` on a `--surface` box, or no fill. A `--surface` row in a `--surface` box cannot be seen. Put the stroke on the container or on the row, not on both. If the rows have strokes, do not draw a box around them: use a kicker above the rows.
- **Mark the active item by changing its color.** Change its fill to the accent tint and its text to accent, or change its existing stroke to accent. Do not add an outline around it. When two parts of one item are active, mark the item once.
- **Light strokes.** A container stroke is 1 px. An accent stroke is at most 1.5 px.
- **No dividers inside an item.** Use space to separate the parts of a cell or a chip, and to separate a header from its rows.
- **Opaque fills on lines.** A tinted fill is translucent, so a line behind it shows through. Put a `--surface` fill under a tinted shape that sits on a line.
- **Matching corners.** A container has a radius of about 10, a row or a cell about 6, and a chip about 4. A nested shape has the outer radius minus its inset, so the corners stay parallel.
- **A small amount of accent.** At most about three items are accent at the same time. If more items are accent, the reader cannot see which one is important. Accent is for the item that is active now. A fixed reference, such as a cutoff line or an axis, is gray in every frame.
- **Dimmed, not hidden.** An item that is not active yet uses an opacity of at least 0.4, so that it stays readable in the dark theme.
- **Both ends of a move.** When something moves from one item to another, mark the item that it leaves and the item that it goes to, including an empty slot or a placeholder.
- **Check the dark theme.** `--line-soft` almost disappears on the dark page. Use `--line` for every line or region that a reader must see, and use `--line-soft` only for quiet borders next to a `--surface` fill.

## Motion

- Motion shows cause and effect: a playhead moves, a delay fills, a scope moves to the next target. Do not animate for decoration.
- Aim for 8 to 12 seconds, then hold the last frame for about 2.5 seconds. Allow more time for a workflow with retries or multiple passes. The last frame shows the complete idea, because readers with reduced motion see only that frame.
- A moving item follows a gutter or a connector. It never passes over text or another chip, even for a moment. Plan its path when you plan the layout.
- `update(t)` must be a pure function of `t`. Do not use timers, CSS transitions, or state kept between frames. Stills then match what readers see.
- The runtime adds a 26 px pause control in the top-right corner. It scales with the drawing when the docs column is narrower than the declared width (about 528 px at a 1280 px window). Keep the top-right 30 × 30 px of each layout empty, kickers included, and move content down in a layout where it would overlap.

### Loops with return paths

Use [the AI engineering ring](../assets/diagrams/ai-engineering-ring.html) as a reference when a workflow can return to a previous step before it completes a lap.

- Make the route readable while paused. Give the two phases distinct headings and align the divider with parallel cuts in the ring. Mirror the cuts so their widths match.
- Use flat fills for the top and side faces. Keep blocks stationary. If a dot grid helps show the drawing plane, use one pattern across the canvas and keep the labels legible.
- Measure the space between a return arrow and the visible inner rim after projection. A smaller ellipse leaves less space at the top and bottom than at the sides. Offset each point along the rim's normal and aim the arrowhead along the final segment.
- Hold each step long enough to read its name. The ring uses 0.6 seconds. Highlight all visible faces and the corresponding label. Keep the number legible against the active fill.
- Light the direction markers in order. Trace the route to the next step and keep the completed path visible. On a retry, fade only the part that the agent repeats.
- Show the effect of finishing a lap. In the ring, the deployment label lights at the crossing, then the agent gains a layer and its performance meter advances.
- Review both themes and layouts in the docs column. Capture the start, a handoff, each retry, the deployment, and the final hold. Watch a complete replay to check that the trace resets and the labels stay still.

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
| `docs/snippets/diagram.mdx` | The `<Diagram>` snippet. It loads one iframe per theme and per layout, and caps the narrow iframe at 1.25 times its width. |

A diagram declares itself in its `<head>`:

```html
<title>When project evaluators run on spans, traces, and sessions</title>
<meta name="description" content="A chat session with three turns …">
<meta name="diagram-wide" content="680x300">
<meta name="diagram-narrow" content="340x272">
<meta name="diagram-stills" content="1.2,4.6,10.5">
```

`build({ svg, width, height, layout })` draws the shapes for the layout, `wide` or `narrow`, and returns `update(t)`. Start from the existing diagram that is closest to the new one.

- `Diagram.start` loads the fonts before it calls `build`, so `getComputedTextLength()` in `build` returns the final width.
- `base.css` styles the type roles with `svg .<role>` selectors, such as `svg .chip-text`. A class that recolors one of these roles needs a selector at least that specific, such as `svg .moving .chip-text`. If it is less specific, the color does not change and no error shows.

## Add a diagram

1. Write `assets/diagrams/<name>.html`. Use a kebab-case name for the idea, not for the page: `evaluation-delay`, not `overview-diagram-2`.
2. Run `node scripts/diagrams.mjs check <name>`. It measures every shape in each layout, every 0.1 seconds of the motion, and fails if one is outside the canvas, text ends within 2 px of the right or bottom edge, or text is under the pause control.
3. Run `node scripts/diagrams.mjs stills <name>`. It prints a review sheet with each theme, each layout, and each time in `diagram-stills`. Check each still against the rules above: Design, Layout, and Borders and emphasis. Look for text that overlaps or is cut off, content under the pause control, text that touches an edge, empty areas, and borders inside borders. Also run `stills <name> --at <times>` for frames during motion, because a moving item can cover text that the stills do not show.
4. Run `node scripts/diagrams.mjs push <name>`. A new path is safe to upload from a branch, because no live page uses it yet.
5. Run `node scripts/diagrams.mjs embed <name>` and paste its two lines into the page: the import after the frontmatter, and the `<Diagram>` tag where the diagram goes.
6. Start the local docs server (`npx mint dev`) and run `node scripts/diagrams.mjs screens <name> --base http://localhost:3000`. It loads each page that embeds the diagram at 320 to 1440 px, in both themes. It fails if a page scrolls sideways, an embed shows no iframe or the wrong theme or layout, the drawing does not fill its iframe, or the drawing is scaled outside 0.75 to 1.3 times its size. It prints a review sheet per diagram with each width in each theme: look at every frame of it for text or shapes that are cut off.

## Change a published diagram

Diagram paths never change. Replacing a published file changes every live page that uses it, before your PR merges. The `version` on each `<Diagram>` tag is the build fingerprint, and it goes in the iframe URL. Browsers and the GCS edge cache keep a URL for an hour (`Cache-Control: public, max-age=3600`), so a page shows a change only when its tag has the new version. So:

1. Edit the source in a PR. Run `check`, review the stills, and run `screens`. Until you replace the published file, `screens` shows the old one.
2. Run `node scripts/diagrams.mjs embed <name>` and update each `<Diagram>` tag for it in the same PR.
3. After the PR merges, run `node scripts/diagrams.mjs push --replace <name>` at once. Until then, the deployed pages request the new version and get the old file, and caches keep it under the new URL for an hour.

`push` without `--replace` never overwrites a published diagram. Every build inlines `base.css` and `runtime.js`, so a change to either one changes every diagram: update all the tags, and replace all the diagrams after the merge.

## Check for drift

Run `node scripts/diagrams.mjs status --check` before you merge, and again after `push --replace`. Before the merge, only the diagrams that the PR changed can show "changed since publish". It fails if a diagram changed since it was published, if a page embeds a diagram that does not exist or is not published, or if a `<Diagram>` tag has sizes or a version that do not match the diagram.
