"""Magnetics dialogs."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QSpinBox,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from filterdesk.analysis.common_mode import CommonModeError, common_mode_sweep
from filterdesk.analysis.mixed_mode import MixedModeError, mixed_mode_balun
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.components_std import (
    AirCoilError,
    BalunDesign,
    BalunError,
    BalunKind,
    design_air_coil,
    design_balun_options,
    design_toroid,
    list_cores,
)
from filterdesk.components_std.air_coil import AirCoilDesign, awg_for_diameter_mm
from filterdesk.components_std.toroid import (
    ToroidCore,
    ToroidDesign,
    ToroidError,
    awg_diameter_mm,
)
from filterdesk.components_std.transformer_topology import TransformerTopology
from filterdesk.domain.circuit import (
    BalunSpec,
    IdealInductor,
    NonIdealInductor,
)
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.gui.dialogs.common import (
    ConfidenceBadge,
    EngineeringLineEdit,
)
from filterdesk.gui.i18n import tr
from filterdesk.io.spice import write_tlt_spice_netlist
from filterdesk.math_utils import amplitude_db
from filterdesk.services.inductor_realization import (
    InductorRealizationError,
    realize_from_air_design,
    realize_from_toroid_design,
)


class _ToroidPage(QWidget):
    """Toroid turn / wire / saturation calculator (live results)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cores: tuple[ToroidCore, ...] = list_cores()
        self._design_value: ToroidDesign | None = None

        self._core = QComboBox()
        for core in self._cores:
            self._core.addItem(
                f"{core.name} - mix {core.material} "
                f"({core.kind.replace('_', ' ')}, {core.color}), "
                f"AL {core.al_nh:g} nH/N^2"
            )
        self._l = EngineeringLineEdit()
        self._l.setText("1u")
        self._turns = QSpinBox()
        self._turns.setRange(0, 999)
        self._turns.setSpecialValueText(tr("auto (from L)"))
        self._current = EngineeringLineEdit()
        self._current.setText("0")
        self._turns_exact = QLabel("-")
        self._turns_used = QLabel("-")
        self._l_achieved = QLabel("-")
        self._wire = QLabel("-")
        self._length = QLabel("-")
        self._flux = QLabel("-")
        self._sat = QLabel("-")

        form = QFormLayout(self)
        form.addRow(tr("Core"), self._core)
        form.addRow(tr("Target L"), self._l)
        form.addRow(tr("Turns (0 = auto)"), self._turns)
        form.addRow(tr("Peak current (A)"), self._current)
        form.addRow(tr("Exact turns"), self._turns_exact)
        form.addRow(tr("Use turns"), self._turns_used)
        form.addRow(tr("Achieved L"), self._l_achieved)
        form.addRow(tr("Wire"), self._wire)
        form.addRow(tr("Wire length"), self._length)
        form.addRow(tr("Peak flux"), self._flux)
        form.addRow(tr("Saturation"), self._sat)

        self._core.currentIndexChanged.connect(self._recompute)
        self._l.editingFinished.connect(self._recompute)
        self._turns.valueChanged.connect(self._recompute)
        self._current.editingFinished.connect(self._recompute)
        self._recompute()

    def selected_core(self) -> ToroidCore:
        return self._cores[self._core.currentIndex()]

    def current_design(self) -> ToroidDesign | None:
        return self._design_value

    def set_target_inductance(self, value_h: float) -> None:
        self._l.setText(format_engineering(value_h, "H", digits=6))
        self._recompute()

    def current_a(self) -> float:
        try:
            return float(self._current.text().strip() or "0")
        except ValueError:
            return 0.0

    def _recompute(self) -> None:
        core = self.selected_core()
        turns = int(self._turns.value())
        try:
            current = float(self._current.text().strip() or "0")
            if turns > 0:
                design = design_toroid(core, turns=turns, current_a=current)
            else:
                target = parse_si(self._l.text().strip() or "0")
                design = design_toroid(core, inductance_h=target, current_a=current)
        except (ToroidError, ValueError):
            self._design_value = None
            for label in (
                self._turns_exact,
                self._turns_used,
                self._l_achieved,
                self._wire,
                self._length,
                self._flux,
                self._sat,
            ):
                label.setText("-")
            return

        self._design_value = design
        self._turns_exact.setText(f"{design.turns_exact:.2f}")
        self._turns_used.setText(str(design.turns))
        self._l_achieved.setText(format_engineering(design.inductance_h, "H", digits=6))
        if design.wire.fits:
            self._wire.setText(
                f"AWG {design.wire.awg} ({design.wire.diameter_mm:.3f} mm), "
                f"max {design.wire.max_diameter_mm:.3f} mm"
            )
        else:
            self._wire.setText(
                f"does not fit (max {design.wire.max_diameter_mm:.3f} mm)"
            )
        self._length.setText(f"{design.wire_length_m:.3f} m")
        if design.flux_density_t is None:
            self._flux.setText("-")
            self._sat.setText("-")
        else:
            self._flux.setText(f"{design.flux_density_t * 1000.0:.1f} mT")
            if design.saturation_ratio is None:
                self._sat.setText(tr("n/a (iron powder)"))
            else:
                flag = "  SATURATED" if design.saturated else ""
                self._sat.setText(f"B/Bsat = {design.saturation_ratio:.2f}{flag}")


class _AirCoilPage(QWidget):
    """Single-layer close-wound air-core solenoid (Wheeler)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._design_value: AirCoilDesign | None = None

        self._l = EngineeringLineEdit()
        self._l.setText("1u")
        self._diameter = EngineeringLineEdit()
        self._diameter.setText("10")
        self._wire_mode = QComboBox()
        self._wire_mode.addItems([tr("Wire AWG"), tr("Wire diameter (mm)")])
        self._awg = QSpinBox()
        self._awg.setRange(8, 40)
        self._awg.setValue(24)
        self._wire_mm = EngineeringLineEdit()
        self._wire_mm.setText(f"{awg_diameter_mm(24):.3f}")
        self._wire_stack = QStackedWidget()
        self._wire_stack.addWidget(self._awg)
        self._wire_stack.addWidget(self._wire_mm)
        self._enamel = EngineeringLineEdit()
        self._enamel.setPlaceholderText(tr("auto (grade 1); 0 = bare"))
        self._turns = QSpinBox()
        self._turns.setRange(0, 9999)
        self._turns.setSpecialValueText(tr("auto (from L)"))

        self._turns_exact = QLabel("-")
        self._turns_used = QLabel("-")
        self._below = QLabel("-")
        self._l_achieved = QLabel("-")
        self._length = QLabel("-")
        self._ratio = QLabel("-")
        self._wire_info = QLabel("-")
        self._wire = QLabel("-")
        self._resistance = QLabel("-")

        note = QLabel(
            "Perfect close winding, single layer. Wire defaults to typical "
            "grade-1 enamel (blank build) — use 0 for bare copper. Enamel "
            "lengthens the coil and lowers L. Self-capacitance / SRF and Q are "
            "not modelled; verify at the operating frequency."
        )
        note.setWordWrap(True)

        form = QFormLayout(self)
        form.addRow(tr("Target L"), self._l)
        form.addRow(tr("Diameter (mm)"), self._diameter)
        form.addRow(tr("Wire"), self._wire_mode)
        form.addRow("", self._wire_stack)
        form.addRow(tr("Enamel build (mm)"), self._enamel)
        form.addRow(tr("Turns (0 = auto)"), self._turns)
        form.addRow(tr("Exact turns"), self._turns_exact)
        form.addRow(tr("Use turns"), self._turns_used)
        form.addRow(tr("Closest below"), self._below)
        form.addRow(tr("Achieved L"), self._l_achieved)
        form.addRow(tr("Coil length"), self._length)
        form.addRow(tr("Length / diameter"), self._ratio)
        form.addRow(tr("Wire size"), self._wire_info)
        form.addRow(tr("Wire length"), self._wire)
        form.addRow(tr("DC resistance"), self._resistance)
        form.addRow(note)

        self._l.editingFinished.connect(self._recompute)
        self._diameter.editingFinished.connect(self._recompute)
        self._wire_mode.currentIndexChanged.connect(self._on_wire_mode)
        self._awg.valueChanged.connect(self._recompute)
        self._wire_mm.editingFinished.connect(self._recompute)
        self._enamel.editingFinished.connect(self._recompute)
        self._turns.valueChanged.connect(self._recompute)
        self._recompute()

    def current_design(self) -> AirCoilDesign | None:
        return self._design_value

    def set_target_inductance(self, value_h: float) -> None:
        self._l.setText(format_engineering(value_h, "H", digits=6))
        self._recompute()

    def _on_wire_mode(self, index: int) -> None:
        self._wire_stack.setCurrentIndex(index)
        if index == 1:
            self._wire_mm.setText(f"{awg_diameter_mm(int(self._awg.value())):.3f}")
        else:
            try:
                diameter = float(self._wire_mm.text().strip())
            except ValueError:
                diameter = 0.0
            if diameter > 0.0:
                self._awg.setValue(awg_for_diameter_mm(diameter))
        self._recompute()

    def _recompute(self) -> None:
        turns = int(self._turns.value())
        use_mm = self._wire_mode.currentIndex() == 1
        try:
            diameter = float(self._diameter.text().strip() or "0")
            awg = None if use_mm else int(self._awg.value())
            wire_mm = float(self._wire_mm.text().strip() or "0") if use_mm else None
            enamel_text = self._enamel.text().strip()
            enamel = float(enamel_text) if enamel_text else None
            if turns > 0:
                design = design_air_coil(
                    diameter_mm=diameter,
                    awg=awg,
                    wire_diameter_mm=wire_mm,
                    enamel_build_mm=enamel,
                    turns=turns,
                )
            else:
                target = parse_si(self._l.text().strip() or "0")
                design = design_air_coil(
                    diameter_mm=diameter,
                    awg=awg,
                    wire_diameter_mm=wire_mm,
                    enamel_build_mm=enamel,
                    inductance_h=target,
                )
        except (AirCoilError, ValueError):
            self._design_value = None
            for label in (
                self._turns_exact,
                self._turns_used,
                self._below,
                self._l_achieved,
                self._length,
                self._ratio,
                self._wire_info,
                self._wire,
                self._resistance,
            ):
                label.setText("-")
            return

        self._design_value = design
        self._turns_exact.setText(f"{design.turns_exact:.2f}")
        self._turns_used.setText(str(design.turns))
        if design.turns_below < design.turns:
            self._below.setText(
                f"{design.turns_below} -> "
                f"{format_engineering(design.inductance_below_h, 'H', digits=6)}"
            )
        else:
            self._below.setText("-")
        self._l_achieved.setText(format_engineering(design.inductance_h, "H", digits=6))
        self._length.setText(f"{design.length_mm:.2f} mm")
        short = " (short coil)" if design.short_coil else ""
        self._ratio.setText(f"{design.length_to_diameter:.2f}{short}")
        if design.enamel_build_mm > 0.0:
            self._wire_info.setText(
                f"{design.wire_diameter_mm:.3f} mm bare / "
                f"{design.overall_diameter_mm:.3f} mm enamelled "
                f"(AWG {design.awg} eq.)"
            )
        else:
            self._wire_info.setText(
                f"{design.wire_diameter_mm:.3f} mm bare (AWG {design.awg} eq.)"
            )
        self._wire.setText(f"{design.wire_length_m:.3f} m")
        self._resistance.setText(f"{design.resistance_ohm:.3f} Ohm")


class CoilCalculatorDialog(QDialog):
    """Coil calculators: toroid (AL) and single-layer air-core (Wheeler)."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        element: IdealInductor | NonIdealInductor | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Coil calculator"))
        self.toroid = _ToroidPage(self)
        self.air_core = _AirCoilPage(self)
        self._element = element
        self._realized: NonIdealInductor | None = None
        if element is not None:
            self.toroid.set_target_inductance(element.value_h)
            self.air_core.set_target_inductance(element.value_h)
        self._tabs = QTabWidget(self)
        self._tabs.addTab(self.toroid, tr("Toroid"))
        self._tabs.addTab(self.air_core, tr("Air-core"))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        if element is not None:
            apply = buttons.addButton(
                tr("Apply to selected inductor"),
                QDialogButtonBox.ButtonRole.ActionRole,
            )
            apply.clicked.connect(self._on_apply)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout = QVBoxLayout(self)
        layout.addWidget(self._tabs)
        layout.addWidget(buttons)

    def _on_apply(self) -> None:
        element = self._element
        if element is None:
            return
        if self._tabs.currentIndex() == 0:
            toroid = self.toroid.current_design()
            if toroid is None:
                return
            try:
                realization = realize_from_toroid_design(
                    element, toroid, current_a=self.toroid.current_a()
                )
            except (InductorRealizationError, ValueError) as exc:
                QMessageBox.warning(self, tr("Realize inductor"), str(exc))
                return
        else:
            air = self.air_core.current_design()
            if air is None:
                return
            try:
                realization = realize_from_air_design(element, air)
            except (InductorRealizationError, ValueError) as exc:
                QMessageBox.warning(self, tr("Realize inductor"), str(exc))
                return
        self._realized = realization.element
        if realization.notes:
            QMessageBox.information(
                self, tr("Winding notes"), "\n".join(realization.notes)
            )
        self.accept()

    def realized_element(self) -> NonIdealInductor | None:
        """The realized inductor, when the user applied a winding."""
        return self._realized


class TransformerDialog(QDialog):
    """Unified transformer / balun / unun designer and boundary inserter."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Transformer / balun / unun")
        self.setMinimumWidth(820)
        self._cores = list_cores()
        self._design_value: BalunDesign | None = None
        self._options: list[BalunDesign] = []
        self._remove_requested = False

        self._core = QComboBox()
        for core in self._cores:
            self._core.addItem(
                f"{core.name} - mix {core.material}, AL {core.al_nh:g} nH/N^2"
            )
        for index, core in enumerate(self._cores):
            if core.name == "FT140-43":
                self._core.setCurrentIndex(index)
                break
        self._kind = QComboBox()
        self._kind.addItems([k.value for k in BalunKind])
        self._kind.setCurrentText(BalunKind.UNUN.value)
        self._topology = QComboBox()
        self._topology.addItems([t.value for t in TransformerTopology])
        self._z_low = EngineeringLineEdit()
        self._z_low.setText("50")
        self._z_high = EngineeringLineEdit()
        self._z_high.setText("200")
        self._frequency = EngineeringLineEdit()
        self._frequency.setText("3.5M")
        self._frequency_max = EngineeringLineEdit()
        self._frequency_max.setText("30M")
        self._power = EngineeringLineEdit()
        self._power.setText("10")

        self._options_table = QTableWidget(0, 9)
        self._options_table.setHorizontalHeaderLabels(
            [
                "Option",
                "Total",
                "Lm",
                "Lk",
                "X/Z",
                "Bsat/B",
                "DCR low/high",
                "Fit",
                "Flags",
            ]
        )
        self._options_table.verticalHeader().setVisible(False)
        self._options_table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self._options_table.setSelectionMode(
            QAbstractItemView.SelectionMode.SingleSelection
        )
        self._options_table.setEditTriggers(
            QAbstractItemView.EditTrigger.NoEditTriggers
        )
        options_header = self._options_table.horizontalHeader()
        for column in range(8):
            options_header.setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        options_header.setSectionResizeMode(8, QHeaderView.ResizeMode.Stretch)
        self._options_table.setColumnWidth(8, 300)
        self._options_table.setWordWrap(True)
        self._options_table.setTextElideMode(Qt.TextElideMode.ElideNone)
        self._options_table.setMaximumHeight(180)
        self._flags_legend = QLabel(
            "LF = magnetizing reactance below target; SAT = Bsat/B below 3; "
            "FIT = no single-layer fit; HF = many turns / leakage at high HF; "
            "THERMAL = estimated hot temperature above 100 °C (or above Tc)."
        )
        self._flags_legend.setWordWrap(True)

        self._turns = QLabel("-")
        self._inductances = QLabel("-")
        self._model = QLabel("-")
        self._vi = QLabel("-")
        self._flux = QLabel("-")
        self._wire = QLabel("-")
        self._notes = QLabel("-")
        self._notes.setWordWrap(True)

        self._coupling = EngineeringLineEdit()
        self._coupling.setText("98")
        self._tan_delta = EngineeringLineEdit()
        self._tan_delta.setText("2")
        self._winding_c = EngineeringLineEdit()
        self._winding_c.setText("0")
        self._line_z0 = EngineeringLineEdit()
        self._line_z0.setText("")
        self._line_length = EngineeringLineEdit()
        self._line_length.setText("")
        self._vf = EngineeringLineEdit()
        self._vf.setText("0.7")
        self._line_loss = EngineeringLineEdit()
        self._line_loss.setText("0")

        design_tab = QWidget()
        design_form = QFormLayout(design_tab)
        design_form.addRow("Core", self._core)
        design_form.addRow("Kind", self._kind)
        design_form.addRow("Topology", self._topology)
        design_form.addRow("Low-side Z (Ohm)", self._z_low)
        design_form.addRow("High-side Z (Ohm)", self._z_high)
        design_form.addRow("Lowest frequency", self._frequency)
        design_form.addRow("Highest frequency", self._frequency_max)
        design_form.addRow("Power (W)", self._power)
        design_form.addRow("Winding options", self._options_table)
        design_form.addRow("Flags legend", self._flags_legend)
        design_form.addRow("Turns", self._turns)
        design_form.addRow("Inductances", self._inductances)
        design_form.addRow("V / I", self._vi)
        design_form.addRow("Peak flux", self._flux)
        design_form.addRow("Wire", self._wire)

        model_tab = QWidget()
        model_form = QFormLayout(model_tab)
        model_form.addRow("Model", self._model)
        model_form.addRow("Coupling (%)", self._coupling)
        model_form.addRow("Core tan delta (%)", self._tan_delta)
        model_form.addRow("Winding C (pF)", self._winding_c)
        model_form.addRow("TLT line Z0 (Ohm)", self._line_z0)
        model_form.addRow("TLT length (m, blank=auto)", self._line_length)
        model_form.addRow("TLT velocity factor", self._vf)
        model_form.addRow("TLT loss (dB/m)", self._line_loss)
        self._cm_table = QTableWidget(0, 3)
        self._cm_table.setHorizontalHeaderLabels(
            [tr("Frequency"), "|Zcm| (Ohm)", tr("Attenuation (dB)")]
        )
        self._cm_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._cm_table.setMaximumHeight(130)
        self._cm_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._mm_table = QTableWidget(0, 3)
        self._mm_table.setHorizontalHeaderLabels(
            [tr("Frequency"), "Sdd21 (dB)", "|Scc|"]
        )
        self._mm_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._mm_table.setMaximumHeight(130)
        self._mm_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._confidence = ConfidenceBadge("thermal")
        model_form.addRow("Mixed-mode (3-port)", self._mm_table)
        model_form.addRow("Common-mode sweep", self._cm_table)
        model_form.addRow("Confidence", self._confidence)
        model_form.addRow("Notes", self._notes)

        tabs = QTabWidget()
        tabs.addTab(design_tab, "Design")
        tabs.addTab(model_tab, "Model")
        self._tabs = tabs

        buttons = QDialogButtonBox()
        self._apply_button = buttons.addButton(
            "Apply as output balun", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self._remove_button = buttons.addButton(
            "Remove", QDialogButtonBox.ButtonRole.ActionRole
        )
        self._export_tlt_button = buttons.addButton(
            tr("Export TLT SPICE…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        close = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self._apply_button.clicked.connect(self.accept)
        self._remove_button.clicked.connect(self._remove)
        self._export_tlt_button.clicked.connect(self._export_tlt_spice)
        close.clicked.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        layout.addWidget(buttons)

        self._core.currentIndexChanged.connect(self._recompute)
        self._kind.currentIndexChanged.connect(self._recompute)
        self._topology.currentIndexChanged.connect(self._recompute)
        for field in (
            self._z_low,
            self._z_high,
            self._frequency,
            self._frequency_max,
            self._power,
            self._coupling,
            self._tan_delta,
            self._winding_c,
            self._line_z0,
            self._line_length,
            self._vf,
            self._line_loss,
        ):
            field.editingFinished.connect(self._recompute)
        self._options_table.itemSelectionChanged.connect(self._on_option_selected)
        self._recompute()

    def selected_core(self) -> ToroidCore:
        return self._cores[self._core.currentIndex()]

    def current_design(self) -> BalunDesign | None:
        return self._design_value

    def balun_spec(self) -> BalunSpec | None:
        return None if self._design_value is None else self._design_value.to_spec()

    def remove_requested(self) -> bool:
        return self._remove_requested

    def _remove(self) -> None:
        self._remove_requested = True
        self.accept()

    def _export_tlt_spice(self) -> None:
        balun = self.balun_spec()
        if balun is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self,
            tr("Export TLT SPICE"),
            "",
            tr("SPICE netlist (*.cir *.net);;All files (*)"),
        )
        if not path:
            return
        try:
            f_min = parse_si(self._frequency.text().strip() or "0")
            f_max = parse_si(self._frequency_max.text().strip() or "0")
            if f_min <= 0.0 or f_max <= f_min:
                f_max = f_min * 1.1
            write_tlt_spice_netlist(
                balun,
                path,
                ac=SweepConfig(
                    f_start_hz=f_min,
                    f_stop_hz=f_max,
                    n_points=101,
                    spacing=SweepSpacing.LOGARITHMIC,
                ),
            )
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, tr("Export TLT SPICE"), str(exc))

    def _recompute(self) -> None:
        try:
            options = design_balun_options(
                self.selected_core(),
                kind=BalunKind(self._kind.currentText()),
                z_unbalanced_ohm=parse_si(self._z_low.text().strip() or "0"),
                z_balanced_ohm=parse_si(self._z_high.text().strip() or "0"),
                f_min_hz=parse_si(self._frequency.text().strip() or "0"),
                f_max_hz=parse_si(self._frequency_max.text().strip() or "0"),
                power_w=float(self._power.text().strip() or "0"),
                topology=TransformerTopology(self._topology.currentText()),
                coupling=float(self._coupling.text().strip() or "0") / 100.0,
                tan_delta=float(self._tan_delta.text().strip() or "0") / 100.0,
                winding_capacitance_f=parse_si(self._winding_c.text().strip() or "0")
                * 1e-12,
                line_z0_ohm=(
                    parse_si(self._line_z0.text().strip())
                    if self._line_z0.text().strip()
                    else None
                ),
                line_length_m=(
                    parse_si(self._line_length.text().strip())
                    if self._line_length.text().strip()
                    else None
                ),
                velocity_factor=float(self._vf.text().strip() or "0"),
                line_loss_db_per_m=float(self._line_loss.text().strip() or "0"),
            )
        except (BalunError, ValueError):
            self._options = []
            self._design_value = None
            self._options_table.setRowCount(0)
            self._export_tlt_button.setEnabled(False)
            for label in (
                self._turns,
                self._inductances,
                self._model,
                self._vi,
                self._flux,
                self._wire,
                self._notes,
            ):
                label.setText("-")
            return
        self._options = options
        self._populate_options()
        recommended = next(
            (
                index
                for index, design in enumerate(options)
                if design.reactance_ratio >= 4.0
            ),
            len(options) // 2,
        )
        self._options_table.blockSignals(True)
        self._options_table.selectRow(recommended)
        self._options_table.blockSignals(False)
        self._show_design(options[recommended])

    def _populate_options(self) -> None:
        self._options_table.setRowCount(len(self._options))
        for row, design in enumerate(self._options):
            dcr = (
                "-"
                if design.dcr_primary_ohm is None or design.dcr_secondary_ohm is None
                else f"{design.dcr_primary_ohm:.3g}/{design.dcr_secondary_ohm:.3g}"
            )
            values = (
                f"{design.n_primary}:{design.n_secondary}",
                str(design.total_turns),
                format_engineering(design.magnetizing_inductance_h, "H", digits=3),
                format_engineering(design.leakage_inductance_h, "H", digits=3),
                f"{design.reactance_ratio:.2f}",
                (
                    "-"
                    if design.bsat_margin is None
                    else f"{(design.bsat_margin_hot or design.bsat_margin):.1f}"
                ),
                dcr,
                str(design.fit.awg) if design.fit.awg is not None else "n/f",
                design.status_text,
            )
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(f"{design.status_text}\n" + "; ".join(design.notes))
                self._options_table.setItem(row, col, item)
        self._options_table.resizeRowsToContents()

    def _on_option_selected(self) -> None:
        rows = self._options_table.selectionModel().selectedRows()
        if not rows:
            return
        row = rows[0].row()
        if 0 <= row < len(self._options):
            self._show_design(self._options[row])

    def _show_design(self, design: BalunDesign) -> None:
        self._design_value = design
        spec = design.to_spec()
        self._turns.setText(
            f"{spec.ratio_text} "
            f"(total {design.total_turns}, X/Z {design.reactance_ratio:.2f})"
        )
        lm = format_engineering(design.magnetizing_inductance_h, "H", digits=4)
        lk = format_engineering(design.leakage_inductance_h, "H", digits=4)
        dcr = ""
        if design.dcr_primary_ohm is not None and design.dcr_secondary_ohm is not None:
            dcr = (
                f"; DCR low/high {design.dcr_primary_ohm:.3g}/"
                f"{design.dcr_secondary_ohm:.3g} Ohm"
            )
        self._inductances.setText(f"Lm {lm}, Lk {lk}{dcr}")
        model = f"{design.kind.value}, Zline {design.z0_line_ohm:.3g} Ohm"
        line_count = spec.guanella_line_count
        if line_count is not None:
            model += f", {line_count}-line Guanella"
        if design.kind.value == "ruthroff" and (
            abs(spec.turns_ratio - 0.5) <= 1e-6 or abs(spec.turns_ratio - 2.0) <= 1e-6
        ):
            model += ", Ruthroff 1:4 distributed"
        if design.length_m:
            model += f", l {design.length_m * 1000.0:.1f} mm"
        if design.common_mode_impedance_ohm > 0.0:
            model += f", Zcm(fmin) {design.common_mode_impedance_ohm:.3g} Ohm"
            cm_db = design.common_mode_attenuation_db
            if cm_db is not None:
                model += f", CM atten {cm_db:.1f} dB"
        if design.total_loss_w is not None:
            model += f", loss {design.total_loss_w:.2f} W, hot {design.thermal_text}"
        self._model.setText(model)
        self._vi.setText(
            f"{design.v_unbalanced_rms:.3g}/{design.v_balanced_rms:.3g} Vrms, "
            f"{design.i_unbalanced_rms_a:.3g}/{design.i_balanced_rms_a:.3g} Arms"
        )
        if design.b_peak_t is None:
            self._flux.setText("-")
        else:
            text = f"{design.b_peak_t * 1000.0:.1f} mT"
            margin = design.bsat_margin_hot or design.bsat_margin
            if margin is not None:
                text += f" (Bsat/B {margin:.2f} hot)"
            self._flux.setText(text)
        self._wire.setText(
            f"primary AWG {design.awg_primary}, secondary AWG "
            f"{design.awg_secondary}; fit AWG {design.fit.awg}"
        )
        self._notes.setText("; ".join(design.notes) if design.notes else "-")
        tlt_export = False
        if spec.guanella_line_count is not None:
            tlt_export = True
        elif design.kind.value == "ruthroff" and abs(spec.turns_ratio - 0.5) <= 1e-6:
            tlt_export = True
        self._export_tlt_button.setEnabled(tlt_export)
        self._show_common_mode(design)
        self._show_mixed_mode(design)

    def _show_mixed_mode(self, design: BalunDesign) -> None:
        self._mm_table.setRowCount(0)
        try:
            f_min = parse_si(self._frequency.text().strip() or "0")
            f_max = parse_si(self._frequency_max.text().strip() or "0")
            if f_min <= 0.0 or f_max <= f_min:
                return
            freqs = [f_min * (f_max / f_min) ** (index / 4.0) for index in range(5)]
            report = mixed_mode_balun(design.to_spec(), freqs)
        except (MixedModeError, ValueError):
            return
        for index, freq in enumerate(report.frequency_hz):
            row = self._mm_table.rowCount()
            self._mm_table.insertRow(row)
            self._mm_table.setItem(
                row,
                0,
                QTableWidgetItem(format_engineering(float(freq), "Hz", digits=5)),
            )
            sdd21 = report.sdd[index, 1, 0]
            self._mm_table.setItem(
                row,
                1,
                QTableWidgetItem(f"{amplitude_db(sdd21):.2f}"),
            )
            self._mm_table.setItem(
                row, 2, QTableWidgetItem(f"{abs(report.scc[index]):.4f}")
            )

    def _show_common_mode(self, design: BalunDesign) -> None:
        self._cm_table.setRowCount(0)
        if design.kind.value != "choke":
            return
        try:
            f_min = parse_si(self._frequency.text().strip() or "0")
            f_max = parse_si(self._frequency_max.text().strip() or "0")
            if f_min <= 0.0 or f_max <= f_min:
                return
            freqs = [f_min * (f_max / f_min) ** (index / 4.0) for index in range(5)]
            report = common_mode_sweep(
                design.to_spec(), freqs, z0_ohm=design.z_unbalanced_ohm
            )
        except (CommonModeError, ValueError):
            return
        for point in report.points:
            row = self._cm_table.rowCount()
            self._cm_table.insertRow(row)
            self._cm_table.setItem(
                row,
                0,
                QTableWidgetItem(
                    format_engineering(point.frequency_hz, "Hz", digits=5)
                ),
            )
            self._cm_table.setItem(
                row, 1, QTableWidgetItem(f"{abs(point.impedance_ohm):.4g}")
            )
            self._cm_table.setItem(
                row, 2, QTableWidgetItem(f"{point.attenuation_db:.2f}")
            )
