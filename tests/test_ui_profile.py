import os
from pathlib import Path

import pytest
from openpyxl import Workbook

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from mark_document.adapters.excel import ExcelRegistry  # noqa: E402
from mark_document.pipeline import NO_TOP_SPACE_PROFILE, TOP_SPACE_PROFILE  # noqa: E402
from mark_document.ui.main_window import MainWindow  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


@pytest.fixture
def window(app):
    win = MainWindow()
    yield win
    win.close()


def _registry_file(path: Path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Hoja"
    ws.append(
        ["FECHA OP", "N DOCS", "OT", "N RE", "N PROTO", "PROTO FIN", "FECHA REP", "NOTARIO"]
    )
    ws.append(
        [
            "07 diciembre, 2026",
            2,
            "772209",
            "100128",
            195472,
            195473,
            "10 diciembre, 2026",
            "Notario 1",
        ]
    )
    wb.save(path)
    return path


def test_mode_select_maps_to_options(window):
    window.mode_combo.setCurrentIndex(0)  # Agregar espacio superior
    assert window._stamp_options() is TOP_SPACE_PROFILE
    window.mode_combo.setCurrentIndex(1)  # Sin agregado
    assert window._stamp_options() is NO_TOP_SPACE_PROFILE


def test_resource_dir_uses_bundle_root_when_frozen(monkeypatch):
    import mark_document.ui.main_window as module

    monkeypatch.setattr(module.sys, "_MEIPASS", "C:\\bundle", raising=False)
    assert module._resource_dir() == Path("C:\\bundle")


def test_output_dir_is_inside_main_dir(window):
    window.main_dir_edit.setText("/tmp/principal")
    assert window._output_dir() == Path("/tmp/principal/_estampados")


def test_removed_controls_are_absent(window):
    for name in (
        "template_edit",
        "output_edit",
        "reference_pre_edit",
        "reference_post_edit",
        "profile_label",
        "overwrite_check",
    ):
        assert not hasattr(window, name)


def test_source_table_shows_loaded_excel_rows(window, tmp_path):
    path = _registry_file(tmp_path / "indice.xlsx")
    window._excel = ExcelRegistry(path)
    window._reload_excel_rows("Hoja")

    assert window.source_table.rowCount() == 1
    assert [window.source_table.item(0, col).text() for col in range(8)] == [
        "07/12/2026",
        "2",
        "772209",
        "100128",
        "195472",
        "195473",
        "10/12/2026",
        "Notario 1",
    ]


def test_preview_assigns_pdfs_and_ignores_output_folder(window, tmp_path):
    main_dir = tmp_path / "principal"
    folder = main_dir / "Nº Repertorio 100128 - Protocolizados 195472 - 195473"
    folder.mkdir(parents=True)
    (folder / "a.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")

    output = main_dir / "_estampados"
    output.mkdir()
    (output / "a_estampado.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")

    path = _registry_file(tmp_path / "indice.xlsx")
    window._excel = ExcelRegistry(path)
    window._reload_excel_rows("Hoja")
    window.main_dir_edit.setText(str(main_dir))
    window._preview()

    assert window.table.rowCount() == 1
    assert window.table.item(0, 1).text() == "a.pdf"
    assert "Salida:" in window.log.toPlainText()
