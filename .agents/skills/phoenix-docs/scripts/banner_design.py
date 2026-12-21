"""Page banner template for Phoenix docs.

Pure functions, like card_design: a banner spec and its marks in, an SVG
document out. Banners reuse the cards' marks and drawings, so cards never
depend on this module and a banner change never re-renders a card.
references/card-design.md describes both.
"""

from __future__ import annotations

import re

from card_design import (
    CX,
    CY,
    FACE,
    FOCAL,
    GROUND,
    GUIDE,
    INK,
    MOTIFS,
    RAISED,
    SECONDARY,
    Mark,
    _bar,
    _draw,
    _fit,
    _recolor,
    el,
)

# --- Page banners ----------------------------------------------------------------
# A banner opens a docs page as a 5:1 strip and shows one piece of art, centred.
# It carries no text: the page heading sits right below it and already names the
# page. The art sits in the middle ten columns of a 12-column grid (104px outer
# margins, 24px gutters, 94px columns), so it keeps one column of air on each
# side.

BW, BH = 1600, 320
MARGIN_X, MARGIN_Y, GUTTER, COLUMN = 104, 48, 24, 94
# Marks in a row are spaced no wider than this, so two or three marks stay a
# group instead of drifting to the edges.
MAX_MARK_PITCH = 240

# The cards' color roles. A banner palette (cards.toml) gives each role a color;
# a card drawing is painted in it by swapping each role's card color.
ROLES = {
    "ground": GROUND,
    "ink": INK,
    "secondary": SECONDARY,
    "guide": GUIDE,
    "face": FACE,
    "raised": RAISED,
    "focal": FOCAL,
}


def paint(svg: str, colors: dict[str, str]) -> str:
    """Repaint an SVG drawn in the card colors with a palette, role for role.

    One pass, so a palette that swaps two roles (light ground, dark ink) cannot
    repaint a color twice.
    """
    swap = {ROLES[role].lower(): color for role, color in colors.items()}
    pattern = "|".join(re.escape(c) for c in swap)
    return re.sub(rf'"({pattern})"', lambda m: f'"{swap[m.group(1).lower()]}"', svg, flags=re.I)


def columns(first: int, last: int) -> tuple[float, float]:
    """Left edge and width of grid columns first..last (1-based, inclusive)."""
    x = MARGIN_X + (first - 1) * (COLUMN + GUTTER)
    return x, (last - first + 1) * COLUMN + (last - first) * GUTTER


ART_COLUMNS = columns(2, 11)


def compose_banner(banner: dict, marks: dict[str, Mark]) -> str:
    """Return the SVG document for one page banner, painted in its palette."""
    if banner.get("motif"):
        art = _banner_motif(banner["motif"])
    elif banner.get("marks"):
        art = _banner_marks([marks[m] for m in banner["marks"]])
    elif banner.get("logo"):
        art = _banner_logo(marks[banner["logo"]])
    else:
        raise ValueError(f"{banner['id']}: a banner needs a motif, a logo or marks")
    svg = el(
        "svg",
        el("defs", _recolor("ink", INK)),
        el("rect", width=BW, height=BH, fill=GROUND),
        art,
        xmlns="http://www.w3.org/2000/svg",
        width=BW,
        height=BH,
        viewBox=f"0 0 {BW} {BH}",
    )
    return paint(svg, banner["colors"])


def _art_box() -> tuple[float, float, float, float]:
    x, w = ART_COLUMNS
    return x, MARGIN_Y, w, BH - 2 * MARGIN_Y


def _banner_motif(motif: str) -> str:
    """A topic drawing, scaled from its card footprint into the art box."""
    x, y, w, h = _art_box()
    foot_w, foot_h = 780, 420  # the drawings' footprint on the card canvas
    scale = min(w / foot_w, h / foot_h)
    dx, dy = x + w / 2 - CX * scale, y + h / 2 - CY * scale
    return el(
        "g", BANNER_MOTIFS[motif](), transform=f"translate({dx:.2f} {dy:.2f}) scale({scale:.4f})"
    )


def _banner_logo(mark: Mark) -> str:
    """One brand mark, centred, sized by visual weight like a logo card."""
    x, y, w, h = _art_box()
    mw, mh = _fit(mark, h * 1.3, h * 0.6, h * h * 0.32)
    return _draw(mark, x + w / 2, y + h / 2, mw, mh)


def _banner_marks(marks: list[Mark]) -> str:
    """Supported brands in one centred row of equal cells, sized by visual weight."""
    x, y, w, h = _art_box()
    pitch = min(w / len(marks), MAX_MARK_PITCH)
    side = min(pitch * 0.6, h * 0.5)
    left = x + (w - pitch * len(marks)) / 2
    out = []
    for i, mark in enumerate(marks):
        # A wide mark may use more of its cell's width, so it keeps the weight of
        # its square neighbours instead of shrinking to fit a square.
        mw, mh = _fit(mark, min(pitch * 0.8, side * 1.6), side, side * side * 0.55)
        out.append(_draw(mark, left + pitch * (i + 0.5), y + h / 2, mw, mh))
    return "".join(out)


# --- Banner-only drawings ----------------------------------------------------------
# Drawn in card coordinates with the cards' shape vocabulary, so one can move to
# card_design.MOTIFS when a card needs it. Moving it re-fingerprints every card.


def _switch(x: float, y: float, on: bool) -> str:
    """A setting: a track with its knob, cyan and to the right when on."""
    w, h, r = 120, 60, 18
    track = {"x": x, "y": y - h / 2, "width": w, "height": h, "rx": h / 2}
    if on:
        return el("rect", **track, fill=FOCAL) + el("circle", cx=x + w - h / 2, cy=y, r=r, fill=INK)
    return el("rect", **track, fill="none", stroke=GUIDE, stroke_width=4) + el(
        "circle", cx=x + h / 2, cy=y, r=r, fill=SECONDARY
    )


def _settings() -> str:
    """Settings: three labelled switches, one turned on."""
    x0, x1, step = 340, 740, 100
    rows = [(-step, 240, False), (0, 180, True), (step, 210, False)]
    return "".join(_bar(x0, CY + dy, w, SECONDARY) + _switch(x1, CY + dy, on) for dy, w, on in rows)


BANNER_MOTIFS = {**MOTIFS, "settings": _settings}
