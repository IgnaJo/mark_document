"""Domain models for the document watermark feature."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import List, Optional


@dataclass
class RepertorioRow:
    """One row of the registry table (Excel or manual)."""

    num_rep: str
    proto_ini: int
    proto_fin: int
    fecha_rep: Optional[date] = None
    fecha_op: Optional[date] = None
    num_docs: Optional[int] = None
    ot: str = ""
    notario: str = ""
    sheet: str = ""
    source_row: Optional[int] = None

    @property
    def proto_count(self) -> int:
        return self.proto_fin - self.proto_ini + 1


@dataclass
class Issue:
    level: str  # "warning" | "error"
    message: str


@dataclass
class Assignment:
    """A single PDF and the values that will be stamped on it."""

    pdf_path: Path
    num_rep: str = ""
    proto: Optional[int] = None
    fecha_rep: Optional[date] = None
    row: Optional[RepertorioRow] = None
    status: str = "pending"  # pending | ready | warning | error
    note: str = ""

    @property
    def is_ready(self) -> bool:
        return bool(self.num_rep) and self.proto is not None


@dataclass
class StampValues:
    num_rep: str
    proto: int
    fecha_rep: Optional[date] = None


@dataclass
class FolderGroup:
    folder: Path
    pdfs: List[Path] = field(default_factory=list)
    row: Optional[RepertorioRow] = None
    issues: List[Issue] = field(default_factory=list)
