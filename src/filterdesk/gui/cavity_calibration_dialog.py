"""Cavity coupling calibration dialog."""

from __future__ import annotations

import json
from pathlib import Path

import pyqtgraph as pg
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from filterdesk.gui.i18n import tr
from filterdesk.gui.widgets import ConfidenceBadge
from filterdesk.services.cavity import CavityFilterDesign
from filterdesk.services.cavity_calibration import (
    CalibrationError,
    CavityCalibration,
    calibrate,
    read_calibration_csv,
    requests_for_design,
)


class CavityCalibrationDialog(QDialog):
    """Invert a user-supplied EM/VNA calibration CSV for the current targets."""

    def __init__(
        self, filter_design: CavityFilterDesign, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Cavity coupling calibration"))
        self.setMinimumSize(820, 700)
        self._filter_design = filter_design
        self._result: CavityCalibration | None = None
        self._csv_path: Path | None = None

        self._file_label = QLabel(tr("No calibration CSV loaded."))
        self._file_label.setWordWrap(True)
        self._confidence = ConfidenceBadge("cavity_calibration")
        self._summary = QLabel("-")
        self._summary.setWordWrap(True)
        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(
            [
                tr("Target"),
                tr("Value"),
                tr("Dimension (mm)"),
                tr("Status"),
            ]
        )
        self._table.setColumnWidth(0, 160)
        self._table.setColumnWidth(1, 140)
        self._table.setColumnWidth(2, 160)
        self._table.setMinimumHeight(170)
        self._plot = pg.PlotWidget(title=tr("Calibration curves"))
        self._plot.setLogMode(x=False, y=True)
        self._plot.setLabel("bottom", tr("Dimension"), units="mm")
        self._plot.setLabel("left", tr("Value"))
        self._plot.showGrid(x=True, y=True, alpha=0.3)
        self._plot.addLegend()
        self._curves = {
            "k": self._plot.plot(
                [],
                [],
                pen=pg.mkPen("#1f77b4", width=2),
                symbol="o",
                symbolSize=6,
                name="k",
            ),
            "qe_in": self._plot.plot(
                [],
                [],
                pen=pg.mkPen("#2ca02c", width=2),
                symbol="s",
                symbolSize=6,
                name="Qe_in",
            ),
            "qe_out": self._plot.plot(
                [],
                [],
                pen=pg.mkPen("#ff7f0e", width=2),
                symbol="t",
                symbolSize=7,
                name="Qe_out",
            ),
        }
        self._plot.setMinimumHeight(240)
        self._note = QLabel(
            tr(
                "Uses the current cavity targets and a user-supplied EM/VNA "
                "table. No coupling dimensions are invented."
            )
        )
        self._note.setWordWrap(True)
        self._warnings = QLabel("")
        self._warnings.setWordWrap(True)
        self._status = QLabel(tr("No calibration CSV loaded."))
        self._status.setWordWrap(True)

        self._load_button = QPushButton(tr("Load CSV…"))
        self._load_button.clicked.connect(self._load_csv)
        self._export_button = QPushButton(tr("Export JSON…"))
        self._export_button.setEnabled(False)
        self._export_button.clicked.connect(self._export)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        buttons.addButton(
            self._load_button, QDialogButtonBox.ButtonRole.ActionRole
        )
        buttons.addButton(
            self._export_button, QDialogButtonBox.ButtonRole.ActionRole
        )

        layout = QVBoxLayout(self)
        layout.addWidget(self._file_label)
        layout.addWidget(self._confidence)
        layout.addWidget(self._note)
        layout.addWidget(self._summary)
        layout.addWidget(self._table)
        layout.addWidget(self._plot, 1)
        layout.addWidget(self._warnings)
        layout.addWidget(self._status)
        layout.addWidget(buttons)

    @property
    def calibration(self) -> CavityCalibration | None:
        return self._result

    def _load_csv(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(
            self,
            tr("Load calibration CSV"),
            "",
            "CSV (*.csv);;All files (*)",
        )
        if not path:
            return
        self._csv_path = Path(path)
        self._file_label.setText(str(path))
        self._run()

    def _run(self) -> None:
        if self._csv_path is None:
            return
        try:
            curves = read_calibration_csv(self._csv_path)
            self._result = calibrate(
                curves, requests_for_design(self._filter_design)
            )
        except (CalibrationError, OSError, ValueError) as exc:
            self._clear_result()
            self._status.setText(str(exc))
            return
        self._summary.setText(self._result.summary())
        self._table.setRowCount(len(self._result.targets))
        for row, target in enumerate(self._result.targets):
            if target.dimension_mm is None:
                dimension = "-"
                status = target.note or tr("no curve")
            else:
                dimension = f"{target.dimension_mm:.6g}"
                status = tr("extrapolated") if target.extrapolated else tr("ok")
            values = (
                target.label,
                f"{target.target:.6g}",
                dimension,
                status,
            )
            for column, value in enumerate(values):
                self._table.setItem(row, column, QTableWidgetItem(value))
        for quantity, curve in self._curves.items():
            calibration = next(
                (
                    item
                    for item in self._result.curves
                    if item.quantity == quantity
                ),
                None,
            )
            if calibration is None:
                curve.setData([], [])
            else:
                curve.setData(
                    [point.dimension_mm for point in calibration.points],
                    [point.value for point in calibration.points],
                )
        self._plot.getViewBox().autoRange(padding=0.08)
        self._warnings.setText("\n".join(self._result.warnings))
        self._status.setText(tr("Calibration ready."))
        self._export_button.setEnabled(True)

    def _clear_result(self) -> None:
        self._result = None
        self._summary.setText("-")
        self._table.setRowCount(0)
        self._warnings.setText("")
        self._export_button.setEnabled(False)
        for curve in self._curves.values():
            curve.setData([], [])

    def _export(self) -> None:
        if self._result is None:
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export calibration JSON"),
            "cavity_calibration.json",
            "JSON (*.json);;All files (*)",
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".json"
        try:
            Path(path).write_text(
                json.dumps(self._result.to_mapping(), indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            QMessageBox.critical(self, tr("Export failed"), str(exc))
            return
        self._status.setText(tr("Wrote {path}", path=path))


__all__ = ["CavityCalibrationDialog"]
