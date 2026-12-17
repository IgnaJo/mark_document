from datetime import date
from pathlib import Path

import pymupdf

from mark_document.adapters.membrete import MembreteTemplate
from mark_document.domain.models import StampValues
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


def test_auto_keeps_height_when_stamp_area_is_free(tmp_path):
    out = tmp_path / "free.pdf"
    result = stamp_pdf(
        ASSETS / "example_pre.pdf",
        _values(),
        MembreteTemplate(TEMPLATE),
        out,
        StampOptions(page_mode="auto"),
    )
    assert result.ok, result.error
    page = pymupdf.open(out)[0]
    # The page has a white full-page background only; it must not count as
    # occupied content, so the page keeps its original height.
    assert round(page.rect.height) == 792
    assert "PROTOCOLIZADO" in page.get_text()
    assert "199540" in page.get_text()


def test_auto_adds_top_band_when_area_is_occupied(tmp_path):
    out = tmp_path / "occupied.pdf"
    source = pymupdf.open(ASSETS / "pre_second_document.pdf")[0]
    source_y = _word_y(source, "CONTRATO")
    result = stamp_pdf(
        ASSETS / "pre_second_document.pdf",
        _values(),
        MembreteTemplate(TEMPLATE),
        out,
        StampOptions(page_mode="auto"),
    )
    assert result.ok, result.error
    page = pymupdf.open(out)[0]
    # Band = ceil(frame_bottom + 12 - topmost_content_y) = ceil(71.205 + 12 - 12).
    assert round(page.rect.height) == 864
    assert round(_word_y(page, "CONTRATO") - source_y) == 72
    assert "PROTOCOLIZADO" in page.get_text()
    assert "101041" in page.get_text()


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


def test_auto_decides_per_page(tmp_path):
    source = tmp_path / "two_pages.pdf"
    doc = pymupdf.open()
    free = doc.new_page(width=612, height=792)
    free.insert_text((72, 120), "pagina libre")
    occupied = doc.new_page(width=612, height=792)
    occupied.insert_text((450, 20), "ocupa")
    occupied_y = [w for w in occupied.get_text("words") if w[4] == "ocupa"][0][1]
    doc.save(source)
    doc.close()

    out = tmp_path / "two_pages_out.pdf"
    result = stamp_pdf(
        source,
        _values(),
        MembreteTemplate(TEMPLATE),
        out,
        StampOptions(page_mode="auto"),
    )
    assert result.ok, result.error
    result_doc = pymupdf.open(out)
    assert result_doc.page_count == 2
    assert round(result_doc[0].rect.height) == 792
    band = round(result_doc[1].rect.height) - 792
    assert band > 0
    assert abs((_word_y(result_doc[1], "ocupa") - occupied_y) - band) < 0.01
