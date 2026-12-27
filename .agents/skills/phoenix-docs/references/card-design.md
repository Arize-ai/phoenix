# Card design language

Card art is a quiet signpost. The card title carries the words. The art tells the reader, at a glance, which product or which part of Phoenix the card is about. Exact values live in `scripts/card_design.py`; this page explains what they are for.

## Principles

1. **One idea per card.** A logo, a logo with one qualifier, or one gesture from the product. Nothing else.
2. **Flat fills, one step of depth.** No gradients, glows, blurred shadows, textures, patterns or decorative lines. A topic drawing gets its depth from one raised plate with flat faces, like the blocks in the hero diagram on the docs home page. Drawings use hairlines and slim bars, not heavy filled blocks.
3. **Black and white first.** Shapes use the docs' neutral grays. Color appears once, and only in a topic drawing.
4. **No text.** Words in art are unreadable at card size and repeat the card title or the page heading.
5. **Designed for the smallest card.** A 1200 px canvas shows at 158 CSS px in a 4-column grid, about one eighth of its size. Draw so the art still reads there.
6. **The name is the picture.** Cards with the same art share one name and one file (see [card-images.md](card-images.md)).

## Choose art in context

Before adding an image, identify the product, source, or action it represents. Check it beside the neighboring cards with their titles and descriptions. Each image must help distinguish a choice. Repeating a general topic drawing across different tasks adds height without adding meaning; use compact icon cards for those links.

Review new art at 158 px and 334 px, in both themes, and inspect the page layout. Successful image downloads, fingerprints, and builds verify delivery, not visual quality. If a page review is blocked, record that gap instead of calling the design approved.

Review banners with the page title, description, introduction, and first actionable section. Use a banner when it adds context; skip it when it only repeats the heading and delays the setup steps.

## Canvas and palette

The canvas is 1200 × 675 (16:9). The ground is flat gray-900, close to the docs' dark card body, so in dark mode a logo seems to sit on the card itself. Each card also has a light image in the `paper` palette: a gray-50 ground, the light card body, with the roles inverted. In light mode that image merges into the card the same way. Draw every card so it holds up in both palettes; `cards.py render --sheet` shows each theme with its own images.

Content centers on an optical center slightly above the middle of the canvas.

| Role | Color | Use |
| --- | --- | --- |
| Ground | `#151616` gray-900 | The whole canvas |
| Ink | `#F7F7F8` gray-50 | Logos, qualifiers, the lockup divider, primary shapes |
| Secondary | `#A1A4AB` gray-400 | Supporting shapes, tool outlines, text bars |
| Guide | `#565A62` gray-600 | Edges, rules, tracks, container outlines |
| Face | `#2B2D31` gray-800 | The top of a raised plate |
| Raised | `#3D4046` gray-700 | Header bands on a plate |
| Focal | `#39C7FF` cyan | The one shape the reader should look at, in topic drawings only |

All colors come from the docs' neutral ramp and accent in `docs/style.css`. Do not add brand colors. The light image and banners swap these roles for a palette; see [Page banners](#page-banners).

## Logo cards

A logo card shows one brand mark in ink, centered.

- **The mark.** Use the brand's single-color symbol. Use the wordmark only when the brand has no symbol. The renderer paints the mark's shape in ink, so a mark with a background or multicolor fills must be cleaned to one silhouette first.
- **Size by visual weight.** Marks are sized by their area, not by their width or height, so a square symbol and a wide mark look equally heavy. A cap keeps any mark inside a box about half the canvas wide and two fifths tall. Thin or outlined marks get a small boost so they do not look lighter than solid ones.

### The lockup

When sibling cards share a brand, each adds one qualifier after a divider: brand, divider, qualifier.

- The brand and the qualifier have the **same height** and the **same ink**.
- The divider is a thin light rule of the same height.
- The space on each side of the divider is equal.
- The three parts center as one group.

A qualifier is either a **language** (Python, TypeScript, JavaScript, Node.js, Go, Java, .NET) or a **Phoenix capability** (evals). Capability glyphs come from the app's own icon set, `js/app/src/components/core/icon/Icons.tsx`, so docs and product use the same symbol for the same idea. Use at most one qualifier.

A card that compares two products shows both brand marks in the lockup, one on each side of the divider.

Overview pages that list many brands (the integrations index) show only the plain brand mark; a qualifier there reads as noise. On a brand's own pages, add a qualifier only when it separates sibling cards. A brand's own sub-products keep the plain brand mark. When one qualifier cannot separate every variant, pick the one that names the product area and let the card titles carry the rest.

Never replace a brand mark with a generic or capability icon. A card about an AWS, Google or Microsoft product always shows that brand's own mark.

For a language, use the mark readers associate with it, not the newest one: Java is the coffee cup, not Duke.

## Topic cards

A topic card draws one gesture from the Phoenix surface it teaches. It uses a small vocabulary of shapes, each with one meaning:

| Shape | Means |
| --- | --- |
| Rounded bar | A line of text or a value |
| Circle | An agent or LLM step |
| Rounded square, outlined | A tool call |
| Raised plate | A container or surface: a subagent, a table, a window, a result list |
| Ring | A score |
| Column | A measured result |
| Chevron | A command prompt or a processing step |
| Play triangle | A video |

One shape in each drawing is cyan. It marks what the reader should look at: the selected span, the passing score, the answer. The row or chip that holds the cyan shape may carry a tint of the same cyan (16% opacity), the way the app marks a selected row. Do not tint anything else.

Line weights are the same in every drawing, so a grid of cards reads as one set:

| Weight | Canvas px | Use |
| --- | --- | --- |
| Hairline | 4 | Containers, rules, connectors, tracks |
| Glyph | 6 to 10 | Chevrons, checks, braces, tool outlines |
| Bar | 20 | A line of text or a value, with fully rounded ends |

### The plate

The surface that a gesture happens on is a plate raised off the card: a top face in the face color over a lip 18 px tall. The lip is the face color shaded 20% darker, in every palette, so the plate reads as raised on both themes. Both have a hairline edge.

- A product surface, such as a trace, a prompt, a table or a terminal, is one plate with a radius of 28. Shapes on it have a fill and no stroke.
- A single step that the drawing is about, such as the judge model or a span processor, is a small square plate.
- Use one plate per drawing. Shapes that feed it or come out of it sit flat on the card.
- Centre the plate and its lip together on the optical centre.

| Motif | Drawing | Cyan shape |
| --- | --- | --- |
| `trace` | A span tree and waterfall on a plate: four spans on one timeline, each starting inside its parent | The selected span |
| `eval` | A score ring around a check mark, on a square plate | The score arc |
| `prompt` | Three lines of text on a plate; the middle line holds a template variable | The variable |
| `dataset` | A ruled table: a header band, three rows, three columns | One value in the selected row |
| `dataset-csv` | A folded file with a grid of delimited rows | One imported value |
| `dataset-jsonl` | Braces around separate record lines | One record |
| `dataset-synthetic` | A sparkle producing new example lines | The generation sparkle |
| `experiment` | Three pairs of slim columns on a baseline rule, baseline in gray beside candidate in ink | The best candidate |
| `agent` | A trajectory read left to right: agent step, tool call, a subagent box holding its own step and tool, then the answer | The answer |
| `retrieval` | A magnifier beside three ranked result bars | The top result |
| `cli` | A terminal window under a header band, its prompt waiting above two lines of output: `>_` | The cursor |
| `judge` | Answer lines pass through a judge model into a score ring | The score arc |
| `pipeline` | Spans pass through one processing step and come out | One processed span |
| `sandbox` | Code brackets inside a dashed, isolated boundary | The slash in `</>` |
| `annotation` | Three trace lines, each with a label chip | The chip marking a failure |
| `video` | A player frame with a play button and a progress bar | The progress |

Dataset-source drawings live in `scripts/dataset_card_design.py`. A four-point sparkle means generated examples. Use these drawings to distinguish source formats, rather than repeating the generic dataset table across task links.

### Drawing a new motif

- Use the shape vocabulary above. Give a new shape a meaning before you use it.
- Use eight shapes or fewer. Remove anything the reader does not need to recognize the gesture.
- Make exactly one shape cyan.
- Keep the drawing inside the middle of the canvas, around the optical center, with the same margins as the other motifs.
- Use the line weights above. Keep every shape at least 28 px long.
- Do not fill a large shape with ink. Ink is for glyphs, steps and the one bar that leads the drawing.
- Render the review sheet and compare the new motif beside the others at 158 px and 334 px, in both themes.

## Page banners

A banner opens a docs page with one piece of art, centred. The page heading sits right below it, so the banner never repeats the page title or carries any other text. Exact values live in `scripts/banner_design.py`.

- **Canvas.** 1600 × 320 (5:1), a short strip, so the page heading and first steps stay near the top. It shows at up to 689 CSS px on desktop and 350 px on a phone. `docs/style.css` holds every banner to 5:1 with `object-fit: cover`, so art made for another canvas loses only ground.
- **Grid.** Twelve 94 px columns with 24 px gutters, 104 px side margins and 48 px top and bottom margins. The art centres in columns 2–11; columns 1 and 12 stay empty.
- **Palette.** Each banner uses one palette from `[palettes]` in `cards.toml`. A palette gives each color role in the table above (ground, face, ink, secondary, guide, raised, focal) one color. The page key picks the palette, so banners rotate through the set and a page keeps its palette when other banners change. A banner may name its palette with `palette`. `graphite` is the cards' own palette. Every color must be a token in `docs/style.css` (the neutral ramp, the page grounds or the accent), and ink, secondary and focal must stand out from the ground. Cards stay in graphite: a grid of different grounds reads as a pattern, not as a set of choices.
- **Themes.** `[themes]` in `cards.toml` maps each palette to the palette it uses on each docs theme. A dark ground becomes its light counterpart on the light theme, and a light ground its dark counterpart on the dark theme, so a banner never shows as a bright strip on a dark page or a dark strip on a white one. `deep` reads on both themes and stays.
- **No text.** No title, label, description or caption. The manifest `title` is the image's alt text only.
- **Art.** Exactly one of:
  - a topic drawing, scaled into the art box;
  - one brand mark, sized by visual weight like a logo card;
  - two to six brand marks in one centred row of equal cells. Cells have a maximum width, so a few marks stay together as a group. A wide mark may use more of its cell's width, so it keeps the weight of its neighbours.
- **Banner-only drawings.** A drawing that only banners need lives in `banner_design.py`, drawn with the card vocabulary in card coordinates, so it can move to `card_design.py` later. Moving it changes every card's fingerprint. `settings` shows three labelled switches; the one switched on is cyan. A switch means a setting.

## Do not

- Use screenshots. Product UI is unreadable at card size.
- Use brand colors, a second accent, or cyan on a logo card.
- Put badges, tiles or stickers in a corner.
- Add decoration: dot grids, rails, frames, glows or noise.
- Put text in the art, banners included. A banner must not repeat the page title.
