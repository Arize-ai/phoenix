"""Card art templates for Phoenix docs.

Pure functions: a card spec and its resolved marks in, an SVG document out.
`cards.py` fingerprints this module's code (not its comments or formatting),
so a visual change here re-renders every card. Keep I/O and CLI code out.

The look is flat and nearly black and white, built only from the docs'
neutral ramp in docs/style.css. The ground is the dark card body color, so in
dark mode a logo appears to sit on the card itself. cards.py also paints each
card in the light `paper` palette for the light theme. Cyan appears only as the
one focal element of a motif.

references/card-design.md describes this design in plain English. Change
the two together.

Scale: 1200 canvas px render at 158 CSS px in a 4-column grid (x0.13) and
334 CSS px in a 2-column grid (x0.28). Container hairlines are 4px, glyph
strokes 6px or more and text bars 20px, so they survive the smaller size.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from html import escape

W, H = 1200, 675
CX, CY = W / 2, 324  # optical centre, a little above the geometric one

# The docs' neutral ramp (docs/style.css) and its one accent.
GROUND = "#151616"  # gray-900, the dark card body
INK = "#F7F7F8"  # gray-50, logos and primary shapes
SECONDARY = "#A1A4AB"  # gray-400, secondary shapes
GUIDE = "#565A62"  # gray-600, edges, rules and tracks
FACE = "#2B2D31"  # gray-800, the top of a raised plate
RAISED = "#3D4046"  # gray-700, header bands on a plate
FOCAL = "#39C7FF"  # the docs' dark-mode accent


@dataclass(frozen=True)
class Mark:
    """A monochrome logo or glyph, measured by the caller."""

    href: str  # data URI of the source image
    aspect: float  # intrinsic height / width of the source image
    bbox: tuple[float, float, float, float]  # visible ink as fractions (x0, y0, x1, y1)
    density: float  # share of the ink bbox that is opaque


def el(tag: str, *children: str, **attrs: object) -> str:
    """Build one SVG element. `stroke_width=2` becomes `stroke-width="2"`."""
    parts = []
    for key, value in attrs.items():
        if value is None:
            continue
        if isinstance(value, float):
            value = f"{value:.2f}".rstrip("0").rstrip(".")
        parts.append(f'{key.rstrip("_").replace("_", "-")}="{escape(str(value))}"')
    head = f"<{tag} {' '.join(parts)}" if parts else f"<{tag}"
    return f"{head}>{''.join(children)}</{tag}>" if children else f"{head}/>"


def compose(card: dict, marks: dict[str, Mark]) -> str:
    """Return the SVG document for one card spec."""
    template = card.get("template", "logo")
    seed = card["id"]
    badge = card.get("badge")
    if template == "logo":
        body = _logo_body(marks[card["logo"]], marks[badge] if badge else None)
    elif template == "topic":
        if badge:
            raise ValueError(f"{seed}: badges belong to logo cards")
        body = MOTIFS[card["motif"]]()
    else:
        raise ValueError(f"{seed}: unknown template {template!r}")
    return el(
        "svg",
        el("defs", _recolor("ink", INK)),
        el("rect", width=W, height=H, fill=GROUND),
        body,
        xmlns="http://www.w3.org/2000/svg",
        width=W,
        height=H,
        viewBox=f"0 0 {W} {H}",
    )


# --- Marks -----------------------------------------------------------------------


def _recolor(name: str, color: str) -> str:
    """A filter that paints any mark in one color while keeping its alpha."""
    return el(
        "filter",
        el("feFlood", flood_color=color),
        el("feComposite", in2="SourceAlpha", operator="in"),
        id=name,
        color_interpolation_filters="sRGB",
    )


def _ratio(mark: Mark) -> float:
    x0, y0, x1, y1 = mark.bbox
    return (x1 - x0) / ((y1 - y0) * mark.aspect)


def _fit(mark: Mark, box_w: float, box_h: float, area: float) -> tuple[float, float]:
    """Size a mark's ink by visual area, capped by a box."""
    ratio = _ratio(mark)
    w = math.sqrt(area * ratio)
    # Thin or outlined marks read lighter than solid ones; nudge them up a little.
    w *= min(max((0.5 / max(mark.density, 0.05)) ** 0.3, 0.92), 1.25)
    h = w / ratio
    if h > box_h:
        w, h = box_h * ratio, box_h
    if w > box_w:
        w, h = box_w, box_w / ratio
    return w, h


def _draw(mark: Mark, cx: float, cy: float, w: float, h: float) -> str:
    """Draw a mark so its ink, not its source padding, is w x h centred on (cx, cy)."""
    x0, y0, x1, _ = mark.bbox
    img_w = w / (x1 - x0)
    img_h = img_w * mark.aspect
    return el(
        "image",
        x=cx - w / 2 - x0 * img_w,
        y=cy - h / 2 - y0 * img_h,
        width=img_w,
        height=img_h,
        filter="url(#ink)",
        href=mark.href,
    )


# --- Logo cards ------------------------------------------------------------------


def _logo_body(logo: Mark, qualifier: Mark | None) -> str:
    """The brand mark alone, or locked up with a qualifier of the same height.

    The lockup reads left to right: brand, divider, qualifier (a language or a
    Phoenix capability), all in the same light ink and centred as one group.
    """
    if qualifier is None:
        w, h = _fit(logo, W * 0.46, H * 0.40, W * H * 0.07)
        return _draw(logo, CX, CY, w, h)
    lw, lh = _fit(logo, W * 0.32, H * 0.27, W * H * 0.04)
    # The qualifier takes the brand's height; only very wide marks shrink.
    qh = min(lh, W * 0.26 / _ratio(qualifier))
    qw = qh * _ratio(qualifier)
    gap, rule = 60, 4
    left = CX - (lw + gap + rule + gap + qw) / 2
    rule_x = left + lw + gap
    return (
        _draw(logo, left + lw / 2, CY, lw, lh)
        + el("rect", x=rule_x, y=CY - lh / 2, width=rule, height=lh, rx=2, fill=INK)
        + _draw(qualifier, rule_x + rule + gap + qw / 2, CY, qw, qh)
    )


# --- Topic motifs ----------------------------------------------------------------
# Each motif is one gesture from the product. The surface it happens on is a
# plate raised off the card, like the blocks in the docs' hero diagram: a top
# face over a shaded lip. Slim bars and glyphs sit on the plate. One shape per
# motif is cyan; the row or chip that holds it may carry a tint of the same cyan.

HAIR = 4  # plate edges, rules and connectors
STROKE = 8  # glyphs: chevrons, checks, braces
BAR = 20  # the thickness of a line of text or a value
TINT = 0.16  # the opacity of the accent behind a selected row or chip
LIFT = 18  # how far a plate stands off the card
SHADE = 0.2  # how much darker a plate's lip is than its top, in every palette


def _bar(x: float, y: float, w: float, fill: str, h: float = BAR) -> str:
    """A rounded bar, vertically centred on y."""
    return el("rect", x=x, y=y - h / 2, width=w, height=h, rx=h / 2, fill=fill)


def _line(x1: float, y1: float, x2: float, y2: float, color: str = GUIDE, width=HAIR) -> str:
    return el(
        "line", x1=x1, y1=y1, x2=x2, y2=y2, stroke=color, stroke_width=width, stroke_linecap="round"
    )


def plate_path(d: str, band: str = "") -> str:
    """Raise any closed outline off the card: its lip, then its top face."""
    edge = {"stroke": GUIDE, "stroke_width": HAIR, "stroke_linejoin": "round"}
    return (
        el("path", d=d, fill=FACE, transform=f"translate(0 {LIFT})", **edge)
        + el("path", d=d, fill="#000000", fill_opacity=SHADE, transform=f"translate(0 {LIFT})")
        + el("path", d=d, fill=FACE)
        + band
        + el("path", d=d, fill="none", **edge)
    )


def _plate(x: float, y: float, w: float, h: float, rx: float = 28, band: float = 0) -> str:
    """A raised surface with its top face at (x, y). `band` adds a header band."""
    r = rx
    d = (
        f"M{x + r} {y} H{x + w - r} Q{x + w} {y} {x + w} {y + r} V{y + h - r} "
        f"Q{x + w} {y + h} {x + w - r} {y + h} H{x + r} Q{x} {y + h} {x} {y + h - r} "
        f"V{y + r} Q{x} {y} {x + r} {y} Z"
    )
    head = (
        f"M{x} {y + band} V{y + r} Q{x} {y} {x + r} {y} H{x + w - r} "
        f"Q{x + w} {y} {x + w} {y + r} V{y + band} Z"
    )
    return plate_path(d, el("path", d=head, fill=RAISED) if band else "")


def _top(h: float) -> float:
    """The y of a plate's top face, so the plate and its lip centre on the card."""
    return CY - (h + LIFT) / 2


def _tint(x: float, y: float, w: float, h: float, rx: float = 14) -> str:
    """The selected row or chip: a tint of the accent, centred on y."""
    return el("rect", x=x, y=y - h / 2, width=w, height=h, rx=rx, fill=FOCAL, fill_opacity=TINT)


def _ring(cx: float, cy: float, r: float, width: float, share: float) -> str:
    """A score: a track with an accent arc over `share` of it."""
    circ = 2 * math.pi * r
    ring = {"cx": cx, "cy": cy, "r": r, "fill": "none", "stroke_width": width}
    return el("circle", **ring, stroke=GUIDE) + el(
        "circle",
        **ring,
        stroke=FOCAL,
        stroke_linecap="round",
        stroke_dasharray=f"{circ * share:.1f} {circ:.1f}",
        transform=f"rotate(-90 {cx} {cy})",
    )


def _trace() -> str:
    """Span tree and waterfall: four spans on one timeline, one selected."""
    w, h, pitch = 660, 300, 60
    x, y = CX - w / 2, _top(h)
    spans = [(0, 0.0, 1.0, INK), (1, 0.06, 0.46, SECONDARY), (1, 0.5, 0.94, FOCAL)]
    spans.append((2, 0.56, 0.78, SECONDARY))
    bx, span = x + 196, w - 196 - 44
    out = [_plate(x, y, w, h), _tint(x + 20, y + 60 + 2 * pitch, w - 40, 44)]
    for i, (depth, a, b, fill) in enumerate(spans):
        cy = y + 60 + i * pitch
        kind = {"x": x + 40 + depth * 32, "y": cy - 14, "width": 28, "height": 28, "rx": 8}
        out.append(el("rect", **kind, fill=SECONDARY))
        out.append(_bar(bx + span * a, cy, span * (b - a), fill))
    return "".join(out)


def _eval() -> str:
    """Score ring: a passing score with a check."""
    w, h = 320, 300
    x, y = CX - w / 2, _top(h)
    cy = y + h / 2
    check = f"M{CX - 36} {cy + 2} l25 25 l48 -52"
    return _plate(x, y, w, h, 48) + _ring(CX, cy, 88, 16, 0.78) + _stroke_path(check, INK, 12)


def _prompt() -> str:
    """Prompt template: three lines of text, one holding a variable."""
    w, h, pitch = 660, 300, 72
    x, y = CX - w / 2, _top(h)
    x0, cy = x + 60, y + h / 2
    return (
        _plate(x, y, w, h)
        + _bar(x0, cy - pitch, 540, SECONDARY)
        + _bar(x0, cy, 130, SECONDARY)
        + _tint(x0 + 150, cy, 230, 50)
        + _bar(x0 + 178, cy, 174, FOCAL)
        + _bar(x0 + 400, cy, 140, SECONDARY)
        + _bar(x0, cy + pitch, 360, SECONDARY)
    )


def _dataset() -> str:
    """Table: a header row over three example rows, one selected."""
    w, row = 660, 76
    x, y = CX - w / 2, _top(row * 4)
    cols = [x, x + 200, x + 440]
    out = [_plate(x, y, w, row * 4, band=row), _tint(x + 16, y + row * 2.5, w - 32, row - 24)]
    widths = [(110, 150, 120), (90, 170, 80), (120, 130, 100), (70, 160, 110)]
    for r, row_widths in enumerate(widths):
        cy = y + row * r + row / 2
        for c, bar_w in enumerate(row_widths):
            fill = INK if r == 0 else (FOCAL if (r, c) == (2, 0) else SECONDARY)
            out.append(_bar(cols[c] + 40, cy, bar_w, fill, h=16))
    return "".join(out)


def _experiment() -> str:
    """Comparison: baseline and candidate runs, the best candidate highlighted."""
    w, h = 560, 320
    x, y = CX - w / 2, _top(h)
    base = y + h - 52
    pairs = [(0.45, 0.62), (0.52, 0.86), (0.4, 0.58)]
    out = [_plate(x, y, w, h), _line(x + 52, base + 2, x + w - 52, base + 2)]
    for i, (a, b) in enumerate(pairs):
        cx = x + 89 + i * 138
        out.append(_column(cx, base, a * 230, SECONDARY))
        out.append(_column(cx + 58, base, b * 230, FOCAL if i == 1 else INK))
    return "".join(out)


def _column(x: float, base: float, h: float, fill: str) -> str:
    w, r = 48, 12
    d = f"M{x} {base} v{-(h - r)} q0 {-r} {r} {-r} h{w - 2 * r} q{r} 0 {r} {r} v{h - r} Z"
    return el("path", d=d, fill=fill)


def _agent() -> str:
    """Agent trajectory: the agent calls a tool, hands off to a subagent that
    calls its own tool, and returns the answer."""
    r, s, box_w, box_h, gap = 34, 62, 290, 170, 70
    top = _top(box_h)
    y = top + box_h / 2

    def step(x: float, radius: float, fill: str) -> str:
        return el("circle", cx=x, cy=y, r=radius, fill=fill)

    def tool(x: float, size: float, fill: str) -> str:
        box = {"x": x - size / 2, "y": y - size / 2, "width": size, "height": size}
        return el("rect", **box, rx=size * 0.26, fill=fill, stroke=SECONDARY, stroke_width=6)

    # Agent, tool, subagent and answer, evenly spaced and centred as a group.
    start = CX - (2 * r + s + box_w + 2 * r + 3 * gap) / 2 + r
    first_tool = start + r + gap + s / 2
    box_x = first_tool + s / 2 + gap
    answer = box_x + box_w + gap + r
    inner_step, inner_tool = box_x + 82, box_x + box_w - 82
    return (
        _line(start, y, box_x, y)
        + _line(box_x + box_w, y, answer, y)
        + _plate(box_x, top, box_w, box_h)
        + _line(inner_step, y, inner_tool, y)
        + step(start, r, INK)
        + tool(first_tool, s, GROUND)
        + step(inner_step, 24, INK)
        + tool(inner_tool, 46, FACE)
        + el("circle", cx=answer, cy=y, r=r + 22, fill=FOCAL, fill_opacity=TINT)
        + step(answer, r, FOCAL)
    )


def _retrieval() -> str:
    """Retrieval: a search over three ranked results, the top one highlighted."""
    w, h, pitch = 480, 250, 68
    x, y = 460, _top(h)
    cy = y + h / 2
    lens = el("circle", cx=318, cy=cy - 14, r=50, fill="none", stroke=INK, stroke_width=10)
    handle = _line(355, cy + 23, 392, cy + 60, INK, 10)
    results = "".join(
        _bar(x + 50, cy - pitch + i * pitch, bar_w, FOCAL if i == 0 else SECONDARY)
        for i, bar_w in enumerate((360, 280, 200))
    )
    return lens + handle + _plate(x, y, w, h) + _tint(x + 22, cy - pitch, w - 44, 50) + results


def _chevron(x: float, y: float, size: float, color: str, width: float = STROKE, flip=False) -> str:
    """A > (or <) mark: a command prompt or a processing step."""
    dx = -size if flip else size
    return _stroke_path(f"M{x} {y - size} l{dx} {size} l{-dx} {size}", color, width)


def _stroke_path(d: str, color: str, width: float) -> str:
    return el(
        "path",
        d=d,
        fill="none",
        stroke=color,
        stroke_width=width,
        stroke_linecap="round",
        stroke_linejoin="round",
    )


def _cli() -> str:
    """Terminal: a window under a header band, its prompt waiting on the cursor."""
    w, h, band = 560, 320, 60
    x, y = CX - w / 2, _top(h)
    size, gap, cursor = 34, 30, 84
    px, py = x + 64, y + band + 80
    dots = "".join(
        el("circle", cx=x + 40 + i * 32, cy=y + band / 2, r=8, fill=SECONDARY) for i in range(3)
    )
    return (
        _plate(x, y, w, h, band=band)
        + dots
        + _chevron(px, py, size, INK, 10)
        + _bar(px + size + gap, py + size - 6, cursor, FOCAL, h=12)
        + _bar(px, py + 96, 300, GUIDE)
        + _bar(px, py + 144, 210, GUIDE)
    )


def _tile(cx: float, size: float) -> tuple[str, float]:
    """A small square plate for one step, and the y of its centre."""
    y = _top(size)
    return _plate(cx - size / 2, y, size, size, size * 0.26), y + size / 2


def _judge() -> str:
    """Eval model: an answer passes through a judge model and comes out scored."""
    ring_r, pitch, size = 56, 52, 130
    tile, cy = _tile(680, size)
    return (
        _bar(270, cy - pitch, 220, SECONDARY)
        + _bar(270, cy, 180, SECONDARY)
        + _bar(270, cy + pitch, 140, SECONDARY)
        + _line(524, cy, 680 - size / 2 - 12, cy)
        + _line(680 + size / 2 + 12, cy, 900 - ring_r - 20, cy)
        + tile
        + el("circle", cx=680, cy=cy, r=30, fill=INK)
        + _ring(900, cy, ring_r, 14, 0.78)
    )


def _pipeline() -> str:
    """Span processor: spans go in, pass one processing step, and go out."""
    pitch = 64
    tile, cy = _tile(CX, 120)
    out = [_bar(260, cy + dy, w, SECONDARY) for dy, w in ((-pitch, 200), (0, 150), (pitch, 180))]
    out += [tile, _chevron(CX - 9, cy, 20, INK)]
    out.append(_tint(722, cy, 206, 48))
    out += [
        _bar(740, cy + dy, w, fill)
        for dy, w, fill in ((-pitch, 200, INK), (0, 150, FOCAL), (pitch, 180, INK))
    ]
    return "".join(out)


def _sandbox() -> str:
    """Sandbox: code running inside an isolated boundary."""
    w, h, inset = 380, 270, 26
    x, y = CX - w / 2, _top(h)
    cy = y + h / 2
    fence = {"x": x + inset, "y": y + inset, "width": w - 2 * inset, "height": h - 2 * inset}
    return (
        _plate(x, y, w, h, 36)
        + el(
            "rect",
            **fence,
            rx=14,
            fill="none",
            stroke=GUIDE,
            stroke_width=HAIR,
            stroke_dasharray="16 14",
        )
        + _chevron(CX - 46, cy, 40, INK, 10, flip=True)
        + _chevron(CX + 46, cy, 40, INK, 10)
        + _stroke_path(f"M{CX + 20} {cy - 52} L{CX - 20} {cy + 52}", FOCAL, 10)
    )


def _annotation() -> str:
    """Error analysis: traces read and labeled, one label marking a failure."""
    w, h, pitch = 700, 290, 74
    x, y = CX - w / 2, _top(h)
    out = [_plate(x, y, w, h)]
    for i, (bar_w, hot) in enumerate(((340, False), (280, True), (380, False))):
        cy = y + h / 2 - pitch + i * pitch
        out.append(_bar(x + 50, cy, bar_w, SECONDARY))
        chip = {"x": x + w - 200, "y": cy - 20, "width": 150, "height": 40, "rx": 20}
        if hot:
            out.append(el("rect", **chip, fill=FOCAL))
        else:
            out.append(el("rect", **chip, fill="none", stroke=GUIDE, stroke_width=HAIR))
    return "".join(out)


def _video() -> str:
    """Video: a player frame with a play button and a progress bar."""
    w, h = 520, 300
    x, y = CX - w / 2, _top(h)
    cy = y + 126
    tri = f"M{CX - 24} {cy - 42} L{CX + 44} {cy} L{CX - 24} {cy + 42} Z"
    return (
        _plate(x, y, w, h)
        + el("path", d=tri, fill=INK, stroke=INK, stroke_width=8, stroke_linejoin="round")
        + _bar(x + 48, y + h - 52, w - 96, GUIDE, h=8)
        + _bar(x + 48, y + h - 52, (w - 96) * 0.42, FOCAL, h=8)
    )


MOTIFS = {
    "trace": _trace,
    "eval": _eval,
    "dataset": _dataset,
    "prompt": _prompt,
    "experiment": _experiment,
    "agent": _agent,
    "retrieval": _retrieval,
    "cli": _cli,
    "judge": _judge,
    "pipeline": _pipeline,
    "sandbox": _sandbox,
    "annotation": _annotation,
    "video": _video,
}
