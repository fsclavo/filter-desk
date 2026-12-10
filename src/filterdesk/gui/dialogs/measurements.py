"""Measurements dialogs."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QWidget,
)

from filterdesk.analysis.four_port import (
    FourPortError,
    FourPortMetrics,
    FourPortMixedMode,
    four_port_metrics,
    mixed_mode_4port,
)
from filterdesk.analysis.types import AnalysisResult
from filterdesk.domain.circuit import (
    Circuit,
)
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.gui.dialogs.common import (
    EngineeringLineEdit,
)
from filterdesk.gui.i18n import tr
from filterdesk.io.mixed_mode_export import mixed_mode_csv, mixed_mode_json
from filterdesk.io.touchstone import (
    TouchstoneError,
    read_touchstone,
)
from filterdesk.math_utils import amplitude_db
from filterdesk.services.compare import CompareError, compare_results
from filterdesk.services.measurements import MeasurementRecord
from filterdesk.services.vna_measurement import VnaMeasurementMetadata
from filterdesk.services.vna_tuning import (
    VnaBoundMode,
    VnaTuningConfig,
    VnaTuningError,
    VnaTuningResult,
    fit_circuit_to_measurement,
)


class VnaTuningDialog(QDialog):
    """Trim circuit values to a measured VNA magnitude response."""

    def __init__(
        self,
        circuit: Circuit,
        measured: AnalysisResult,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Tune to VNA measurement")
        self._circuit = circuit
        self._measured = measured
        self._result: VnaTuningResult | None = None

        freq = measured.frequency_hz
        self._f_min = EngineeringLineEdit()
        self._f_min.setText(f"{float(freq.min()):.6g}")
        self._f_max = EngineeringLineEdit()
        self._f_max.setText(f"{float(freq.max()):.6g}")
        self._bound = EngineeringLineEdit()
        self._bound.setText("20")
        self._max_points = QSpinBox()
        self._max_points.setRange(2, max(2, measured.frequency_hz.size))
        self._max_points.setValue(min(401, measured.frequency_hz.size))
        self._bound_mode = QComboBox()
        self._bound_mode.addItems([mode.value for mode in VnaBoundMode])
        self._fit_s11 = QCheckBox("Fit S11")
        self._fit_s11.setChecked(True)
        self._fit_s21 = QCheckBox("Fit S21")
        self._fit_s21.setChecked(True)
        self._fit_phase = QCheckBox("Fit phase / auto delay")
        self._fit_phase.setChecked(False)

        self._summary = QLabel("-")
        self._summary.setWordWrap(True)
        self._details = QLabel("-")
        self._details.setWordWrap(True)
        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels(["Component", "Initial", "Final"])
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )

        form = QFormLayout(self)
        form.addRow("Measured", QLabel(measured.backend or "VNA"))
        form.addRow("Fit from", self._f_min)
        form.addRow("Fit to", self._f_max)
        form.addRow("Bound (%)", self._bound)
        form.addRow("Search", self._bound_mode)
        form.addRow("Max points", self._max_points)
        form.addRow(self._fit_s11, self._fit_s21)
        form.addRow(self._fit_phase)
        form.addRow("Result", self._summary)
        form.addRow("Details", self._details)
        form.addRow(self._table)

        buttons = QDialogButtonBox()
        self._run_button = buttons.addButton(
            "Run fit", QDialogButtonBox.ButtonRole.ActionRole
        )
        self._apply_button = buttons.addButton(
            "Apply", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self._apply_button.setEnabled(False)
        close = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self._run_button.clicked.connect(self._run_fit)
        self._apply_button.clicked.connect(self.accept)
        close.clicked.connect(self.reject)
        form.addRow(buttons)

    def current_result(self) -> VnaTuningResult | None:
        return self._result

    def result_circuit(self) -> Circuit | None:
        return None if self._result is None else self._result.circuit

    def _run_fit(self) -> None:
        try:
            bound = float(self._bound.text().strip() or "0") / 100.0
            cfg = VnaTuningConfig(
                bound_pct=bound,
                bound_mode=VnaBoundMode(self._bound_mode.currentText()),
                max_points=self._max_points.value(),
                fit_s11=self._fit_s11.isChecked(),
                fit_s21=self._fit_s21.isChecked(),
                fit_phase=self._fit_phase.isChecked(),
                f_min_hz=parse_si(self._f_min.text().strip() or "0"),
                f_max_hz=parse_si(self._f_max.text().strip() or "0"),
            )
        except (VnaTuningError, ValueError) as exc:
            QMessageBox.warning(self, "VNA tuning", str(exc))
            return
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            result = fit_circuit_to_measurement(self._circuit, self._measured, cfg)
        except (VnaTuningError, ValueError) as exc:
            self._result = None
            self._apply_button.setEnabled(False)
            QMessageBox.warning(self, "VNA tuning", str(exc))
            return
        finally:
            QApplication.restoreOverrideCursor()
        self._result = result
        self._summary.setText(
            f"{result.initial_rms_db:.3f} -> {result.final_rms_db:.3f} dB RMS "
            f"({result.improvement_db:+.3f} dB, {result.n_evaluations} evaluations)"
        )
        details = (
            f"S21 {result.initial_rms_s21_db:.3f} -> "
            f"{result.final_rms_s21_db:.3f} dB RMS; "
            f"S11 {result.initial_rms_s11_db:.3f} -> "
            f"{result.final_rms_s11_db:.3f} dB RMS; "
            f"{result.frequency_hz.size} points"
        )
        if result.delay_s is not None:
            details += (
                f"; delay {result.delay_s * 1e9:.2f} ns"
                f"; phase S21 {result.phase_s21_deg or 0.0:+.2f} deg"
                f", S11 {result.phase_s11_deg or 0.0:+.2f} deg"
            )
        if result.quality_notes:
            details += "; quality: " + "; ".join(result.quality_notes)
        self._details.setText(details)
        self._table.setRowCount(len(result.refs))
        for row, (ref, initial, final) in enumerate(
            zip(result.refs, result.initial_values, result.final_values, strict=True)
        ):
            self._table.setItem(row, 0, QTableWidgetItem(ref))
            self._table.setItem(row, 1, QTableWidgetItem(f"{initial:.6g}"))
            self._table.setItem(row, 2, QTableWidgetItem(f"{final:.6g}"))
        self._apply_button.setEnabled(True)


class MeasurementDetailsDialog(QDialog):
    """Editable provenance and comparison for one stored measurement."""

    def __init__(
        self,
        record: MeasurementRecord,
        analysis: AnalysisResult | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Measurement details"))
        self.setMinimumWidth(620)
        self._record = record
        metadata = record.metadata
        self._vna = QLineEdit(metadata.vna_model)
        self._calibration = QLineEdit(metadata.calibration)
        self._reference = QLineEdit(metadata.reference_plane)
        self._cables = QLineEdit(metadata.cables)
        self._connectors = QLineEdit(metadata.connectors)
        self._terminations = QLineEdit(metadata.terminations)
        self._fixture = QLineEdit(metadata.fixture)
        self._temperature = QLineEdit(
            "" if metadata.temperature_c is None else f"{metadata.temperature_c:g}"
        )
        self._temperature.setPlaceholderText(tr("optional, °C"))
        self._measured_at = QLineEdit(metadata.measured_at)
        self._operator = QLineEdit(metadata.operator)
        self._notes = QLineEdit(metadata.notes)
        form = QFormLayout(self)
        form.addRow(tr("Name"), QLabel(record.name))
        form.addRow(tr("Source"), QLabel(record.source or "—"))
        form.addRow(tr("VNA model"), self._vna)
        form.addRow(tr("Calibration"), self._calibration)
        form.addRow(tr("Reference plane"), self._reference)
        form.addRow(tr("Cables"), self._cables)
        form.addRow(tr("Connectors"), self._connectors)
        form.addRow(tr("Terminations"), self._terminations)
        form.addRow(tr("Fixture"), self._fixture)
        form.addRow(tr("Temperature (C)"), self._temperature)
        form.addRow(tr("Measured at"), self._measured_at)
        form.addRow(tr("Operator"), self._operator)
        form.addRow(tr("Notes"), self._notes)
        if analysis is None:
            comparison = tr("Analyze a design to compare against this measurement.")
        else:
            try:
                comparison = compare_results(
                    analysis, record.to_analysis_result()
                ).summary()
            except CompareError as exc:
                comparison = str(exc)
        compare_label = QLabel(comparison)
        compare_label.setWordWrap(True)
        form.addRow(tr("Comparison"), compare_label)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save
            | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def updated_record(self) -> MeasurementRecord:
        temperature_text = self._temperature.text().strip()
        try:
            temperature = float(temperature_text) if temperature_text else None
        except ValueError as exc:
            raise ValueError(tr("Temperature must be a number.")) from exc
        metadata = VnaMeasurementMetadata(
            vna_model=self._vna.text().strip(),
            calibration=self._calibration.text().strip(),
            reference_plane=self._reference.text().strip(),
            cables=self._cables.text().strip(),
            connectors=self._connectors.text().strip(),
            terminations=self._terminations.text().strip(),
            fixture=self._fixture.text().strip(),
            temperature_c=temperature,
            measured_at=self._measured_at.text().strip(),
            operator=self._operator.text().strip(),
            notes=self._notes.text().strip(),
        )
        return replace(self._record, metadata=metadata)

    def accept(self) -> None:
        try:
            self.updated_record()
        except ValueError as exc:
            QMessageBox.warning(self, tr("Measurement details"), str(exc))
            return
        super().accept()


class FourPortMixedModeDialog(QDialog):
    """Import a 4-port Touchstone file and show its mixed-mode S blocks."""

    _MAX_ROWS = 2000

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("4-port mixed-mode"))
        self.setMinimumWidth(820)
        self._path = QLabel("-")
        self._path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._open_button = QPushButton(tr("Open .s4p…"))
        self._open_button.clicked.connect(self._choose_file)
        self._report: FourPortMixedMode | None = None
        self._metrics: FourPortMetrics | None = None
        self._source: str | None = None
        self._export_csv_button = QPushButton(tr("Export CSV…"))
        self._export_json_button = QPushButton(tr("Export JSON…"))
        self._export_csv_button.setEnabled(False)
        self._export_json_button.setEnabled(False)
        self._export_csv_button.clicked.connect(self._export_csv)
        self._export_json_button.clicked.connect(self._export_json)
        self._summary = QLabel(tr("Open a 4-port Touchstone file to analyze."))
        self._summary.setWordWrap(True)
        self._metrics_summary = QLabel("")
        self._metrics_summary.setWordWrap(True)
        self._table = QTableWidget(0, 5)
        self._table.setHorizontalHeaderLabels(
            [
                tr("Frequency"),
                tr("Sdd21 (dB)"),
                tr("Sdc21 (dB)"),
                tr("Scd21 (dB)"),
                tr("Scc21 (dB)"),
            ]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._asymmetry = QTableWidget(0, 4)
        self._asymmetry.setHorizontalHeaderLabels(
            [
                tr("Frequency"),
                tr("Amp imbalance (dB)"),
                tr("Phase imbalance (°)"),
                tr("CMRR (dB)"),
            ]
        )
        self._asymmetry.verticalHeader().setVisible(False)
        self._asymmetry.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._asymmetry.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._plot = pg.PlotWidget(title=tr("Mixed-mode S (dB)"))
        self._plot.setLogMode(x=True, y=False)
        self._plot.showGrid(x=True, y=True, alpha=0.3)
        self._plot.setLabel("bottom", tr("Frequency"), units="Hz")
        self._plot.setLabel("left", tr("Magnitude"), units="dB")
        self._plot.addLegend()
        self._plot.setMinimumHeight(280)
        self._curve_sdd = self._plot.plot(
            pen=pg.mkPen("#1f77b4", width=2), name="Sdd21"
        )
        self._curve_sdc = self._plot.plot(
            pen=pg.mkPen("#ff7f0e", width=2), name="Sdc21"
        )
        self._curve_scd = self._plot.plot(
            pen=pg.mkPen("#2ca02c", width=2), name="Scd21"
        )
        self._curve_scc = self._plot.plot(
            pen=pg.mkPen("#d62728", width=2), name="Scc21"
        )
        self._view_tabs = QTabWidget()
        self._view_tabs.addTab(self._table, tr("Table"))
        self._view_tabs.addTab(self._asymmetry, tr("Asymmetry"))
        self._view_tabs.addTab(self._plot, tr("Plot"))

        top = QHBoxLayout()
        top.addWidget(self._open_button)
        top.addWidget(self._path, 1)
        top.addWidget(self._export_csv_button)
        top.addWidget(self._export_json_button)
        self._export_status = QLabel("")
        form = QFormLayout(self)
        form.addRow(top)
        form.addRow(self._summary)
        form.addRow(self._metrics_summary)
        form.addRow(self._export_status)
        form.addRow(self._view_tabs)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        form.addRow(buttons)

    @staticmethod
    def _db(value: complex) -> float:
        return amplitude_db(value)

    def _default_export_name(self, suffix: str) -> str:
        stem = Path(self._source).stem if self._source else "mixed_mode"
        return f"{stem}{suffix}"

    def _export_csv(self) -> None:
        if self._report is None:
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export mixed-mode CSV"),
            self._default_export_name(".csv"),
            "CSV (*.csv);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            Path(path).write_text(mixed_mode_csv(self._report), encoding="utf-8")
        except OSError as exc:
            QMessageBox.critical(self, tr("Export failed"), str(exc))
            return
        self._export_status.setText(tr("Wrote {path}", path=path))

    def _export_json(self) -> None:
        if self._report is None:
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export mixed-mode JSON"),
            self._default_export_name(".json"),
            "JSON (*.json);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            Path(path).write_text(
                mixed_mode_json(
                    self._report,
                    source=self._source,
                    metrics=self._metrics,
                ),
                encoding="utf-8",
            )
        except OSError as exc:
            QMessageBox.critical(self, tr("Export failed"), str(exc))
            return
        self._export_status.setText(tr("Wrote {path}", path=path))

    def _choose_file(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(
            self,
            tr("Open 4-port Touchstone"),
            "",
            "Touchstone 4-port (*.s4p *.S4P);;All files (*)",
        )
        if path:
            self.load_path(path)

    def load_path(self, path: str | Path) -> bool:
        try:
            data = read_touchstone(path)
            if data.n_ports != 4:
                raise FourPortError(
                    tr(
                        "Mixed-mode requires a 4-port file (got {ports}).",
                        ports=data.n_ports,
                    )
                )
            report = mixed_mode_4port(data.s, data.frequency_hz, z0_ohm=data.z0_ohm)
            metrics = four_port_metrics(data.s, data.frequency_hz, z0_ohm=data.z0_ohm)
        except (TouchstoneError, FourPortError, OSError, ValueError) as exc:
            self._table.setRowCount(0)
            empty = np.array([], dtype=float)
            for curve in (
                self._curve_sdd,
                self._curve_sdc,
                self._curve_scd,
                self._curve_scc,
            ):
                curve.setData(empty, empty)
            self._report = None
            self._metrics = None
            self._source = None
            self._export_csv_button.setEnabled(False)
            self._export_json_button.setEnabled(False)
            self._export_status.setText("")
            self._summary.setText(str(exc))
            self._metrics_summary.setText("")
            self._asymmetry.setRowCount(0)
            self._path.setText(str(path))
            return False

        self._path.setText(str(path))
        self._report = report
        self._metrics = metrics
        self._source = data.source
        self._metrics_summary.setText(metrics.summary())
        self._export_csv_button.setEnabled(True)
        self._export_json_button.setEnabled(True)
        self._export_status.setText("")
        shown = min(report.frequency_hz.size, self._MAX_ROWS)
        suffix = (
            f" — showing {shown} of {report.frequency_hz.size} points"
            if shown < report.frequency_hz.size
            else ""
        )
        self._summary.setText(
            tr(
                "4-port, {points} points, {fmin}–{fmax}; Zd={zd} Ω, Zc={zc} Ω{suffix}",
                points=report.frequency_hz.size,
                fmin=format_engineering(float(report.frequency_hz[0]), "Hz"),
                fmax=format_engineering(float(report.frequency_hz[-1]), "Hz"),
                zd=format_engineering(report.z0_diff_ohm, "Ohm", digits=4),
                zc=format_engineering(report.z0_common_ohm, "Ohm", digits=4),
                suffix=suffix,
            )
        )
        indices = np.linspace(0, report.frequency_hz.size - 1, shown, dtype=int)
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(indices.size)
            for row, index in enumerate(indices):
                values = (
                    report.frequency_hz[index],
                    self._db(complex(report.sdd[index, 1, 0])),
                    self._db(complex(report.sdc[index, 1, 0])),
                    self._db(complex(report.scd[index, 1, 0])),
                    self._db(complex(report.scc[index, 1, 0])),
                )
                cells = (
                    format_engineering(float(values[0]), "Hz", digits=5),
                    f"{values[1]:.2f}",
                    f"{values[2]:.2f}",
                    f"{values[3]:.2f}",
                    f"{values[4]:.2f}",
                )
                for column, text in enumerate(cells):
                    self._table.setItem(row, column, QTableWidgetItem(text))
        finally:
            self._table.setUpdatesEnabled(True)
        self._table.resizeRowsToContents()
        self._asymmetry.setUpdatesEnabled(False)
        try:
            self._asymmetry.setRowCount(indices.size)
            for row, index in enumerate(indices):
                asymmetry_values = (
                    format_engineering(
                        float(metrics.frequency_hz[index]), "Hz", digits=5
                    ),
                    f"{metrics.amplitude_imbalance_db[index]:.3f}",
                    f"{metrics.phase_imbalance_deg[index]:.2f}",
                    f"{metrics.cmrr_db[index]:.2f}",
                )
                for column, text in enumerate(asymmetry_values):
                    self._asymmetry.setItem(row, column, QTableWidgetItem(text))
        finally:
            self._asymmetry.setUpdatesEnabled(True)

        freq = report.frequency_hz
        curves = (
            (self._curve_sdd, report.sdd[:, 1, 0]),
            (self._curve_sdc, report.sdc[:, 1, 0]),
            (self._curve_scd, report.scd[:, 1, 0]),
            (self._curve_scc, report.scc[:, 1, 0]),
        )
        for curve, series in curves:
            curve.setData(freq, np.asarray([self._db(complex(v)) for v in series]))
        self._plot.autoRange()
        return True
