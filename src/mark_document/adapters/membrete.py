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

# Reference stamp layout measured from the Adobe output (example_post.pdf).
# Coordinates are in template points and already account for the template's
# own crop box (which PyMuPDF normalizes to 0,0).
_REF_ANCHORS = {
    "protocolizado": (89.25, 22.90),
    "rep": (34.23, 38.63),
    "de": (102.73, 38.63),
}
_REF_SIZE_PROTOCOLIZADO = 14.0
_REF_SIZE_DETAIL = 13.0
_DATE_FORMAT = "%d-%m-%Y"


class MembreteTemplate:
    """Renders one filled stamp page from the ``sello_proto.pdf`` template.

    The template contains three lines with placeholders::

        PROTOCOLIZADO N°
        REP N°            DE
        DOCUMENTO

    When the template matches the reference layout, values are written at the
    positions measured from the reference output (larger value font, so they
    stand out from the 6pt labels). Otherwise values are inserted right after
    their anchor tokens.
    """

    def __init__(self, path: Path, font_path: Optional[Path] = None):
        self.path = Path(path)
        if not self.path.exists():
            raise FileNotFoundError(f"No existe la plantilla: {self.path}")
        self.font_path = Path(font_path) if font_path else None

    def border_rect(self):
        """Return the stamp frame rectangle in template coordinates, if any."""
        doc = pymupdf.open(self.path)
        try:
            page = doc[0]
            best = None
            for drawing in page.get_drawings():
                rect = drawing["rect"]
                if rect.width <= 50 or rect.height <= 20:
                    continue
                if rect.width >= page.rect.width - 1:
                    continue  # full-page background
                if best is None or rect.get_area() > best.get_area():
                    best = rect
            return best
        finally:
            doc.close()

    def render(self, values: StampValues, font_scale: float = 1.0) -> bytes:
        doc = pymupdf.open(self.path)
        # The template's frame and labels live in a FreeText annotation, which
        # page embedding (show_pdf_page) ignores. Bake it into page content
        # first, so the values written below end up on top of its white fill.
        doc.bake()
        page = doc[0]
        words = page.get_text("words")

        if _is_reference_template(page):
            anchors = _REF_ANCHORS
            size_proto = _REF_SIZE_PROTOCOLIZADO * font_scale
            size_detail = _REF_SIZE_DETAIL * font_scale
        else:
            lines = _group_by_line(words)
            anchors = _resolve_anchors(lines)
            size_proto = size_detail = _font_size(words, anchors)

        color = (0, 0, 0)
        date_text = values.fecha_rep.strftime(_DATE_FORMAT) if values.fecha_rep else ""

        _write(page, anchors.get("protocolizado"), str(values.proto), size_proto, color, self.font_path)
        _write(page, anchors.get("rep"), values.num_rep, size_detail, color, self.font_path)
        if date_text:
            _write(page, anchors.get("de"), date_text, size_detail, color, self.font_path)

        buffer = io.BytesIO()
        doc.save(buffer, garbage=4, deflate=True)
        doc.close()
        return buffer.getvalue()


def _is_reference_template(page) -> bool:
    if not (170.0 <= page.rect.width <= 200.0):
        return False
    text = page.get_text().upper()
    return _LABEL_PROTOCOLIZADO in text and _LABEL_REP in text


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


def _write(page, point, text, size, color, font_path) -> None:
    if not text or point is None:
        return
    kwargs = dict(fontsize=size, color=color)
    if font_path:
        kwargs.update(fontname="custom", fontfile=str(font_path))
    page.insert_text(point, text, **kwargs)
