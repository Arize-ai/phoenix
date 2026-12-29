# Social media

Choose the asset that makes the point visible. For an interaction, crop a real recording
or screenshot with `phoenix-ui-capture`. For a command worth copying, make a code card.
For a launch, design a short visual story. Use `phoenix-explainer-video` for a walkthrough
when the audience needs instructions.

## Launch motion

- **Design the poster first.** Frame zero should work as a still. For an integration,
  pair the official marks side by side at comparable visual weight. Follow
  `assets/brand/README.md` and the partner’s brand rules. Preserve clear space and
  proportions. Use a plain background and let the marks carry the frame.
- **Show what connects.** A line from the paired marks can branch to the capabilities
  the integration adds. A model picker can switch providers. Cut motion that could play
  unchanged behind an unrelated announcement, including ambient waves and particles.
- **Keep labels short.** Use the official wordmarks and a plain sans serif for any
  product labels. Leave the copy in the post.
- **Cut for the feed.** Hold the result long enough to read, then match the opening
  frame. Let the action set the length.

Review the exported video muted at ~360 px wide, including the first frame, fastest
transition, payoff and loop seam. Can you tell who is involved and what happened without
reading a paragraph? If the answer depends on the caption, simplify the shot. Describe
the action and any meaningful on-screen text in the alt text.

### Optional HTML render

Start with a blank composition. The existing renderer can capture custom HTML, SVG or
canvas without the explainer template. Expose `window.__video` with numeric `width`,
`height`, `fps`, `duration` (seconds) and `ready: true` once fonts and assets are loaded.
Implement `window.__seek(ms)` to draw any frame deterministically. Use even dimensions.
Run from the repo root with Playwright and ffmpeg installed. Set `DIR` to the working
directory containing the composition.

```sh
RENDER=.agents/skills/phoenix-explainer-video/scripts/render.mjs
node "$RENDER" "$DIR/index.html" --sheet 12
node "$RENDER" "$DIR/index.html" --out "$DIR/launch.mp4"
```

## Code cards and carousels

Use real, verified code. Crop to the relevant lines, emphasize the change and check the
longest line at phone width. Transcribe the snippet in the alt text.

For **static cards only**, copy `.agents/skills/phoenix-explainer-video/assets/template.html`
to the working directory as `index.html`. Copy this skill’s `assets/card.css` and the
logo from `assets/brand/` alongside it. Link `card.css` after the template styles.
Replace the sample scenes with one section per card and keep the runtime.

```html
<section class="scene card" data-dur="4">
  <img class="card-brand" src="arize-phoenix-logo-dark.svg" alt="Arize Phoenix">
  <div class="card-body">
    <h2 class="title">…</h2>
    <pre class="code">…</pre>
  </div>
</section>
```

Use the token classes in `card.css` and `.hl` on the key `.mask` line. With the renderer
above, capture each settled scene with `--look dark --stills 3.5,7.5 --stills-dir "$DIR/out"`.
For LinkedIn carousels, combine the stills into a PDF with one slide per page.
