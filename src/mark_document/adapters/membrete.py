"""Membrete template adapter: fill the ``sello_proto`` placeholders."""
from __future__ import annotations

import io
from pathlib import Path
from typing import List, Optional, Tuple

import pymupdf

from ..domain.models import StampValues

# Label tokens that anchor each value inside the template.
_LABEL_PROTOCOLIZADO = "PROTOCOLIZADO"
_LABEL_REP = "REP"
_LABEL_DE = "DE"

FALLBACK_FONT = "helv"


class MembreteTemplate:
    """Renders one filled stamp page from the ``sello_proto.pdf`` template.

    The template contains three lines with placeholders::

        PROTOCOLIZADO N°
        REP N°            DE
        DOCUMENTO

    Values are inserted right after their anchor tokens, preserving the
    template layout (graphics, boxes and fonts stay untouched).
    """

    def __init__(self, path: Path, font_path: Optional[Path] = None):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"No existe la plantilla: {self.path}")
        self.font_path = Path(font_path) if font_path else None

    def render(self, values: StampValues) -> bytes:
        doc = pymupdf.open(self.path)
        page = doc[0]
        words = page.get_text("words")

        lines = _group_by_line(words)
        anchors = _resolve_anchors(lines)

        size = _font_size(words, anchors)
        color = (0, 0, 0)
        date_text = values.fecha_rep.strftime("%d/%m/%Y") if values.fecha_rep else ""

        _write(page, anchors, "protocolizado", str(values.proto), size, color, self.font_path)
        _write(page, anchors, "rep", values.num_rep, size, color, self.font_path)
        if date_text:
            _write(page, anchors, "de", date_text, size, color, self.font_path)

        buffer = io.BytesIO()
        doc.save(buffer, garbage=4, deflate=True)
        doc.close()
        return buffer.getvalue()


def _group_by_line(words: List[Tuple]) -> dict:
    lines: dict = {}
    for word in words:
        # pymupdf word tuple: (x0, y0, x1, y1, text, block_no, line_no, word_no)
        x0, y0, x1, y1, text = word[0], word[1], word[2], word[3], word[4]
        key = (word[5], word[6])
        lines.setdefault(key, []).append((x0, y0, x1, y1, text))
    return lines


def _resolve_anchors(lines: dict) -> dict:
    """Find insertion anchors: (x, baseline_y) for each value."""
    anchors: dict = {}
    for items in lines.values():
        items_sorted = sorted(items, key=lambda w: w[0])
        labels = [w[4].upper() for w in items_sorted]
        joined = " ".join(labels)
        if _LABEL_PROTOCOLIZADO in joined:
            anchor = _after_token(items_sorted, _LABEL_PROTOCOLIZADO)
            if anchor:
                anchors["protocolizado"] = anchor
        if _LABEL_REP in labels and "de" not in anchors:
            anchor = _after_token(items_sorted, _LABEL_REP)
            if anchor:
                anchors["rep"] = anchor
            anchor_de = _after_token(items_sorted, _LABEL_DE)
            if anchor_de:
                anchors["de"] = anchor_de
    return anchors


def _after_token(items: List[Tuple], token: str) -> Optional[Tuple[float, float]]:
    """Return the point right after the token on its line."""
    for x0, y0, x1, y1, text in items:
        if text.upper().startswith(token):
            return (x1 + 2.0, y1)
    return None


def _font_size(words: List[Tuple], anchors: dict) -> float:
    if not words:
        return 8.0
    heights = [w[3] - w[1] for w in words if (w[3] - w[1]) > 0]
    if not heights:
        return 8.0
    # Median glyph height as a reasonable font size.
    heights.sort()
    return max(6.0, round(heights[len(heights) // 2], 1))


def _write(page, anchors, key, text, size, color, font_path) -> None:
    if not text:
        return
    point = anchors.get(key)
    if point is None:
        return
    kwargs = dict(fontsize=size, color=color)
    if font_path:
        kwargs.update(fontname="custom", fontfile=str(font_path))
    page.insert_text(point, text, **kwargs)
