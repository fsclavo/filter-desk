"""Manual target updates derived from the current circuit response."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.types import AnalysisResult, SweepConfig, SweepSpacing
from filterdesk.domain.circuit import IdealCapacitor, IdealInductor
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.gui.commands import SetSpecCommand
from filterdesk.services.session import DesignSession
from filterdesk.services.spec_update import (
    SpecUpdateError,
    update_spec_from_response,
)
from filterdesk.synthesis import synthesize


def _hpf(cutoff_hz: float = 10e6) -> FilterSpec:
    return FilterSpec(
        family=ApproximationFamily.CHEBYSHEV_TYPE_I,
        response=FilterResponse.HIGH_PASS,
        order=7,
        cutoff_hz=cutoff_hz,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_HP_SERIES_C_INPUT,
        cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
        passband_ripple_db=0.1,
    )


def _analysis(spec: FilterSpec, scale: float = 1.0):
    circuit = synthesize(spec).circuit
    elements = []
    for el in circuit.elements:
        if isinstance(el, IdealCapacitor):
            elements.append(replace(el, value_f=el.value_f * scale))
        elif isinstance(el, IdealInductor):
            elements.append(replace(el, value_h=el.value_h * scale))
        else:
            elements.append(el)
    circuit = replace(circuit, elements=elements)
    sweep = SweepConfig(1e5, 1e8, 20000, SweepSpacing.LOGARITHMIC)
    return circuit, analyze_circuit(circuit, sweep)


def _butter_hp(cutoff_hz: float = 10e6) -> FilterSpec:
    return FilterSpec(
        family=ApproximationFamily.BUTTERWORTH,
        response=FilterResponse.HIGH_PASS,
        order=5,
        cutoff_hz=cutoff_hz,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_HP_SERIES_C_INPUT,
        cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
    )


def _cheby2_hp(cutoff_hz: float = 10e6) -> FilterSpec:
    return FilterSpec(
        family=ApproximationFamily.CHEBYSHEV_TYPE_II,
        response=FilterResponse.HIGH_PASS,
        order=5,
        cutoff_hz=cutoff_hz,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_HP_SERIES_C_INPUT,
        cutoff_definition=CutoffDefinition.STOPBAND_EDGE,
        stopband_attenuation_db=40.0,
    )


def _butter_band(response: FilterResponse) -> FilterSpec:
    topology = (
        TopologyId.LADDER_BP_SERIES_RES_INPUT
        if response is FilterResponse.BAND_PASS
        else TopologyId.LADDER_BS_SERIES_TANK_INPUT
    )
    return FilterSpec(
        family=ApproximationFamily.BUTTERWORTH,
        response=response,
        order=3,
        f_center_hz=10e6,
        bandwidth_hz=2e6,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=topology,
        cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
    )


def _synthetic_analysis(
    frequency_hz: np.ndarray, s21_db: np.ndarray
) -> AnalysisResult:
    frequency = np.asarray(frequency_hz, dtype=float)
    magnitude = np.asarray(s21_db, dtype=float)
    zeros = np.zeros(frequency.size, dtype=complex)
    return AnalysisResult(
        frequency_hz=frequency,
        s11=zeros.copy(),
        s21=(10.0 ** (magnitude / 20.0)).astype(complex),
        s12=zeros.copy(),
        s22=zeros.copy(),
        zin_ohm=np.full(frequency.size, 50.0 + 0.0j),
        zout_ohm=np.full(frequency.size, 50.0 + 0.0j),
        z0_source_ohm=50.0,
        z0_load_ohm=50.0,
    )


def test_hpf_target_update_preserves_structure() -> None:
    spec = _hpf(10e6)
    circuit, analysis = _analysis(spec)
    update = update_spec_from_response(spec, circuit, analysis)
    assert update.new_spec.family is spec.family
    assert update.new_spec.order == spec.order
    assert update.new_spec.topology_id is spec.topology_id
    assert update.new_spec.cutoff_definition is CutoffDefinition.RIPPLE_EDGE
    assert update.new_spec.cutoff_hz == pytest.approx(10e6, rel=1e-6)
    assert update.criterion == "passband ripple edge"
    assert update.threshold_db == pytest.approx(-0.1)


def test_scaled_circuit_derives_shifted_cutoff() -> None:
    spec = _hpf(10e6)
    circuit, analysis = _analysis(spec, scale=10.0)
    update = update_spec_from_response(spec, circuit, analysis)
    assert update.new_spec.cutoff_hz == pytest.approx(1e6, rel=1e-6)
    assert update.old_spec.cutoff_hz == 10e6


def test_update_errors_when_no_crossing() -> None:
    spec = _hpf(10e6)
    circuit, _ = _analysis(spec)
    analysis = analyze_circuit(
        circuit, SweepConfig(100e6, 200e6, 101, SweepSpacing.LOGARITHMIC)
    )
    with pytest.raises(SpecUpdateError, match="no .* crossing"):
        update_spec_from_response(spec, circuit, analysis)


def test_butterworth_uses_half_power_criterion() -> None:
    spec = _butter_hp()
    circuit, analysis = _analysis(spec)
    update = update_spec_from_response(spec, circuit, analysis)
    assert update.criterion == "half-power (-3 dB)"
    assert update.threshold_db == pytest.approx(-3.0)
    assert update.new_spec.cutoff_hz == pytest.approx(10e6, rel=1e-3)


def test_chebyshev_ii_uses_stopband_criterion() -> None:
    spec = _cheby2_hp()
    circuit, analysis = _analysis(spec)
    update = update_spec_from_response(spec, circuit, analysis)
    assert update.criterion == "stopband edge"
    assert update.threshold_db == pytest.approx(-40.0)
    assert update.new_spec.cutoff_hz == pytest.approx(10e6, rel=1e-5)


def test_chebyshev_i_update_requires_ripple() -> None:
    spec = _hpf()
    circuit, analysis = _analysis(spec)
    invalid = replace(spec, passband_ripple_db=None)
    with pytest.raises(
        SpecUpdateError, match="ripple-edge update needs passband ripple"
    ):
        update_spec_from_response(invalid, circuit, analysis)


def test_chebyshev_ii_update_requires_stopband_attenuation() -> None:
    spec = _hpf()
    circuit, analysis = _analysis(spec)
    invalid = replace(
        spec,
        family=ApproximationFamily.CHEBYSHEV_TYPE_II,
        passband_ripple_db=None,
        stopband_attenuation_db=None,
        cutoff_definition=CutoffDefinition.STOPBAND_EDGE,
    )
    with pytest.raises(
        SpecUpdateError, match="stopband-edge update needs stopband attenuation"
    ):
        update_spec_from_response(invalid, circuit, analysis)


def test_stopband_edge_update_requires_stopband_attenuation() -> None:
    spec = _hpf()
    circuit, analysis = _analysis(spec)
    invalid = replace(
        spec,
        family=ApproximationFamily.BUTTERWORTH,
        passband_ripple_db=None,
        stopband_attenuation_db=None,
        cutoff_definition=CutoffDefinition.STOPBAND_EDGE,
    )
    with pytest.raises(
        SpecUpdateError, match="stopband-edge update needs stopband attenuation"
    ):
        update_spec_from_response(invalid, circuit, analysis)


def test_update_requires_at_least_two_points() -> None:
    spec = _hpf()
    circuit, _ = _analysis(spec)
    analysis = _synthetic_analysis(np.array([10e6]), np.array([-3.0]))
    with pytest.raises(SpecUpdateError, match="at least two points"):
        update_spec_from_response(spec, circuit, analysis)


@pytest.mark.parametrize(
    "response", [FilterResponse.BAND_PASS, FilterResponse.BAND_STOP]
)
def test_band_update_requires_two_crossings(response: FilterResponse) -> None:
    spec = _butter_band(response)
    circuit = synthesize(spec).circuit
    frequency = np.geomspace(1e6, 1e8, 200)
    analysis = _synthetic_analysis(
        frequency, np.linspace(-60.0, 0.0, frequency.size)
    )
    with pytest.raises(SpecUpdateError, match="fewer than two .* crossings"):
        update_spec_from_response(spec, circuit, analysis)


@pytest.mark.parametrize(
    "response", [FilterResponse.BAND_PASS, FilterResponse.BAND_STOP]
)
def test_band_update_derives_center_and_bandwidth(
    response: FilterResponse,
) -> None:
    spec = _butter_band(response)
    circuit = synthesize(spec).circuit
    frequency = np.geomspace(1e6, 1e8, 2001)
    shape = np.exp(-((np.log10(frequency) - 7.0) / 0.3) ** 2)
    s21_db = (
        40.0 * shape - 40.0
        if response is FilterResponse.BAND_PASS
        else -40.0 * shape
    )
    analysis = _synthetic_analysis(frequency, s21_db)
    update = update_spec_from_response(spec, circuit, analysis)
    low, high = update.edges_hz
    assert update.criterion == "half-power (-3 dB)"
    assert update.new_spec.f_center_hz == pytest.approx(10e6, rel=1e-6)
    assert update.new_spec.f_center_hz == pytest.approx((low * high) ** 0.5)
    assert update.new_spec.bandwidth_hz == pytest.approx(high - low)
    assert update.new_spec.z_source_ohm == circuit.port_in.impedance_ohm
    assert update.new_spec.z_load_ohm == circuit.port_out.impedance_ohm


def test_set_spec_command_undo_keeps_circuit() -> None:
    session = DesignSession()
    session.synthesize()
    old_spec = session.spec
    old_circuit = session.circuit
    new_spec = replace(old_spec, cutoff_hz=50e6)

    class DummyUndo:
        def push(self, command):
            command.redo()

    undo = DummyUndo()
    command = SetSpecCommand(session, new_spec)
    undo.push(command)
    assert session.spec.cutoff_hz == 50e6
    assert session.circuit is old_circuit
    command.undo()
    assert session.spec == old_spec
    assert session.circuit is old_circuit


def test_design_menu_has_update_spec() -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.main_window import MainWindow

    app = QApplication.instance() or QApplication([])
    window = MainWindow(DesignSession(), auto_run=False)
    design = next(
        a.menu() for a in window.menuBar().actions() if "&Design" in a.text()
    )
    labels = [a.text().replace("&", "") for a in design.actions()]
    assert any("Update spec from circuit" in label for label in labels)
    window.close()
    assert app is not None
