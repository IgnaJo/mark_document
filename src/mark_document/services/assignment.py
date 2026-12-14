"""Build the editable, pre-filled PDF <-> protocol assignment list."""
from __future__ import annotations

from typing import List, Tuple

from ..domain.models import Assignment, FolderGroup, Issue, RepertorioRow


def build_assignments(
    groups: List[FolderGroup], rows: List[RepertorioRow]
) -> Tuple[List[Assignment], List[Issue]]:
    """Pre-fill each PDF with the next protocol number of its matched repertorio."""
    assignments: List[Assignment] = []
    issues: List[Issue] = []

    for group in groups:
        row = group.row
        if row is None:
            for pdf in group.pdfs:
                assignments.append(
                    Assignment(pdf_path=pdf, status="warning", note="Sin repertorio asignado")
                )
            issues.append(
                Issue(
                    "warning",
                    f"Carpeta '{group.folder.name}' sin repertorio coincidente; "
                    f"asignar manualmente.",
                )
            )
            continue

        proto = row.proto_ini
        for pdf in group.pdfs:
            if proto <= row.proto_fin:
                assignments.append(
                    Assignment(
                        pdf_path=pdf,
                        num_rep=row.num_rep,
                        proto=proto,
                        fecha_rep=row.fecha_rep,
                        row=row,
                        status="ready",
                    )
                )
                proto += 1
            else:
                assignments.append(
                    Assignment(
                        pdf_path=pdf,
                        num_rep=row.num_rep,
                        fecha_rep=row.fecha_rep,
                        row=row,
                        status="error",
                        note="Excede el rango de protocolizados",
                    )
                )
                issues.append(
                    Issue(
                        "error",
                        f"Repertorio {row.num_rep}: hay mas PDFs que protocolizados "
                        f"({group.folder.name}).",
                    )
                )
        if proto <= row.proto_fin:
            missing = row.proto_fin - proto + 1
            issues.append(
                Issue(
                    "warning",
                    f"Repertorio {row.num_rep}: faltan {missing} PDF(s) para cubrir "
                    f"el rango {row.proto_ini}-{row.proto_fin}.",
                )
            )

    return assignments, issues
