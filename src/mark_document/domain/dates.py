"""Parsing helpers for Spanish dates used in the registry."""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from typing import Any, Optional

_MONTHS = {
    "enero": 1,
    "febrero": 2,
    "marzo": 3,
    "abril": 4,
    "mayo": 5,
    "junio": 6,
    "julio": 7,
    "agosto": 8,
    "septiembre": 9,
    "setiembre": 9,
    "octubre": 10,
    "noviembre": 11,
    "diciembre": 12,
}

_SPANISH_DATE = re.compile(
    r"(\d{1,2})\s+(?:de\s+)?([a-z]+)\s+(?:de\s+)?(\d{4})", re.IGNORECASE
)


def _strip_accents(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in normalized if not unicodedata.combining(ch))


def parse_fecha(value: Any) -> Optional[date]:
    """Parse a registry date.

    Accepts ``date``/``datetime`` objects, ISO ``YYYY-MM-DD``,
    ``DD/MM/YYYY`` and Spanish text such as ``07 diciembre, 2026``.
    """
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value

    text = _strip_accents(str(value)).strip()
    if not text:
        return None

    text = text.replace(",", " ").replace(".", " ")
    text = re.sub(r"\s+", " ", text).strip()

    # A range such as "30 al 03 noviembre 2026" has no single date.
    if re.search(r"\b\d{1,2}\s+al\s+\d{1,2}\b", text, re.IGNORECASE):
        return None

    match = _SPANISH_DATE.search(text)
    if match:
        day, month_name, year = match.groups()
        month = _MONTHS.get(month_name.lower())
        if month:
            return date(int(year), month, int(day))

    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    return None
