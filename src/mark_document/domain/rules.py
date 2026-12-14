"""Business rules for validating registry rows."""
from __future__ import annotations

from typing import List

from .models import Issue, RepertorioRow

MAX_PROTOCOLIZADOS = 100


def validate_row(row: RepertorioRow) -> List[Issue]:
    """Validate a single registry row.

    Repertorio numbers are intentionally NOT checked for correlativity:
    several operators can take repertorios concurrently from a global system.
    Protocol numbers inside one repertorio must be correlative and <= 100.
    """
    issues: List[Issue] = []

    if row.proto_fin < row.proto_ini:
        issues.append(
            Issue(
                "error",
                f"Repertorio {row.num_rep}: PROTO FIN ({row.proto_fin}) "
                f"es menor que N°PROTO ({row.proto_ini}).",
            )
        )
        return issues

    count = row.proto_count
    if count > MAX_PROTOCOLIZADOS:
        issues.append(
            Issue(
                "error",
                f"Repertorio {row.num_rep}: {count} protocolizados supera el maximo "
                f"de {MAX_PROTOCOLIZADOS}.",
            )
        )

    if row.num_docs is not None and row.num_docs != count:
        issues.append(
            Issue(
                "warning",
                f"Repertorio {row.num_rep}: N° DOCS ({row.num_docs}) no coincide "
                f"con el rango de protocolizados ({count}).",
            )
        )

    return issues


def validate_rows(rows: List[RepertorioRow]) -> List[Issue]:
    issues: List[Issue] = []
    for row in rows:
        issues.extend(validate_row(row))
    return issues
