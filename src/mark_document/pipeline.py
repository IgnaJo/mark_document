"""Reference-driven stamping pipeline.

The Adobe workflow that produces the reference outputs varies between document
families: the extra band can be added below (content anchored at the top) or
at the top (content shifted down), and the stamp frame's horizontal placement
changes.  This module derives those parameters from a ``pre -> post`` reference
pair and applies the same operation to any document of that family.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Iterable, Optional

import pymupdf

from .adapters.membrete import MembreteTemplate
from .domain.dates import parse_fecha
from .domain.models import StampValues
from .services.stamping import StampOptions, StampResult, stamp_pdf

_FRAME_TOP_LIMIT = 100.0

# Built-in UI profiles measured from the reference pairs in ``assets``.
# "Sin agregado" is the first pipeline (example_pre -> example_post): the
# stamp goes at the top and 144 pt are added below while the content stays
# anchored at the top.
NO_TOP_SPACE_PROFILE = StampOptions(
    band=144.0,
    page_mode="reference",
    stamp_right_margin=30.529,
    stamp_top=18.879,
    frame_width=169.257,
)
# "Agregar espacio superior" is the second example (pre_second -> post_second):
# a 72 pt band is inserted at the top and the content shifts down.
TOP_SPACE_PROFILE = StampOptions(
    band=72.0,
    page_mode="extend",
    stamp_right_margin=92.041,
    stamp_top=18.879,
    frame_width=169.257,
)


def derive_options(reference_pre: Path, reference_post: Path) -> StampOptions:
    """Measure the operation from a reference pair and return its options."""
    pre_doc = pymupdf.open(Path(reference_pre))
    post_doc = pymupdf.open(Path(reference_post))
    try:
        if pre_doc.page_count == 0 or post_doc.page_count == 0:
            raise ValueError("Los PDFs de referencia no tienen páginas.")
        pre_page, post_page = pre_doc[0], post_doc[0]
        band = round(post_page.rect.height - pre_page.rect.height, 2)
        if band < 0:
            raise ValueError("El PDF post es más bajo que el pre.")
        shift = _content_shift(pre_page, post_page)
        page_mode = "extend" if abs(shift - band) <= 1.0 else "reference"
        frame = _stamp_frame(post_page)
        if frame is None:
            raise ValueError(
                "No se encontró el marco del sello en el PDF post de referencia."
            )
        return StampOptions(
            band=band,
            page_mode=page_mode,
            stamp_right_margin=round(post_page.rect.width - frame.x1, 3),
            stamp_top=round(frame.y0, 3),
            frame_width=round(frame.width, 3),
        )
    finally:
        pre_doc.close()
        post_doc.close()


def _text_lines(page) -> dict:
    lines: dict = {}
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text and text not in lines:
                lines[text] = line["bbox"]
    return lines


def _content_shift(pre_page, post_page) -> float:
    """Median vertical shift of the text lines shared by both pages."""
    pre_lines = _text_lines(pre_page)
    post_lines = _text_lines(post_page)
    deltas = [
        post_lines[text][1] - pre_lines[text][1]
        for text in pre_lines
        if text in post_lines
    ]
    if not deltas:
        return 0.0
    deltas.sort()
    return deltas[len(deltas) // 2]


def _stamp_frame(page) -> Optional[pymupdf.Rect]:
    """Locate the dark, unfilled frame drawn by the stamp at the top."""
    best = None
    for drawing in page.get_drawings():
        color = drawing.get("color")
        if color is None or max(color) > 0.25:
            continue
        if drawing.get("fill") is not None:
            continue
        rect = drawing["rect"]
        if rect.y0 > _FRAME_TOP_LIMIT or rect.width < 100 or rect.height < 20:
            continue
        if best is None or rect.width * rect.height > best.width * best.height:
            best = rect
    return best


def stamp_from_reference(
    input_pdf: Path,
    reference_pre: Path,
    reference_post: Path,
    values: StampValues,
    output: Path,
    template: MembreteTemplate,
) -> StampResult:
    """Stamp ``input_pdf`` using the geometry derived from a reference pair."""
    options = derive_options(reference_pre, reference_post)
    return stamp_pdf(input_pdf, values, template, output, options)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="mark-document-pipeline",
        description="Estampa un PDF replicando la geometría de un par pre/post de referencia.",
    )
    parser.add_argument("--reference-pre", required=True, help="PDF de entrada de referencia")
    parser.add_argument("--reference-post", required=True, help="PDF de salida de referencia")
    parser.add_argument("--input", required=True, help="PDF a estampar")
    parser.add_argument("--output", required=True, help="PDF de salida")
    parser.add_argument("--template", default="sello_proto.pdf", help="Plantilla del membrete")
    parser.add_argument("--rep", required=True, help="N° REP.")
    parser.add_argument("--proto", required=True, type=int, help="N° protocolizado")
    parser.add_argument("--date", dest="fecha", default="", help="FECHA REP. (DD-MM-AAAA)")
    parser.add_argument(
        "--show-profile",
        action="store_true",
        help="Imprime la geometría derivada y termina",
    )
    return parser


def main(argv: Optional[Iterable[str]] = None) -> int:
    args = _build_parser().parse_args(list(argv) if argv is not None else None)
    reference_pre = Path(args.reference_pre)
    reference_post = Path(args.reference_post)

    if args.show_profile:
        options = asdict(derive_options(reference_pre, reference_post))
        print(json.dumps(options, ensure_ascii=False, indent=2))
        return 0

    fecha = None
    if args.fecha:
        fecha = parse_fecha(args.fecha)
        if fecha is None:
            print(f"Fecha inválida: {args.fecha!r}", file=sys.stderr)
            return 2

    result = stamp_from_reference(
        Path(args.input),
        reference_pre,
        reference_post,
        StampValues(num_rep=str(args.rep), proto=int(args.proto), fecha_rep=fecha),
        Path(args.output),
        MembreteTemplate(Path(args.template)),
    )
    if result.ok:
        print(f"OK: {result.output} ({result.pages} páginas)")
        return 0
    print(f"ERROR: {result.error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
