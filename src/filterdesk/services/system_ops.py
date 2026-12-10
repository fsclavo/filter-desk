"""Shared operations for the system-design union.

This module is the single dispatch point for `SystemDesign`.  Consumers use
branches/specs/metrics helpers instead of repeating ``isinstance`` checks; a new
system topology only needs a dataclass and its registrations here.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum

import numpy as np
from numpy.typing import NDArray

from filterdesk.analysis.metrics import band_edges
from filterdesk.analysis.multiport import SParameters
from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.types import AnalysisResult
from filterdesk.domain.circuit import Circuit
from filterdesk.domain.specs import FilterSpec
from filterdesk.services.diplexer import (
    BandDiplexerDesign,
    DiplexerDesign,
    evaluate_band_diplexer,
    evaluate_diplexer,
)
from filterdesk.services.duplexer import DuplexerDesign, evaluate_duplexer
from filterdesk.services.multiplexer import MultiplexerDesign, evaluate_multiplexer

type SystemDesign = (
    DiplexerDesign | BandDiplexerDesign | DuplexerDesign | MultiplexerDesign
)


class SystemKind(StrEnum):
    DIPLEXER = "diplexer"
    BAND_DIPLEXER = "band_diplexer"
    DUPLEXER = "duplexer"
    MULTIPLEXER = "multiplexer"


@dataclass(frozen=True, slots=True)
class SystemMetricsSnapshot:
    """Uniform metric view used by Monte-Carlo and sensitivity."""

    isolation_db: float | None
    insertion_db: float | None
    out_of_band_db: float | None


def kind(design: SystemDesign) -> SystemKind:
    """Return the concrete system kind without exposing type checks to callers."""
    match design:
        case MultiplexerDesign():
            return SystemKind.MULTIPLEXER
        case DuplexerDesign():
            return SystemKind.DUPLEXER
        case BandDiplexerDesign():
            return SystemKind.BAND_DIPLEXER
        case DiplexerDesign():
            return SystemKind.DIPLEXER
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def branches(design: SystemDesign) -> tuple[tuple[str, Circuit], ...]:
    """Return ``(label, circuit)`` in the canonical port order."""
    match design:
        case MultiplexerDesign():
            return tuple(
                (band.label.capitalize(), circuit)
                for band, circuit in zip(design.bands, design.circuits, strict=True)
            )
        case DuplexerDesign():
            return (("TX", design.tx_circuit), ("RX", design.rx_circuit))
        case BandDiplexerDesign() | DiplexerDesign():
            return (("Low", design.low_circuit), ("High", design.high_circuit))
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def specs(design: SystemDesign) -> tuple[FilterSpec, ...]:
    """Return branch specifications in the same order as :func:`branches`."""
    match design:
        case MultiplexerDesign():
            return design.specs
        case DuplexerDesign():
            return (design.tx_spec, design.rx_spec)
        case BandDiplexerDesign() | DiplexerDesign():
            return (design.low_spec, design.high_spec)
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def branch_analyses(
    design: SystemDesign,
) -> tuple[tuple[str, AnalysisResult], ...]:
    """Return ``(label, analysis)`` in the same order as :func:`branches`."""
    match design:
        case MultiplexerDesign():
            return tuple(
                (band.label.capitalize(), analysis)
                for band, analysis in zip(design.bands, design.analyses, strict=True)
            )
        case DuplexerDesign():
            return (("TX", design.tx_analysis), ("RX", design.rx_analysis))
        case BandDiplexerDesign() | DiplexerDesign():
            return (("Low", design.low_analysis), ("High", design.high_analysis))
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def port_labels(design: SystemDesign) -> tuple[str, ...]:
    """Return the common port label followed by every branch label."""
    return ("Common", *(label for label, _ in branches(design)))


def with_branches(design: SystemDesign, circuits: tuple[Circuit, ...]) -> SystemDesign:
    """Replace branch circuits without reanalyzing or rebuilding metrics."""
    match design:
        case MultiplexerDesign():
            if len(circuits) != len(design.circuits):
                raise ValueError("multiplexer branch count changed")
            return replace(design, circuits=circuits)
        case DuplexerDesign():
            if len(circuits) != 2:
                raise ValueError("duplexer needs TX and RX circuits")
            return replace(design, tx_circuit=circuits[0], rx_circuit=circuits[1])
        case BandDiplexerDesign() | DiplexerDesign():
            if len(circuits) != 2:
                raise ValueError("diplexer needs low and high circuits")
            return replace(
                design,
                low_circuit=circuits[0],
                high_circuit=circuits[1],
            )
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def metrics_snapshot(design: SystemDesign) -> SystemMetricsSnapshot:
    """Flatten the per-kind metrics into the three values used by engines."""
    match design:
        case DuplexerDesign():
            duplexer_metrics = design.metrics
            return SystemMetricsSnapshot(
                isolation_db=duplexer_metrics.worst_isolation_db,
                insertion_db=_max_optional(
                    duplexer_metrics.tx_insertion_loss_db,
                    duplexer_metrics.rx_insertion_loss_db,
                ),
                out_of_band_db=None,
            )
        case MultiplexerDesign():
            return SystemMetricsSnapshot(
                isolation_db=None,
                insertion_db=_max_optional(
                    *(band.insertion_loss_db for band in design.metrics.bands)
                ),
                out_of_band_db=_max_optional(
                    *(band.out_of_band_db for band in design.metrics.bands)
                ),
            )
        case BandDiplexerDesign() | DiplexerDesign():
            diplexer_metrics = design.metrics
            return SystemMetricsSnapshot(
                isolation_db=None,
                insertion_db=_max_optional(
                    diplexer_metrics.low_insertion_loss_db,
                    diplexer_metrics.high_insertion_loss_db,
                ),
                out_of_band_db=_max_optional(
                    diplexer_metrics.low_out_of_band_db,
                    diplexer_metrics.high_out_of_band_db,
                ),
            )
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def default_isolation_target(design: SystemDesign) -> float | None:
    """Return the design's own isolation target, when it has one."""
    match design:
        case DuplexerDesign():
            return design.config.min_isolation_db
        case _:
            return None


def isolation_curve(design: SystemDesign) -> NDArray[np.float64] | None:
    """Return the worst pairwise isolation magnitude for the combined network."""
    network = design.network
    if network.n_ports < 3:
        return None
    if network.n_ports == 3:
        return np.asarray(np.abs(network.s[:, 2, 1]), dtype=np.float64)
    pairs = [
        np.abs(network.s[:, column, row])
        for row in range(1, network.n_ports)
        for column in range(row + 1, network.n_ports)
    ]
    if not pairs:
        return None
    return np.asarray(np.maximum.reduce(pairs), dtype=np.float64)


def rebuild_system_design(
    design: SystemDesign, circuits: tuple[Circuit, ...]
) -> SystemDesign:
    """Reanalyze ``circuits`` on the stored sweep and rebuild the N-port."""
    match design:
        case MultiplexerDesign():
            if len(circuits) != len(design.circuits):
                raise ValueError("multiplexer branch count changed")
            analyses = tuple(
                analyze_circuit(circuit, design.sweep, backend=_backend(analysis))
                for circuit, analysis in zip(circuits, design.analyses, strict=True)
            )
            network = SParameters.parallel_branches(
                tuple(SParameters.from_analysis(analysis) for analysis in analyses)
            )
            return replace(
                design,
                circuits=circuits,
                analyses=analyses,
                network=network,
                metrics=evaluate_multiplexer(
                    network,
                    design.bands,
                    [band_edges(spec) for spec in design.specs],
                ),
            )
        case DuplexerDesign():
            if len(circuits) != 2:
                raise ValueError("duplexer needs TX and RX circuits")
            tx_analysis = analyze_circuit(
                circuits[0], design.sweep, backend=_backend(design.tx_analysis)
            )
            rx_analysis = analyze_circuit(
                circuits[1], design.sweep, backend=_backend(design.rx_analysis)
            )
            network = SParameters.parallel_branches(
                (
                    SParameters.from_analysis(tx_analysis),
                    SParameters.from_analysis(rx_analysis),
                )
            )
            return replace(
                design,
                tx_circuit=circuits[0],
                rx_circuit=circuits[1],
                tx_analysis=tx_analysis,
                rx_analysis=rx_analysis,
                network=network,
                metrics=evaluate_duplexer(
                    network,
                    design.metrics.tx_band_hz,
                    design.metrics.rx_band_hz,
                    target_isolation_db=design.config.min_isolation_db,
                    max_insertion_loss_db=design.config.max_insertion_loss_db,
                ),
            )
        case BandDiplexerDesign():
            low_analysis, high_analysis, network = _diplexer_network(design, circuits)
            return replace(
                design,
                low_circuit=circuits[0],
                high_circuit=circuits[1],
                low_analysis=low_analysis,
                high_analysis=high_analysis,
                network=network,
                metrics=evaluate_band_diplexer(network, design.config),
            )
        case DiplexerDesign():
            low_analysis, high_analysis, network = _diplexer_network(design, circuits)
            return replace(
                design,
                low_circuit=circuits[0],
                high_circuit=circuits[1],
                low_analysis=low_analysis,
                high_analysis=high_analysis,
                network=network,
                metrics=evaluate_diplexer(network, design.config),
            )
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def rebuild_system_with_circuit(
    design: SystemDesign, index: int, circuit: Circuit
) -> SystemDesign:
    """Reanalyze one branch and rebuild the combined network/metrics."""
    match design:
        case MultiplexerDesign():
            if not 0 <= index < len(design.circuits):
                raise ValueError("multiplexer branch index out of range")
            analyses = list(design.analyses)
            analyses[index] = analyze_circuit(
                circuit, design.sweep, backend=_backend(analyses[index])
            )
            circuits = list(design.circuits)
            circuits[index] = circuit
            network = SParameters.parallel_branches(
                tuple(SParameters.from_analysis(item) for item in analyses)
            )
            return replace(
                design,
                circuits=tuple(circuits),
                analyses=tuple(analyses),
                network=network,
                metrics=evaluate_multiplexer(
                    network,
                    design.bands,
                    [band_edges(spec) for spec in design.specs],
                ),
            )
        case DuplexerDesign():
            if index not in (0, 1):
                raise ValueError("duplexer branch index must be 0 or 1")
            tx_circuit = circuit if index == 0 else design.tx_circuit
            rx_circuit = circuit if index == 1 else design.rx_circuit
            tx_analysis = (
                analyze_circuit(
                    circuit, design.sweep, backend=_backend(design.tx_analysis)
                )
                if index == 0
                else design.tx_analysis
            )
            rx_analysis = (
                analyze_circuit(
                    circuit, design.sweep, backend=_backend(design.rx_analysis)
                )
                if index == 1
                else design.rx_analysis
            )
            network = SParameters.parallel_branches(
                (
                    SParameters.from_analysis(tx_analysis),
                    SParameters.from_analysis(rx_analysis),
                )
            )
            return replace(
                design,
                tx_circuit=tx_circuit,
                rx_circuit=rx_circuit,
                tx_analysis=tx_analysis,
                rx_analysis=rx_analysis,
                network=network,
                metrics=evaluate_duplexer(
                    network,
                    design.metrics.tx_band_hz,
                    design.metrics.rx_band_hz,
                    target_isolation_db=design.config.min_isolation_db,
                    max_insertion_loss_db=design.config.max_insertion_loss_db,
                ),
            )
        case BandDiplexerDesign() | DiplexerDesign():
            if index not in (0, 1):
                raise ValueError("diplexer branch index must be 0 or 1")
            low_circuit = circuit if index == 0 else design.low_circuit
            high_circuit = circuit if index == 1 else design.high_circuit
            low_analysis = (
                analyze_circuit(
                    circuit, design.sweep, backend=_backend(design.low_analysis)
                )
                if index == 0
                else design.low_analysis
            )
            high_analysis = (
                analyze_circuit(
                    circuit, design.sweep, backend=_backend(design.high_analysis)
                )
                if index == 1
                else design.high_analysis
            )
            network = SParameters.parallel_branches(
                (
                    SParameters.from_analysis(low_analysis),
                    SParameters.from_analysis(high_analysis),
                )
            )
            metrics = (
                evaluate_band_diplexer(network, design.config)
                if isinstance(design, BandDiplexerDesign)
                else evaluate_diplexer(network, design.config)
            )
            return replace(
                design,
                low_circuit=low_circuit,
                high_circuit=high_circuit,
                low_analysis=low_analysis,
                high_analysis=high_analysis,
                network=network,
                metrics=metrics,
            )
    raise TypeError(f"unsupported system design: {type(design).__name__}")


def _diplexer_network(
    design: BandDiplexerDesign | DiplexerDesign,
    circuits: tuple[Circuit, ...],
) -> tuple[AnalysisResult, AnalysisResult, SParameters]:
    if len(circuits) != 2:
        raise ValueError("diplexer needs low and high circuits")
    low_analysis = analyze_circuit(
        circuits[0], design.sweep, backend=_backend(design.low_analysis)
    )
    high_analysis = analyze_circuit(
        circuits[1], design.sweep, backend=_backend(design.high_analysis)
    )
    network = SParameters.parallel_branches(
        (
            SParameters.from_analysis(low_analysis),
            SParameters.from_analysis(high_analysis),
        )
    )
    return low_analysis, high_analysis, network


def _backend(analysis: object) -> str:
    return str(getattr(analysis, "backend", "") or "abcd")


def _max_optional(*values: float | None) -> float | None:
    present = [value for value in values if value is not None]
    return max(present) if present else None


__all__ = [
    "SystemDesign",
    "SystemKind",
    "SystemMetricsSnapshot",
    "branch_analyses",
    "branches",
    "default_isolation_target",
    "isolation_curve",
    "kind",
    "metrics_snapshot",
    "port_labels",
    "rebuild_system_design",
    "rebuild_system_with_circuit",
    "specs",
    "with_branches",
]
