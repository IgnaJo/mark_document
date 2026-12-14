"""Background worker that stamps PDFs without blocking the UI."""
from __future__ import annotations

from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QThread, Signal

from ..adapters.membrete import MembreteTemplate
from ..domain.models import Assignment, StampValues
from ..services.stamping import StampOptions, stamp_pdf


class StampWorker(QThread):
    item_done = Signal(int, int, str, bool)

    def __init__(
        self,
        jobs: List[Tuple[Assignment, Path]],
        template_path: Path,
        options: Optional[StampOptions] = None,
    ):
        super().__init__()
        self.jobs = jobs
        self.template_path = Path(template_path)
        self.options = options or StampOptions()
        self._stop = False

    def stop(self) -> None:
        self._stop = True

    def run(self) -> None:  # noqa: D401 - QThread entry point
        total = len(self.jobs)
        try:
            template = MembreteTemplate(self.template_path)
        except Exception as exc:  # pragma: no cover - surfaced to UI
            self.item_done.emit(0, total, f"No se pudo cargar la plantilla: {exc}", False)
            return

        for index, (assignment, output) in enumerate(self.jobs, start=1):
            if self._stop:
                self.item_done.emit(index, total, "Cancelado por el usuario", False)
                break
            values = StampValues(
                num_rep=assignment.num_rep,
                proto=int(assignment.proto) if assignment.proto is not None else 0,
                fecha_rep=assignment.fecha_rep,
            )
            result = stamp_pdf(
                assignment.pdf_path, values, template, output, self.options
            )
            message = assignment.pdf_path.name
            if not result.ok and result.error:
                message = f"{message}: {result.error}"
            self.item_done.emit(index, total, message, result.ok)
