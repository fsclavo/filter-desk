"""Distributed high-pass stub synthesis and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from filterdesk.__main__ import main
from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.stress import compute_stress
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.circuit import MicrostripLineElement, MicrostripStubElement
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    ElementRole,
    FilterResponse,
    MicrostripStubKind,
    TopologyId,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.io.spice import spice_netlist
from filterdesk.io.touchstone import read_sparameters
from filterdesk.synthesis import synthesize
from filterdesk.synthesis.distributed import (
    DistributedSynthesisError,
    design_distributed_highpass,
    design_distributed_highpass_shunt,
)


def _spec(
    family: ApproximationFamily = ApproximationFamily.CHEBYSHEV_TYPE_I,
    order: int = 3,
    ripple: float | None = 0.1,
) -> FilterSpec:
    return FilterSpec(
        family=family,
        response=FilterResponse.HIGH_PASS,
        order=order,
        cutoff_hz=100e6,
        cutoff_definition=(
            CutoffDefinition.RIPPLE_EDGE
            if family is ApproximationFamily.CHEBYSHEV_TYPE_I
            else CutoffDefinition.HALF_POWER_3DB
        ),
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_HP_SERIES_C_INPUT,
        passband_ripple_db=ripple,
    )


def _compare(spec: FilterSpec) -> tuple[float, float]:
    design = design_distributed_highpass(spec, "FR4")
    sweep = SweepConfig(5e6, 250e6, 800, SweepSpacing.LOGARITHMIC)
    distributed = analyze_circuit(design.circuit, sweep)
    lumped = analyze_circuit(synthesize(spec).circuit, sweep)
    f = distributed.frequency_hz
    dist_db = 20.0 * np.log10(np.maximum(np.abs(distributed.s21), 1e-15))
    lump_db = 20.0 * np.log10(np.maximum(np.abs(lumped.s21), 1e-15))
    passband = (f >= 100e6) & (f <= 200e6)
    stopband = f <= 90e6
    pass_error = float(np.max(np.abs(dist_db[passband] - lump_db[passband])))
    stop_penalty = float(np.max(dist_db[stopband] - lump_db[stopband]))
    return pass_error, stop_penalty


@pytest.mark.parametrize(
    ("family", "order", "ripple"),
    [
        (ApproximationFamily.BUTTERWORTH, 3, None),
        (ApproximationFamily.CHEBYSHEV_TYPE_I, 3, 0.1),
        (ApproximationFamily.CHEBYSHEV_TYPE_I, 5, 0.1),
    ],
)
def test_highpass_matches_lumped_prototype(
    family: ApproximationFamily, order: int, ripple: float | None
) -> None:
    spec = _spec(family, order, ripple)
    design = design_distributed_highpass(spec, "FR4")
    assert len(design.circuit.elements) == order
    assert design.electrical_length_deg == pytest.approx(45.0)
    for element in design.circuit.elements:
        assert isinstance(element.stub_kind, MicrostripStubKind)
    assert design.circuit.elements[0].role is ElementRole.SERIES
    assert design.circuit.elements[0].stub_kind is MicrostripStubKind.OPEN
    assert design.circuit.elements[1].role is ElementRole.SHUNT
    assert design.circuit.elements[1].stub_kind is MicrostripStubKind.SHORT
    assert any("series stubs" in warning for warning in design.warnings)

    pass_error, stop_penalty = _compare(spec)
    assert pass_error < 1.0
    assert stop_penalty < 6.0
    assert design.meta["passband_error_db"] < 1.0
    assert design.meta["stopband_penalty_db"] < 6.0


def test_series_stub_abcd_and_skrf_agree() -> None:
    spec = _spec()
    design = design_distributed_highpass(spec, "FR4")
    sweep = SweepConfig(10e6, 250e6, 201, SweepSpacing.LOGARITHMIC)
    abcd = analyze_circuit(design.circuit, sweep, backend="abcd")
    skrf = analyze_circuit(design.circuit, sweep, backend="skrf")
    assert abcd.s21 == pytest.approx(skrf.s21, abs=1e-8)
    assert abcd.s11 == pytest.approx(skrf.s11, abs=1e-8)


def test_spice_export_handles_series_stubs() -> None:
    design = design_distributed_highpass(_spec(), "FR4")
    text = spice_netlist(design.circuit)
    assert "TST1" in text
    assert "TST2" in text
    assert "TST3" in text
    assert "RST1open" in text
    assert "RST2short" in text


def test_highpass_stress_uses_series_stub_impedance() -> None:
    design = design_distributed_highpass(_spec(), "FR4")
    report = compute_stress(design.circuit, frequency_hz=150e6, power_w=10.0)
    assert len(report.entries) == 3
    for entry in report.entries:
        assert np.isfinite(entry.v_peak_v)
        assert np.isfinite(entry.i_peak_a)
        assert entry.v_peak_v > 0.0
    assert report.entries[0].i_peak_a > 0.0


def test_shunt_highpass_is_microstrip_realizable() -> None:
    design = design_distributed_highpass_shunt(
        _spec(), "FR4", z0_min_ohm=10.0, z0_max_ohm=250.0
    )
    assert design.meta["realization"] == "shunt_stub_microstrip"
    assert design.meta["passband_error_db"] <= 2.0
    assert design.meta["min_stopband_db"] >= 20.0
    assert design.meta["stopband_penalty_db"] <= 25.0
    assert any("no series stubs" in warning for warning in design.warnings)
    for element in design.circuit.elements:
        if isinstance(element, MicrostripStubElement):
            assert element.role is ElementRole.SHUNT
            assert element.stub_kind is MicrostripStubKind.SHORT
        else:
            assert isinstance(element, MicrostripLineElement)
            assert element.role is ElementRole.SERIES
    net = spice_netlist(design.circuit)
    assert "TST1" in net and "TTL1" in net


def test_shunt_highpass_order5_is_exact_optimum_distributed() -> None:
    design = design_distributed_highpass_shunt(
        _spec(order=5), "FR4", z0_min_ohm=10.0, z0_max_ohm=250.0
    )
    assert design.meta["realization"] == "optimum_distributed_highpass"
    assert design.meta["stub_count"] == 5
    assert design.meta["response_order"] == 9
    assert design.meta["passband_error_db"] <= 2.0
    assert design.meta["min_stopband_db"] >= 20.0
    assert design.meta["passband_ripple_db"] <= 1.0
    assert design.meta["min_return_loss_db"] >= 10.0
    assert design.electrical_length_deg == pytest.approx(35.0)
    assert len(design.circuit.elements) == 9
    stubs = [
        element
        for element in design.circuit.elements
        if isinstance(element, MicrostripStubElement)
    ]
    lines = [
        element
        for element in design.circuit.elements
        if isinstance(element, MicrostripLineElement)
    ]
    assert len(stubs) == 5
    assert len(lines) == 4
    assert all(element.role is ElementRole.SHUNT for element in stubs)
    assert all(
        element.stub_kind is MicrostripStubKind.SHORT for element in stubs
    )
    assert all(element.role is ElementRole.SERIES for element in lines)
    assert all(element.angle_deg == pytest.approx(70.0) for element in lines)
    assert any(
        "optimum-distributed" in warning.lower()
        for warning in design.warnings
    )
    net = spice_netlist(design.circuit)
    assert all(f"TST{index}" in net for index in range(1, 6))
    assert all(f"TTL{index}" in net for index in range(1, 5))


def test_shunt_highpass_order5_warns_on_narrow_z0_range() -> None:
    design = design_distributed_highpass_shunt(
        _spec(order=5), "FR4", z0_min_ohm=50.0, z0_max_ohm=250.0
    )
    assert design.meta["realization"] == "optimum_distributed_highpass"
    assert any("outside the requested" in warning for warning in design.warnings)


def test_shunt_highpass_order5_stress_is_finite() -> None:
    design = design_distributed_highpass_shunt(
        _spec(order=5), "FR4", z0_min_ohm=10.0, z0_max_ohm=250.0
    )
    report = compute_stress(design.circuit, frequency_hz=150e6, power_w=10.0)
    assert len(report.entries) == 9
    for entry in report.entries:
        assert np.isfinite(entry.v_peak_v)
        assert np.isfinite(entry.i_peak_a)
        assert entry.v_peak_v >= 0.0
        assert entry.i_peak_a >= 0.0


def test_shunt_highpass_order5_abcd_and_skrf_agree() -> None:
    design = design_distributed_highpass_shunt(
        _spec(order=5), "FR4", z0_min_ohm=10.0, z0_max_ohm=250.0
    )
    sweep = SweepConfig(10e6, 250e6, 201, SweepSpacing.LOGARITHMIC)
    abcd = analyze_circuit(design.circuit, sweep, backend="abcd")
    skrf = analyze_circuit(design.circuit, sweep, backend="skrf")
    assert abcd.s21 == pytest.approx(skrf.s21, abs=1e-8)
    assert abcd.s11 == pytest.approx(skrf.s11, abs=1e-8)


def test_shunt_highpass_rejects_unsupported_order() -> None:
    with pytest.raises(DistributedSynthesisError, match="order 3.*order 5"):
        design_distributed_highpass_shunt(_spec(order=7), "FR4")


def test_shunt_highpass_order5_requires_chebyshev_ripple() -> None:
    with pytest.raises(DistributedSynthesisError, match="Chebyshev-I"):
        design_distributed_highpass_shunt(
            _spec(ApproximationFamily.BUTTERWORTH, 5, None), "FR4"
        )
    with pytest.raises(DistributedSynthesisError, match="0.1 dB"):
        design_distributed_highpass_shunt(_spec(order=5, ripple=0.01), "FR4")


def test_highpass_validation() -> None:
    with pytest.raises(DistributedSynthesisError):
        design_distributed_highpass(
            FilterSpec(
                family=ApproximationFamily.BUTTERWORTH,
                response=FilterResponse.LOW_PASS,
                order=3,
                cutoff_hz=100e6,
                cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
                z_source_ohm=50.0,
                z_load_ohm=50.0,
                topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
            ),
            "FR4",
        )
    with pytest.raises(DistributedSynthesisError):
        design_distributed_highpass(_spec(order=6), "FR4")
    with pytest.raises(DistributedSynthesisError):
        design_distributed_highpass(_spec(), "FR4", z0_min_ohm=100, z0_max_ohm=10)
    with pytest.raises(DistributedSynthesisError):
        design_distributed_highpass(
            FilterSpec(
                family=ApproximationFamily.CHEBYSHEV_TYPE_I,
                response=FilterResponse.BAND_PASS,
                order=3,
                f_center_hz=100e6,
                bandwidth_hz=10e6,
                cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
                z_source_ohm=50.0,
                z_load_ohm=50.0,
                topology_id=TopologyId.LADDER_BP_SERIES_RES_INPUT,
                passband_ripple_db=0.1,
            ),
            "FR4",
        )


def test_cli_distributed_highpass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "highpass.s2p"
    code = main(
        [
            "distributed",
            "--family",
            "chebyshev_type_i",
            "--response",
            "high_pass",
            "--order",
            "3",
            "--cutoff",
            "100M",
            "--ripple",
            "0.1",
            "--substrate",
            "FR4",
            "--export-s2p",
            str(out),
            "--json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["electrical_length_deg"] == 45.0
    assert [line["ref"] for line in payload["lines"]] == ["ST1", "ST2", "ST3"]
    assert payload["lines"][0]["role"] == "series"
    assert payload["lines"][0]["stub_kind"] == "open"
    assert payload["lines"][1]["role"] == "shunt"
    assert payload["lines"][1]["stub_kind"] == "short"
    assert out.is_file()
    assert read_sparameters(out).n_ports == 2


def test_cli_distributed_highpass_shunt(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "highpass_shunt.s2p"
    code = main(
        [
            "distributed",
            "--family",
            "chebyshev_type_i",
            "--response",
            "high_pass",
            "--order",
            "3",
            "--cutoff",
            "100M",
            "--ripple",
            "0.1",
            "--substrate",
            "FR4",
            "--realization",
            "shunt",
            "--export-s2p",
            str(out),
            "--json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["realization"] == "shunt_stub_microstrip"
    assert any(line["ref"].startswith("ST") for line in payload["lines"])
    assert any(line["ref"].startswith("TL") for line in payload["lines"])
    assert out.is_file()


def test_cli_distributed_highpass_shunt_order5(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "highpass_shunt_order5.s2p"
    code = main(
        [
            "distributed",
            "--family",
            "chebyshev_type_i",
            "--response",
            "high_pass",
            "--order",
            "5",
            "--cutoff",
            "100M",
            "--ripple",
            "0.1",
            "--substrate",
            "FR4",
            "--realization",
            "shunt",
            "--z0-min",
            "10",
            "--z0-max",
            "250",
            "--export-s2p",
            str(out),
            "--json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["realization"] == "optimum_distributed_highpass"
    assert sum(line["ref"].startswith("ST") for line in payload["lines"]) == 5
    assert sum(line["ref"].startswith("TL") for line in payload["lines"]) == 4
    assert payload["practicality"]["level"] == "impractical"
    assert payload["practicality"]["via_count"] == 5
    assert payload["practicality"]["board_length_mm"] > 1000.0
    assert out.is_file()
    assert read_sparameters(out).n_ports == 2
