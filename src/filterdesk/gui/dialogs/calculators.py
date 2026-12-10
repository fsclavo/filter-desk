"""Calculators dialogs."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from filterdesk.analysis.sensitivity import SensitivityReport
from filterdesk.components_std import (
    COAX_CABLES,
    AttenuatorDesign,
    AttenuatorError,
    AttenuatorKind,
    CoaxCable,
    CoaxStubDesign,
    CoaxStubError,
    CoaxStubKind,
    CoaxStubResponse,
    ESeries,
    MatchingDesign,
    MatchingError,
    MatchingTopology,
    SnapStrategy,
    coax_stub_response,
    design_attenuator,
    design_coax_stub,
    design_matching,
    design_microstrip,
    inductor_resistance_ohm_from_q,
    list_substrates,
)
from filterdesk.components_std.microstrip import (
    MicrostripError,
    MicrostripLine,
    Substrate,
)
from filterdesk.domain.circuit import (
    MicrostripLineElement,
    MicrostripStubElement,
)
from filterdesk.domain.enums import ApproximationFamily, FilterResponse
from filterdesk.domain.specs import FilterSpec
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.gui.dialogs.common import (
    ConfidenceBadge,
    EngineeringLineEdit,
)
from filterdesk.gui.i18n import tr
from filterdesk.gui.plot_axes import freq_plot
from filterdesk.gui.workers import (
    DistributedDesignSignals,
    start_distributed_design,
)
from filterdesk.io.coax_export import coax_notch_csv
from filterdesk.montecarlo import MonteCarloConfig, ToleranceDistribution
from filterdesk.optimization import OptimizationConfig, OptimizeMethod
from filterdesk.services.bands import (
    ALL_PRESETS,
    REJECTION_PRESETS,
    Band,
    BandKind,
    band_preset_spec,
)
from filterdesk.services.design_sweep import DesignSweepRow, SweepAxis
from filterdesk.services.hf_band import (
    BandFilterDesign,
    BandFilterDesignError,
    BandFilterRequest,
    design_band_filter,
)
from filterdesk.synthesis.distributed import (
    DistributedDesign,
    DistributedSynthesisError,
    design_distributed_highpass,
    design_distributed_lowpass,
)

_STRATEGY_LABELS: dict[SnapStrategy, str] = {
    SnapStrategy.INDEPENDENT: "Independent (all L and C)",
    SnapStrategy.L_ONLY: "L only",
    SnapStrategy.C_ONLY: "C only",
    SnapStrategy.PRESERVE_LC_RESONANCES: "Preserve LC resonances",
}


class SnapDialog(QDialog):
    """Choose an E-series and a snap strategy."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        series: ESeries | str = ESeries.E24,
        strategy: SnapStrategy | str = SnapStrategy.INDEPENDENT,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Snap to E-series"))
        self._series = QComboBox()
        for es in ESeries:
            self._series.addItem(es.value, es)
        self._series.setCurrentIndex(list(ESeries).index(ESeries(series)))
        self._strategy = QComboBox()
        for st in SnapStrategy:
            self._strategy.addItem(tr(_STRATEGY_LABELS[st]), st)
        self._strategy.setCurrentIndex(list(SnapStrategy).index(SnapStrategy(strategy)))
        form = QFormLayout(self)
        form.addRow(tr("Series"), self._series)
        form.addRow(tr("Strategy"), self._strategy)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    @property
    def series(self) -> ESeries:
        return ESeries(self._series.currentData())

    @property
    def strategy(self) -> SnapStrategy:
        return SnapStrategy(self._strategy.currentData())

    @classmethod
    def ask(
        cls,
        parent: QWidget | None = None,
        *,
        series: ESeries | str = ESeries.E24,
        strategy: SnapStrategy | str = SnapStrategy.INDEPENDENT,
    ) -> tuple[ESeries, SnapStrategy] | None:
        dialog = cls(parent, series=series, strategy=strategy)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.series, dialog.strategy
        return None


class NonIdealDialog(QDialog):
    """Enter finite-Q / ESR / parasitic values for the whole circuit."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Apply parasitics / finite Q"))
        self._ind_q = EngineeringLineEdit()
        self._ind_q.setPlaceholderText(tr("e.g. 100 (blank = ideal)"))
        self._q_freq = EngineeringLineEdit()
        self._q_freq.setPlaceholderText(tr("e.g. 100M (required for Q)"))
        self._ind_dcr = EngineeringLineEdit()
        self._ind_dcr.setPlaceholderText(tr("e.g. 0.5 (ohm, optional)"))
        self._ind_cpar = EngineeringLineEdit()
        self._ind_cpar.setPlaceholderText(tr("e.g. 0.2p (F, optional)"))
        self._cap_esr = EngineeringLineEdit()
        self._cap_esr.setPlaceholderText(tr("e.g. 0.05 (ohm, optional)"))
        self._cap_esl = EngineeringLineEdit()
        self._cap_esl.setPlaceholderText(tr("e.g. 0.5n (H, optional)"))
        form = QFormLayout(self)
        form.addRow(tr("Inductor Q"), self._ind_q)
        form.addRow(tr("Q reference freq"), self._q_freq)
        form.addRow(tr("Inductor DCR"), self._ind_dcr)
        form.addRow(tr("Inductor Cpar"), self._ind_cpar)
        form.addRow(tr("Capacitor ESR"), self._cap_esr)
        form.addRow(tr("Capacitor ESL"), self._cap_esl)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def kwargs(self) -> dict[str, float]:
        kwargs: dict[str, float] = {}
        q_text = self._ind_q.text().strip()
        if q_text:
            kwargs["inductor_q"] = float(q_text)
            freq_text = self._q_freq.text().strip()
            if not freq_text:
                raise ValueError(tr("Q reference frequency is required when Q is set"))
            kwargs["q_frequency_hz"] = parse_si(freq_text)
        for key, field in (
            ("inductor_dcr_ohm", self._ind_dcr),
            ("inductor_parallel_capacitance_f", self._ind_cpar),
            ("capacitor_esr_ohm", self._cap_esr),
            ("capacitor_esl_h", self._cap_esl),
        ):
            text = field.text().strip()
            if text:
                kwargs[key] = parse_si(text)
        return kwargs

    @classmethod
    def ask(cls, parent: QWidget | None = None) -> dict[str, float] | None:
        dialog = cls(parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.kwargs()
        return None


class ParasiticDialog(QDialog):
    """Edit the parasitics of a single inductor or capacitor arm."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        kind: str,
        value: float = 0.0,
        series_resistance_ohm: float = 0.0,
        parallel_capacitance_f: float = 0.0,
        esr_ohm: float = 0.0,
        esl_h: float = 0.0,
    ) -> None:
        super().__init__(parent)
        self._kind = kind
        self._value = value
        form = QFormLayout(self)
        if kind == "inductor":
            self.setWindowTitle(tr("Inductor parasitics"))
            self._r = EngineeringLineEdit()
            self._r.setText(format_engineering(series_resistance_ohm, "Ohm", digits=6))
            self._cp = EngineeringLineEdit()
            self._cp.setText(format_engineering(parallel_capacitance_f, "F", digits=6))
            self._q = EngineeringLineEdit()
            self._q.setPlaceholderText(tr("optional; overrides DCR"))
            self._q_freq = EngineeringLineEdit()
            self._q_freq.setPlaceholderText(tr("e.g. 100M"))
            form.addRow(tr("Series R (DCR)"), self._r)
            form.addRow(tr("Parallel C (Cp)"), self._cp)
            form.addRow(tr("Q"), self._q)
            form.addRow(tr("Q reference freq"), self._q_freq)
        else:
            self.setWindowTitle(tr("Capacitor parasitics"))
            self._esr = EngineeringLineEdit()
            self._esr.setText(format_engineering(esr_ohm, "Ohm", digits=6))
            self._esl = EngineeringLineEdit()
            self._esl.setText(format_engineering(esl_h, "H", digits=6))
            form.addRow(tr("ESR"), self._esr)
            form.addRow(tr("ESL"), self._esl)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def kwargs(self) -> dict[str, float]:
        if self._kind == "inductor":
            kwargs = {
                "parallel_capacitance_f": parse_si(self._cp.text().strip() or "0"),
            }
            q_text = self._q.text().strip()
            if q_text:
                freq_text = self._q_freq.text().strip()
                if not freq_text:
                    raise ValueError(
                        tr("Q reference frequency is required when Q is set")
                    )
                kwargs["series_resistance_ohm"] = inductor_resistance_ohm_from_q(
                    self._value, float(q_text), parse_si(freq_text)
                )
            else:
                kwargs["series_resistance_ohm"] = parse_si(
                    self._r.text().strip() or "0"
                )
            return kwargs
        return {
            "esr_ohm": parse_si(self._esr.text().strip() or "0"),
            "esl_h": parse_si(self._esl.text().strip() or "0"),
        }

    @classmethod
    def ask(
        cls, parent: QWidget | None = None, **kwargs: object
    ) -> dict[str, float] | None:
        dialog = cls(parent, **kwargs)  # type: ignore[arg-type]
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.kwargs()
        return None


class MonteCarloDialog(QDialog):
    """Configure a Monte-Carlo tolerance run."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial: MonteCarloConfig | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Monte-Carlo tolerances"))
        base = initial or MonteCarloConfig()
        self._trials = QSpinBox()
        self._trials.setRange(1, 100_000)
        self._trials.setValue(base.n_trials)
        self._tol = EngineeringLineEdit()
        self._tol.setText(f"{base.tolerance_pct:g}")
        self._dist = QComboBox()
        for dist in ToleranceDistribution:
            self._dist.addItem(dist.value, dist)
        self._dist.setCurrentIndex(list(ToleranceDistribution).index(base.distribution))
        self._seed = QLineEdit()
        self._seed.setPlaceholderText(tr("optional integer"))
        if base.seed is not None:
            self._seed.setText(str(base.seed))
        form = QFormLayout(self)
        form.addRow(tr("Trials"), self._trials)
        form.addRow(tr("Tolerance ± (%)"), self._tol)
        form.addRow(tr("Distribution"), self._dist)
        form.addRow(tr("Seed"), self._seed)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def to_config(self) -> MonteCarloConfig:
        seed_text = self._seed.text().strip()
        return MonteCarloConfig(
            n_trials=int(self._trials.value()),
            tolerance_pct=parse_si(self._tol.text().strip() or "0"),
            distribution=ToleranceDistribution(self._dist.currentData()),
            seed=int(seed_text) if seed_text else None,
        )

    @classmethod
    def ask(
        cls,
        parent: QWidget | None = None,
        *,
        initial: MonteCarloConfig | None = None,
    ) -> MonteCarloConfig | None:
        dialog = cls(parent, initial=initial)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.to_config()
        return None


class OptimizeDialog(QDialog):
    """Configure a component-value optimization run."""

    _METHOD_LABELS: dict[OptimizeMethod, str] = {
        OptimizeMethod.LEAST_SQUARES: "Least squares (limit residuals)",
        OptimizeMethod.NELDER_MEAD: "Nelder–Mead (bounded)",
        OptimizeMethod.DIFFERENTIAL_EVOLUTION: "Differential evolution (global)",
        OptimizeMethod.DUAL_ANNEALING: "Dual annealing (global)",
    }

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        initial: OptimizationConfig | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Optimize to limits"))
        base = initial or OptimizationConfig()
        self._method = QComboBox()
        for method in OptimizeMethod:
            self._method.addItem(tr(self._METHOD_LABELS[method]), method)
        self._method.setCurrentIndex(list(OptimizeMethod).index(base.method))
        self._bound = EngineeringLineEdit()
        self._bound.setText(f"{base.bound_pct:g}")
        self._bound.setPlaceholderText(tr("e.g. 0.2 = ±20%"))
        self._max_iter = QSpinBox()
        self._max_iter.setRange(1, 100_000)
        self._max_iter.setValue(base.max_iter)
        self._seed = QLineEdit()
        self._seed.setPlaceholderText(tr("optional integer (global methods)"))
        if base.seed is not None:
            self._seed.setText(str(base.seed))
        form = QFormLayout(self)
        form.addRow(tr("Method"), self._method)
        form.addRow(tr("Bound (± fraction)"), self._bound)
        form.addRow(tr("Max iterations"), self._max_iter)
        form.addRow(tr("Seed"), self._seed)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def to_config(self) -> OptimizationConfig:
        seed_text = self._seed.text().strip()
        return OptimizationConfig(
            method=OptimizeMethod(self._method.currentData()),
            bound_pct=float(self._bound.text().strip() or "0.2"),
            max_iter=int(self._max_iter.value()),
            seed=int(seed_text) if seed_text else None,
        )

    @classmethod
    def ask(
        cls,
        parent: QWidget | None = None,
        *,
        initial: OptimizationConfig | None = None,
    ) -> OptimizationConfig | None:
        dialog = cls(parent, initial=initial)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.to_config()
        return None


class SensitivityDialog(QDialog):
    """Show ranked component sensitivities and optionally tune the selection."""

    def __init__(
        self, report: SensitivityReport, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Component sensitivity"))
        self._rows = report.rows
        self._action: tuple[str, int] | None = None

        self._table = QTableWidget(len(self._rows), 6, self)
        self._table.setHorizontalHeaderLabels(
            [
                tr("Ref"),
                tr("Value"),
                tr("d|S21| dB/%"),
                tr("RMS dB/%"),
                tr("Worst f"),
                tr("Suggestion"),
            ]
        )
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        for index, row in enumerate(self._rows):
            value = (
                format_engineering(row.value, row.unit, digits=6)
                if row.unit
                else f"{row.value:.6g}"
            )
            worst = format_engineering(row.worst_frequency_hz, "Hz", digits=6)
            suggestion = (
                tr("increase")
                if row.direction > 0
                else tr("decrease")
                if row.direction < 0
                else "—"
            )
            cells = [
                row.ref,
                value,
                f"{row.max_abs_db_per_pct:.4f}",
                f"{row.rms_db_per_pct:.4f}",
                worst,
                suggestion,
            ]
            for column, text in enumerate(cells):
                self._table.setItem(index, column, QTableWidgetItem(text))
        if self._rows:
            self._table.selectRow(0)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        tune = buttons.addButton(
            "Tune selected", QDialogButtonBox.ButtonRole.ActionRole
        )
        tune.clicked.connect(self._on_tune)
        buttons.rejected.connect(self.reject)

        note = QLabel(
            tr(
                "{count} components · step {step:g}% · backend {backend}. "
                "A tuning suggestion requires limits/objectives.",
                count=len(self._rows),
                step=report.relative_step_pct,
                backend=report.backend,
            )
        )
        note.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(self._table)
        layout.addWidget(note)
        layout.addWidget(buttons)

    def _on_tune(self) -> None:
        index = self._table.currentRow()
        if 0 <= index < len(self._rows):
            row = self._rows[index]
            self._action = (row.ref, row.direction if row.direction else 1)
            self.accept()

    def take_action(self) -> tuple[str, int] | None:
        """Element ref + direction to nudge, when the user chose to tune."""
        return self._action


class AttenuatorDialog(QDialog):
    """Symmetric T/Pi resistive attenuator designer (live values)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Attenuator pad"))
        self._db = EngineeringLineEdit()
        self._db.setText("6")
        self._z0 = EngineeringLineEdit()
        self._z0.setText("50")
        self._kind = QComboBox()
        for _kind, label in (
            (AttenuatorKind.TEE, tr("T pad")),
            (AttenuatorKind.PI, tr("Pi pad")),
        ):
            self._kind.addItem(label)
        self._series = QLabel("—")
        self._shunt = QLabel("—")
        form = QFormLayout(self)
        form.addRow(tr("Attenuation (dB)"), self._db)
        form.addRow(tr("System Z0 (Ohm)"), self._z0)
        form.addRow(tr("Topology"), self._kind)
        form.addRow(tr("Series R"), self._series)
        form.addRow(tr("Shunt R"), self._shunt)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self._db.editingFinished.connect(self._recompute)
        self._z0.editingFinished.connect(self._recompute)
        self._kind.currentIndexChanged.connect(self._recompute)
        self._recompute()

    def _kind_value(self) -> AttenuatorKind:
        return (AttenuatorKind.TEE, AttenuatorKind.PI)[self._kind.currentIndex()]

    def _design(self) -> AttenuatorDesign:
        return design_attenuator(
            float(self._db.text().strip() or "0"),
            parse_si(self._z0.text().strip() or "50"),
            self._kind_value(),
        )

    def _recompute(self) -> None:
        try:
            design = self._design()
        except (AttenuatorError, ValueError):
            self._series.setText("—")
            self._shunt.setText("—")
            return
        self._series.setText(format_engineering(design.r_series_ohm, "Ohm", digits=4))
        self._shunt.setText(format_engineering(design.r_shunt_ohm, "Ohm", digits=4))

    @classmethod
    def ask(cls, parent: QWidget | None = None) -> AttenuatorDesign | None:
        dialog = cls(parent)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        try:
            return dialog._design()
        except (AttenuatorError, ValueError):
            return None


class MatchingDialog(QDialog):
    """Design an L/Pi/T matching network to a complex load (live values)."""

    _TOPOS: tuple[tuple[MatchingTopology, str], ...] = (
        (MatchingTopology.L, tr("L (2 elements)")),
        (MatchingTopology.PI, tr("Pi (3 elements)")),
        (MatchingTopology.T, tr("T (3 elements)")),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Matching network"))
        self._z0 = EngineeringLineEdit()
        self._z0.setText("50")
        self._rl = EngineeringLineEdit()
        self._rl.setText("25")
        self._xl = EngineeringLineEdit()
        self._xl.setText("0")
        self._f = EngineeringLineEdit()
        self._f.setText("7.1M")
        self._topo = QComboBox()
        for _t, label in self._TOPOS:
            self._topo.addItem(label)
        self._q = EngineeringLineEdit()
        self._q.setPlaceholderText(tr("auto (Pi/T only)"))
        self._model = QCheckBox(tr("Model the load (series X) at the output"))
        self._where = QComboBox()
        self._where.addItem(tr("Input"))
        self._where.addItem(tr("Output"))
        self._summary = QLabel("—")
        self._summary.setWordWrap(True)

        form = QFormLayout(self)
        form.addRow(tr("Source Z0 (Ohm)"), self._z0)
        form.addRow(tr("Load R (Ohm)"), self._rl)
        form.addRow(tr("Load X (Ohm, +ind/-cap)"), self._xl)
        form.addRow(tr("Frequency"), self._f)
        form.addRow(tr("Topology"), self._topo)
        form.addRow(tr("Loaded Q"), self._q)
        form.addRow(tr("Insert at"), self._where)
        form.addRow(self._model)
        form.addRow(tr("Elements"), self._summary)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

        for field in (self._z0, self._rl, self._xl, self._f, self._q):
            field.editingFinished.connect(self._recompute)
        self._topo.currentIndexChanged.connect(self._recompute)
        self._recompute()

    def _topology(self) -> MatchingTopology:
        return self._TOPOS[self._topo.currentIndex()][0]

    def _design(self) -> MatchingDesign:
        q_text = self._q.text().strip()
        return design_matching(
            parse_si(self._z0.text().strip() or "50"),
            parse_si(self._rl.text().strip() or "1"),
            parse_si(self._xl.text().strip() or "0"),
            parse_si(self._f.text().strip() or "1M"),
            self._topology(),
            float(q_text) if q_text else None,
        )

    def _recompute(self) -> None:
        try:
            design = self._design()
        except (MatchingError, ValueError) as exc:
            self._summary.setText(f"— ({exc})")
            return
        parts = []
        for el in design.elements:
            unit = "H" if el.kind == "L" else "F"
            value_text = format_engineering(el.value, unit, digits=4)
            parts.append(f"{el.role.value} {el.kind}={value_text}")
        self._summary.setText(
            "  ".join(parts) + f"   (Zin={design.input_impedance_ohm.real:.4g}"
            f"{design.input_impedance_ohm.imag:+g}j)"
        )

    def result_tuple(self) -> tuple[MatchingDesign, bool, bool]:
        return (
            self._design(),
            self._model.isChecked(),
            self._where.currentIndex() == 0,
        )

    @classmethod
    def ask(
        cls, parent: QWidget | None = None
    ) -> tuple[MatchingDesign, bool, bool] | None:
        dialog = cls(parent)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        try:
            return dialog.result_tuple()
        except (MatchingError, ValueError):
            return None


class DesignSweepDialog(QDialog):
    """Configure a design parameter sweep."""

    _AXIS_LABELS: dict[SweepAxis, str] = {
        SweepAxis.ORDER: "Order",
        SweepAxis.FAMILY: "Family",
        SweepAxis.CUTOFF: "Cutoff (Hz)",
        SweepAxis.CENTER: "Center (Hz)",
        SweepAxis.BANDWIDTH: "Bandwidth (Hz)",
        SweepAxis.RIPPLE: "Passband ripple (dB)",
        SweepAxis.STOPBAND_ATT: "Stopband attenuation (dB)",
        SweepAxis.M_FACTOR: "m parameter",
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Parameter sweep"))
        self._axis = QComboBox()
        for axis in SweepAxis:
            self._axis.addItem(tr(self._AXIS_LABELS.get(axis, axis.value)), axis.value)
        self._values = QLineEdit()
        self._values.setPlaceholderText(tr("e.g. 3,5,7,9"))
        self._points = QSpinBox()
        self._points.setRange(64, 8192)
        self._points.setValue(512)
        form = QFormLayout(self)
        form.addRow(tr("Axis"), self._axis)
        form.addRow(tr("Values"), self._values)
        form.addRow(tr("Points"), self._points)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def selection(self) -> tuple[SweepAxis, str, int]:
        axis = SweepAxis(str(self._axis.currentData()))
        return axis, self._values.text().strip(), int(self._points.value())

    @classmethod
    def ask(cls, parent: QWidget | None = None) -> tuple[SweepAxis, str, int] | None:
        dialog = cls(parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.selection()
        return None


class DesignSweepResultDialog(QDialog):
    """Show sweep rows and let the user load one into the design."""

    def __init__(
        self, rows: list[DesignSweepRow], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Design sweep"))
        self._rows = tuple(rows)
        self._spec: FilterSpec | None = None

        headers = [
            tr("Value"),
            "OK",
            "N",
            tr("Ripple dB"),
            tr("Stop dB"),
            tr("RL dB"),
            tr("GD ps"),
            tr("Note / error"),
        ]
        self._table = QTableWidget(len(self._rows), len(headers), self)
        self._table.setHorizontalHeaderLabels(headers)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.verticalHeader().setVisible(False)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )
        first_ok = -1
        for index, row in enumerate(self._rows):
            metrics = row.metrics
            if row.ok and first_ok < 0:
                first_ok = index
            cells = [
                str(row.value),
                tr("yes") if row.ok else tr("no"),
                str(row.n_components) if row.ok else "",
                (
                    ""
                    if metrics is None or metrics.passband_ripple_db is None
                    else f"{metrics.passband_ripple_db:.3f}"
                ),
                (
                    ""
                    if metrics is None or metrics.stopband_attenuation_db is None
                    else f"{metrics.stopband_attenuation_db:.1f}"
                ),
                (
                    ""
                    if metrics is None or metrics.min_return_loss_db is None
                    else f"{metrics.min_return_loss_db:.1f}"
                ),
                (
                    ""
                    if metrics is None or metrics.group_delay_ripple_s is None
                    else f"{metrics.group_delay_ripple_s * 1e12:.1f}"
                ),
                row.note or row.error or "",
            ]
            for column, text in enumerate(cells):
                self._table.setItem(index, column, QTableWidgetItem(text))
        if first_ok >= 0:
            self._table.selectRow(first_ok)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        apply = buttons.addButton(
            tr("Apply selected"), QDialogButtonBox.ButtonRole.ActionRole
        )
        apply.clicked.connect(self._on_apply)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(self._table)
        layout.addWidget(buttons)

    def _on_apply(self) -> None:
        index = self._table.currentRow()
        if 0 <= index < len(self._rows):
            row = self._rows[index]
            if row.ok and row.spec is not None:
                self._spec = row.spec
                self.accept()

    def take_spec(self) -> FilterSpec | None:
        """Specification of the applied row, if the user chose one."""
        return self._spec


class MicrostripDialog(QDialog):
    """Microstrip line calculator (Hammerstad-Jensen, first-order losses)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Microstrip line")
        self._substrates = list_substrates()
        self._line_value: MicrostripLine | None = None

        self._substrate = QComboBox()
        for substrate in self._substrates:
            self._substrate.addItem(
                f"{substrate.name} - er {substrate.er:g}, "
                f"h {substrate.h_mm:g} mm, tanD {substrate.tan_delta:g}"
            )
        self._z0 = EngineeringLineEdit()
        self._z0.setText("50")
        self._frequency = EngineeringLineEdit()
        self._frequency.setText("1G")
        self._length = EngineeringLineEdit()
        self._length.setText("0")

        self._width = QLabel("-")
        self._eeff = QLabel("-")
        self._lambda = QLabel("-")
        self._loss = QLabel("-")
        self._length_result = QLabel("-")
        self._confidence = ConfidenceBadge("microstrip")

        form = QFormLayout(self)
        form.addRow("Confidence", self._confidence)
        form.addRow("Substrate", self._substrate)
        form.addRow("Z0 (Ohm)", self._z0)
        form.addRow("Frequency", self._frequency)
        form.addRow("Length (m, optional)", self._length)
        form.addRow("Width", self._width)
        form.addRow("Effective er", self._eeff)
        form.addRow("Wavelength", self._lambda)
        form.addRow("Loss", self._loss)
        form.addRow("Length result", self._length_result)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        form.addRow(buttons)

        self._substrate.currentIndexChanged.connect(self._recompute)
        for field in (self._z0, self._frequency, self._length):
            field.editingFinished.connect(self._recompute)
        self._recompute()

    def selected_substrate(self) -> Substrate:
        return self._substrates[self._substrate.currentIndex()]

    def current_line(self) -> MicrostripLine | None:
        return self._line_value

    def _recompute(self) -> None:
        try:
            line = design_microstrip(
                parse_si(self._z0.text().strip() or "0"),
                self.selected_substrate(),
                parse_si(self._frequency.text().strip() or "0"),
                length_m=parse_si(self._length.text().strip() or "0"),
            )
        except (MicrostripError, ValueError):
            self._line_value = None
            for label in (
                self._width,
                self._eeff,
                self._lambda,
                self._loss,
                self._length_result,
            ):
                label.setText("-")
            return
        self._line_value = line
        self._width.setText(f"{line.width_mm:.3f} mm")
        self._eeff.setText(f"{line.eeff:.4f}")
        self._lambda.setText(
            f"{line.wavelength_m * 1000.0:.2f} mm "
            f"(lambda/4 {line.quarter_wave_m * 1000.0:.2f} mm)"
        )
        self._loss.setText(
            f"{line.loss_db_per_m:.3f} dB/m "
            f"(cond {line.conductor_loss_db_per_m:.3f}, "
            f"diel {line.dielectric_loss_db_per_m:.3f})"
        )
        if line.length_m:
            self._length_result.setText(
                f"{line.electrical_length_deg():.1f} deg, loss {line.loss_db():.4f} dB"
            )
        else:
            self._length_result.setText("-")


class CoaxStubDialog(QDialog):
    """Shunt coaxial stub notch calculator (lambda/4 open or lambda/2 short)."""

    _KINDS: tuple[tuple[CoaxStubKind, str], ...] = (
        (CoaxStubKind.OPEN_QUARTER, tr("Open λ/4")),
        (CoaxStubKind.SHORT_HALF, tr("Shorted λ/2")),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Coaxial stub notch"))
        self._design: CoaxStubDesign | None = None
        self._cables: tuple[CoaxCable | None, ...] = (None, *COAX_CABLES)
        self._cable = QComboBox()
        self._cable.addItem(tr("Custom"))
        for cable in COAX_CABLES:
            self._cable.addItem(cable.name)
        self._z0 = EngineeringLineEdit()
        self._z0.setText("50")
        self._frequency = EngineeringLineEdit()
        self._frequency.setText("146M")
        self._vf = EngineeringLineEdit()
        self._vf.setText("0.66")
        self._kind = QComboBox()
        for _kind, label in self._KINDS:
            self._kind.addItem(label)
        self._loss = EngineeringLineEdit()
        self._loss.setText("0")
        self._line_z0 = EngineeringLineEdit()
        self._line_z0.setText("50")
        self._length = QLabel("-")
        self._wavelength = QLabel("-")
        self._loss_result = QLabel("-")
        self._depth = QLabel("-")
        self._bandwidth = QLabel("-")
        self._loaded_q = QLabel("-")
        self._response: CoaxStubResponse | None = None
        self._plot = freq_plot(tr("Notch response"))
        self._plot.setLogMode(x=True, y=False)
        self._plot.setLabel("left", tr("Magnitude"), units="dB")
        self._plot.addLegend()
        self._plot.setMinimumHeight(260)
        self._curve_s21 = self._plot.plot(pen=pg.mkPen("#1f77b4", width=2), name="S21")
        self._curve_s11 = self._plot.plot(pen=pg.mkPen("#d62728", width=2), name="S11")
        self._export_status = QLabel("")
        self._note = QLabel(
            tr(
                "Shunt stub across the feedline. Ideal narrowband notch; "
                "verify connectors, cable loss and the real velocity factor."
            )
        )
        self._note.setWordWrap(True)
        form = QFormLayout(self)
        form.addRow(tr("Cable preset"), self._cable)
        form.addRow(tr("Cable Z0 (Ohm)"), self._z0)
        form.addRow(tr("Notch frequency"), self._frequency)
        form.addRow(tr("Velocity factor"), self._vf)
        form.addRow(tr("Stub type"), self._kind)
        form.addRow(tr("Cable loss (dB/m)"), self._loss)
        form.addRow(tr("Through-line Z0 (Ohm)"), self._line_z0)
        form.addRow(tr("Physical length"), self._length)
        form.addRow(tr("Guided wavelength"), self._wavelength)
        form.addRow(tr("Estimated loss"), self._loss_result)
        form.addRow(tr("Notch depth"), self._depth)
        form.addRow(tr("−3 dB bandwidth"), self._bandwidth)
        form.addRow(tr("Loaded Q"), self._loaded_q)
        form.addRow(self._note)
        form.addRow(self._plot)
        form.addRow(self._export_status)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        self._export_button = buttons.addButton(
            tr("Export coax CSV…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        self._export_button.setEnabled(False)
        self._export_button.clicked.connect(self._export_csv)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        form.addRow(buttons)
        for field in (self._z0, self._frequency, self._vf, self._loss, self._line_z0):
            field.editingFinished.connect(self._recompute)
        self._kind.currentIndexChanged.connect(self._recompute)
        self._cable.currentIndexChanged.connect(self._on_cable_changed)
        self._on_cable_changed()
        self._recompute()

    def current_design(self) -> CoaxStubDesign | None:
        return self._design

    def _export_csv(self) -> None:
        if self._design is None or self._response is None:
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export coax notch CSV"),
            "coax_notch.csv",
            "CSV (*.csv);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        try:
            Path(path).write_text(
                coax_notch_csv(self._design, self._response), encoding="utf-8"
            )
        except OSError as exc:
            QMessageBox.critical(self, tr("Export failed"), str(exc))
            return
        self._export_status.setText(tr("Wrote {path}", path=path))

    def _selected_cable(self) -> CoaxCable | None:
        return self._cables[self._cable.currentIndex()]

    def _on_cable_changed(self) -> None:
        cable = self._selected_cable()
        custom = cable is None
        for field in (self._z0, self._vf, self._loss):
            field.setEnabled(custom)
        if cable is not None:
            self._z0.setText(f"{cable.z0_ohm:g}")
            self._vf.setText(f"{cable.velocity_factor:g}")
        self._recompute()

    def _recompute(self) -> None:
        cable = self._selected_cable()
        try:
            frequency = parse_si(self._frequency.text().strip() or "0")
            if cable is not None:
                self._loss.setText(f"{cable.loss_db_per_m(frequency):.4g}")
            design = design_coax_stub(
                parse_si(self._z0.text().strip() or "0"),
                frequency,
                float(self._vf.text().strip() or "0"),
                kind=self._KINDS[self._kind.currentIndex()][0],
                loss_db_per_m=float(self._loss.text().strip() or "0"),
                cable=cable,
            )
            response = coax_stub_response(
                design,
                line_z0_ohm=parse_si(self._line_z0.text().strip() or "0"),
            )
        except (CoaxStubError, ValueError):
            self._design = None
            self._response = None
            empty = np.array([], dtype=float)
            self._curve_s21.setData(empty, empty)
            self._curve_s11.setData(empty, empty)
            self._export_button.setEnabled(False)
            for label in (
                self._length,
                self._wavelength,
                self._loss_result,
                self._depth,
                self._bandwidth,
                self._loaded_q,
            ):
                label.setText("-")
            return
        self._design = design
        self._response = response
        self._length.setText(f"{design.length_m * 1000.0:.2f} mm")
        self._wavelength.setText(f"{design.wavelength_m * 1000.0:.2f} mm")
        self._loss_result.setText(f"{design.loss_db:.4f} dB")
        self._depth.setText(
            "≥120 dB"
            if response.notch_depth_db >= 120.0
            else f"{response.notch_depth_db:.1f} dB"
        )
        self._bandwidth.setText(
            "-"
            if response.bandwidth_3db_hz is None
            else format_engineering(response.bandwidth_3db_hz, "Hz")
        )
        self._loaded_q.setText(
            "-" if response.loaded_q is None else f"{response.loaded_q:.2f}"
        )
        self._curve_s21.setData(response.frequency_hz, response.s21_db)
        self._curve_s11.setData(response.frequency_hz, response.s11_db)
        self._plot.autoRange()
        self._export_button.setEnabled(True)


class DistributedSynthesisDialog(QDialog):
    """Convert a low-pass or high-pass spec into a microstrip realization."""

    def __init__(self, spec: FilterSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Distributed microstrip realization"))
        self._spec = spec
        self._substrates = list_substrates()
        self._design: DistributedDesign | None = None
        self._busy = False
        self._signals: DistributedDesignSignals | None = None

        self._substrate = QComboBox()
        for substrate in self._substrates:
            self._substrate.addItem(
                f"{substrate.name} - er {substrate.er:g}, "
                f"h {substrate.h_mm:g} mm, tanD {substrate.tan_delta:g}"
            )
        self._angle = EngineeringLineEdit()
        self._angle.setText("30")
        self._z_min = EngineeringLineEdit()
        self._z_min.setText("10")
        self._z_max = EngineeringLineEdit()
        self._z_max.setText("250")
        self._realization = QComboBox()
        if spec.response == FilterResponse.LOW_PASS:
            self._realization.addItem(tr("Stepped impedance (microstrip)"), "lowpass")
            self._realization.setEnabled(False)
        elif spec.response == FilterResponse.HIGH_PASS:
            self._realization.addItem(tr("Series stubs (ideal TEM)"), "series")
            self._realization.addItem(
                tr("All-shunt microstrip (order 3 or 5)"), "shunt"
            )
            if spec.order not in (3, 5):
                self._realization.setToolTip(
                    tr(
                        "All-shunt microstrip supports order 3 (numerical "
                        "fit) or order 5 (exact optimum-distributed, "
                        "Chebyshev-I 0.1 dB); current order: {order}.",
                        order=spec.order,
                    )
                )
            elif spec.order == 5 and (
                spec.family != ApproximationFamily.CHEBYSHEV_TYPE_I
                or spec.passband_ripple_db is None
                or abs(float(spec.passband_ripple_db) - 0.1) > 1e-9
            ):
                self._realization.setToolTip(
                    tr(
                        "Order-5 all-shunt microstrip requires Chebyshev-I "
                        "with 0.1 dB ripple."
                    )
                )
            self._angle.setText("45")
            self._angle.setEnabled(False)
        self._confidence = ConfidenceBadge(
            "distributed_hp"
            if spec.response == FilterResponse.HIGH_PASS
            else "distributed"
        )
        self._preview = QLabel()
        self._preview.setWordWrap(True)
        self._preview.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._practicality = QLabel()
        self._practicality.setWordWrap(True)
        self._practicality.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        form = QFormLayout(self)
        form.addRow(tr("Confidence"), self._confidence)
        form.addRow(tr("Substrate"), self._substrate)
        form.addRow(tr("Realization"), self._realization)
        form.addRow(tr("Electrical length (deg)"), self._angle)
        form.addRow(tr("Minimum Z0 (Ohm)"), self._z_min)
        form.addRow(tr("Maximum Z0 (Ohm)"), self._z_max)
        form.addRow(tr("Practicality"), self._practicality)
        form.addRow(tr("Preview"), self._preview)

        self._compute_button = QPushButton(tr("Compute"))
        self._compute_button.clicked.connect(self._recompute)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.addButton(self._compute_button, QDialogButtonBox.ButtonRole.ActionRole)
        form.addRow(buttons)
        self._buttons = buttons

        self._substrate.currentIndexChanged.connect(self._schedule_recompute)
        for field in (self._angle, self._z_min, self._z_max):
            field.editingFinished.connect(self._schedule_recompute)
        self._realization.currentIndexChanged.connect(self._on_realization_changed)
        self._on_realization_changed()

    def selected_substrate(self) -> Substrate:
        return self._substrates[self._substrate.currentIndex()]

    def design(self) -> DistributedDesign | None:
        return self._design

    def accept(self) -> None:
        if self._design is None or self._busy:
            return
        super().accept()

    def reject(self) -> None:
        if self._busy:
            self._preview.setText(tr("Please wait for the fit to finish."))
            return
        super().reject()

    def _mode(self) -> str:
        return str(self._realization.currentData())

    def _shunt_issue(self) -> str | None:
        """Return why the all-shunt mode is unavailable, or ``None``."""
        if self._spec.response != FilterResponse.HIGH_PASS:
            return None
        if self._spec.order == 3:
            return None
        if self._spec.order == 5:
            ripple = self._spec.passband_ripple_db
            if (
                self._spec.family != ApproximationFamily.CHEBYSHEV_TYPE_I
                or ripple is None
                or abs(float(ripple) - 0.1) > 1e-9
            ):
                return tr(
                    "Order-5 all-shunt microstrip requires Chebyshev-I "
                    "with 0.1 dB ripple."
                )
            return None
        return tr(
            "All-shunt microstrip supports order 3 (numerical fit) or "
            "order 5 (exact optimum-distributed, Chebyshev-I 0.1 dB); "
            "current order: {order}.",
            order=self._spec.order,
        )

    def _shunt_ready_text(self) -> str:
        if self._spec.order == 5:
            return tr(
                "Press Compute to synthesize the exact optimum-distributed "
                "prototype (five stubs, order-9 commensurate response)."
            )
        return tr(
            "Press Compute to fit the all-shunt prototype. A wide "
            "Z0 range is recommended (e.g. 10–250 Ω)."
        )

    def _practicality_text(self, assessment: dict[str, object]) -> str:
        level = str(assessment.get("level", ""))
        level_text = {
            "ok": tr("Practical for home fabrication"),
            "caution": tr("Buildable with care"),
            "impractical": tr("Not practical for home fabrication"),
        }.get(level, level)
        length = float(str(assessment.get("board_length_mm", 0.0)))
        width = float(str(assessment.get("board_width_mm", 0.0)))
        vias = int(float(str(assessment.get("via_count", 0))))
        min_width = float(str(assessment.get("min_width_mm", 0.0)))
        return tr(
            "{level}: estimated board {length:.0f} × {width:.0f} mm, "
            "{vias} via(s), min trace {min_width:.2f} mm.",
            level=level_text,
            length=length,
            width=width,
            vias=vias,
            min_width=min_width,
        )

    def _on_realization_changed(self) -> None:
        if self._mode() == "shunt":
            issue = self._shunt_issue()
            if issue is not None:
                self._set_error(issue)
                self._compute_button.setEnabled(False)
                self._confidence.set_key("distributed_hp_shunt")
                return
            self._design = None
            self._practicality.clear()
            self._preview.setText(self._shunt_ready_text())
            self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            self._compute_button.setEnabled(True)
            self._confidence.set_key("distributed_hp_shunt")
            return
        self._compute_button.setEnabled(True)
        if self._spec.response == FilterResponse.HIGH_PASS:
            self._confidence.set_key("distributed_hp")
        else:
            self._confidence.set_key("distributed")
        self._recompute()

    def _schedule_recompute(self) -> None:
        if self._busy:
            return
        if self._mode() == "shunt":
            issue = self._shunt_issue()
            if issue is not None:
                self._set_error(issue)
                self._compute_button.setEnabled(False)
                return
            self._design = None
            self._practicality.clear()
            self._preview.setText(self._shunt_ready_text())
            self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
            self._compute_button.setEnabled(True)
            return
        self._compute_button.setEnabled(True)
        self._recompute()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._substrate.setEnabled(not busy)
        self._realization.setEnabled(
            not busy and self._spec.response == FilterResponse.HIGH_PASS
        )
        self._angle.setEnabled(
            not busy and self._spec.response == FilterResponse.LOW_PASS
        )
        self._z_min.setEnabled(not busy)
        self._z_max.setEnabled(not busy)
        self._compute_button.setEnabled(not busy)
        if busy:
            self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)

    def _apply_design(self, design: DistributedDesign) -> None:
        self._design = design
        rows = []
        for el in design.circuit.elements:
            if isinstance(el, MicrostripLineElement):
                rows.append(
                    f"{el.id}: Z0={el.z0_ohm:.4g} Ω, W={el.width_mm:.3g} mm, "
                    f"L={el.length_m * 1e3:.4g} mm, θ={el.angle_deg:.3g}°"
                )
            elif isinstance(el, MicrostripStubElement):
                rows.append(
                    f"{el.id}: {el.role.value} {el.stub_kind.value} stub, "
                    f"Z0={el.z0_ohm:.4g} Ω, W={el.width_mm:.3g} mm, "
                    f"L={el.length_m * 1e3:.4g} mm, θ={el.angle_deg:.3g}°"
                )
        if design.warnings:
            rows.append("")
            rows.extend(f"Warning: {warning}" for warning in design.warnings)
        self._preview.setText("\n".join(rows))
        assessment = design.meta.get("practicality")
        if isinstance(assessment, dict):
            self._practicality.setText(self._practicality_text(assessment))
        else:
            self._practicality.setText(tr("Not evaluated."))
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
        if design.meta.get("realization") in {
            "shunt_stub_microstrip",
            "optimum_distributed_highpass",
        }:
            self._confidence.set_key("distributed_hp_shunt")
        elif self._spec.response == FilterResponse.HIGH_PASS:
            self._confidence.set_key("distributed_hp")
        else:
            self._confidence.set_key("distributed")

    def _set_error(self, message: str) -> None:
        self._design = None
        self._practicality.clear()
        self._preview.setText(message)
        self._buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)

    def _recompute(self) -> None:
        if self._busy:
            return
        if self._mode() == "shunt":
            issue = self._shunt_issue()
            if issue is not None:
                self._set_error(issue)
                self._compute_button.setEnabled(False)
                return
        try:
            z_min = float(self._z_min.text().strip() or "0")
            z_max = float(self._z_max.text().strip() or "0")
            if self._spec.response == FilterResponse.LOW_PASS:
                design = design_distributed_lowpass(
                    self._spec,
                    self.selected_substrate(),
                    electrical_length_deg=float(self._angle.text().strip() or "0"),
                    z0_min_ohm=z_min,
                    z0_max_ohm=z_max,
                )
            elif self._spec.response == FilterResponse.HIGH_PASS:
                if self._mode() == "shunt":
                    self._design = None
                    self._practicality.clear()
                    self._set_busy(True)
                    self._preview.setText(
                        tr("Synthesizing all-shunt microstrip prototype…")
                    )
                    self._signals = start_distributed_design(
                        self._spec,
                        self.selected_substrate(),
                        "shunt",
                        0.0,
                        z_min,
                        z_max,
                        self._on_distributed_finished,
                        self._on_distributed_failed,
                        parent=self,
                    )
                    return
                design = design_distributed_highpass(
                    self._spec,
                    self.selected_substrate(),
                    z0_min_ohm=z_min,
                    z0_max_ohm=z_max,
                )
            else:
                raise DistributedSynthesisError(
                    "choose a low-pass or high-pass specification"
                )
        except (DistributedSynthesisError, ValueError) as exc:
            self._set_error(str(exc))
            return
        self._apply_design(design)

    def _on_distributed_finished(self, design: object) -> None:
        self._signals = None
        self._set_busy(False)
        if isinstance(design, DistributedDesign):
            self._apply_design(design)
        else:  # pragma: no cover - defensive
            self._set_error("distributed synthesis returned an invalid result")

    def _on_distributed_failed(self, message: str) -> None:
        self._signals = None
        self._set_busy(False)
        self._set_error(message)


class BandFilterWizardDialog(QDialog):
    """Quick or guided Chebyshev-I design for any amateur/broadcast band."""

    _KINDS: tuple[tuple[BandKind, str], ...] = (
        (BandKind.LPF, tr("Transmit LPF")),
        (BandKind.HPF, tr("High-pass")),
        (BandKind.BPF, tr("Band-pass")),
        (BandKind.BSF, tr("Band-stop (notch)")),
    )
    _MODES: tuple[str, ...] = (tr("Quick preset"), tr("Guided design"))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Band filter wizard"))
        self.setMinimumWidth(820)
        self._design_value: BandFilterDesign | None = None

        self._mode = QComboBox()
        for label in self._MODES:
            self._mode.addItem(label)
        self._band = QComboBox()
        for band in ALL_PRESETS:
            self._band.addItem(band.name)
        self._band.setCurrentIndex(
            next((i for i, b in enumerate(ALL_PRESETS) if b.name == "40 m"), 0)
        )
        self._kind = QComboBox()
        self._kind_choices = self._KINDS
        self._rejection_mode: bool | None = None
        self._last_amateur_kind = BandKind.LPF
        for _kind, label in self._KINDS:
            self._kind.addItem(label)

        self._quick_summary = QLabel("-")
        self._quick_summary.setWordWrap(True)
        quick = QWidget()
        quick_layout = QFormLayout(quick)
        quick_layout.addRow(self._quick_summary)

        self._z_in = EngineeringLineEdit()
        self._z_in.setText("50")
        self._z_out = EngineeringLineEdit()
        self._z_out.setText("50")
        self._ripple = EngineeringLineEdit()
        self._ripple.setText("0.1")
        self._max_il = EngineeringLineEdit()
        self._max_il.setText("0.5")
        self._min_stop = EngineeringLineEdit()
        self._min_stop.setText("30")
        self._pass_edge = EngineeringLineEdit()
        self._stop_edge = EngineeringLineEdit()
        self._guard = EngineeringLineEdit()
        self._guard.setText("50")
        self._max_order = QSpinBox()
        self._max_order.setRange(2, 12)
        self._max_order.setValue(12)
        self._snap = QCheckBox(tr("Snap after apply"))
        self._snap.setChecked(False)
        self._snap_series = QComboBox()
        for series in (ESeries.E24, ESeries.E48, ESeries.E96):
            self._snap_series.addItem(series.value)
        self._snap_series.setEnabled(False)

        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            [
                tr("Order"),
                tr("Passband"),
                tr("Stop low"),
                tr("Stop high"),
                tr("2f/3f"),
                tr("Status"),
            ]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._result = QLabel("-")
        self._result.setWordWrap(True)
        self._notes = QLabel("-")
        self._notes.setWordWrap(True)
        self._confidence = ConfidenceBadge("filter_synthesis")

        guided = QWidget()
        guided_layout = QFormLayout(guided)
        guided_layout.addRow(tr("Source Z (Ohm)"), self._z_in)
        guided_layout.addRow(tr("Load Z (Ohm)"), self._z_out)
        guided_layout.addRow(tr("Passband ripple (dB)"), self._ripple)
        guided_layout.addRow(tr("Max insertion loss (dB)"), self._max_il)
        guided_layout.addRow(tr("Min stopband attenuation (dB)"), self._min_stop)
        guided_layout.addRow(tr("Pass edge (Hz)"), self._pass_edge)
        guided_layout.addRow(tr("Stop edge (Hz)"), self._stop_edge)
        guided_layout.addRow(tr("Stopband guard (% of band span)"), self._guard)
        guided_layout.addRow(tr("Max order"), self._max_order)
        guided_layout.addRow(self._snap)
        guided_layout.addRow(tr("Series"), self._snap_series)
        guided_layout.addRow(tr("Candidates"), self._table)
        guided_layout.addRow(self._confidence)
        guided_layout.addRow(tr("Result"), self._result)
        guided_layout.addRow(tr("Notes"), self._notes)

        self._stack = QStackedWidget()
        self._stack.addWidget(quick)
        self._stack.addWidget(guided)

        form = QFormLayout(self)
        form.addRow(tr("Mode"), self._mode)
        form.addRow(tr("Band"), self._band)
        form.addRow(tr("Filter"), self._kind)
        form.addRow(self._stack)

        self._design_button = QPushButton(tr("Design"))
        self._apply_button = QPushButton(tr("Apply to project"))
        self._apply_button.setEnabled(False)
        buttons = QDialogButtonBox()
        buttons.addButton(self._design_button, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.addButton(self._apply_button, QDialogButtonBox.ButtonRole.AcceptRole)
        close = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self._design_button.clicked.connect(self._run_design)
        self._apply_button.clicked.connect(self.accept)
        close.clicked.connect(self.reject)
        form.addRow(buttons)

        self._band.currentIndexChanged.connect(self._on_selection_changed)
        self._band.currentIndexChanged.connect(self._sync_snap_series)
        self._kind.currentIndexChanged.connect(self._on_selection_changed)
        self._mode.currentIndexChanged.connect(self._sync_mode)
        self._snap.toggled.connect(self._snap_series.setEnabled)
        self._sync_kind_choices()
        self._sync_snap_series()
        self._sync_edges()
        self._sync_mode()

    def selection(self) -> tuple[Band, BandKind]:
        return ALL_PRESETS[self._band.currentIndex()], self.result_kind()

    def current_design(self) -> BandFilterDesign | None:
        return self._design_value

    def result_spec(self) -> FilterSpec | None:
        if self._mode.currentIndex() == 0:
            return self._quick_spec()
        if self._design_value is None or self._design_value.selected is None:
            return None
        return self._design_value.selected.spec

    def result_band(self) -> Band:
        return ALL_PRESETS[self._band.currentIndex()]

    def result_kind(self) -> BandKind:
        return self._kind_choices[self._kind.currentIndex()][0]

    def snap_enabled(self) -> bool:
        return self._snap.isChecked()

    def snap_series(self) -> ESeries:
        return ESeries(self._snap_series.currentText())

    def result_request(self) -> BandFilterRequest:
        if self._mode.currentIndex() == 1 and self._design_value is not None:
            return self._design_value.request
        return BandFilterRequest(self.result_band(), self.result_kind())

    def _quick_spec(self) -> FilterSpec | None:
        try:
            return band_preset_spec(self.result_band(), self.result_kind())
        except (KeyError, ValueError):
            return None

    def _kind_label(self) -> str:
        return self._kind_choices[self._kind.currentIndex()][1]

    def _sync_kind_choices(self) -> None:
        rejection = self.result_band() in REJECTION_PRESETS
        if rejection == self._rejection_mode:
            return
        if self._rejection_mode is False:
            self._last_amateur_kind = self.result_kind()
        self._rejection_mode = rejection
        choices = (self._KINDS[-1],) if rejection else self._KINDS
        preferred = BandKind.BSF if rejection else self._last_amateur_kind
        self._kind.blockSignals(True)
        self._kind.clear()
        for _kind, label in choices:
            self._kind.addItem(label)
        self._kind_choices = choices
        index = next(
            (i for i, (kind, _label) in enumerate(choices) if kind is preferred),
            0,
        )
        self._kind.setCurrentIndex(index)
        self._kind.blockSignals(False)

    def _describe_spec(self, spec: FilterSpec) -> str:
        if spec.response in (FilterResponse.LOW_PASS, FilterResponse.HIGH_PASS):
            return tr(
                "Order {order} Chebyshev-I {kind}; cutoff {cutoff}.",
                order=spec.order,
                kind=self._kind_label(),
                cutoff=format_engineering(spec.cutoff_hz, "Hz"),
            )
        return tr(
            "Order {order} Chebyshev-I {kind}; center {center}; bandwidth {bandwidth}.",
            order=spec.order,
            kind=self._kind_label(),
            center=format_engineering(spec.f_center_hz or 0.0, "Hz"),
            bandwidth=format_engineering(spec.bandwidth_hz or 0.0, "Hz"),
        )

    def _sync_snap_series(self) -> None:
        recommended = ESeries.E96 if self.result_band().low_hz >= 100e6 else ESeries.E24
        index = self._snap_series.findText(recommended.value)
        if index >= 0:
            self._snap_series.setCurrentIndex(index)

    def _sync_edges(self) -> None:
        band, kind = self.selection()
        edges = kind in (BandKind.LPF, BandKind.HPF)
        if kind is BandKind.LPF:
            pass_edge, stop_edge = band.high_hz, band.high_hz * 1.5
        elif kind is BandKind.HPF:
            pass_edge, stop_edge = band.low_hz, band.low_hz / 1.5
        else:
            pass_edge, stop_edge = band.low_hz, band.high_hz
        self._pass_edge.setText(format_engineering(pass_edge, "Hz"))
        self._stop_edge.setText(format_engineering(stop_edge, "Hz"))
        self._pass_edge.setEnabled(edges)
        self._stop_edge.setEnabled(edges)
        self._guard.setEnabled(not edges)

    def _sync_mode(self) -> None:
        guided = self._mode.currentIndex() == 1
        self._stack.setCurrentIndex(1 if guided else 0)
        self._design_button.setVisible(guided)
        if guided:
            self._run_design()
        else:
            self._update_quick()

    def _on_selection_changed(self) -> None:
        self._sync_kind_choices()
        self._sync_edges()
        if self._mode.currentIndex() == 1:
            self._run_design()
        else:
            self._update_quick()

    def _update_quick(self) -> None:
        self._design_value = None
        spec = self._quick_spec()
        if spec is None:
            self._quick_summary.setText(tr("Invalid band preset."))
            self._apply_button.setEnabled(False)
            return
        self._quick_summary.setText(self._describe_spec(spec))
        self._apply_button.setEnabled(True)

    def _run_design(self) -> None:
        if self._mode.currentIndex() != 1:
            return
        band, kind = self.selection()
        try:
            request = BandFilterRequest(
                band=band,
                kind=kind,
                z_source_ohm=parse_si(self._z_in.text().strip() or "0"),
                z_load_ohm=parse_si(self._z_out.text().strip() or "0"),
                passband_ripple_db=float(self._ripple.text().strip() or "0"),
                max_insertion_loss_db=float(self._max_il.text().strip() or "0"),
                min_stopband_attenuation_db=float(self._min_stop.text().strip() or "0"),
                stopband_guard=float(self._guard.text().strip() or "0") / 100.0,
                max_order=self._max_order.value(),
                pass_edge_hz=(
                    parse_si(self._pass_edge.text().strip() or "0")
                    if kind in (BandKind.LPF, BandKind.HPF)
                    else None
                ),
                stop_edge_hz=(
                    parse_si(self._stop_edge.text().strip() or "0")
                    if kind in (BandKind.LPF, BandKind.HPF)
                    else None
                ),
            )
            design = design_band_filter(request)
        except (BandFilterDesignError, ValueError) as exc:
            self._design_value = None
            self._table.setRowCount(0)
            self._result.setText(str(exc))
            self._notes.setText("-")
            self._apply_button.setEnabled(False)
            return
        self._design_value = design
        self._table.setRowCount(len(design.candidates))
        for row, candidate in enumerate(design.candidates):
            harmonics = "—"
            if (
                candidate.harmonic_2f_db is not None
                and candidate.harmonic_3f_db is not None
            ):
                harmonics = (
                    f"{-candidate.harmonic_2f_db:.0f}/"
                    f"{-candidate.harmonic_3f_db:.0f} dB"
                )
            values = (
                str(candidate.order),
                f"{candidate.passband_min_db:.2f} dB",
                "—"
                if candidate.stopband_low_db is None
                else f"{candidate.stopband_low_db:.1f} dB",
                "—"
                if candidate.stopband_high_db is None
                else f"{candidate.stopband_high_db:.1f} dB",
                harmonics,
                tr("OK") if candidate.ok else tr("No"),
            )
            for col, value in enumerate(values):
                self._table.setItem(row, col, QTableWidgetItem(value))
        self._table.resizeRowsToContents()
        if design.selected is None:
            self._result.setText(tr("No order met the requirements"))
            self._notes.setText("; ".join(design.notes))
            self._apply_button.setEnabled(False)
            return
        spec = design.selected.spec
        self._result.setText(self._describe_spec(spec))
        self._notes.setText("; ".join(design.notes))
        self._apply_button.setEnabled(True)
