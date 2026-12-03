"""Coaxial cavity physical-dimensions dialog."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from filterdesk.domain.units import parse_si
from filterdesk.gui.i18n import tr
from filterdesk.gui.widgets import ConfidenceBadge, EngineeringLineEdit
from filterdesk.services.cavity import CavityFilterDesign
from filterdesk.services.cavity_physical import (
    CavityPhysicalError,
    CavityWave,
    CoaxialCavityConfig,
    CoaxialCavityDesign,
    design_coaxial_cavity,
)


class CavityPhysicalDialog(QDialog):
    """First-order coaxial cavity dimensions and Qu estimate."""

    estimated_qu_selected = Signal(float)

    def __init__(
        self, filter_design: CavityFilterDesign, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Cavity physical dimensions"))
        self.setMinimumWidth(820)
        self._filter_design = filter_design
        self._design: CoaxialCavityDesign | None = None

        self._wave = QComboBox()
        self._wave.addItem(tr("Quarter-wave (tunable gap)"), CavityWave.QUARTER.value)
        self._wave.addItem(tr("Half-wave"), CavityWave.HALF.value)
        self._outer = EngineeringLineEdit()
        self._outer.setText("50")
        self._inner = EngineeringLineEdit()
        self._inner.setPlaceholderText(tr("auto from Z0"))
        self._z0 = EngineeringLineEdit()
        self._z0.setText(f"{filter_design.config.z0_ohm:g}")
        self._conductivity = EngineeringLineEdit()
        self._conductivity.setText("5.8e7")
        self._er = EngineeringLineEdit()
        self._er.setText("1.0")
        self._tan = EngineeringLineEdit()
        self._tan.setText("0.0")
        self._gap = EngineeringLineEdit()
        self._gap.setPlaceholderText(tr("ideal λ/4"))
        self._length = EngineeringLineEdit()
        self._length.setPlaceholderText(tr("ideal λ/4"))

        self._confidence = ConfidenceBadge("cavity_physical")
        self._summary = QLabel("-")
        self._summary.setWordWrap(True)
        self._geometry = QTableWidget(0, 2)
        self._geometry.setHorizontalHeaderLabels([tr("Item"), tr("Value")])
        self._geometry.setColumnWidth(0, 280)
        self._geometry.setColumnWidth(1, 180)
        self._geometry.verticalHeader().setDefaultSectionSize(24)
        self._geometry.setMinimumHeight(360)
        self._couplings = QTableWidget(0, 3)
        self._couplings.setHorizontalHeaderLabels(
            [tr("Coupling"), "k", tr("BW (MHz)")]
        )
        self._couplings.setColumnWidth(0, 120)
        self._couplings.setMinimumHeight(90)
        self._note = QLabel(
            tr(
                "First-order estimate; no EM or VNA validation. Provide a "
                "tuning gap or a length, not both."
            )
        )
        self._note.setWordWrap(True)
        self._warnings = QLabel("")
        self._warnings.setWordWrap(True)
        self._status = QLabel("")
        self._status.setWordWrap(True)

        self._compute_button = QPushButton(tr("Compute"))
        self._compute_button.clicked.connect(self._run)
        self._use_button = QPushButton(tr("Use estimated Qu"))
        self._use_button.setEnabled(False)
        self._use_button.clicked.connect(self._use_estimated)
        self._export_button = QPushButton(tr("Export JSON…"))
        self._export_button.setEnabled(False)
        self._export_button.clicked.connect(self._export)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        buttons.addButton(
            self._compute_button, QDialogButtonBox.ButtonRole.ActionRole
        )
        buttons.addButton(
            self._use_button, QDialogButtonBox.ButtonRole.ActionRole
        )
        buttons.addButton(
            self._export_button, QDialogButtonBox.ButtonRole.ActionRole
        )

        form = QFormLayout()
        form.addRow(tr("Wave"), self._wave)
        form.addRow(tr("Outer diameter (mm)"), self._outer)
        form.addRow(tr("Inner diameter (mm)"), self._inner)
        form.addRow(tr("Reference Z0 (Ohm)"), self._z0)
        form.addRow(tr("Conductivity (S/m)"), self._conductivity)
        form.addRow(tr("Dielectric er"), self._er)
        form.addRow(tr("Loss tangent"), self._tan)
        form.addRow(tr("Tuning gap (mm)"), self._gap)
        form.addRow(tr("Length (mm)"), self._length)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(self._note)
        layout.addWidget(self._confidence)
        layout.addWidget(self._summary)
        layout.addWidget(self._geometry)
        layout.addWidget(self._couplings)
        layout.addWidget(self._warnings)
        layout.addWidget(self._status)
        layout.addWidget(buttons)
        self._wave.currentIndexChanged.connect(self._on_wave_changed)
        self._on_wave_changed()
        self._run()

    @property
    def design(self) -> CoaxialCavityDesign | None:
        return self._design

    def _on_wave_changed(self) -> None:
        quarter = (
            self._wave.currentData() == CavityWave.QUARTER.value
        )
        self._gap.setEnabled(quarter)
        self._length.setEnabled(quarter)

    def _run(self) -> None:
        try:
            wave = CavityWave(str(self._wave.currentData()))
            quarter = wave is CavityWave.QUARTER
            design = design_coaxial_cavity(
                self._filter_design,
                CoaxialCavityConfig(
                    wave=wave,
                    outer_diameter_mm=parse_si(self._outer.text()),
                    inner_diameter_mm=(
                        parse_si(self._inner.text())
                        if self._inner.text().strip()
                        else None
                    ),
                    z0_ohm=parse_si(self._z0.text()),
                    conductivity_s_m=parse_si(self._conductivity.text()),
                    dielectric_er=parse_si(self._er.text()),
                    loss_tangent=parse_si(self._tan.text()),
                    tuning_gap_mm=(
                        parse_si(self._gap.text())
                        if quarter and self._gap.text().strip()
                        else None
                    ),
                    length_mm=(
                        parse_si(self._length.text())
                        if quarter and self._length.text().strip()
                        else None
                    ),
                ),
            )
        except (CavityPhysicalError, ValueError) as exc:
            self._clear()
            self._status.setText(str(exc))
            return
        self._design = design
        self._summary.setText(design.summary())
        rows = (
            (tr("Wave"), "λ/4" if design.config.wave is CavityWave.QUARTER else "λ/2"),
            (tr("Inner diameter (mm)"), f"{design.inner_diameter_mm:.5g}"),
            (tr("Outer diameter (mm)"), f"{design.outer_diameter_mm:.5g}"),
            (tr("Inner conductor length (mm)"), f"{design.length_mm:.5g}"),
            (tr("Overall height (mm)"), f"{design.overall_height_mm:.5g}"),
            (
                tr("Tuning gap (mm)"),
                "-" if design.tuning_gap_mm is None else f"{design.tuning_gap_mm:.5g}",
            ),
            (
                tr("Tuning capacitance (pF)"),
                "-"
                if design.tuning_capacitance_pf is None
                else f"{design.tuning_capacitance_pf:.5g}",
            ),
            (
                tr("Characteristic impedance (Ohm)"),
                f"{design.characteristic_impedance_ohm:.5g}",
            ),
            (tr("Conductor Q"), f"{design.conductor_q:.5g}"),
            (
                tr("Dielectric Q"),
                "-" if design.dielectric_q is None else f"{design.dielectric_q:.5g}",
            ),
            (tr("Unloaded Q"), f"{design.unloaded_q:.5g}"),
            (
                tr("Estimated center IL (dB)"),
                f"{design.estimated_center_il_db:.4g}",
            ),
            (tr("External Q in"), f"{design.filter_design.qe_in:.5g}"),
            (tr("External Q out"), f"{design.filter_design.qe_out:.5g}"),
        )
        self._geometry.setRowCount(len(rows))
        for row, (label, value) in enumerate(rows):
            self._geometry.setItem(row, 0, QTableWidgetItem(label))
            self._geometry.setItem(row, 1, QTableWidgetItem(value))
        self._couplings.setRowCount(len(design.coupling_targets))
        for row, target in enumerate(design.coupling_targets):
            values = (
                f"{target.index}–{target.index + 1}",
                f"{target.k:.6g}",
                f"{target.coupling_bandwidth_hz / 1e6:.6g}",
            )
            for column, value in enumerate(values):
                self._couplings.setItem(row, column, QTableWidgetItem(value))
        self._warnings.setText("\n".join(design.warnings))
        self._status.setText(tr("Physical estimate ready."))
        self._use_button.setEnabled(True)
        self._export_button.setEnabled(True)

    def _clear(self) -> None:
        self._design = None
        self._summary.setText("-")
        self._geometry.setRowCount(0)
        self._couplings.setRowCount(0)
        self._warnings.setText("")
        self._use_button.setEnabled(False)
        self._export_button.setEnabled(False)

    def _use_estimated(self) -> None:
        if self._design is not None:
            self.estimated_qu_selected.emit(self._design.unloaded_q)
            self.accept()

    def _export(self) -> None:
        if self._design is None:
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export cavity physical estimate"),
            "cavity_physical.json",
            "JSON (*.json);;All files (*)",
        )
        if not path:
            return
        if not Path(path).suffix:
            path += ".json"
        try:
            Path(path).write_text(
                json.dumps(self._design.to_mapping(), indent=2) + "\n",
                encoding="utf-8",
            )
        except OSError as exc:
            QMessageBox.critical(self, tr("Export failed"), str(exc))
            return
        self._status.setText(tr("Wrote {path}", path=path))


__all__ = ["CavityPhysicalDialog"]
