"""Systems Analysis dialogs."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from filterdesk.domain.units import parse_si
from filterdesk.gui.dialogs.common import (
    EngineeringLineEdit,
    _delta_text,
    _form_pair,
    _mc_pair,
    _mc_triplet,
    _mc_value,
)
from filterdesk.gui.i18n import tr
from filterdesk.io.touchstone import (
    TouchstoneError,
    read_touchstone,
)
from filterdesk.montecarlo import ToleranceDistribution
from filterdesk.services.system_compare import (
    SystemCompareError,
    compare_system_paths,
    default_measurement_paths,
)
from filterdesk.services.system_montecarlo import (
    SystemMonteCarloConfig,
    SystemMonteCarloError,
    analyze_system_montecarlo,
)
from filterdesk.services.system_ops import (
    SystemDesign,
)
from filterdesk.services.system_parasitics import (
    SystemParasiticsConfig,
)
from filterdesk.services.system_sensitivity import (
    SystemSensitivityError,
    analyze_system_sensitivity,
)


class SystemMonteCarloDialog(QDialog):
    """Monte-Carlo tolerance / yield analysis for a system design."""

    def __init__(self, design: SystemDesign, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("System Monte Carlo"))
        self.setMinimumWidth(760)
        self._design = design
        self._trials = QSpinBox()
        self._trials.setRange(10, 2000)
        self._trials.setValue(200)
        self._tolerance = QDoubleSpinBox()
        self._tolerance.setRange(0.1, 20.0)
        self._tolerance.setDecimals(1)
        self._tolerance.setValue(2.0)
        self._tolerance.setSuffix(" %")
        self._distribution = QComboBox()
        self._distribution.addItem(tr("Uniform"), ToleranceDistribution.UNIFORM.value)
        self._distribution.addItem(tr("Normal"), ToleranceDistribution.NORMAL.value)
        self._seed = QLineEdit()
        self._seed.setPlaceholderText(tr("blank = random"))
        self._max_il = EngineeringLineEdit()
        self._max_il.setText("3")
        self._max_oob = EngineeringLineEdit()
        self._max_oob.setText("-15")
        self._table = QTableWidget(0, 2)
        self._table.setHorizontalHeaderLabels([tr("Metric"), tr("Value")])
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._note = QLabel(
            tr(
                "Monte-Carlo uses the current design and tolerance model. "
                "It does not include thermal, power, EM or vendor model data. "
                "Large trials can take several seconds."
            )
        )
        self._note.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        run_button = buttons.addButton(
            tr("Run"), QDialogButtonBox.ButtonRole.ActionRole
        )
        run_button.clicked.connect(self.run)
        form = QFormLayout(self)
        form.addRow(
            _form_pair(tr("Trials"), self._trials, tr("Tolerance"), self._tolerance)
        )
        form.addRow(
            _form_pair(
                tr("Distribution"),
                self._distribution,
                tr("Seed"),
                self._seed,
            )
        )
        form.addRow(
            _form_pair(
                tr("Max insertion loss (dB)"),
                self._max_il,
                tr("Max out-of-band (dB)"),
                self._max_oob,
            )
        )
        form.addRow(self._table)
        form.addRow(self._note)
        form.addRow(self._status)
        form.addRow(buttons)

    def run(self) -> None:
        seed_text = self._seed.text().strip()
        try:
            config = SystemMonteCarloConfig(
                n_trials=int(self._trials.value()),
                tolerance_pct=self._tolerance.value(),
                distribution=ToleranceDistribution(
                    str(self._distribution.currentData())
                ),
                seed=int(seed_text) if seed_text else None,
                max_insertion_loss_db=parse_si(self._max_il.text()),
                max_out_of_band_db=parse_si(self._max_oob.text()),
            )
            result = analyze_system_montecarlo(self._design, config)
        except (SystemMonteCarloError, ValueError) as exc:
            self._status.setText(str(exc))
            return
        rows = [
            (tr("Trials"), str(result.n_trials)),
            (tr("Yield"), f"{result.yield_fraction * 100:.1f}%"),
            (tr("Passes"), str(result.passes)),
            (
                tr("Isolation min / p05 / p50"),
                _mc_triplet(
                    result.isolation_min_db,
                    result.isolation_p05_db,
                    result.isolation_p50_db,
                ),
            ),
            (
                tr("Max insertion loss / p95"),
                _mc_pair(result.insertion_max_db, result.insertion_p95_db),
            ),
            (
                tr("Worst out-of-band / p95"),
                _mc_pair(result.out_of_band_max_db, result.out_of_band_p95_db),
            ),
            (
                tr("Failures isolation / IL / OOB"),
                (
                    f"{result.isolation_failures} / "
                    f"{result.insertion_failures} / "
                    f"{result.out_of_band_failures}"
                ),
            ),
            (tr("Isolation target"), _mc_value(result.isolation_target_db)),
            (tr("Max insertion target"), f"{result.insertion_target_db:.2f} dB"),
            (tr("Out-of-band target"), _mc_value(result.out_of_band_target_db)),
        ]
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(len(rows))
            for row, (label, value) in enumerate(rows):
                self._table.setItem(row, 0, QTableWidgetItem(label))
                self._table.setItem(row, 1, QTableWidgetItem(value))
        finally:
            self._table.setUpdatesEnabled(True)
        self._table.resizeRowsToContents()
        self._status.setText(result.summary())


class SystemCompareDialog(QDialog):
    """Compare 2-port VNA captures against simulated system paths."""

    def __init__(self, design: SystemDesign, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("System measurement compare"))
        self.setMinimumWidth(980)
        self._design = design
        self._paths = default_measurement_paths(design)
        self._files: dict[str, Path] = {}
        self._table = QTableWidget(0, 7)
        self._table.setHorizontalHeaderLabels(
            [
                tr("Path"),
                tr("File"),
                tr("Points"),
                tr("S21 RMS"),
                tr("S21 max"),
                tr("S11 RMS"),
                tr("S11 max"),
            ]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._note = QLabel(
            tr(
                "Each file is a 2-port VNA capture from the first to the second "
                "port; terminate every other system port in 50 Ω. This is not a "
                "true N-port VNA measurement."
            )
        )
        self._note.setWordWrap(True)
        self._status = QLabel("")
        self._status.setWordWrap(True)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        browse_button = buttons.addButton(
            tr("Browse…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        compare_button = buttons.addButton(
            tr("Compare"), QDialogButtonBox.ButtonRole.ActionRole
        )
        browse_button.clicked.connect(self._browse)
        compare_button.clicked.connect(self._compare)
        form = QFormLayout(self)
        form.addRow(self._table)
        form.addRow(self._note)
        form.addRow(self._status)
        form.addRow(buttons)
        self._refresh()

    def _refresh(self) -> None:
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(len(self._paths))
            for row, path in enumerate(self._paths):
                self._table.setItem(row, 0, QTableWidgetItem(path.label))
                self._table.setItem(
                    row,
                    1,
                    QTableWidgetItem(str(self._files.get(path.label, ""))),
                )
                for column in range(2, 7):
                    self._table.setItem(row, column, QTableWidgetItem(""))
        finally:
            self._table.setUpdatesEnabled(True)
        self._table.resizeRowsToContents()

    def _browse(self) -> None:
        row = self._table.currentRow()
        if not 0 <= row < len(self._paths):
            self._status.setText(tr("Select a path row first."))
            return
        path = self._paths[row]
        filename, _selected = QFileDialog.getOpenFileName(
            self,
            tr("Open measured .s2p"),
            "",
            "Touchstone 2-port (*.s2p *.S2P);;All files (*)",
        )
        if not filename:
            return
        self._files[path.label] = Path(filename)
        self._refresh()
        self._table.selectRow(row)

    def _compare(self) -> None:
        measurements = {}
        try:
            for label, filename in self._files.items():
                data = read_touchstone(filename)
                if data.n_ports != 2:
                    raise SystemCompareError(
                        tr(
                            "{path}: expected 2 ports, got {ports}",
                            path=label,
                            ports=data.n_ports,
                        )
                    )
                measurements[label] = data.to_analysis_result()
            results = compare_system_paths(self._design, measurements)
        except (SystemCompareError, TouchstoneError, OSError, ValueError) as exc:
            self._status.setText(str(exc))
            return
        by_label = {result.path.label: result for result in results}
        for row, path in enumerate(self._paths):
            result = by_label.get(path.label)
            if result is None:
                continue
            comparison = result.compare
            values = (
                str(comparison.n_points),
                f"{comparison.s21_db_rms_error:.3f} dB",
                f"{comparison.s21_db_max_error:.3f} dB",
                f"{comparison.s11_db_rms_error:.3f} dB",
                f"{comparison.s11_db_max_error:.3f} dB",
            )
            for column, value in enumerate(values, start=2):
                self._table.setItem(row, column, QTableWidgetItem(value))
        self._status.setText(tr("Compared {count} path(s).", count=len(results)))


class SystemSensitivityDialog(QDialog):
    """Deterministic ±delta sensitivity table for a system design."""

    def __init__(self, design: SystemDesign, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("System sensitivity"))
        self.setMinimumWidth(820)
        self._design = design
        self._delta = QDoubleSpinBox()
        self._delta.setRange(0.1, 50.0)
        self._delta.setDecimals(1)
        self._delta.setValue(5.0)
        self._delta.setSuffix(" %")
        self._table = QTableWidget(0, 7)
        self._table.setHorizontalHeaderLabels(
            [
                tr("Branch"),
                tr("Ref"),
                tr("Type"),
                tr("Impact (dB)"),
                tr("Isolation Δ (dB)"),
                tr("IL Δ (dB)"),
                tr("OOB Δ (dB)"),
            ]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._note = QLabel(
            tr(
                "Deterministic ±delta per component; not a Monte Carlo/yield "
                "analysis. Metrics are recomputed on the current design."
            )
        )
        self._note.setWordWrap(True)
        self._status = QLabel("")
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        run_button = buttons.addButton(
            tr("Run"), QDialogButtonBox.ButtonRole.ActionRole
        )
        run_button.clicked.connect(self.run)
        form = QFormLayout(self)
        form.addRow(tr("Delta (%)"), self._delta)
        form.addRow(self._table)
        form.addRow(self._note)
        form.addRow(self._status)
        form.addRow(buttons)
        self.run()

    def run(self) -> None:
        try:
            report = analyze_system_sensitivity(self._design, self._delta.value())
        except (SystemSensitivityError, ValueError) as exc:
            self._status.setText(str(exc))
            return
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(len(report.rows))
            for row, item in enumerate(report.rows):
                values = (
                    item.branch,
                    item.ref,
                    item.kind,
                    f"{item.score_db:.3f}",
                    _delta_text(item.isolation_delta_db),
                    _delta_text(item.insertion_delta_db),
                    _delta_text(item.out_of_band_delta_db),
                )
                for column, value in enumerate(values):
                    self._table.setItem(row, column, QTableWidgetItem(value))
        finally:
            self._table.setUpdatesEnabled(True)
        self._table.resizeRowsToContents()
        self._status.setText(report.summary())


class SystemParasiticsDialog(QDialog):
    """Configure simple finite-Q / parasitic assumptions for system branches."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("System parasitics"))
        self._q = QLineEdit()
        self._q.setPlaceholderText(tr("blank = ideal"))
        self._dcr = EngineeringLineEdit()
        self._dcr.setText("0")
        self._cp = EngineeringLineEdit()
        self._cp.setText("0")
        self._srf = EngineeringLineEdit()
        self._srf.setPlaceholderText(tr("blank = none"))
        self._esr = EngineeringLineEdit()
        self._esr.setText("0")
        self._esl = EngineeringLineEdit()
        self._esl.setText("0")
        note = QLabel(
            tr(
                "Q uses each branch center/cutoff as its reference frequency. "
                "The model is first-order; verify with measurements."
            )
        )
        note.setWordWrap(True)
        form = QFormLayout(self)
        form.addRow(tr("Inductor Q"), self._q)
        form.addRow(tr("Inductor DCR (Ohm)"), self._dcr)
        form.addRow(tr("Inductor Cp (F)"), self._cp)
        form.addRow(tr("Inductor SRF (Hz)"), self._srf)
        form.addRow(tr("Capacitor ESR (Ohm)"), self._esr)
        form.addRow(tr("Capacitor ESL (H)"), self._esl)
        form.addRow(note)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def config(self) -> SystemParasiticsConfig:
        q_text = self._q.text().strip()
        srf_text = self._srf.text().strip()
        return SystemParasiticsConfig(
            inductor_q=float(q_text) if q_text else None,
            inductor_dcr_ohm=parse_si(self._dcr.text()),
            inductor_parallel_capacitance_f=parse_si(self._cp.text()),
            inductor_srf_hz=parse_si(srf_text) if srf_text else None,
            capacitor_esr_ohm=parse_si(self._esr.text()),
            capacitor_esl_h=parse_si(self._esl.text()),
        )

    def accept(self) -> None:
        try:
            self.config()
        except ValueError as exc:
            QMessageBox.warning(self, tr("System parasitics"), str(exc))
            return
        super().accept()

    @classmethod
    def ask(cls, parent: QWidget | None = None) -> SystemParasiticsConfig | None:
        dialog = cls(parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.config()
        return None
