"""Coaxial cavity geometry and unloaded-Q estimate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from filterdesk.__main__ import main
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.io.touchstone import read_sparameters
from filterdesk.services.cavity import (
    CavityFilterConfig,
    design_cavity_filter,
)
from filterdesk.services.cavity_physical import (
    CavityPhysicalError,
    CavityWave,
    CoaxialCavityConfig,
    design_coaxial_cavity,
)

_C0 = 299_792_458.0


def _filter_design(order: int = 3, qu: float | None = None):
    return design_cavity_filter(
        CavityFilterConfig(
            center_hz=145e6,
            bandwidth_hz=1e6,
            order=order,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
            qu=qu,
        ),
        SweepConfig(135e6, 155e6, 401, SweepSpacing.LINEAR),
    )


def test_quarter_wave_geometry_and_q() -> None:
    design = design_coaxial_cavity(
        _filter_design(), CoaxialCavityConfig(outer_diameter_mm=50.0)
    )
    expected_length = _C0 / (4.0 * 145e6)
    assert design.inner_diameter_mm == pytest.approx(21.7299, abs=0.01)
    assert design.length_mm == pytest.approx(expected_length * 1000.0)
    assert design.characteristic_impedance_ohm == pytest.approx(50.0, abs=1e-9)
    assert design.tuning_gap_mm is None
    assert design.overall_height_mm == pytest.approx(design.length_mm)
    assert design.conductor_q == pytest.approx(2300.0, rel=0.01)
    assert design.unloaded_q == pytest.approx(design.conductor_q)
    assert design.estimated_center_il_db > 0.0
    assert len(design.coupling_targets) == 2
    assert design.coupling_targets[0].coupling_bandwidth_hz == pytest.approx(
        0.0063391043 * 145e6
    )
    assert any("Coupling hardware" in warning for warning in design.warnings)
    assert any("No EM or VNA" in warning for warning in design.warnings)


def test_length_and_gap_are_consistent() -> None:
    by_length = design_coaxial_cavity(
        _filter_design(),
        CoaxialCavityConfig(outer_diameter_mm=50.0, length_mm=400.0),
    )
    assert by_length.tuning_gap_mm is not None
    assert by_length.tuning_gap_mm == pytest.approx(0.40325, abs=0.001)
    assert by_length.overall_height_mm == pytest.approx(
        by_length.length_mm + by_length.tuning_gap_mm
    )

    by_gap = design_coaxial_cavity(
        _filter_design(),
        CoaxialCavityConfig(
            outer_diameter_mm=50.0, tuning_gap_mm=by_length.tuning_gap_mm
        ),
    )
    assert by_gap.length_mm == pytest.approx(400.0, abs=0.01)
    assert by_gap.tuning_capacitance_pf == pytest.approx(
        by_length.tuning_capacitance_pf, rel=1e-9
    )


def test_inner_diameter_and_z0_warning() -> None:
    matched = design_coaxial_cavity(
        _filter_design(),
        CoaxialCavityConfig(
            outer_diameter_mm=50.0, inner_diameter_mm=21.7299104
        ),
    )
    assert matched.characteristic_impedance_ohm == pytest.approx(50.0, abs=1e-6)
    assert not any("Specified inner diameter" in w for w in matched.warnings)

    mismatched = design_coaxial_cavity(
        _filter_design(),
        CoaxialCavityConfig(outer_diameter_mm=50.0, inner_diameter_mm=20.0),
    )
    assert mismatched.characteristic_impedance_ohm > 50.0
    assert any("Specified inner diameter" in w for w in mismatched.warnings)


def test_half_wave_and_dielectric_loss() -> None:
    half = design_coaxial_cavity(
        _filter_design(),
        CoaxialCavityConfig(outer_diameter_mm=50.0, wave=CavityWave.HALF),
    )
    assert half.length_mm == pytest.approx(1000.0 * _C0 / (2.0 * 145e6))
    assert half.tuning_gap_mm is None
    assert any("Half-wave tuning" in warning for warning in half.warnings)

    lossy = design_coaxial_cavity(
        _filter_design(),
        CoaxialCavityConfig(
            outer_diameter_mm=50.0,
            dielectric_er=2.1,
            loss_tangent=0.001,
        ),
    )
    assert lossy.dielectric_q == pytest.approx(1000.0)
    assert lossy.unloaded_q < lossy.conductor_q
    assert lossy.length_mm < half.length_mm


def test_invalid_physical_config() -> None:
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(outer_diameter_mm=0.0)
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(outer_diameter_mm=50.0, inner_diameter_mm=50.0)
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(outer_diameter_mm=50.0, z0_ohm=0.0)
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(outer_diameter_mm=50.0, dielectric_er=0.9)
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(outer_diameter_mm=50.0, loss_tangent=-0.1)
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(outer_diameter_mm=50.0, tuning_gap_mm=0.0)
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(outer_diameter_mm=50.0, length_mm=0.0)
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(
            outer_diameter_mm=50.0, length_mm=400.0, tuning_gap_mm=1.0
        )
    with pytest.raises(CavityPhysicalError):
        CoaxialCavityConfig(
            outer_diameter_mm=50.0,
            wave=CavityWave.HALF,
            tuning_gap_mm=1.0,
        )
    with pytest.raises(CavityPhysicalError):
        design_coaxial_cavity(
            _filter_design(),
            CoaxialCavityConfig(outer_diameter_mm=50.0, length_mm=600.0),
        )


def test_cli_cavity_physical_json_and_s2p(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "physical.s2p"
    physical_out = tmp_path / "physical.json"
    code = main(
        [
            "cavity",
            "--center",
            "145M",
            "--bandwidth",
            "1M",
            "--order",
            "3",
            "--physical",
            "--outer-diameter",
            "50",
            "--length",
            "400",
            "--physical-output",
            str(physical_out),
            "--output",
            str(out),
            "--json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    physical = payload["physical"]
    assert physical["kind"] == "coaxial-cavity"
    assert physical["inner_diameter_mm"] == pytest.approx(21.7299, abs=0.01)
    assert physical["tuning_gap_mm"] == pytest.approx(0.40325, abs=0.001)
    assert physical["unloaded_q"] > 2000.0
    assert payload["s2p_qu"] == pytest.approx(physical["unloaded_q"])
    assert any("Coupling hardware" in w for w in payload["warnings"])
    assert physical_out.is_file()
    assert read_sparameters(out).n_ports == 2
    written = json.loads(physical_out.read_text(encoding="utf-8"))
    assert written["kind"] == "coaxial-cavity"


def test_cli_cavity_physical_text(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(
        [
            "cavity",
            "--center",
            "145M",
            "--bandwidth",
            "1M",
            "--order",
            "3",
            "--tuning-gap",
            "1",
            "--output",
            str(tmp_path / "physical_text.s2p"),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "Coaxial λ/4 cavity" in captured.out
    assert "coupling 1-2" in captured.out
    assert "using the estimated physical Qu" in captured.out
    assert "warning:" in captured.err
    assert "Wrote" in captured.err
