from datetime import date

import pymupdf
from openpyxl import Workbook

from mark_document.adapters.excel import ExcelRegistry
from mark_document.adapters.membrete import MembreteTemplate
from mark_document.domain.models import StampValues
from mark_document.services.assignment import build_assignments
from mark_document.services.discovery import assign_rows, group_pdfs_by_folder
from mark_document.services.stamping import output_path_for, stamp_pdf

TEMPLATE = __import__("pathlib").Path(__file__).resolve().parents[1] / "sello_proto.pdf"


def _make_pdf(path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), "contenido")
    doc.save(path)
    doc.close()


def test_end_to_end_pipeline(tmp_path):
    xlsx = tmp_path / "registro.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Hoja"
    ws.append(["FECHA OP", "N° DOCS", "OT", "N° REP.", "N°PROTO", "PROTO FIN", "FECHA REP.", "NOTARIO"])
    ws.append(["07 diciembre, 2026", 2, "123", "87623", 100, 101, "23 julio, 2021", "notario 1"])
    wb.save(xlsx)

    main = tmp_path / "07 diciembre, 2026"
    folder = main / "Nº Repertorio 87623 - Protocolizados 100 - 101"
    folder.mkdir(parents=True)
    _make_pdf(folder / "a.pdf")
    _make_pdf(folder / "b.pdf")

    rows = ExcelRegistry(xlsx).read_rows("Hoja")
    groups = group_pdfs_by_folder(main)
    assign_rows(groups, rows)
    assignments, issues = build_assignments(groups, rows)

    assert [a.proto for a in assignments] == [100, 101]
    assert assignments[0].num_rep == "87623"
    assert assignments[0].fecha_rep == date(2021, 7, 23)
    assert issues == []

    output_dir = tmp_path / "salida"
    template = MembreteTemplate(TEMPLATE)
    for assignment in assignments:
        dest = output_path_for(assignment.pdf_path, main, output_dir)
        result = stamp_pdf(
            assignment.pdf_path,
            StampValues(assignment.num_rep, assignment.proto, assignment.fecha_rep),
            template,
            dest,
        )
        assert result.ok, result.error
        assert dest.exists()
        doc = pymupdf.open(dest)
        assert round(doc[0].rect.height) == 842 + 144
        doc.close()


def test_discovery_excludes_output_subfolder(tmp_path):
    main = tmp_path / "principal"
    source_folder = main / "Nº Repertorio 87623 - Protocolizados 100 - 101"
    source_folder.mkdir(parents=True)
    _make_pdf(source_folder / "a.pdf")

    output = main / "_estampados"
    output.mkdir()
    _make_pdf(output / "a_estampado.pdf")

    groups = group_pdfs_by_folder(main)
    assert {g.folder for g in groups} == {source_folder, output}

    groups = group_pdfs_by_folder(main, exclude_dirs=[output])
    assert [g.folder for g in groups] == [source_folder]
    assert [p.name for g in groups for p in g.pdfs] == ["a.pdf"]
