from datetime import date
from pathlib import Path

import pymupdf

from mark_document.adapters.membrete import MembreteTemplate
from mark_document.domain.models import StampValues
from mark_document.services.stamping import StampOptions, stamp_pdf

TEMPLATE = Path(__file__).resolve().parents[1] / "sello_proto.pdf"


def make_pdf(path: Path, pages: int = 1, width=595, height=842) -> Path:
    doc = pymupdf.open()
    for _ in range(pages):
        page = doc.new_page(width=width, height=height)
        page.insert_text((72, 100), "Documento original")
    doc.save(path)
    doc.close()
    return path


def test_membrete_render_fills_values():
    rendered = MembreteTemplate(TEMPLATE).render(
        StampValues(num_rep="87623", proto=57228, fecha_rep=date(2021, 7, 23))
    )
    doc = pymupdf.open("pdf", rendered)
    text = doc[0].get_text()
    doc.close()
    assert "57228" in text
    assert "87623" in text
    assert "23" in text


def test_stamp_pdf_extends_page_and_keeps_source(tmp_path):
    src = make_pdf(tmp_path / "src.pdf", pages=2)
    src_bytes = src.read_bytes()
    output = tmp_path / "out" / "src.pdf"

    result = stamp_pdf(
        src,
        StampValues(num_rep="87623", proto=57228, fecha_rep=date(2021, 7, 23)),
        MembreteTemplate(TEMPLATE),
        output,
        StampOptions(band=72.0),
    )

    assert result.ok, result.error
    assert output.exists()
    assert src.read_bytes() == src_bytes  # original untouched

    out_doc = pymupdf.open(output)
    assert out_doc.page_count == 2
    assert round(out_doc[0].rect.height) == 842 + 72
    assert round(out_doc[0].rect.width) == 595
    out_doc.close()


def test_stamp_refuses_to_overwrite_source(tmp_path):
    src = make_pdf(tmp_path / "src.pdf")
    result = stamp_pdf(
        src,
        StampValues(num_rep="1", proto=2),
        MembreteTemplate(TEMPLATE),
        src,
    )
    assert not result.ok
