"""Stamping engine: add a top band and draw the membrete stamp."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable, Iterable, List, Optional

import pymupdf

from ..adapters.membrete import MembreteTemplate
from ..domain.models import Assignment, StampValues


@dataclass
class StampOptions:
    band: float = 144.0  # extra height: 144 "reference", 72 top-shifted "extend"
    page_mode: str = "reference"  # "reference" | "extend" | "auto" | "overlay" | "keep_a4_scale"
    stamp_margin: float = 14.0  # legacy "keep_a4_scale" only
    stamp_height_ratio: float = 0.80  # legacy "keep_a4_scale" only
    stamp_right_margin: Optional[float] = None  # None -> reference default
    stamp_top: float = 18.888
    frame_width: float = 169.242


# Reference stamp geometry measured from the Adobe output (example_post.pdf):
# the frame sits at the top-right corner of a 612pt-wide page.
_REF_RIGHT_MARGIN = 30.531
_REF_TOP = 18.888
_REF_BORDER_W = 169.242

# Minimum gap between the stamp frame and existing content in "auto" mode.
_AUTO_CLEARANCE = 12.0

# Built-in "Agregar espacio superior" profiles measured from the reference
# pairs in ``assets``:
# - example_pre -> example_post: the stamp area is free, so the page grows
#   144 pt below while the source content stays anchored at the top; the
#   stamp sits 30.531 pt from the right edge.
# - pre_second_document -> post_second_document: the stamp area is occupied,
#   so a 72 pt band is inserted at the top (content shifts down) and the
#   stamp sits 92.04 pt from the right edge.
_FREE_SPACE_BAND = 144.0
_FREE_SPACE_RIGHT_MARGIN = 30.531
_OCCUPIED_SPACE_BAND = 72.0
_OCCUPIED_SPACE_RIGHT_MARGIN = 92.04


@dataclass
class StampResult:
    source: Path
    output: Optional[Path]
    ok: bool
    pages: int = 0
    skipped: bool = False
    error: str = ""


def output_path_for(src: Path, main_dir: Path, output_dir: Path) -> Path:
    src = Path(src)
    try:
        relative = src.relative_to(main_dir)
    except ValueError:
        relative = Path(src.name)
    return Path(output_dir) / relative


def stamp_pdf(
    src: Path,
    values: StampValues,
    template: MembreteTemplate,
    output: Path,
    options: Optional[StampOptions] = None,
) -> StampResult:
    options = options or StampOptions()
    src = Path(src)
    output = Path(output)
    if src.resolve() == output.resolve():
        return StampResult(src, output, ok=False, error="Salida igual al original.")

    try:
        mode = _mode_scale(options)
        reference_border = None
        reference_scale = 1.0
        if mode in ("reference", "extend", "auto", "overlay"):
            reference_border = template.border_rect()
            if reference_border is not None and reference_border.width > 0:
                reference_scale = options.frame_width / reference_border.width
            template_bytes = template.render(values, font_scale=1.0 / reference_scale)
        else:
            template_bytes = template.render(values)

        doc = pymupdf.open(src)
        stamp = pymupdf.open("pdf", template_bytes)
        out = pymupdf.open()

        if doc.page_count > 0:
            page = doc[0]
            width = page.rect.width
            height = page.rect.height
            if mode == "reference":
                new_h = height + options.band
                new_page = out.new_page(width=width, height=new_h)
                # Keep the source content anchored at the top; extra space goes below.
                target = pymupdf.Rect(0, 0, width, height)
                new_page.show_pdf_page(target, doc, page.number, keep_proportion=False)
                _place_stamp_frame(
                    new_page, stamp, width, reference_border, reference_scale, options
                )
            elif mode == "extend":
                new_h = height + options.band
                new_page = out.new_page(width=width, height=new_h)
                # Insert the band at the top: source content shifts down by band.
                target = pymupdf.Rect(0, options.band, width, new_h)
                new_page.show_pdf_page(target, doc, page.number, keep_proportion=False)
                _place_stamp_frame(
                    new_page, stamp, width, reference_border, reference_scale, options
                )
            elif mode == "auto":
                # "Agregar espacio superior": always reserve room using the
                # reference profiles from assets instead of overlaying in place.
                frame = _frame_rect(width, reference_border, reference_scale, options)
                top = _top_content_in_rect(page, frame) if frame is not None else None
                if top is None:
                    # Free stamp area: reproduce example_post (extra space
                    # below, source content anchored at the top).
                    band = _FREE_SPACE_BAND
                    new_page = out.new_page(width=width, height=height + band)
                    new_page.show_pdf_page(
                        pymupdf.Rect(0, 0, width, height),
                        doc,
                        page.number,
                        keep_proportion=False,
                    )
                    _place_stamp_frame(
                        new_page,
                        stamp,
                        width,
                        reference_border,
                        reference_scale,
                        _auto_options(options, _FREE_SPACE_RIGHT_MARGIN),
                    )
                else:
                    # Occupied stamp area: reproduce post_second_document (top
                    # band of at least 72 pt, content shifted down).
                    occupied = _auto_options(options, _OCCUPIED_SPACE_RIGHT_MARGIN)
                    frame = _frame_rect(
                        width, reference_border, reference_scale, occupied
                    )
                    top = (
                        _top_content_in_rect(page, frame)
                        if frame is not None
                        else None
                    )
                    minimal = (
                        math.ceil(frame.y1 + _AUTO_CLEARANCE - top)
                        if frame is not None and top is not None
                        else 1.0
                    )
                    band = max(_OCCUPIED_SPACE_BAND, max(1.0, minimal))
                    new_page = out.new_page(width=width, height=height + band)
                    new_page.show_pdf_page(
                        pymupdf.Rect(0, band, width, height + band),
                        doc,
                        page.number,
                        keep_proportion=False,
                    )
                    _place_stamp_frame(
                        new_page,
                        stamp,
                        width,
                        reference_border,
                        reference_scale,
                        occupied,
                    )
            elif mode == "overlay":
                # "Sin agregado": keep the original page size and overlay the
                # stamp at the top-right, even if content is already there.
                new_page = out.new_page(width=width, height=height)
                new_page.show_pdf_page(
                    pymupdf.Rect(0, 0, width, height),
                    doc,
                    page.number,
                    keep_proportion=False,
                )
                _place_stamp_frame(
                    new_page, stamp, width, reference_border, reference_scale, options
                )
            else:
                new_page = out.new_page(width=width, height=height)
                target = pymupdf.Rect(0, options.band, width, height)
                new_page.show_pdf_page(target, doc, page.number, keep_proportion=True)
                _place_stamp(new_page, stamp, width, options)

            # Only the first page carries the stamp and its extra space; the
            # remaining pages are copied unchanged.
            if doc.page_count > 1:
                out.insert_pdf(doc, from_page=1, to_page=doc.page_count - 1)

        output.parent.mkdir(parents=True, exist_ok=True)
        out.save(output, garbage=4, deflate=True)
        pages = out.page_count
        out.close()
        doc.close()
        stamp.close()
        return StampResult(src, output, ok=True, pages=pages)
    except Exception as exc:  # pragma: no cover - surfaced to the UI
        return StampResult(src, output, ok=False, error=str(exc))


def _mode_scale(options: StampOptions) -> str:
    if options.page_mode in (
        "reference",
        "extend",
        "auto",
        "overlay",
        "keep_a4_scale",
    ):
        return options.page_mode
    return "reference"


def _auto_options(options: StampOptions, right_margin: float) -> StampOptions:
    """Fill the mode's built-in right margin unless the caller set one."""
    if options.stamp_right_margin is not None:
        return options
    return replace(options, stamp_right_margin=right_margin)


def _frame_rect(
    page_width: float, border, scale: float, options: StampOptions
) -> Optional[pymupdf.Rect]:
    """Target rectangle of the stamp frame in page coordinates."""
    if border is None:
        return None
    right_margin = (
        options.stamp_right_margin
        if options.stamp_right_margin is not None
        else _REF_RIGHT_MARGIN
    )
    x1 = page_width - right_margin
    frame_x0 = x1 - options.frame_width
    frame_y0 = options.stamp_top
    return pymupdf.Rect(
        frame_x0, frame_y0, x1, frame_y0 + border.height * scale
    )


def _place_stamp_frame(
    page, stamp_doc, page_width: float, border, scale: float, options: StampOptions
) -> None:
    """Place the stamp so its frame lands at the configured top-right position."""
    if stamp_doc.page_count == 0 or border is None:
        return
    stamp_page = stamp_doc[0]
    sw, sh = stamp_page.rect.width, stamp_page.rect.height
    if sw <= 0 or sh <= 0:
        return
    frame = _frame_rect(page_width, border, scale, options)
    if frame is None:
        return
    x0 = frame.x0 - border.x0 * scale
    y0 = frame.y0 - border.y0 * scale
    rect = pymupdf.Rect(x0, y0, x0 + sw * scale, y0 + sh * scale)
    page.show_pdf_page(rect, stamp_doc, 0, keep_proportion=False)


def _top_content_in_rect(page, rect: pymupdf.Rect) -> Optional[float]:
    """Top edge of visible page content intersecting ``rect``, if any.

    Text, images and non-background drawings count as content; white fills,
    white strokes and page-sized background rectangles are ignored so a blank
    background does not trigger a band.
    """
    tops: List[float] = []
    for word in page.get_text("words"):
        word_rect = pymupdf.Rect(word[:4])
        if word_rect.intersects(rect):
            tops.append(word_rect.y0)
    for info in page.get_images(full=True):
        try:
            rects = page.get_image_rects(info[0])
        except Exception:  # pragma: no cover - broken image metadata
            rects = []
        for image_rect in rects:
            if image_rect.intersects(rect):
                tops.append(image_rect.y0)
    page_area = page.rect.width * page.rect.height
    for drawing in page.get_drawings():
        drawing_rect = drawing["rect"]
        if not drawing_rect.intersects(rect):
            continue
        if _is_background_drawing(drawing, page_area):
            continue
        tops.append(drawing_rect.y0)
    return min(tops) if tops else None


def _is_background_drawing(drawing, page_area: float) -> bool:
    fill = drawing.get("fill")
    color = drawing.get("color")
    if fill is None and color is None:
        return True
    if fill is not None and max(fill) >= 0.99:
        return True
    if color is not None and max(color) >= 0.99:
        return True
    rect = drawing["rect"]
    return rect.width * rect.height >= page_area * 0.9


def _place_stamp(page, stamp_doc, page_width: float, options: StampOptions) -> None:
    if stamp_doc.page_count == 0:
        return
    stamp_page = stamp_doc[0]
    sw, sh = stamp_page.rect.width, stamp_page.rect.height
    if sw <= 0 or sh <= 0:
        return
    target_h = min(options.band * options.stamp_height_ratio, sh * 2.5)
    scale = target_h / sh
    target_w = sw * scale
    x1 = page_width - options.stamp_margin
    x0 = x1 - target_w
    y0 = options.stamp_margin
    rect = pymupdf.Rect(x0, y0, x1, y0 + target_h)
    page.show_pdf_page(rect, stamp_doc, 0, keep_proportion=True)


def stamp_batch(
    assignments: Iterable[Assignment],
    rows_by_pdf_output,
    template: MembreteTemplate,
    options: Optional[StampOptions] = None,
    on_progress: Optional[Callable[[int, int, StampResult], None]] = None,
    should_stop: Optional[Callable[[], bool]] = None,
) -> List[StampResult]:
    """Stamp a batch. ``rows_by_pdf_output`` maps each assignment to its output path."""
    options = options or StampOptions()
    items = list(assignments)
    total = len(items)
    results: List[StampResult] = []
    for index, assignment in enumerate(items, start=1):
        if should_stop and should_stop():
            break
        output = rows_by_pdf_output(assignment)
        values = StampValues(
            num_rep=assignment.num_rep,
            proto=int(assignment.proto) if assignment.proto is not None else 0,
            fecha_rep=assignment.fecha_rep,
        )
        result = stamp_pdf(assignment.pdf_path, values, template, output, options)
        results.append(result)
        if on_progress:
            on_progress(index, total, result)
    return results
