"""PySide6 main window: load registry (Excel or manual), preview and stamp."""
from __future__ import annotations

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
from ..pipeline import derive_options
from ..services.assignment import build_assignments
from ..services.discovery import assign_rows, group_pdfs_by_folder
from ..services.stamping import StampOptions, output_path_for
from .workers import StampWorker

COLUMNS = ["Carpeta", "Archivo", "N° REP.", "Protocolizado", "Fecha Rep.", "Estado"]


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
        self._options: Optional[StampOptions] = None

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        layout.addWidget(self._build_inputs())
        layout.addWidget(self._build_manual_form())

        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setEditTriggers(
            QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.table, stretch=1)

        layout.addLayout(self._build_actions())
        self._update_profile_label()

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

        self.template_edit = QLineEdit(self._default_template())
        template_btn = QPushButton("Examinar…")
        template_btn.clicked.connect(self._browse_template)

        self.output_edit = QLineEdit()
        output_btn = QPushButton("Examinar…")
        output_btn.clicked.connect(self._browse_output)

        grid.addWidget(QLabel("Excel (.xlsx):"), 0, 0)
        grid.addWidget(self.excel_edit, 0, 1)
        grid.addWidget(excel_btn, 0, 2)
        grid.addWidget(QLabel("Hoja:"), 0, 3)
        grid.addWidget(self.sheet_combo, 0, 4)
        grid.addWidget(self.manual_check, 0, 5)

        grid.addWidget(QLabel("Directorio principal:"), 1, 0)
        grid.addWidget(self.main_dir_edit, 1, 1)
        grid.addWidget(main_btn, 1, 2)

        grid.addWidget(QLabel("Plantilla membrete:"), 2, 0)
        grid.addWidget(self.template_edit, 2, 1)
        grid.addWidget(template_btn, 2, 2)

        grid.addWidget(QLabel("Carpeta de salida:"), 3, 0)
        grid.addWidget(self.output_edit, 3, 1)
        grid.addWidget(output_btn, 3, 2)

        self.reference_pre_edit = QLineEdit()
        self.reference_pre_edit.setToolTip(
            "Opcional: PDF de entrada del par de referencia (ej. example_pre.pdf)."
        )
        pre_btn = QPushButton("Examinar…")
        pre_btn.clicked.connect(self._browse_reference_pre)
        self.reference_pre_edit.editingFinished.connect(self._update_profile_label)

        self.reference_post_edit = QLineEdit()
        self.reference_post_edit.setToolTip(
            "Opcional: PDF de salida del mismo par (ej. example_post.pdf)."
        )
        post_btn = QPushButton("Examinar…")
        post_btn.clicked.connect(self._browse_reference_post)
        self.reference_post_edit.editingFinished.connect(self._update_profile_label)

        self.profile_label = QLabel()
        self.profile_label.setWordWrap(True)

        grid.addWidget(QLabel("Referencia pre:"), 4, 0)
        grid.addWidget(self.reference_pre_edit, 4, 1)
        grid.addWidget(pre_btn, 4, 2)
        grid.addWidget(QLabel("Referencia post:"), 4, 3)
        grid.addWidget(self.reference_post_edit, 4, 4)
        grid.addWidget(post_btn, 4, 5)
        grid.addWidget(self.profile_label, 5, 0, 1, 6)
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
        self.overwrite_check = QCheckBox("Sobrescribir salida existente")

        self.progress = QProgressBar()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumBlockCount(2000)

        grid.addWidget(self.preview_btn, 0, 0)
        grid.addWidget(self.apply_btn, 0, 1)
        grid.addWidget(self.cancel_btn, 0, 2)
        grid.addWidget(self.overwrite_check, 0, 3)
        grid.addWidget(self.progress, 0, 4)
        grid.addWidget(self.log, 1, 0, 1, 5)
        return grid

    # ------------------------------------------------------------- path pickers
    def _default_template(self) -> str:
        candidate = Path.cwd() / "sello_proto.pdf"
        return str(candidate) if candidate.exists() else ""

    def _browse_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Elegir Excel", "", "Excel (*.xlsx)")
        if path:
            self.excel_edit.setText(path)
            self._load_excel(path)

    def _browse_main_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Elegir directorio principal")
        if path:
            self.main_dir_edit.setText(path)

    def _browse_template(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Elegir plantilla", "", "PDF (*.pdf)")
        if path:
            self.template_edit.setText(path)

    def _browse_output(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Elegir carpeta de salida")
        if path:
            self.output_edit.setText(path)

    def _browse_reference_pre(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Referencia pre", "", "PDF (*.pdf)")
        if path:
            self.reference_pre_edit.setText(path)
            self._update_profile_label()

    def _browse_reference_post(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Referencia post", "", "PDF (*.pdf)")
        if path:
            self.reference_post_edit.setText(path)
            self._update_profile_label()

    # ------------------------------------------------------------ reference profile
    def _update_profile_label(self) -> None:
        self._resolve_options(show_errors=False, log=False)

    def _resolve_options(
        self, show_errors: bool = True, log: bool = False
    ) -> Optional[StampOptions]:
        """Return the stamp options for this batch.

        With a complete pre/post reference pair the geometry is derived from it.
        With no reference at all the fallback "auto" mode is used per page:
        overlay the stamp when its area is free, otherwise insert a top band.
        """
        pre = self.reference_pre_edit.text().strip()
        post = self.reference_post_edit.text().strip()

        if not pre and not post:
            options = StampOptions(page_mode="auto")
            self._options = options
            self.profile_label.setText(
                "Sin referencia: autodetección por página (agrega banda sólo si el sello se superpone)."
            )
            if log:
                self._log("Perfil: autodetección por página.")
            return options

        if not pre or not post:
            message = "Carga el par de referencia completo (pre y post) o deja ambos vacíos."
            self._options = None
            self.profile_label.setText("Referencia incompleta: " + message)
            if show_errors:
                QMessageBox.warning(self, "Referencia", message)
            return None

        try:
            options = derive_options(Path(pre), Path(post))
        except Exception as exc:
            self._options = None
            self.profile_label.setText("Referencia inválida (revisá el par pre/post).")
            if show_errors:
                QMessageBox.warning(
                    self,
                    "Referencia",
                    f"No se pudo derivar el perfil de referencia:\n{exc}",
                )
            if log:
                self._log(f"[error] Referencia: {exc}")
            return None

        self._options = options
        summary = self._profile_summary(options)
        self.profile_label.setText(summary)
        if log:
            self._log("Perfil: " + summary)
        return options

    def _profile_summary(self, options: StampOptions) -> str:
        margin = (
            "default"
            if options.stamp_right_margin is None
            else f"{options.stamp_right_margin:g}"
        )
        return (
            f"Banda {options.band:g} pt · modo {options.page_mode} · "
            f"margen derecho {margin} · top {options.stamp_top:g} · "
            f"marco {options.frame_width:g}"
        )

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

        template = self.template_edit.text().strip()
        if not template or not Path(template).exists():
            QMessageBox.warning(self, "Falta", "La plantilla de membrete no existe.")
            return

        if self._resolve_options(log=True) is None:
            return

        try:
            groups = group_pdfs_by_folder(main_dir)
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
        options = self._resolve_options(log=True)
        if options is None:
            return
        template_text = self.template_edit.text().strip()
        output_text = self.output_edit.text().strip()
        if not output_text:
            output = self._main_dir.parent / f"{self._main_dir.name}_estampados"
            self.output_edit.setText(str(output))
        else:
            output = Path(output_text)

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
            if dest.exists() and not self.overwrite_check.isChecked():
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

        self._worker = StampWorker(jobs, Path(template_text), options)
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
