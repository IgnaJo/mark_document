from datetime import date
from pathlib import Path

import pymupdf

from mark_document.adapters.membrete import MembreteTemplate
from mark_document.domain.models import StampValues
from mark_document.pipeline import (
    NO_TOP_SPACE_PROFILE,
    TOP_SPACE_PROFILE,
    derive_options,
    main,
    stamp_from_reference,
)

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "mark_document" / "assets"
TEMPLATE = ROOT / "sello_proto.pdf"


def test_derive_options_first_reference():
    opts = derive_options(ASSETS / "example_pre.pdf", ASSETS / "example_post.pdf")
    assert opts.band == 144.0
    assert opts.page_mode == "reference"
    assert abs(opts.stamp_right_margin - 30.529) < 0.05
    assert abs(opts.stamp_top - 18.879) < 0.05
    assert abs(opts.frame_width - 169.257) < 0.1


def test_derive_options_second_reference():
    opts = derive_options(
        ASSETS / "pre_second_document.pdf", ASSETS / "post_second_document.pdf"
    )
    assert opts.band == 72.0
    assert opts.page_mode == "extend"
    assert abs(opts.stamp_right_margin - 92.04) < 0.05
    assert abs(opts.stamp_top - 18.88) < 0.05
    assert abs(opts.frame_width - 169.26) < 0.1


def test_builtin_profiles_match_reference_pairs():
    assert NO_TOP_SPACE_PROFILE == derive_options(
        ASSETS / "example_pre.pdf", ASSETS / "example_post.pdf"
    )
    assert TOP_SPACE_PROFILE == derive_options(
        ASSETS / "pre_second_document.pdf", ASSETS / "post_second_document.pdf"
    )


def _line_y(page, needle):
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            text = "".join(span["text"] for span in line["spans"])
            if needle in text:
                return line["bbox"][1]
    return None


def test_pipeline_reproduces_post_second_document(tmp_path):
    pre = ASSETS / "pre_second_document.pdf"
    post_path = ASSETS / "post_second_document.pdf"
    output = tmp_path / "out.pdf"

    result = stamp_from_reference(
        pre,
        pre,
        post_path,
        StampValues(num_rep="101041", proto=199540, fecha_rep=date(2026, 12, 14)),
        output,
        MembreteTemplate(TEMPLATE),
    )
    assert result.ok, result.error

    post_doc = pymupdf.open(post_path)
    post = post_doc[0]
    doc = pymupdf.open(output)
    page = doc[0]

    # Same page size as the reference (612x864: 72pt band inserted at the top).
    assert round(page.rect.width) == round(post.rect.width) == 612
    assert round(page.rect.height) == round(post.rect.height) == 864

    # The content is shifted down by the 72pt band, as in the reference.
    needle = "CONTRATO DE CRÉDITO"
    assert abs(_line_y(page, needle) - _line_y(post, needle)) < 0.5
    assert round(_line_y(page, needle) - _line_y(pymupdf.open(pre)[0], needle)) == 72

    # The stamp labels land where the reference places them.
    for needle in ("PROTOCOLIZADO N°", "DOCUMENTO"):
        mine = page.search_for(needle)
        ref = post.search_for(needle)
        assert mine and ref, needle
        assert abs(mine[0].x0 - ref[0].x0) < 1.5, needle
        assert abs(mine[0].y0 - ref[0].y0) < 1.5, needle

    # Filled values are present with the reference font sizes and date format.
    for token in ("199540", "101041", "14-12-2026"):
        assert page.search_for(token), token
    sizes = {}
    for block in page.get_text("dict")["blocks"]:
        if block.get("type") != 0:
            continue
        for line in block["lines"]:
            for span in line["spans"]:
                text = span["text"].strip()
                if text in ("199540", "101041", "14-12-2026"):
                    sizes[text] = round(span["size"], 1)
    assert abs(sizes["199540"] - 14.0) < 0.3
    assert abs(sizes["101041"] - 13.0) < 0.3
    assert abs(sizes["14-12-2026"] - 13.0) < 0.3

    # The stamp frame xobject sits at the measured top-right position.
    stamp = [x for x in page.get_xobjects() if 150 < (x[3][2] - x[3][0]) < 220]
    assert stamp
    x0, _, x1, y1_pdf = stamp[0][3]
    top = page.rect.height - y1_pdf
    assert abs(x0 - 342.51) < 1.5
    assert abs(top - 11.33) < 1.5
    assert abs((x1 - x0) - 184.45) < 2.0

    doc.close()
    post_doc.close()


def test_cli_show_profile(capsys):
    code = main(
        [
            "--reference-pre",
            str(ASSETS / "pre_second_document.pdf"),
            "--reference-post",
            str(ASSETS / "post_second_document.pdf"),
            "--input",
            str(ASSETS / "pre_second_document.pdf"),
            "--output",
            "unused.pdf",
            "--rep",
            "1",
            "--proto",
            "1",
            "--show-profile",
        ]
    )
    assert code == 0
    out = capsys.readouterr().out
    assert '"page_mode": "extend"' in out
    assert '"band": 72.0' in out
