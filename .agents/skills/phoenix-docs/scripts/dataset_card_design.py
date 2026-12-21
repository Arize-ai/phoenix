"""Source-specific dataset illustrations, using the shared card palette and canvas.

Keep these task drawings separate so adding one does not change existing card
fingerprints. The CLI includes this module only for the motifs defined here.
"""

from __future__ import annotations

import card_design as design


def _csv() -> str:
    """A folded document containing delimited rows and columns."""
    el = design.el
    return el(
        "g",
        design.plate_path("M390 104H690L810 224V544H390Z")
        + el(
            "path",
            d="M690 104V224H810",
            fill="none",
            stroke=design.GUIDE,
            stroke_width=design.HAIR,
            stroke_linejoin="round",
        )
        + el(
            "path",
            d="M442 270H758V480H442Z M442 340H758 M442 410H758 M547 270V480 M653 270V480",
            fill="none",
            stroke=design.GUIDE,
            stroke_width=design.HAIR,
        )
        + el("rect", x=463, y=296, width=62, height=18, rx=9, fill=design.SECONDARY)
        + el("rect", x=569, y=366, width=62, height=18, rx=9, fill=design.FOCAL)
        + el("rect", x=675, y=436, width=62, height=18, rx=9, fill=design.SECONDARY),
        transform=f"translate(0 {-design.LIFT / 2})",
    )


def _records(x: float, w: float, h: float, lines: list[tuple[float, str]]) -> str:
    """A plate of record lines, one per row."""
    y = design._top(h)
    cy = y + h / 2
    return design._plate(x, y, w, h) + "".join(
        design._bar(x + 40, cy + (i - 1) * 78, bar_w, fill) for i, (bar_w, fill) in enumerate(lines)
    )


def _jsonl() -> str:
    """Braces surround separate record lines, with one record selected."""
    el = design.el
    brace = (
        "M445 144H417Q377 144 377 184V274Q377 324 329 324Q377 324 377 374V464Q377 504 417 504H445"
    )
    stroke = {"fill": "none", "stroke": design.INK, "stroke_width": design.STROKE}
    lines = [(180, design.SECONDARY), (130, design.FOCAL), (180, design.SECONDARY)]
    return (
        el("path", d=brace, **stroke)
        + el("path", d=brace, transform="translate(1200 0) scale(-1 1)", **stroke)
        + _records(470, 260, 290, lines)
    )


def _synthetic() -> str:
    """Generated examples: a sparkle produces three new record lines."""
    el = design.el
    lines = [(210, design.SECONDARY), (160, design.INK), (210, design.SECONDARY)]
    return (
        el(
            "path",
            d="M400 220L428 296L504 324L428 352L400 428L372 352L296 324L372 296Z",
            fill=design.FOCAL,
        )
        + el(
            "path",
            d="M548 324H618 M590 296L618 324L590 352",
            fill="none",
            stroke=design.INK,
            stroke_width=design.STROKE,
            stroke_linecap="round",
            stroke_linejoin="round",
        )
        + _records(660, 290, 290, lines)
    )


MOTIFS = {
    "dataset-csv": _csv,
    "dataset-jsonl": _jsonl,
    "dataset-synthetic": _synthetic,
}


def compose(card: dict) -> str:
    """Render one dataset-source drawing on the shared card canvas."""
    return design.el(
        "svg",
        design.el("rect", width=design.W, height=design.H, fill=design.GROUND),
        MOTIFS[card["motif"]](),
        xmlns="http://www.w3.org/2000/svg",
        width=design.W,
        height=design.H,
        viewBox=f"0 0 {design.W} {design.H}",
    )
