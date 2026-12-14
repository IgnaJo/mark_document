from .assignment import build_assignments
from .discovery import assign_rows, group_pdfs_by_folder, match_repertorio
from .stamping import (
    StampOptions,
    StampResult,
    output_path_for,
    stamp_batch,
    stamp_pdf,
)

__all__ = [
    "build_assignments",
    "assign_rows",
    "group_pdfs_by_folder",
    "match_repertorio",
    "StampOptions",
    "StampResult",
    "output_path_for",
    "stamp_batch",
    "stamp_pdf",
]
