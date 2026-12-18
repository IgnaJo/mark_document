from datetime import date
from pathlib import Path

import pymupdf

from mark_document.adapters.membrete import MembreteTemplate
from mark_document.domain.models import StampValues
from mark_document.pipeline import NO_TOP_SPACE_PROFILE, TOP_SPACE_PROFILE
from mark_document.services.stamping import StampOptions, stamp_pdf

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "mark_document" / "assets"
TEMPLATE = ROOT / "sello_proto.pdf"


def _values():
    return StampValues("101041", 199540, date(2026, 12, 14))


def _word_y(page, text):
    hits = [w for w in page.get_text("words") if w[4] == text]
    assert hits, f"missing word {text!r}"
    return hits[0][1]


def _heading_y(page):
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"])
            if "CONTRATO DE CRÉDITO" in text:
                return line["bbox"][1]
    return None


def _stamp_xobject(page):
    stamps = [x for x in page.get_xobjects() if 150 < (x[3][2] - x[3][0]) < 220]
    assert stamps, "stamp xobject not found"
    return stamps[0][3]


def test_no_top_space_profile_reproduces_example_post(tmp_path):
    out = tmp_path / "example_out.pdf"
    result = stamp_pdf(
        ASSETS / "example_pre.pdf",
        _values(),
        MembreteTemplate(TEMPLATE),
        out,
        NO_TOP_SPACE_PROFILE,
    )
    assert result.ok, result.error
    pre = pymupdf.open(ASSETS / "example_pre.pdf")[0]
    page = pymupdf.open(out)[0]
    # First pipeline: +144 pt below, content anchored at the top.
    assert round(page.rect.height) == 936
    assert abs(_heading_y(page) - _heading_y(pre)) < 0.5
    assert "PROTOCOLIZADO" in page.get_text()
    assert "199540" in page.get_text()
    x0, _, x1, y1_pdf = _stamp_xobject(page)
    top = page.rect.height - y1_pdf
    assert abs(x0 - 404.04) < 1.5
    assert abs(top - 11.34) < 1.5
    assert abs(x1 - 588.51) < 1.5


def test_top_space_profile_reproduces_post_second_document(tmp_path):
    out = tmp_path / "second_out.pdf"
    source = pymupdf.open(ASSETS / "pre_second_document.pdf")[0]
    source_y = _word_y(source, "CONTRATO")
    result = stamp_pdf(
        ASSETS / "pre_second_document.pdf",
        _values(),
        MembreteTemplate(TEMPLATE),
        out,
        TOP_SPACE_PROFILE,
    )
    assert result.ok, result.error
    page = pymupdf.open(out)[0]
    # Second example: +72 pt band on top, content shifted down.
    assert round(page.rect.height) == 864
    assert round(_word_y(page, "CONTRATO") - source_y) == 72
    assert "PROTOCOLIZADO" in page.get_text()
    assert "101041" in page.get_text()
    x0, _, x1, y1_pdf = _stamp_xobject(page)
    top = page.rect.height - y1_pdf
    assert abs(x0 - 342.51) < 1.5
    assert abs(top - 11.33) < 1.5
    assert abs((x1 - x0) - 184.45) < 2.0


def test_overlay_keeps_height_even_with_content(tmp_path):
    source = pymupdf.open(ASSETS / "pre_second_document.pdf")[0]
    source_y = _word_y(source, "CONTRATO")
    out = tmp_path / "overlay.pdf"
    result = stamp_pdf(
        ASSETS / "pre_second_document.pdf",
        _values(),
        MembreteTemplate(TEMPLATE),
        out,
        StampOptions(page_mode="overlay"),
    )
    assert result.ok, result.error
    page = pymupdf.open(out)[0]
    assert round(page.rect.height) == 792
    assert round(_word_y(page, "CONTRATO") - source_y) == 0
    assert "PROTOCOLIZADO" in page.get_text()


def test_profile_stamps_only_first_page_and_keeps_rest(tmp_path):
    source = tmp_path / "two_pages.pdf"
    doc = pymupdf.open()
    first = doc.new_page(width=612, height=792)
    first.insert_text((72, 120), "pagina uno")
    second = doc.new_page(width=612, height=792)
    second.insert_text((72, 120), "pagina dos")
    second_y = _word_y(second, "dos")
    doc.save(source)
    doc.close()

    out = tmp_path / "two_pages_out.pdf"
    result = stamp_pdf(
        source,
        _values(),
        MembreteTemplate(TEMPLATE),
        out,
        NO_TOP_SPACE_PROFILE,
    )
    assert result.ok, result.error
    result_doc = pymupdf.open(out)
    assert result_doc.page_count == 2
    # First page: first-pipeline profile (+144) and stamp.
    assert round(result_doc[0].rect.height) == 792 + 144
    assert "PROTOCOLIZADO" in result_doc[0].get_text()
    # Second page: untouched, original size, no stamp.
    assert round(result_doc[1].rect.height) == 792
    assert abs(_word_y(result_doc[1], "dos") - second_y) < 0.01
    assert "PROTOCOLIZADO" not in result_doc[1].get_text()
