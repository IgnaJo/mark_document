"""PySide6 main window: load registry (Excel or manual), preview and stamp."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..adapters.excel import ExcelRegistry
from ..adapters.manual import build_manual_row
from ..domain.dates import parse_fecha
from ..domain.models import Assignment, Issue, RepertorioRow
from ..domain.rules import validate_row
from ..pipeline import NO_TOP_SPACE_PROFILE, TOP_SPACE_PROFILE
from ..services.assignment import build_assignments
from ..services.discovery import assign_rows, group_pdfs_by_folder
from ..services.stamping import StampOptions, output_path_for
from .workers import StampWorker

COLUMNS = ["Carpeta", "Archivo", "N° REP.", "Protocolizado", "Fecha Rep.", "Estado"]
SOURCE_COLUMNS = [
    "Fecha OP",
    "N° Docs",
    "OT",
    "N° REP.",
    "N°PROTO",
    "PROTO FIN",
    "Fecha Rep.",
    "Notario",
]
OUTPUT_FOLDER = "_estampados"


def _resource_dir() -> Path:
    """Root for bundled data files.

    PyInstaller onefile unpacks ``--add-data`` files into ``sys._MEIPASS``;
    in a source checkout they live at the repository root.
    """
    bundled = getattr(sys, "_MEIPASS", None)
    if bundled:
        return Path(bundled)
    return Path(__file__).resolve().parents[3]


DEFAULT_TEMPLATE = _resource_dir() / "sello_proto.pdf"
if not DEFAULT_TEMPLATE.exists():  # pragma: no cover - installed-package fallback
    DEFAULT_TEMPLATE = Path.cwd() / "sello_proto.pdf"


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Mark Document — Membrete de registro")
        self.resize(1100, 720)

        self.rows: List[RepertorioRow] = []
        self.assignments: List[Assignment] = []
        self._excel: Optional[ExcelRegistry] = None
        self._worker: Optional[StampWorker] = None
        self._main_dir: Optional[Path] = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        layout.addWidget(self._build_inputs())
        layout.addWidget(self._build_manual_form())
        layout.addWidget(self._build_source_table())

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, stretch=1)

        layout.addLayout(self._build_actions())

    # ------------------------------------------------------------------ UI build
    def _build_inputs(self) -> QGroupBox:
        box = QGroupBox("Datos")
        grid = QGridLayout(box)

        self.excel_edit = QLineEdit()
        excel_btn = QPushButton("Examinar…")
        excel_btn.clicked.connect(self._browse_excel)
        self.sheet_combo = QComboBox()
        self.sheet_combo.currentTextChanged.connect(self._reload_excel_rows)

        self.manual_check = QCheckBox("Ingreso manual (sin Excel)")
        self.manual_check.toggled.connect(self._toggle_manual)

        self.main_dir_edit = QLineEdit()
        main_btn = QPushButton("Examinar…")
        main_btn.clicked.connect(self._browse_main_dir)

        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Agregar espacio superior", "Sin agregado"])
        self.mode_combo.setToolTip(
            "Agregar espacio superior inserta 72 pt arriba y desplaza el contenido "
            "(post_second_document); Sin agregado agrega 144 pt abajo y mantiene "
            "el contenido arriba (example_post). El sello va solo en la primera página."
        )

        grid.addWidget(QLabel("Excel (.xlsx):"), 0, 0)
        grid.addWidget(self.excel_edit, 0, 1)
        grid.addWidget(excel_btn, 0, 2)
        grid.addWidget(QLabel("Hoja:"), 0, 3)
        grid.addWidget(self.sheet_combo, 0, 4)
        grid.addWidget(self.manual_check, 0, 5)

        grid.addWidget(QLabel("Directorio principal:"), 1, 0)
        grid.addWidget(self.main_dir_edit, 1, 1)
        grid.addWidget(main_btn, 1, 2)

        grid.addWidget(QLabel("Espacio:"), 2, 0)
        grid.addWidget(self.mode_combo, 2, 1)
        return box

    def _build_manual_form(self) -> QGroupBox:
        self.manual_box = QGroupBox("Repertorio manual")
        grid = QGridLayout(self.manual_box)

        self.m_rep = QLineEdit()
        self.m_ini = QLineEdit()
        self.m_fin = QLineEdit()
        self.m_fecha = QLineEdit()
        self.m_fecha.setPlaceholderText("dd/mm/aaaa")
        self.m_notario = QLineEdit()
        add_btn = QPushButton("Agregar repertorio")
        add_btn.clicked.connect(self._add_manual_row)

        self.manual_summary = QLabel("Sin repertorios manuales")

        grid.addWidget(QLabel("N° REP.:"), 0, 0)
        grid.addWidget(self.m_rep, 0, 1)
        grid.addWidget(QLabel("N°PROTO:"), 0, 2)
        grid.addWidget(self.m_ini, 0, 3)
        grid.addWidget(QLabel("PROTO FIN:"), 0, 4)
        grid.addWidget(self.m_fin, 0, 5)
        grid.addWidget(QLabel("FECHA REP.:"), 0, 6)
        grid.addWidget(self.m_fecha, 0, 7)
        grid.addWidget(QLabel("NOTARIO:"), 0, 8)
        grid.addWidget(self.m_notario, 0, 9)
        grid.addWidget(add_btn, 1, 0)
        grid.addWidget(self.manual_summary, 1, 1, 1, 9)

        self.manual_box.setVisible(False)
        return self.manual_box

    def _build_source_table(self) -> QGroupBox:
        box = QGroupBox("Datos cargados del Excel / manuales")
        layout = QVBoxLayout(box)
        self.source_table = QTableWidget(0, len(SOURCE_COLUMNS))
        self.source_table.setHorizontalHeaderLabels(SOURCE_COLUMNS)
        self.source_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.source_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.source_table)
        return box

    def _build_actions(self) -> QGridLayout:
        grid = QGridLayout()
        self.preview_btn = QPushButton("Cargar / Previsualizar")
        self.preview_btn.clicked.connect(self._preview)
        self.apply_btn = QPushButton("Aplicar estampado")
        self.apply_btn.clicked.connect(self._apply)
        self.apply_btn.setEnabled(False)
        self.cancel_btn = QPushButton("Cancelar")
        self.cancel_btn.clicked.connect(self._cancel)
        self.cancel_btn.setEnabled(False)

        self.progress = QProgressBar()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)

        grid.addWidget(self.preview_btn, 0, 0)
        grid.addWidget(self.apply_btn, 0, 1)
        grid.addWidget(self.cancel_btn, 0, 2)
        grid.addWidget(self.progress, 0, 3)
        grid.addWidget(self.log, 1, 0, 1, 4)
        return grid

    # ------------------------------------------------------------- path pickers
    def _browse_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Elegir Excel", "", "Excel (*.xlsx)")
        if path:
            self.excel_edit.setText(path)
            self._load_excel(path)

    def _browse_main_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Elegir directorio principal")
        if path:
            self.main_dir_edit.setText(path)

    def _stamp_options(self) -> StampOptions:
        # Index 0 = "Agregar espacio superior" (second example, band on top);
        # index 1 = "Sin agregado" (first pipeline, space added below).
        if self.mode_combo.currentIndex() == 0:
            return TOP_SPACE_PROFILE
        return NO_TOP_SPACE_PROFILE

    def _output_dir(self) -> Path:
        return Path(self.main_dir_edit.text().strip()) / OUTPUT_FOLDER

    # -------------------------------------------------------------- excel load
    def _load_excel(self, path: str) -> None:
        try:
            self._excel = ExcelRegistry(Path(path))
            sheets = self._excel.list_sheets()
        except Exception as exc:
            QMessageBox.warning(self, "Excel", f"No se pudo abrir el Excel:\n{exc}")
            self._excel = None
            return
        self.sheet_combo.blockSignals(True)
        self.sheet_combo.clear()
        self.sheet_combo.addItems(sheets)
        self.sheet_combo.blockSignals(False)
        if sheets:
            self._reload_excel_rows(sheets[0])

    def _reload_excel_rows(self, sheet: str) -> None:
        if not self._excel or not sheet:
            return
        try:
            self.rows = self._excel.read_rows(sheet)
        except Exception as exc:
            self.rows = []
            self._log(f"Error leyendo hoja '{sheet}': {exc}")
            QMessageBox.warning(
                self,
                "Excel",
                f"No se pudo leer la hoja '{sheet}':\n{exc}",
            )
            return
        self._log(f"Hoja '{sheet}': {len(self.rows)} repertorio(s) cargados.")
        self._fill_source_table(self.rows)
        for row in self.rows:
            for issue in validate_row(row):
                self._log(f"[{issue.level}] {issue.message}")

    # ------------------------------------------------------------- manual rows
    def _toggle_manual(self, enabled: bool) -> None:
        self.manual_box.setVisible(enabled)
        self.excel_edit.setEnabled(not enabled)
        self.sheet_combo.setEnabled(not enabled)

    def _add_manual_row(self) -> None:
        try:
            row = build_manual_row(
                num_rep=self.m_rep.text(),
                proto_ini=int(self.m_ini.text()),
                proto_fin=int(self.m_fin.text()),
                fecha_rep=parse_fecha(self.m_fecha.text()),
                notario=self.m_notario.text(),
            )
        except ValueError:
            QMessageBox.warning(self, "Manual", "Revisa los numeros de protocolizado.")
            return
        if not row.num_rep:
            QMessageBox.warning(self, "Manual", "Falta el N° REP.")
            return
        for issue in validate_row(row):
            self._log(f"[{issue.level}] {issue.message}")
        self.rows.append(row)
        self._fill_source_table(self.rows)
        self.manual_summary.setText(
            f"{len(self.rows)} repertorio(s): "
            + ", ".join(f"{r.num_rep} ({r.proto_ini}-{r.proto_fin})" for r in self.rows)
        )
        for edit in (self.m_rep, self.m_ini, self.m_fin, self.m_fecha):
            edit.clear()

    # ----------------------------------------------------------------- preview
    def _preview(self) -> None:
        main_dir_text = self.main_dir_edit.text().strip()
        if not main_dir_text:
            QMessageBox.warning(self, "Falta", "Elegi el directorio principal.")
            return
        main_dir = Path(main_dir_text)
        if not main_dir.is_dir():
            QMessageBox.warning(self, "Falta", "El directorio principal no existe.")
            return
        if not self.rows:
            QMessageBox.warning(
                self, "Falta", "Carga un Excel con una hoja o agrega repertorios manuales."
            )
            return

        output = self._output_dir()
        self._log(f"Salida: '{output}' (no se sobrescriben los originales).")

        try:
            groups = group_pdfs_by_folder(main_dir, exclude_dirs=[output])
            assign_rows(groups, self.rows)
            assignments, issues = build_assignments(groups, self.rows)
        except Exception as exc:
            QMessageBox.warning(self, "Preview", f"No se pudo recorrer el directorio:\n{exc}")
            return

        self._main_dir = main_dir
        self.assignments = assignments
        self._fill_table(assignments)
        self._log(
            f"Preview: {len(assignments)} PDF(s) en {len(groups)} carpeta(s)."
        )
        for issue in issues:
            self._log(f"[{issue.level}] {issue.message}")
        self.apply_btn.setEnabled(bool(assignments))

    def _fill_source_table(self, rows) -> None:
        self.source_table.setRowCount(len(rows))
        for i, row in enumerate(rows):
            values = [
                row.fecha_op.strftime("%d/%m/%Y") if row.fecha_op else "",
                "" if row.num_docs is None else str(row.num_docs),
                row.ot,
                row.num_rep,
                str(row.proto_ini),
                str(row.proto_fin),
                row.fecha_rep.strftime("%d/%m/%Y") if row.fecha_rep else "",
                row.notario,
            ]
            for col, value in enumerate(values):
                self.source_table.setItem(i, col, QTableWidgetItem(value))

    def _fill_table(self, assignments: List[Assignment]) -> None:
        self.table.setRowCount(len(assignments))
        for i, a in enumerate(assignments):
            fecha = a.fecha_rep.strftime("%d/%m/%Y") if a.fecha_rep else ""
            folder = ""
            try:
                folder = str(a.pdf_path.parent.relative_to(self._main_dir))
            except Exception:
                folder = a.pdf_path.parent.name
            values = [
                folder,
                a.pdf_path.name,
                a.num_rep,
                "" if a.proto is None else str(a.proto),
                fecha,
                a.status if not a.note else f"{a.status}: {a.note}",
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col in (0, 1, 5):
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(i, col, item)

    # ------------------------------------------------------------------- apply
    def _apply(self) -> None:
        if not self.assignments or not self._main_dir:
            return
        options = self._stamp_options()
        output = self._output_dir()

        jobs = []
        skipped = 0
        for i, assignment in enumerate(self.assignments):
            num_rep = self._cell(i, 2).strip()
            proto_text = self._cell(i, 3).strip()
            fecha_text = self._cell(i, 4).strip()
            if not num_rep or not proto_text:
                continue
            try:
                proto = int(proto_text)
            except ValueError:
                self._log(f"[error] Protocolizado invalido en {assignment.pdf_path.name}")
                continue
            assignment.num_rep = num_rep
            assignment.proto = proto
            assignment.fecha_rep = parse_fecha(fecha_text) or assignment.fecha_rep
            dest = output_path_for(assignment.pdf_path, self._main_dir, output)
            if dest.exists():
                skipped += 1
                continue
            jobs.append((assignment, dest))

        if not jobs:
            QMessageBox.information(
                self,
                "Nada que hacer",
                "No hay PDFs listos para estampar (o todos ya existen en la salida).",
            )
            return

        self._log(
            f"Aplicando: {len(jobs)} PDF(s) a '{output}'"
            + (f" ({skipped} existentes omitidos)" if skipped else "")
        )
        self.progress.setRange(0, len(jobs))
        self.progress.setValue(0)
        self._set_busy(True)

        self._worker = StampWorker(jobs, DEFAULT_TEMPLATE, options)
        self._worker.item_done.connect(self._on_item_done)
        self._worker.finished.connect(self._on_finished)
        self._worker.start()

    def _on_item_done(self, index: int, total: int, message: str, ok: bool) -> None:
        self.progress.setValue(index)
        mark = "ok" if ok else "error"
        self._log(f"[{mark}] {index}/{total} {message}")

    def _on_finished(self) -> None:
        self._set_busy(False)
        self._worker = None
        self._log("Proceso terminado.")

    def _cancel(self) -> None:
        if self._worker:
            self._worker.stop()
            self._log("Cancelacion solicitada…")

    def _set_busy(self, busy: bool) -> None:
        self.preview_btn.setEnabled(not busy)
        self.apply_btn.setEnabled(not busy)
        self.cancel_btn.setEnabled(busy)

    # ------------------------------------------------------------------ helpers
    def _cell(self, row: int, col: int) -> str:
        item = self.table.item(row, col)
        return item.text() if item else ""

    def _log(self, message: str) -> None:
        self.log.appendPlainText(message)
