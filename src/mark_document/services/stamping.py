"""Stamping engine: add a top band and draw the membrete stamp."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, List, Optional

import pymupdf

from ..adapters.membrete import MembreteTemplate
from ..domain.models import Assignment, StampValues


@dataclass
class StampOptions:
    band: float = 72.0  # points reserved at the top (1 inch)
    page_mode: str = "extend"  # "extend" | "keep_a4_scale"
    stamp_margin: float = 14.0
    stamp_height_ratio: float = 0.80  # of the band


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
        template_bytes = template.render(values)
        doc = pymupdf.open(src)
        stamp = pymupdf.open("pdf", template_bytes)
        out = pymupdf.open()

        scale = _mode_scale(options)
        for page in doc:
            width = page.rect.width
            height = page.rect.height
            if scale == "extend":
                new_h = height + options.band
                new_page = out.new_page(width=width, height=new_h)
                target = pymupdf.Rect(0, options.band, width, new_h)
                new_page.show_pdf_page(target, doc, page.number, keep_proportion=False)
            else:
                new_page = out.new_page(width=width, height=height)
                target = pymupdf.Rect(0, options.band, width, height)
                new_page.show_pdf_page(target, doc, page.number, keep_proportion=True)
            _place_stamp(new_page, stamp, width, options)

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
    return options.page_mode if options.page_mode in ("extend", "keep_a4_scale") else "extend"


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
