"""Shared SystemDesign dispatch: branches, specs, metrics and rebuild."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

import pytest

from filterdesk.analysis.types import SweepConfig, SweepSpacing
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
from filterdesk.services.system_ops import (
    SystemDesign,
    SystemKind,
    branch_analyses,
    branches,
    default_isolation_target,
    isolation_curve,
    kind,
    metrics_snapshot,
    port_labels,
    rebuild_system_design,
    rebuild_system_with_circuit,
    specs,
    with_branches,
)


def _diplexer() -> SystemDesign:
    return design_diplexer(
        DiplexerConfig(
            low_cutoff_hz=30e6,
            high_cutoff_hz=40e6,
            order=5,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(1e6, 200e6, 101, SweepSpacing.LOGARITHMIC),
    )


def _band_diplexer() -> SystemDesign:
    return design_band_diplexer(
        BandDiplexerConfig(
            low_center_hz=14e6,
            high_center_hz=28e6,
            low_bandwidth_hz=0.5e6,
            high_bandwidth_hz=1e6,
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(10e6, 32e6, 101, SweepSpacing.LOGARITHMIC),
    )


def _duplexer() -> SystemDesign:
    return design_duplexer(
        DuplexerConfig(
            tx_center_hz=145e6,
            tx_bandwidth_hz=1e6,
            rx_center_hz=147e6,
            rx_bandwidth_hz=1e6,
            order=4,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
            min_isolation_db=60.0,
        ),
        SweepConfig(140e6, 152e6, 101, SweepSpacing.LOGARITHMIC),
    )


def _multiplexer() -> SystemDesign:
    return design_multiplexer(
        MultiplexerConfig(
            bands=(
                MultiplexerBand("low", 14e6, 0.3e6),
                MultiplexerBand("mid", 21e6, 0.5e6),
                MultiplexerBand("high", 28e6, 0.5e6),
            ),
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(10e6, 32e6, 101, SweepSpacing.LOGARITHMIC),
    )


CASES: tuple[tuple[Callable[[], SystemDesign], SystemKind, list[str]], ...] = (
    (_diplexer, SystemKind.DIPLEXER, ["Low", "High"]),
    (_band_diplexer, SystemKind.BAND_DIPLEXER, ["Low", "High"]),
    (_duplexer, SystemKind.DUPLEXER, ["TX", "RX"]),
    (_multiplexer, SystemKind.MULTIPLEXER, ["Low", "Mid", "High"]),
)


@pytest.mark.parametrize(("factory", "expected_kind", "labels"), CASES)
def test_branches_specs_and_analyses_are_uniform(
    factory: Callable[[], SystemDesign],
    expected_kind: SystemKind,
    labels: list[str],
) -> None:
    design = factory()
    assert kind(design) is expected_kind
    assert [label for label, _circuit in branches(design)] == labels
    assert len(specs(design)) == len(labels)
    assert [label for label, _analysis in branch_analyses(design)] == labels
    assert list(port_labels(design)) == ["Common", *labels]


@pytest.mark.parametrize(("factory", "expected_kind", "labels"), CASES)
def test_with_branches_preserves_type_and_order(
    factory: Callable[[], SystemDesign],
    expected_kind: SystemKind,
    labels: list[str],
) -> None:
    design = factory()
    circuits = tuple(circuit for _label, circuit in branches(design))
    replacement = with_branches(design, circuits)
    assert kind(replacement) is expected_kind
    assert [label for label, _circuit in branches(replacement)] == labels


@pytest.mark.parametrize(("factory", "expected_kind", "labels"), CASES)
def test_rebuild_reanalyzes_all_branches(
    factory: Callable[[], SystemDesign],
    expected_kind: SystemKind,
    labels: list[str],
) -> None:
    design = factory()
    circuits = tuple(circuit for _label, circuit in branches(design))
    rebuilt = rebuild_system_design(design, circuits)
    assert kind(rebuilt) is expected_kind
    assert [label for label, _circuit in branches(rebuilt)] == labels
    assert rebuilt.network.n_ports == len(labels) + 1
    assert [label for label, _analysis in branch_analyses(rebuilt)] == labels


@pytest.mark.parametrize(("factory", "expected_kind", "labels"), CASES)
def test_rebuild_one_branch_keeps_network_shape(
    factory: Callable[[], SystemDesign],
    expected_kind: SystemKind,
    labels: list[str],
) -> None:
    design = factory()
    first_circuit = branches(design)[0][1]
    rebuilt = rebuild_system_with_circuit(design, 0, first_circuit)
    assert kind(rebuilt) is expected_kind
    assert rebuilt.network.n_ports == len(labels) + 1


@pytest.mark.parametrize(("factory", "expected_kind", "labels"), CASES)
def test_metrics_snapshot_and_isolation_curve(
    factory: Callable[[], SystemDesign],
    expected_kind: SystemKind,
    labels: list[str],
) -> None:
    design = factory()
    snapshot = metrics_snapshot(design)
    assert snapshot.insertion_db is not None
    if expected_kind is SystemKind.DUPLEXER:
        assert snapshot.isolation_db is not None
        assert snapshot.out_of_band_db is None
        assert default_isolation_target(design) == 60.0
    else:
        assert snapshot.isolation_db is None
        assert default_isolation_target(design) is None
    curve = isolation_curve(design)
    assert curve is not None
    assert curve.shape == (design.network.n_points,)


def test_unsupported_design_is_rejected() -> None:
    unsupported = cast(SystemDesign, object())
    with pytest.raises(TypeError, match="unsupported system design"):
        kind(unsupported)
    with pytest.raises(TypeError, match="unsupported system design"):
        branches(unsupported)
    with pytest.raises(TypeError, match="unsupported system design"):
        with_branches(unsupported, ())
