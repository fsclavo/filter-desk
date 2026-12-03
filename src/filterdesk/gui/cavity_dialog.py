"""Cavity coupling-matrix filter design dialog."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.gui.cavity_calibration_dialog import CavityCalibrationDialog
from filterdesk.gui.cavity_physical_dialog import CavityPhysicalDialog
from filterdesk.gui.i18n import tr
from filterdesk.gui.plot_axes import freq_plot
from filterdesk.gui.widgets import ConfidenceBadge, EngineeringLineEdit
from filterdesk.io.touchstone import write_sparameters
from filterdesk.services.cavity import (
    CavityFilterConfig,
    CavityFilterDesign,
    CavityFilterError,
    design_cavity_filter,
)


class CavityDialog(QDialog):
    """All-pole cavity coupling-matrix design with response plot."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Cavity filter"))
        self.setMinimumWidth(820)
        self._design: CavityFilterDesign | None = None

        self._center = EngineeringLineEdit()
        self._center.setText("100M")
        self._bandwidth = EngineeringLineEdit()
        self._bandwidth.setText("1M")
        self._order = QSpinBox()
        self._order.setRange(1, 12)
        self._order.setValue(3)
        self._family = QComboBox()
        self._family.addItem(
            tr("Chebyshev I"), ApproximationFamily.CHEBYSHEV_TYPE_I.value
        )
        self._family.addItem(
            tr("Butterworth"), ApproximationFamily.BUTTERWORTH.value
        )
        self._ripple = EngineeringLineEdit()
        self._ripple.setText("0.1")
        self._qu = EngineeringLineEdit()
        self._qu.setPlaceholderText(tr("lossless"))
        self._z0 = EngineeringLineEdit()
        self._z0.setText("50")
        self._auto_sweep = QCheckBox(tr("Auto sweep"))
        self._auto_sweep.setChecked(True)
        self._f_start = EngineeringLineEdit()
        self._f_start.setText("90M")
        self._f_start.setEnabled(False)
        self._f_stop = EngineeringLineEdit()
        self._f_stop.setText("110M")
        self._f_stop.setEnabled(False)
        self._points = QSpinBox()
        self._points.setRange(101, 20_001)
        self._points.setValue(2001)
        self._spacing = QComboBox()
        self._spacing.addItem(tr("Linear"), SweepSpacing.LINEAR.value)
        self._spacing.addItem(
            tr("Logarithmic"), SweepSpacing.LOGARITHMIC.value
        )

        self._confidence = ConfidenceBadge("cavity")
        self._summary = QLabel("-")
        self._summary.setWordWrap(True)
        self._table = QTableWidget(0, 3)
        self._table.setHorizontalHeaderLabels([tr("Coupling"), "k", "m"])
        self._table.setToolTip(
            tr(
                "Coupling table: k is the physical coupling coefficient; "
                "m is the normalized matrix value."
            )
        )
        self._table.setMinimumHeight(150)
        self._note = QLabel("")
        self._note.setWordWrap(True)
        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._plot = freq_plot(tr("Cavity response"))
        self._plot.setLogMode(x=True, y=False)
        self._plot.setLabel("left", tr("Magnitude"), units="dB")
        self._plot.setYRange(-120, 5)
        self._plot.addLegend()
        self._s21_curve = self._plot.plot(
            [],
            [],
            pen=pg.mkPen("#1f77b4", width=2),
            name=tr("S21"),
        )
        self._s11_curve = self._plot.plot(
            [],
            [],
            pen=pg.mkPen("#d62728", width=2),
            name=tr("S11"),
        )
        self._plot.setMinimumHeight(240)

        self._design_button = QPushButton(tr("Design"))
        self._design_button.clicked.connect(self._run_design)
        self._export_button = QPushButton(tr("Export Touchstone…"))
        self._export_button.setEnabled(False)
        self._export_button.clicked.connect(self._export)
        self._physical_button = QPushButton(tr("Physical dimensions…"))
        self._physical_button.setEnabled(False)
        self._physical_button.clicked.connect(self._open_physical)
        self._calibration_button = QPushButton(tr("Coupling calibration…"))
        self._calibration_button.setEnabled(False)
        self._calibration_button.clicked.connect(self._open_calibration)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        buttons.addButton(
            self._design_button, QDialogButtonBox.ButtonRole.ActionRole
        )
        buttons.addButton(
            self._export_button, QDialogButtonBox.ButtonRole.ActionRole
        )
        buttons.addButton(
            self._physical_button, QDialogButtonBox.ButtonRole.ActionRole
        )
        buttons.addButton(
            self._calibration_button, QDialogButtonBox.ButtonRole.ActionRole
        )

        form = QFormLayout()
        form.addRow(tr("Center frequency"), self._center)
        form.addRow(tr("Bandwidth"), self._bandwidth)
        form.addRow(tr("Order"), self._order)
        form.addRow(tr("Family"), self._family)
        form.addRow(tr("Ripple (dB)"), self._ripple)
        form.addRow(tr("Unloaded Q (optional)"), self._qu)
        form.addRow(tr("Reference Z0 (Ohm)"), self._z0)
        form.addRow(self._auto_sweep)
        form.addRow(tr("Sweep start"), self._f_start)
        form.addRow(tr("Sweep stop"), self._f_stop)
        form.addRow(tr("Points"), self._points)
        form.addRow(tr("Spacing"), self._spacing)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._confidence)
        layout.addWidget(self._summary)
        layout.addWidget(self._table)
        layout.addWidget(self._plot, 1)
        layout.addWidget(self._note)
        layout.addWidget(self._status)
        layout.addWidget(buttons)

        self._family.currentIndexChanged.connect(self._on_family_changed)
        self._auto_sweep.toggled.connect(self._on_auto_sweep)
        self._center.editingFinished.connect(self._sync_sweep)
        self._bandwidth.editingFinished.connect(self._sync_sweep)
        self._on_family_changed()

    @property
    def design(self) -> CavityFilterDesign | None:
        return self._design

    def _on_family_changed(self) -> None:
        chebyshev = (
            self._family.currentData()
            == ApproximationFamily.CHEBYSHEV_TYPE_I.value
        )
        self._ripple.setEnabled(chebyshev)
        self._run_design()

    def _on_auto_sweep(self, checked: bool) -> None:
        self._f_start.setEnabled(not checked)
        self._f_stop.setEnabled(not checked)
        if checked:
            self._sync_sweep()

    def _sync_sweep(self) -> None:
        if not self._auto_sweep.isChecked():
            return
        try:
            center = parse_si(self._center.text())
            bandwidth = parse_si(self._bandwidth.text())
        except ValueError:
            return
        start = max(center - 10.0 * bandwidth, center / 10.0)
        stop = center + 10.0 * bandwidth
        self._f_start.setText(format_engineering(start, "Hz"))
        self._f_stop.setText(format_engineering(stop, "Hz"))

    def _run_design(self) -> None:
        try:
            if self._auto_sweep.isChecked():
                self._sync_sweep()
            family = ApproximationFamily(str(self._family.currentData()))
            qu_text = self._qu.text().strip()
            config = CavityFilterConfig(
                center_hz=parse_si(self._center.text()),
                bandwidth_hz=parse_si(self._bandwidth.text()),
                order=int(self._order.value()),
                family=family,
                ripple_db=(
                    parse_si(self._ripple.text())
                    if family is ApproximationFamily.CHEBYSHEV_TYPE_I
                    else None
                ),
                qu=parse_si(qu_text) if qu_text else None,
                z0_ohm=parse_si(self._z0.text()),
            )
            sweep = SweepConfig(
                f_start_hz=parse_si(self._f_start.text()),
                f_stop_hz=parse_si(self._f_stop.text()),
                n_points=int(self._points.value()),
                spacing=SweepSpacing(str(self._spacing.currentData())),
            )
            self._design = design_cavity_filter(config, sweep)
        except (CavityFilterError, ValueError) as exc:
            self._clear_design()
            self._status.setText(str(exc))
            return
        self._summary.setText(self._design.summary())
        self._table.setRowCount(len(self._design.couplings))
        for row, coupling in enumerate(self._design.couplings):
            values = (
                f"{coupling.index}–{coupling.index + 1}",
                f"{coupling.k:.6g}",
                f"{coupling.m:.6g}",
            )
            for column, value in enumerate(values):
                self._table.setItem(row, column, QTableWidgetItem(value))
        self._note.setText(" ".join(self._design.warnings))
        if not self._design.couplings:
            self._note.setText(
                tr("Single resonator: no inter-resonator coupling.")
                + " "
                + self._note.text()
            )
        self._status.setText(tr("Design ready."))
        self._export_button.setEnabled(True)
        self._physical_button.setEnabled(True)
        self._calibration_button.setEnabled(True)
        self._update_plot()

    def _clear_design(self) -> None:
        self._design = None
        self._summary.setText("-")
        self._table.setRowCount(0)
        self._note.setText("")
        self._export_button.setEnabled(False)
        self._physical_button.setEnabled(False)
        self._calibration_button.setEnabled(False)
        self._s21_curve.setData([], [])
        self._s11_curve.setData([], [])

    def _update_plot(self) -> None:
        assert self._design is not None
        frequencies = self._design.network.frequency_hz
        s21 = 20.0 * np.log10(
            np.maximum(np.abs(self._design.network.s[:, 1, 0]), 1e-15)
        )
        s11 = 20.0 * np.log10(
            np.maximum(np.abs(self._design.network.s[:, 0, 0]), 1e-15)
        )
        self._s21_curve.setData(frequencies, np.maximum(s21, -160.0))
        self._s11_curve.setData(frequencies, np.maximum(s11, -160.0))
        self._plot.getViewBox().autoRange(padding=0.05)
        self._plot.setYRange(-120, 5)

    def _open_physical(self) -> None:
        if self._design is None:
            return
        dialog = CavityPhysicalDialog(self._design, self)
        dialog.estimated_qu_selected.connect(self._apply_estimated_qu)
        dialog.exec()

    def _apply_estimated_qu(self, qu: float) -> None:
        self._qu.setText(f"{qu:.6g}")
        self._run_design()

    def _open_calibration(self) -> None:
        if self._design is None:
            return
        CavityCalibrationDialog(self._design, self).exec()

    def _export(self) -> None:
        if self._design is None:
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export cavity filter"),
            "cavity.s2p",
            "Touchstone (*.s2p);;All files (*)",
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".s2p"
        try:
            write_sparameters(self._design.network, path)
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, tr("Export failed"), str(exc))
            return
        self._status.setText(tr("Wrote {path}", path=path))


__all__ = ["CavityDialog"]
