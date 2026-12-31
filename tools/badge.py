#!/usr/bin/env python3
"""tools/badge.py — the conformance badge: a deterministic flat SVG.

The badge reads `<label> | <message>`: `kaleidl | conformant` in green
(`#4c1`) when a runtime conforms to the vector suite, `kaleidl |
non-conformant` in red (`#e05d44`) otherwise (kaleidl/kaleidl-testsuite#122).
The output is deterministic — no timestamp, no random id, no external
reference: the same inputs always render the same bytes, so a badge
uploaded from CI is diffable. Text is XML-escaped and the widths are
computed from the text lengths (Verdana 11px, ~6.5px per character).

    from badge import conformance_badge
    svg = conformance_badge(True)

CLI:

    python3 tools/badge.py --conformant --out kaleidl-conformant.svg
    python3 tools/badge.py --non-conformant --out kaleidl-non-conformant.svg
"""

from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape

CONFORMANT_COLOR = "#4c1"
NON_CONFORMANT_COLOR = "#e05d44"
LABEL_COLOR = "#555"
TEXT_COLOR = "#fff"
HEIGHT = 20
# Verdana 11px averages ~6.5px per character; widths are kept in tenths
# of a pixel so the arithmetic is integer and deterministic.
CHAR_WIDTH_TENTHS = 65
PADDING = 10
TEXT_BASELINE_Y = 15
GRADIENT_ID = "kaleidl-badge-gradient"
CLIP_ID = "kaleidl-badge-clip"


def text_width(text: str) -> int:
    """The rendered width of `text` in whole pixels (rounded up)."""
    return (len(text) * CHAR_WIDTH_TENTHS + 9) // 10


def _format_half(value: int) -> str:
    """Half of an integer pixel width, formatted deterministically."""
    whole, half = divmod(value, 2)
    return f"{whole}.5" if half else str(whole)


def _escape(text: str) -> str:
    return escape(text, {'"': "&quot;", "'": "&apos;"})


def render(label: str, message: str, color: str) -> str:
    """Render a flat shields-style badge `<label> | <message>` in `color`."""
    label_width = text_width(label) + PADDING
    message_width = text_width(message) + PADDING
    width = label_width + message_width
    label_x = _format_half(label_width)
    message_x = _format_half(label_width * 2 + message_width)
    aria = _escape(f"{label} | {message}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}"'
        f' height="{HEIGHT}" role="img" aria-label="{aria}">\n'
        f"  <title>{aria}</title>\n"
        f'  <linearGradient id="{GRADIENT_ID}" x2="0" y2="100%">\n'
        '    <stop offset="0" stop-color="#bbb" stop-opacity=".1"/>\n'
        '    <stop offset="1" stop-opacity=".1"/>\n'
        "  </linearGradient>\n"
        f'  <clipPath id="{CLIP_ID}">'
        f'<rect width="{width}" height="{HEIGHT}" rx="3" fill="#fff"/></clipPath>\n'
        f'  <g clip-path="url(#{CLIP_ID})">\n'
        f'    <rect width="{label_width}" height="{HEIGHT}" fill="{LABEL_COLOR}"/>\n'
        f'    <rect x="{label_width}" width="{message_width}" height="{HEIGHT}"'
        f' fill="{_escape(color)}"/>\n'
        f'    <rect width="{width}" height="{HEIGHT}" fill="url(#{GRADIENT_ID})"/>\n'
        "  </g>\n"
        f'  <g fill="{TEXT_COLOR}" text-anchor="middle"'
        ' font-family="Verdana,Geneva,DejaVu Sans,sans-serif" font-size="11">\n'
        f'    <text x="{label_x}" y="{TEXT_BASELINE_Y}">{_escape(label)}</text>\n'
        f'    <text x="{message_x}" y="{TEXT_BASELINE_Y}">{_escape(message)}</text>\n'
        "  </g>\n"
        "</svg>\n"
    )


def conformance_badge(conformant: bool, label: str = "kaleidl") -> str:
    """The badge for a conformance verdict: green when conformant, red otherwise."""
    if conformant:
        return render(label, "conformant", CONFORMANT_COLOR)
    return render(label, "non-conformant", NON_CONFORMANT_COLOR)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Render the deterministic kaleidl conformance badge (flat SVG)."
    )
    verdict = parser.add_mutually_exclusive_group(required=True)
    verdict.add_argument(
        "--conformant",
        action="store_true",
        help="render the green `kaleidl | conformant` badge",
    )
    verdict.add_argument(
        "--non-conformant",
        action="store_true",
        help="render the red `kaleidl | non-conformant` badge",
    )
    parser.add_argument("--label", default="kaleidl", help="the badge's left text")
    parser.add_argument("--out", help="write the SVG here (default: stdout)")
    opts = parser.parse_args(argv)
    svg = conformance_badge(opts.conformant, opts.label)
    if opts.out:
        out = Path(opts.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(svg, encoding="utf-8")
    else:
        print(svg, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
