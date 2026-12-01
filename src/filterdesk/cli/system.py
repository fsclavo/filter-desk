"""Shared helpers for system-level CLI commands."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from filterdesk.io.build_sheet import (
    write_multiplexer_build_sheet,
)
from filterdesk.montecarlo import (
    ToleranceDistribution,
)
from filterdesk.services.report import system_report
from filterdesk.services.system_montecarlo import (
    SystemMonteCarloConfig,
    SystemMonteCarloResult,
    analyze_system_montecarlo,
)
from filterdesk.services.system_rebuild import SystemDesign
from filterdesk.services.system_sensitivity import (
    SystemSensitivityReport,
    analyze_system_sensitivity,
)
from filterdesk.services.system_snap import (
    SystemSnapResult,
)


def _sensitivity_report(
    system_design: SystemDesign, delta_pct: float
) -> SystemSensitivityReport:
    return analyze_system_sensitivity(system_design, delta_pct)


def _montecarlo_report(
    system_design: SystemDesign, mc_args: argparse.Namespace
) -> SystemMonteCarloResult | None:
    if not mc_args.montecarlo:
        return None
    return analyze_system_montecarlo(
        system_design,
        SystemMonteCarloConfig(
            n_trials=int(mc_args.mc_trials),
            tolerance_pct=float(mc_args.mc_tol),
            distribution=ToleranceDistribution(str(mc_args.mc_distribution)),
            seed=mc_args.mc_seed,
            max_insertion_loss_db=float(mc_args.mc_max_il),
            max_out_of_band_db=float(mc_args.mc_max_oob),
        ),
    )


def _print_montecarlo(report: SystemMonteCarloResult) -> None:
    print(f"Monte Carlo: {report.summary()}")


def _montecarlo_to_json(
    report: SystemMonteCarloResult,
) -> dict[str, object]:
    return {
        "n_trials": report.n_trials,
        "passes": report.passes,
        "yield_fraction": report.yield_fraction,
        "isolation_min_db": report.isolation_min_db,
        "isolation_p05_db": report.isolation_p05_db,
        "isolation_p50_db": report.isolation_p50_db,
        "isolation_p95_db": report.isolation_p95_db,
        "insertion_max_db": report.insertion_max_db,
        "insertion_p95_db": report.insertion_p95_db,
        "out_of_band_max_db": report.out_of_band_max_db,
        "out_of_band_p95_db": report.out_of_band_p95_db,
        "isolation_failures": report.isolation_failures,
        "insertion_failures": report.insertion_failures,
        "out_of_band_failures": report.out_of_band_failures,
        "isolation_target_db": report.isolation_target_db,
        "insertion_target_db": report.insertion_target_db,
        "out_of_band_target_db": report.out_of_band_target_db,
    }


def _print_system_sensitivity(report: SystemSensitivityReport) -> None:
    print(f"System sensitivity ±{report.delta_pct:g}%:")
    for row in report.rows:
        print(
            f"  {row.branch:6s} {row.ref:8s} {row.kind:10s} "
            f"impact={row.score_db:.3f} dB  "
            f"iso={_system_delta_text(row.isolation_delta_db)}  "
            f"IL={_system_delta_text(row.insertion_delta_db)}  "
            f"OOB={_system_delta_text(row.out_of_band_delta_db)}"
        )


def _system_sensitivity_to_json(
    report: SystemSensitivityReport,
) -> dict[str, object]:
    return {
        "delta_pct": report.delta_pct,
        "rows": [
            {
                "branch": row.branch,
                "ref": row.ref,
                "kind": row.kind,
                "score_db": row.score_db,
                "direction": row.direction,
                "isolation_delta_db": row.isolation_delta_db,
                "insertion_delta_db": row.insertion_delta_db,
                "out_of_band_delta_db": row.out_of_band_delta_db,
            }
            for row in report.rows
        ],
    }


def _write_system_build_sheet(
    system_design: object,
    path: Path,
    group: bool,
    snap_result: SystemSnapResult | None = None,
) -> None:
    report = system_report(system_design)  # type: ignore[arg-type]
    notes = list(report.notes)
    if snap_result is not None:
        notes.append(
            "Component values snapped to "
            f"{snap_result.series.value} "
            f"(max delta {snap_result.max_delta_pct:.2f}%)."
        )
    write_multiplexer_build_sheet(
        [(branch.label, branch.circuit) for branch in report.branches],
        path,
        summary=report.summary,
        title=report.title,
        notes=notes,
        series=None,
        group=group,
    )
    print(f"Wrote {path}", file=sys.stderr)


def _system_delta_text(value: float | None) -> str:
    return "—" if value is None else f"{value:+.3f}"

