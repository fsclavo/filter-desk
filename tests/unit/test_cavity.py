"""Cavity coupling-matrix synthesis and CLI."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from filterdesk.__main__ import main
from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.io.touchstone import read_sparameters
from filterdesk.services.cavity import (
    CavityFilterConfig,
    CavityFilterError,
    design_cavity_filter,
)
from filterdesk.synthesis import synthesize
from filterdesk.synthesis.families.butterworth import butterworth_g_values
from filterdesk.synthesis.families.chebyshev_i import chebyshev_type_i_g_values


def _sweep() -> SweepConfig:
    return SweepConfig(80e6, 120e6, 801, SweepSpacing.LOGARITHMIC)


def _lumped(
    family: ApproximationFamily, order: int, ripple_db: float | None = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    spec = FilterSpec(
        family=family,
        response=FilterResponse.BAND_PASS,
        order=order,
        f_center_hz=100e6,
        bandwidth_hz=10e6,
        cutoff_definition=(
            CutoffDefinition.RIPPLE_EDGE
            if family is ApproximationFamily.CHEBYSHEV_TYPE_I
            else CutoffDefinition.HALF_POWER_3DB
        ),
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_BP_SERIES_RES_INPUT,
        passband_ripple_db=ripple_db,
    )
    result = analyze_circuit(synthesize(spec).circuit, _sweep())
    return result.s11, result.s21, result.s12, result.s22


def test_butterworth_couplings_and_qe() -> None:
    config = CavityFilterConfig(
        center_hz=100e6,
        bandwidth_hz=10e6,
        order=3,
        family=ApproximationFamily.BUTTERWORTH,
    )
    design = design_cavity_filter(config, _sweep())
    assert design.g_values == butterworth_g_values(3)
    expected_k = 0.1 / math.sqrt(2.0)
    assert [coupling.k for coupling in design.couplings] == pytest.approx(
        [expected_k, expected_k]
    )
    assert design.qe_in == pytest.approx(10.0)
    assert design.qe_out == pytest.approx(10.0)
    expected_m = 1.0 / math.sqrt(2.0)
    assert np.asarray(design.coupling_matrix) == pytest.approx(
        np.array(
            [
                [0.0, expected_m, 0.0],
                [expected_m, 0.0, expected_m],
                [0.0, expected_m, 0.0],
            ]
        )
    )
    assert design.center_il_db == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize("order", [3, 4, 5])
def test_coupling_values_match_prototype(order: int) -> None:
    ripple = 0.1
    g = chebyshev_type_i_g_values(order, ripple)
    design = design_cavity_filter(
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=10e6,
            order=order,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=ripple,
        ),
        _sweep(),
    )
    fbw = 0.1
    expected_k = [
        fbw / math.sqrt(g[index] * g[index + 1])
        for index in range(1, order)
    ]
    assert [coupling.k for coupling in design.couplings] == pytest.approx(
        expected_k
    )
    assert design.qe_in == pytest.approx(g[0] * g[1] / fbw)
    assert design.qe_out == pytest.approx(g[order] * g[order + 1] / fbw)


@pytest.mark.parametrize(
    ("family", "order", "ripple"),
    [
        (ApproximationFamily.BUTTERWORTH, 3, None),
        (ApproximationFamily.BUTTERWORTH, 4, None),
        (ApproximationFamily.CHEBYSHEV_TYPE_I, 3, 0.1),
        (ApproximationFamily.CHEBYSHEV_TYPE_I, 4, 0.1),
        (ApproximationFamily.CHEBYSHEV_TYPE_I, 5, 0.1),
    ],
)
def test_response_matches_lumped_bpf(
    family: ApproximationFamily, order: int, ripple: float | None
) -> None:
    design = design_cavity_filter(
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=10e6,
            order=order,
            family=family,
            ripple_db=ripple,
        ),
        _sweep(),
    )
    s11, s21, s12, s22 = _lumped(family, order, ripple)
    assert design.network.s[:, 0, 0] == pytest.approx(s11, abs=1e-12)
    assert design.network.s[:, 1, 0] == pytest.approx(s21, abs=1e-12)
    assert design.network.s[:, 0, 1] == pytest.approx(s12, abs=1e-12)
    assert design.network.s[:, 1, 1] == pytest.approx(s22, abs=1e-12)


def test_passivity_and_reciprocity() -> None:
    for qu in (None, 500.0):
        design = design_cavity_filter(
            CavityFilterConfig(
                center_hz=100e6,
                bandwidth_hz=10e6,
                order=4,
                family=ApproximationFamily.CHEBYSHEV_TYPE_I,
                ripple_db=0.1,
                qu=qu,
            ),
            _sweep(),
        )
        s11 = design.network.s[:, 0, 0]
        s21 = design.network.s[:, 1, 0]
        assert np.all(np.abs(s11) ** 2 + np.abs(s21) ** 2 <= 1.0 + 1e-12)
        assert design.network.s[:, 0, 1] == pytest.approx(s21, abs=1e-15)


def test_finite_qu_insertion_loss_and_single_resonator() -> None:
    single = design_cavity_filter(
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=10e6,
            order=1,
            family=ApproximationFamily.BUTTERWORTH,
            qu=100.0,
        ),
        _sweep(),
    )
    expected = -20.0 * math.log10(1.0 / 1.1)
    assert single.couplings == ()
    assert single.center_il_db == pytest.approx(expected, abs=1e-12)

    high = design_cavity_filter(
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=10e6,
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
            qu=1000.0,
        ),
        _sweep(),
    )
    low = design_cavity_filter(
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=10e6,
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
            qu=500.0,
        ),
        _sweep(),
    )
    assert 0.0 < high.center_il_db < low.center_il_db
    center = int(np.argmin(np.abs(low.network.frequency_hz - 100e6)))
    expected_low = -20.0 * np.log10(abs(low.network.s[center, 1, 0]))
    assert low.center_il_db == pytest.approx(expected_low, abs=1e-5)


def test_high_order_response_is_finite() -> None:
    design = design_cavity_filter(
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=1e6,
            order=12,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
            qu=5000.0,
        ),
        _sweep(),
    )
    assert len(design.couplings) == 11
    assert len(design.coupling_matrix) == 12
    assert np.all(np.isfinite(design.network.s))
    assert design.center_il_db > 0.0


def test_invalid_cavity_config() -> None:
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(center_hz=0.0, bandwidth_hz=1e6)
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(center_hz=100e6, bandwidth_hz=0.0)
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(center_hz=100e6, bandwidth_hz=200e6)
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(center_hz=100e6, bandwidth_hz=1e6, order=0)
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(center_hz=100e6, bandwidth_hz=1e6, order=13)
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=1e6,
            family=ApproximationFamily.ELLIPTIC,
        )
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(
            center_hz=100e6,
            bandwidth_hz=1e6,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=None,
        )
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(center_hz=100e6, bandwidth_hz=1e6, qu=0.0)
    with pytest.raises(CavityFilterError):
        CavityFilterConfig(center_hz=100e6, bandwidth_hz=1e6, z0_ohm=0.0)


def test_cli_cavity_json_and_s2p(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "cavity.s2p"
    code = main(
        [
            "cavity",
            "--center",
            "100M",
            "--bandwidth",
            "1M",
            "--order",
            "3",
            "--family",
            "chebyshev_type_i",
            "--ripple",
            "0.1",
            "--qu",
            "500",
            "--points",
            "101",
            "--output",
            str(out),
            "--json",
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert out.exists()
    payload = json.loads(captured.out)
    assert payload["kind"] == "cavity"
    assert payload["order"] == 3
    assert payload["family"] == "chebyshev_type_i"
    assert payload["ripple_db"] == 0.1
    assert payload["qu"] == 500.0
    assert len(payload["couplings"]) == 2
    assert payload["couplings"][0]["k"] > 0.0
    assert payload["qe_in"] > 0.0
    assert payload["center_il_db"] > 0.0
    assert payload["n_points"] == 101
    network = read_sparameters(out)
    assert network.n_ports == 2
    assert network.n_points == 101
    center = int(np.argmin(np.abs(network.frequency_hz - 100e6)))
    assert 20.0 * np.log10(abs(network.s[center, 1, 0])) == pytest.approx(
        -payload["center_il_db"], abs=1e-9
    )


def test_cli_cavity_text_and_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "text.s2p"
    code = main(
        [
            "cavity",
            "--center",
            "100M",
            "--bandwidth",
            "1M",
            "--order",
            "3",
            "--family",
            "butterworth",
            "--points",
            "11",
            "--output",
            str(out),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "Cavity coupling-matrix BPF" in captured.out
    assert "k12" in captured.out
    assert "warning:" in captured.err
    assert out.exists()

    bad = main(
        [
            "cavity",
            "--center",
            "100M",
            "--bandwidth",
            "1M",
            "--order",
            "0",
            "--output",
            str(tmp_path / "bad.s2p"),
        ]
    )
    assert bad == 2
    assert "error:" in capsys.readouterr().err
