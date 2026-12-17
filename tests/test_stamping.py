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
    assert "PROTOCOLIZADO" in out_doc[0].get_text()
    # Only the first page is stamped; the rest keep their original size.
    assert round(out_doc[1].rect.height) == 842
    assert round(out_doc[1].rect.width) == 595
    assert "PROTOCOLIZADO" not in out_doc[1].get_text()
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


ASSETS = Path(__file__).resolve().parents[1] / "src" / "mark_document" / "assets"


def _heading_y(page):
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"])
            if "CONTRATO DE CRÉDITO" in text:
                return line["bbox"][1]
    return None


def test_reference_mode_reproduces_example_post(tmp_path):
    """Stamping example_pre must match the Adobe reference (example_post)."""
    post_doc = pymupdf.open(ASSETS / "example_post.pdf")
    post = post_doc[0]
    output = tmp_path / "example_out.pdf"

    result = stamp_pdf(
        ASSETS / "example_pre.pdf",
        StampValues(num_rep="100128", proto=195477, fecha_rep=date(2026, 12, 10)),
        MembreteTemplate(TEMPLATE),
        output,
    )
    assert result.ok, result.error

    doc = pymupdf.open(output)
    page = doc[0]

    # The template frame/labels (a FreeText annotation in sello_proto.pdf)
    # must be part of the stamped page, not only the filled values.
    assert "PROTOCOLIZADO" in page.get_text()
    assert "DOCUMENTO" in page.get_text()

    # Same final page size as the reference.
    assert round(page.rect.width) == round(post.rect.width)
    assert round(page.rect.height) == round(post.rect.height)

    # Source content stays anchored at the top (extra height goes below).
    assert abs(_heading_y(page) - _heading_y(post)) < 0.5

    # Filled values land where the reference has them.
    for token in ("195477", "100128", "10-12-2026"):
        mine = page.search_for(token)
        ref = post.search_for(token)
        assert mine and ref, token
        assert abs(mine[0].x0 - ref[0].x0) < 3.0, token
        assert abs(mine[0].y0 - ref[0].y0) < 3.0, token

    # The stamp frame is placed at the measured top-right position.
    stamp = [x for x in page.get_xobjects() if 150 < (x[3][2] - x[3][0]) < 220]
    assert stamp, "stamp xobject not found"
    x0, _, x1, y1_pdf = stamp[0][3]
    top = page.rect.height - y1_pdf
    assert abs(x0 - 404.04) < 1.5
    assert abs(top - 11.34) < 1.5
    assert abs(x1 - 588.51) < 1.5

    doc.close()
    post_doc.close()
