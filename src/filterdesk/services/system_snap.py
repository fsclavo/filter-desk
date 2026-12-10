"""Snap system branches to E-series and rebuild the combined response."""

from __future__ import annotations

from dataclasses import dataclass

from filterdesk.components_std import ESeries, SnapReport, SnapStrategy, snap_circuit
from filterdesk.services.system_ops import (
    SystemDesign,
    branches,
    rebuild_system_design,
)


@dataclass(frozen=True, slots=True)
class SystemSnapResult:
    design: SystemDesign
    reports: tuple[SnapReport, ...]
    series: ESeries
    strategy: SnapStrategy

    @property
    def max_delta_pct(self) -> float:
        return max((report.max_delta_pct for report in self.reports), default=0.0)

    @property
    def changed(self) -> bool:
        return any(report.entries for report in self.reports)


def snap_system_design(
    design: SystemDesign,
    series: ESeries | str,
    strategy: SnapStrategy | str = SnapStrategy.PRESERVE_LC_RESONANCES,
) -> SystemSnapResult:
    """Snap every branch and recompute the combined metrics on the same sweep."""
    series_enum = ESeries(series)
    strategy_enum = SnapStrategy(strategy)
    snapped = [
        snap_circuit(circuit, series_enum, strategy_enum)
        for _label, circuit in branches(design)
    ]
    circuits = tuple(circuit for circuit, _report in snapped)
    reports = tuple(report for _circuit, report in snapped)
    return SystemSnapResult(
        design=rebuild_system_design(design, circuits),
        reports=reports,
        series=series_enum,
        strategy=strategy_enum,
    )


__all__ = ["SystemSnapResult", "snap_system_design"]
