"""Folder discovery: walk the main directory and group PDFs by subfolder."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, Iterable, List, Optional

from ..domain.models import FolderGroup, RepertorioRow


def group_pdfs_by_folder(
    main_dir: Path, exclude_dirs: Optional[Iterable[Path]] = None
) -> List[FolderGroup]:
    main_dir = Path(main_dir)
    if not main_dir.is_dir():
        raise NotADirectoryError(f"No es un directorio: {main_dir}")
    excluded = {Path(directory).resolve() for directory in exclude_dirs or []}

    groups: List[FolderGroup] = []
    root_pdfs = sorted(p for p in main_dir.iterdir() if p.is_file() and _is_pdf(p))
    if root_pdfs:
        groups.append(FolderGroup(folder=main_dir, pdfs=root_pdfs))

    for child in sorted(p for p in main_dir.iterdir() if p.is_dir()):
        if child.resolve() in excluded:
            continue
        pdfs = sorted(p for p in child.rglob("*") if p.is_file() and _is_pdf(p))
        if pdfs:
            groups.append(FolderGroup(folder=child, pdfs=pdfs))
    return groups


def _is_pdf(path: Path) -> bool:
    return path.suffix.lower() == ".pdf"


_POSITIONAL_FOLDER = re.compile(r"^P\s*(\d+)\b", re.IGNORECASE)


def _digits(text: str) -> List[str]:
    return re.findall(r"\d+", text)


def match_repertorio(folder_name: str, rows: List[RepertorioRow]) -> Optional[RepertorioRow]:
    """Match a folder to a row by its ``N° REP.`` or by ``P<n>`` position.

    Folders named ``P1``, ``P2``, ... map to the first, second, ... row of
    the loaded registry, which is the layout used by some document sets.
    """
    folder_digits = set(_digits(folder_name))
    candidates = [
        row for row in rows if str(row.num_rep) and str(row.num_rep) in folder_digits
    ]
    if len(candidates) == 1:
        return candidates[0]

    positional = _POSITIONAL_FOLDER.match(folder_name.strip())
    if positional:
        index = int(positional.group(1)) - 1
        if 0 <= index < len(rows):
            return rows[index]
    return None


def assign_rows(groups: List[FolderGroup], rows: List[RepertorioRow]) -> None:
    for group in groups:
        group.row = match_repertorio(group.folder.name, rows)
