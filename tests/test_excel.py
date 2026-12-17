from datetime import date

from openpyxl import Workbook

from mark_document.adapters.excel import ExcelRegistry

HEADER = [
    "FECHA OP",
    "N° DOCS",
    "OT",
    "N° REP.",
    "N°PROTO",
    "PROTO FIN",
    "FECHA REP.",
    "NOTARIO",
]


def build_workbook(path):
    wb = Workbook()
    first = wb.active
    first.title = "Hoja A"
    first.append(["titulo"])
    first.append(HEADER)
    first.append(["07 diciembre, 2026", 100, "123456", "87623", 57228, 57327, "23 julio, 2021", "notario 1"])
    first.append(["07 diciembre, 2026", 57, "123456", "87629", 57529, 57628, "28 julio, 2021", "notario 1"])

    second = wb.create_sheet("Hoja B")
    second.append(HEADER)
    second.append(["01 enero, 2027", 2, "999", "90001", 1, 2, "02 febrero, 2022", "notario 2"])
    wb.save(path)
    return path


def test_list_sheets(tmp_path):
    path = build_workbook(tmp_path / "reg.xlsx")
    reg = ExcelRegistry(path)
    assert reg.list_sheets() == ["Hoja A", "Hoja B"]


def test_read_rows_from_selected_sheet(tmp_path):
    path = build_workbook(tmp_path / "reg.xlsx")
    reg = ExcelRegistry(path)
    rows = reg.read_rows("Hoja A")
    assert len(rows) == 2
    assert rows[0].num_rep == "87623"
    assert rows[0].proto_ini == 57228
    assert rows[0].proto_fin == 57327
    assert rows[0].num_docs == 100
    assert rows[0].fecha_rep == date(2021, 7, 23)
    assert rows[0].fecha_op == date(2026, 12, 7)
    assert rows[0].notario == "notario 1"


def test_read_rows_other_sheet(tmp_path):
    path = build_workbook(tmp_path / "reg.xlsx")
    rows = ExcelRegistry(path).read_rows("Hoja B")
    assert len(rows) == 1
    assert rows[0].num_rep == "90001"
    assert rows[0].proto_count == 2


def test_header_variant_and_dotted_dates(tmp_path):
    path = tmp_path / "indice.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Indice"
    ws.append(
        ["FECHA OP", "N DOCS", "OT", "N RE", "N PROTO", "PROTO FIN", "FECHA REP", "NOTARIO "]
    )
    ws.append(
        [
            "30 al 03 noviembre. 2026",
            100,
            "772209",
            100128,
            195472,
            195571,
            "10 diciembre. 2026",
            "Notario 1",
        ]
    )
    wb.save(path)

    rows = ExcelRegistry(path).read_rows("Indice")
    assert len(rows) == 1
    assert rows[0].num_rep == "100128"
    assert rows[0].proto_ini == 195472
    assert rows[0].proto_fin == 195571
    assert rows[0].fecha_rep == date(2026, 12, 10)
    assert rows[0].fecha_op is None
    assert rows[0].notario == "Notario 1"
