"""Measured vs simulated system path comparison."""

from __future__ import annotations

from typing import cast

import numpy as np
import pytest

from filterdesk.analysis.types import AnalysisResult, SweepConfig, SweepSpacing
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.services.diplexer import (
    BandDiplexerConfig,
    DiplexerConfig,
    design_band_diplexer,
    design_diplexer,
)
from filterdesk.services.duplexer import DuplexerConfig, design_duplexer
from filterdesk.services.multiplexer import (
    MultiplexerBand,
    MultiplexerConfig,
    design_multiplexer,
)
from filterdesk.services.system_compare import (
    MeasurementPath,
    SystemCompareError,
    compare_system_paths,
    default_measurement_paths,
)
from filterdesk.services.system_rebuild import SystemDesign


def _design():
    return design_diplexer(
        DiplexerConfig(
            low_cutoff_hz=30e6,
            high_cutoff_hz=40e6,
            order=5,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(1e6, 200e6, 201, SweepSpacing.LOGARITHMIC),
    )


def _measured_from_path(design, from_port: int, to_port: int) -> AnalysisResult:
    network = design.network
    zeros = np.zeros_like(network.frequency_hz, dtype=np.complex128)
    return AnalysisResult(
        frequency_hz=network.frequency_hz,
        s11=network.s[:, from_port, from_port],
        s21=network.s[:, to_port, from_port],
        s12=network.s[:, from_port, to_port],
        s22=network.s[:, to_port, to_port],
        zin_ohm=zeros + 50.0,
        zout_ohm=zeros + 50.0,
        z0_source_ohm=50.0,
        z0_load_ohm=50.0,
        backend="measured",
    )


def _multiplexer():
    return design_multiplexer(
        MultiplexerConfig(
            bands=(
                MultiplexerBand("low", 14e6, 0.3e6),
                MultiplexerBand("high", 28e6, 0.5e6),
            ),
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(10e6, 32e6, 401, SweepSpacing.LOGARITHMIC),
    )


def _duplexer():
    return design_duplexer(
        DuplexerConfig(
            tx_center_hz=145e6,
            tx_bandwidth_hz=1e6,
            rx_center_hz=147e6,
            rx_bandwidth_hz=1e6,
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(140e6, 152e6, 401, SweepSpacing.LOGARITHMIC),
    )


def _band_diplexer():
    return design_band_diplexer(
        BandDiplexerConfig(
            low_center_hz=14e6,
            high_center_hz=21e6,
            low_bandwidth_hz=0.3e6,
            high_bandwidth_hz=0.5e6,
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(10e6, 25e6, 401, SweepSpacing.LOGARITHMIC),
    )


def test_default_paths_include_common_and_isolation() -> None:
    paths = default_measurement_paths(_design())
    labels = [path.label for path in paths]
    assert "Common → Low" in labels
    assert "Common → High" in labels
    assert "Low ↔ High" in labels


def test_identical_path_has_zero_error() -> None:
    design = _design()
    measured = _measured_from_path(design, 0, 1)
    results = compare_system_paths(design, {"Common → Low": measured})
    assert len(results) == 1
    assert results[0].compare.s21_db_rms_error < 1e-9
    assert results[0].compare.s11_db_rms_error < 1e-9


def test_multiplexer_paths_include_adjacent_isolation() -> None:
    paths = default_measurement_paths(_multiplexer())
    assert [path.label for path in paths] == [
        "Common → Low",
        "Common → High",
        "Low ↔ High",
    ]
    assert [(path.from_port, path.to_port) for path in paths] == [
        (0, 1),
        (0, 2),
        (1, 2),
    ]


def test_duplexer_paths_include_tx_rx_isolation() -> None:
    paths = default_measurement_paths(_duplexer())
    assert [path.label for path in paths] == [
        "Common → TX",
        "Common → RX",
        "TX ↔ RX",
    ]


def test_band_diplexer_paths_include_cross_band_isolation() -> None:
    paths = default_measurement_paths(_band_diplexer())
    assert [path.label for path in paths] == [
        "Common → Low",
        "Common → High",
        "Low ↔ High",
    ]


def test_unsupported_design_is_rejected() -> None:
    with pytest.raises(SystemCompareError, match="unsupported system design"):
        default_measurement_paths(cast(SystemDesign, object()))


def test_compare_requires_at_least_one_path() -> None:
    with pytest.raises(SystemCompareError, match="no measured paths"):
        compare_system_paths(_design(), {})


def test_compare_wraps_compare_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    design = _design()
    measured = _measured_from_path(design, 0, 1)

    def _fail(*args: object, **kwargs: object) -> None:
        raise ValueError("boom")

    monkeypatch.setattr(
        "filterdesk.services.system_compare.compare_results", _fail
    )
    with pytest.raises(SystemCompareError, match="Common → Low: boom"):
        compare_system_paths(design, {"Common → Low": measured})


@pytest.mark.parametrize(
    ("path", "match"),
    [
        (MeasurementPath("bad", -1, 1), "invalid from port: -1"),
        (MeasurementPath("bad", 0, 9), "invalid to port: 9"),
        (MeasurementPath("bad", 1, 1), "from and to ports must differ"),
    ],
)
def test_invalid_measurement_paths_are_rejected(
    monkeypatch: pytest.MonkeyPatch, path: MeasurementPath, match: str
) -> None:
    design = _design()
    measured = _measured_from_path(design, 0, 1)
    monkeypatch.setattr(
        "filterdesk.services.system_compare.default_measurement_paths",
        lambda _design: (path,),
    )
    with pytest.raises(SystemCompareError, match=match):
        compare_system_paths(design, {path.label: measured})
