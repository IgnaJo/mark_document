"""Excel adapter: read registry rows from a Google-Sheets-exported .xlsx."""
from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional

from openpyxl import load_workbook

from ..domain.dates import parse_fecha
from ..domain.models import RepertorioRow

# Canonical field -> accepted normalized header labels.
_ALIASES: Dict[str, List[str]] = {
    "fecha_op": ["FECHA OP"],
    "num_docs": ["N DOCS", "NUM DOCS", "NUMERO DOCS"],
    "ot": ["OT"],
    "num_rep": [
        "N REP",
        "N RE",
        "NRO RE",
        "NUM RE",
        "N REPERTORIO",
        "REP",
        "REPERTORIO",
        "NUMERO REP",
    ],
    "proto_ini": ["N PROTO", "PROTO", "N PROTOCOLO", "PROTO INI"],
    "proto_fin": ["PROTO FIN", "PROTOCOLO FIN"],
    "fecha_rep": ["FECHA REP", "FECHA REPERTORIO"],
    "notario": ["NOTARIO"],
}


def _norm(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.upper()
    text = re.sub(r"[^A-Z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _to_int(value: object) -> Optional[int]:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return int(value)
    digits = re.sub(r"[^0-9]", "", str(value))
    return int(digits) if digits else None


def _to_str(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


class ExcelRegistry:
    """Reads one sheet of a registry workbook into ``RepertorioRow`` objects."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._wb = load_workbook(self.path, data_only=True, read_only=True)

    def list_sheets(self) -> List[str]:
        return list(self._wb.sheetnames)

    def read_rows(self, sheet: Optional[str] = None) -> List[RepertorioRow]:
        name = sheet or self._wb.sheetnames[0]
        ws = self._wb[name]
        header_cells = self._find_header(ws)
        if header_cells is None:
            raise ValueError(
                f"No se encontro el encabezado esperado en la hoja '{name}'."
            )
        header_row, columns = header_cells

        rows: List[RepertorioRow] = []
        for excel_row in ws.iter_rows(min_row=header_row + 1, values_only=True):
            record = {
                field: excel_row[columns[field]]
                for field in columns
                if columns[field] < len(excel_row)
            }
            proto_ini = _to_int(record.get("proto_ini"))
            proto_fin = _to_int(record.get("proto_fin"))
            num_rep = _to_str(record.get("num_rep"))
            if proto_ini is None and proto_fin is None and not num_rep:
                continue
            if proto_ini is None or proto_fin is None or not num_rep:
                continue
            rows.append(
                RepertorioRow(
                    num_rep=num_rep,
                    proto_ini=proto_ini,
                    proto_fin=proto_fin,
                    fecha_rep=parse_fecha(record.get("fecha_rep")),
                    fecha_op=parse_fecha(record.get("fecha_op")),
                    num_docs=_to_int(record.get("num_docs")),
                    ot=_to_str(record.get("ot")),
                    notario=_to_str(record.get("notario")),
                    sheet=name,
                )
            )
        return rows

    def _find_header(self, ws):
        """Locate the header row and map canonical fields to column indexes."""
        for row_index, row in enumerate(ws.iter_rows(values_only=True), start=1):
            labels = [_norm(cell) for cell in row]
            columns: Dict[str, int] = {}
            for field, aliases in _ALIASES.items():
                for col, label in enumerate(labels):
                    if label in aliases and field not in columns:
                        columns[field] = col
                        break
            # A usable header must contain the core keys.
            if {"num_rep", "proto_ini", "proto_fin"} <= set(columns):
                return row_index, columns
        return None

    def close(self) -> None:
        try:
            self._wb.close()
        except Exception:  # pragma: no cover - best effort
            pass
