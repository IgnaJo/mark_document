"""Manual data-entry adapter: build registry rows from user input."""
from __future__ import annotations

from datetime import date
from typing import Optional

from ..domain.models import RepertorioRow


def build_manual_row(
    num_rep: str,
    proto_ini: int,
    proto_fin: int,
    fecha_rep: Optional[date] = None,
    fecha_op: Optional[date] = None,
    num_docs: Optional[int] = None,
    ot: str = "",
    notario: str = "",
) -> RepertorioRow:
    """Create a ``RepertorioRow`` from manually entered values."""
    return RepertorioRow(
        num_rep=str(num_rep).strip(),
        proto_ini=int(proto_ini),
        proto_fin=int(proto_fin),
        fecha_rep=fecha_rep,
        fecha_op=fecha_op,
        num_docs=num_docs,
        ot=ot.strip(),
        notario=notario.strip(),
        sheet="manual",
    )
