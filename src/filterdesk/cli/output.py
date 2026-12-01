"""CLI text, JSON and CSV output helpers."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from filterdesk.analysis.compliance import (
    ComplianceResult,
)
from filterdesk.analysis.harmonics import (
    HarmonicReport,
)
from filterdesk.analysis.sensitivity import SensitivityReport
from filterdesk.analysis.stress import (
    StressReport,
)
from filterdesk.analysis.types import AnalysisResult
from filterdesk.components_std import (
    SnapReport,
)
from filterdesk.domain.circuit import (
    IdealBruneLC,
    IdealCapacitor,
    IdealDualBruneLC,
    IdealInductor,
    IdealParallelLC,
    IdealSeriesLC,
    NonIdealCapacitor,
    NonIdealInductor,
)
from filterdesk.domain.enums import (
    FilterResponse,
)
from filterdesk.domain.specs import (
    FilterSpec,
    filter_spec_to_mapping,
)
from filterdesk.domain.units import format_engineering
from filterdesk.montecarlo import (
    MonteCarloResult,
    wilson_interval,
)
from filterdesk.optimization import (
    OptimizationResult,
)
from filterdesk.services.design_sweep import (
    DesignSweepRow,
    SweepAxis,
)
from filterdesk.synthesis import synthesis_note
from filterdesk.synthesis.api import SynthesisResult


def _emit_synthesis_note(spec: FilterSpec) -> None:
    note = synthesis_note(spec)
    if note:
        print(f"Note: {note}", file=sys.stderr)

def _print_synth_human(result: SynthesisResult) -> None:
    print("Specification:")
    for key, value in filter_spec_to_mapping(result.spec).items():
        print(f"  {key}: {value}")
    proto = result.prototype
    if proto.arms is not None:
        print("Prototype arms (normalized):")
        for i, arm in enumerate(proto.arms, start=1):
            if arm.value is not None:
                print(f"  [{i}] {arm.kind} = {arm.value:.12g}")
            else:
                print(f"  [{i}] {arm.kind} L={arm.L:.12g} C={arm.C:.12g}")
    else:
        print("Prototype g-values:")
        print("  " + ", ".join(f"{g:.12g}" for g in proto.g_values))
    print("Components:")
    for el in result.circuit.elements:
        g_txt = f"{el.g:.12g}" if el.g is not None else "—"
        if isinstance(el, IdealCapacitor):
            eng = format_engineering(el.value_f, "F")
            print(f"  {el.id:4s}  {el.role.value:6s}  {eng}  (g={g_txt})")
        elif isinstance(el, IdealInductor):
            eng = format_engineering(el.value_h, "H")
            print(f"  {el.id:4s}  {el.role.value:6s}  {eng}  (g={g_txt})")
        elif isinstance(el, NonIdealInductor):
            print(
                f"  {el.id:4s}  {el.role.value:6s}  "
                f"L={format_engineering(el.value_h, 'H')} "
                f"R={format_engineering(el.series_resistance_ohm, 'Ohm')} "
                f"Cp={format_engineering(el.parallel_capacitance_f, 'F')}  (g={g_txt})"
            )
        elif isinstance(el, NonIdealCapacitor):
            print(
                f"  {el.id:4s}  {el.role.value:6s}  "
                f"C={format_engineering(el.value_f, 'F')} "
                f"ESR={format_engineering(el.esr_ohm, 'Ohm')} "
                f"ESL={format_engineering(el.esl_h, 'H')}  (g={g_txt})"
            )
        elif isinstance(el, (IdealSeriesLC, IdealParallelLC)):
            join = "+" if isinstance(el, IdealSeriesLC) else "||"
            print(
                f"  {el.id:4s}  {el.role.value:6s}  "
                f"{format_engineering(el.value_h, 'H')} {join} "
                f"{format_engineering(el.value_f, 'F')}  (g={g_txt})"
            )
        elif isinstance(el, (IdealBruneLC, IdealDualBruneLC)):
            kind = "Brune+" if isinstance(el, IdealBruneLC) else "Brune||"
            print(
                f"  {el.id:4s}  {el.role.value:6s}  {kind}  "
                f"Ls={format_engineering(el.series_l_h, 'H')} "
                f"Cs={format_engineering(el.series_c_f, 'F')} "
                f"Lp={format_engineering(el.parallel_l_h, 'H')} "
                f"Cp={format_engineering(el.parallel_c_f, 'F')}"
            )

def _print_compliance(report: ComplianceResult) -> None:
    print(f"Spec compliance: {'PASS' if report.ok else 'FAIL'}")
    if report.passband_ripple_db is not None:
        print(f"  passband ripple: {report.passband_ripple_db:.3f} dB")
    if report.stopband_attenuation_db is not None:
        print(f"  stopband attenuation: {report.stopband_attenuation_db:.2f} dB")
    if report.edge_loss_db:
        print(
            "  edge loss: "
            + ", ".join(f"{value:.2f} dB" for value in report.edge_loss_db)
        )
    for issue in report.issues:
        print(f"  issue: {issue}")
    for note in report.notes:
        print(f"  note: {note}")

def _synth_to_json(result: SynthesisResult) -> dict[str, object]:
    components: list[dict[str, object]] = []
    for el in result.circuit.elements:
        row: dict[str, object] = {
            "ref": el.id,
            "role": el.role.value,
            "type": el.element_type.value,
            "g": el.g,
            "node_a": el.node_a,
            "node_b": el.node_b,
        }
        if isinstance(el, IdealCapacitor):
            row["value_F"] = el.value_f
        elif isinstance(el, IdealInductor):
            row["value_H"] = el.value_h
        elif isinstance(el, NonIdealInductor):
            row["value_H"] = el.value_h
            row["series_R_Ohm"] = el.series_resistance_ohm
            row["parallel_C_F"] = el.parallel_capacitance_f
        elif isinstance(el, NonIdealCapacitor):
            row["value_F"] = el.value_f
            row["esr_Ohm"] = el.esr_ohm
            row["esl_H"] = el.esl_h
        elif isinstance(el, (IdealSeriesLC, IdealParallelLC)):
            row["value_H"] = el.value_h
            row["value_F"] = el.value_f
        elif isinstance(el, (IdealBruneLC, IdealDualBruneLC)):
            row["series_L_H"] = el.series_l_h
            row["series_C_F"] = el.series_c_f
            row["parallel_L_H"] = el.parallel_l_h
            row["parallel_C_F"] = el.parallel_c_f
        components.append(row)
    proto_obj: dict[str, object] = {
        "family": result.prototype.family.value,
        "epsilon": result.prototype.epsilon,
        "passband_ripple_db": result.prototype.passband_ripple_db,
        "stopband_attenuation_db": result.prototype.stopband_attenuation_db,
        "m_parameter": result.prototype.m_parameter,
    }
    if result.prototype.arms is not None:
        proto_obj["arms"] = [
            {
                "kind": a.kind,
                **({"value": a.value} if a.value is not None else {"L": a.L, "C": a.C}),
            }
            for a in result.prototype.arms
        ]
    else:
        proto_obj["g_values"] = list(result.prototype.g_values)
    note = synthesis_note(result.spec)
    payload: dict[str, object] = {
        "spec": filter_spec_to_mapping(result.spec),
        "prototype": proto_obj,
        "components": components,
    }
    if note is not None:
        payload["note"] = note
    return payload

def _print_snap_report(report: SnapReport) -> None:
    print(
        f"Snap to {report.series.value} ({report.strategy.value}); "
        f"max change {report.max_delta_pct:.2f}%"
    )
    for entry in report.entries:
        print(
            f"  {entry.element_id:6s} {entry.part:2s}  "
            f"{entry.original:.6g} -> {entry.snapped:.6g}  "
            f"({entry.delta_pct:+.2f}%)"
        )

def _snap_to_json(result: SynthesisResult, report: SnapReport) -> dict[str, object]:
    payload = _synth_to_json(result)
    payload["snap"] = {
        "series": report.series.value,
        "strategy": report.strategy.value,
        "max_delta_pct": report.max_delta_pct,
        "entries": [
            {
                "ref": e.element_id,
                "part": e.part,
                "original": e.original,
                "snapped": e.snapped,
                "delta_pct": e.delta_pct,
            }
            for e in report.entries
        ],
    }
    return payload

def _print_analysis_human(
    synth: SynthesisResult,
    backend: str,
    result_freq_count: int,
    s21_db: list[float],
    s11_db: list[float],
    freqs: list[float],
    gd_ns: list[float],
    vswr_in: list[float],
) -> None:
    _print_synth_human(synth)
    print(f"Analysis backend: {backend}  points: {result_freq_count}")
    print("Sample points (first / mid / last):")
    idxs = [0, result_freq_count // 2, result_freq_count - 1]
    for i in idxs:
        print(
            f"  f={format_engineering(freqs[i], 'Hz')}  "
            f"S21={s21_db[i]:.3f} dB  S11={s11_db[i]:.3f} dB  "
            f"VSWR={vswr_in[i]:.3f}  GD={gd_ns[i]:.3f} ns"
        )
    print(
        f"|S21| range: {min(s21_db):.3f} … {max(s21_db):.3f} dB  "
        f"|S11| range: {min(s11_db):.3f} … {max(s11_db):.3f} dB"
    )

def _stress_frequency(spec: FilterSpec) -> float | None:
    if spec.response in (FilterResponse.BAND_PASS, FilterResponse.BAND_STOP):
        return spec.f_center_hz
    return spec.cutoff_hz if spec.cutoff_hz > 0.0 else None

def _stress_sweep_frequencies(analysis: AnalysisResult) -> tuple[float, ...]:
    frequencies = [float(f) for f in analysis.frequency_hz if float(f) > 0.0]
    if not frequencies:
        return ()
    count = min(25, len(frequencies))
    if count == 1:
        return (frequencies[0],)
    indices = {
        round(index * (len(frequencies) - 1) / (count - 1))
        for index in range(count)
    }
    return tuple(sorted({frequencies[index] for index in indices}))

def _print_stress(report: StressReport) -> None:
    if report.is_sweep and report.sweep_start_hz is not None:
        span = (
            f"{format_engineering(report.sweep_start_hz, 'Hz', digits=6)}–"
            f"{format_engineering(report.sweep_stop_hz or 0.0, 'Hz', digits=6)}"
        )
        where = f"sweep {span}, {report.points} points"
    else:
        where = f"@ {format_engineering(report.frequency_hz, 'Hz', digits=6)}"
    print(
        f"Power stress {where} "
        f"(P={report.power_w:g} W, Z0={report.z0_ohm:g} Ohm):"
    )
    for entry in report.entries:
        print(
            f"  {entry.ref:6s} {entry.role.value:6s} "
            f"Z={abs(entry.impedance_ohm):.4g} Ohm  "
            f"Vpk={entry.v_peak_v:.4g} V  Ipk={entry.i_peak_a:.4g} A"
        )
    print(
        f"  worst: V={report.worst_voltage_ref} ({report.max_v_peak_v:.4g} V), "
        f"I={report.worst_current_ref} ({report.max_i_peak_a:.4g} A)"
    )

def _stress_to_json(report: StressReport) -> dict[str, object]:
    return {
        "power_w": report.power_w,
        "z0_ohm": report.z0_ohm,
        "frequency_hz": report.frequency_hz,
        "sweep_start_hz": report.sweep_start_hz,
        "sweep_stop_hz": report.sweep_stop_hz,
        "points": report.points,
        "max_v_peak_v": report.max_v_peak_v,
        "max_i_peak_a": report.max_i_peak_a,
        "max_v_frequency_hz": report.max_v_frequency_hz,
        "max_i_frequency_hz": report.max_i_frequency_hz,
        "elements": [
            {
                "ref": e.ref,
                "role": e.role.value,
                "impedance_ohm": abs(e.impedance_ohm),
                "v_peak_v": e.v_peak_v,
                "i_peak_a": e.i_peak_a,
                "voltage_frequency_hz": e.voltage_frequency_hz,
                "current_frequency_hz": e.current_frequency_hz,
            }
            for e in report.entries
        ],
    }

def _print_harmonics(report: HarmonicReport) -> None:
    print(
        f"Harmonics (f0 = "
        f"{format_engineering(report.fundamental_hz, 'Hz', digits=6)}, "
        f"|S21|(f0)={report.fundamental_s21_db:.3f} dB):"
    )
    for h in report.harmonics:
        print(
            f"  {h.order}f = {format_engineering(h.frequency_hz, 'Hz', digits=6)}  "
            f"|S21|={h.s21_db:.2f} dB  suppression={h.suppression_db:.2f} dB"
        )

def _harmonics_to_json(report: HarmonicReport) -> dict[str, object]:
    return {
        "fundamental_hz": report.fundamental_hz,
        "fundamental_s21_db": report.fundamental_s21_db,
        "min_suppression_db": report.min_suppression_db,
        "harmonics": [
            {
                "order": h.order,
                "frequency_hz": h.frequency_hz,
                "s21_db": h.s21_db,
                "suppression_db": h.suppression_db,
            }
            for h in report.harmonics
        ],
    }

def _print_mc_human(spec: FilterSpec, result: MonteCarloResult) -> None:
    cfg = result.config
    print(
        f"Monte-Carlo: {result.n_trials} trials  tol=±{cfg.tolerance_pct:g}%  "
        f"({cfg.distribution.value})  seed={cfg.seed}"
    )
    f = result.frequency_hz
    idxs = [0, f.shape[0] // 2, f.shape[0] - 1]
    print("S21 envelope (min … max dB) at sample points:")
    for i in idxs:
        print(
            f"  f={format_engineering(float(f[i]), 'Hz')}  "
            f"{result.s21_db_min[i]:.3f} … {result.s21_db_max[i]:.3f} dB  "
            f"(p05..p95 {result.s21_db_p05[i]:.3f} … "
            f"{result.s21_db_p95[i]:.3f})"
        )
    print(f"Worst-case spread: {result.max_spread_db:.3f} dB")
    if result.yield_fraction is not None:
        lo, hi = wilson_interval(result.passes, result.n_trials)
        print(
            f"Yield: {100.0 * result.yield_fraction:.2f}% "
            f"({result.passes}/{result.n_trials}; 95% CI "
            f"{100.0 * lo:.1f}–{100.0 * hi:.1f}%)"
        )

def _mc_to_json(spec: FilterSpec, result: MonteCarloResult) -> dict[str, object]:
    cfg = result.config
    payload: dict[str, object] = {
        "spec": filter_spec_to_mapping(spec),
        "trials": result.n_trials,
        "tolerance_pct": cfg.tolerance_pct,
        "distribution": cfg.distribution.value,
        "seed": cfg.seed,
        "max_spread_db": result.max_spread_db,
    }
    if cfg.overrides:
        payload["element_tolerances"] = {
            ref: tol.tolerance_pct for ref, tol in cfg.overrides.items()
        }
    if result.yield_fraction is not None:
        lo, hi = wilson_interval(result.passes, result.n_trials)
        payload["yield"] = {
            "fraction": result.yield_fraction,
            "passes": result.passes,
            "ci95": [lo, hi],
        }
    return payload

def _print_optimize_human(result: OptimizationResult) -> None:
    print(
        f"Optimize ({result.method.value}): cost {result.initial_cost:.5f} -> "
        f"{result.final_cost:.5f} (evals {result.n_evaluations})"
    )
    for ref, x0, x1 in zip(
        result.refs, result.initial_values, result.final_values, strict=True
    ):
        pct = 0.0 if x0 == 0 else 100.0 * (x1 - x0) / x0
        print(f"  {ref:6s} {x0:.6g} -> {x1:.6g} ({pct:+.2f}%)")

def _optimize_to_json(result: OptimizationResult) -> dict[str, object]:
    return {
        "method": result.method.value,
        "success": result.success,
        "message": result.message,
        "initial_cost": result.initial_cost,
        "final_cost": result.final_cost,
        "n_evaluations": result.n_evaluations,
        "components": [
            {"ref": ref, "initial": float(x0), "final": float(x1)}
            for ref, x0, x1 in zip(
                result.refs, result.initial_values, result.final_values, strict=True
            )
        ],
    }

def _print_sensitivity_human(report: SensitivityReport) -> None:
    print(f"Component sensitivity (+1% step, backend {report.backend}):")
    print(
        f"  {'Ref':8s} {'Value':>12s} {'d|S21|dB/%':>12s} {'RMS':>9s} "
        f"{'Worst f':>11s}  Dir"
    )
    for row in report.rows:
        value = (
            format_engineering(row.value, row.unit, digits=6)
            if row.unit
            else f"{row.value:.6g}"
        )
        worst = format_engineering(row.worst_frequency_hz, "Hz", digits=6)
        direction = "+" if row.direction > 0 else "-" if row.direction < 0 else "—"
        print(
            f"  {row.ref:8s} {value:>12s} {row.max_abs_db_per_pct:12.4f} "
            f"{row.rms_db_per_pct:9.4f} {worst:>11s}  {direction}"
        )
    if report.rows and report.rows[0].limit_margin_delta is None:
        print("  (no limits/objectives supplied: tuning direction not estimated)")

def _sensitivity_to_json(report: SensitivityReport) -> dict[str, object]:
    return {
        "backend": report.backend,
        "relative_step_pct": report.relative_step_pct,
        "band_hz": list(report.band) if report.band is not None else None,
        "components": [
            {
                "ref": row.ref,
                "element_id": row.element_id,
                "field": row.field,
                "value": row.value,
                "unit": row.unit,
                "max_abs_db_per_pct": row.max_abs_db_per_pct,
                "rms_db_per_pct": row.rms_db_per_pct,
                "worst_frequency_hz": row.worst_frequency_hz,
                "limit_margin_delta": row.limit_margin_delta,
                "direction": row.direction,
            }
            for row in report.rows
        ],
    }

def _fmt_metric(value: float | None) -> str:
    return "" if value is None else f"{value:.6g}"

def _sweep_row_json(row: DesignSweepRow) -> dict[str, object]:
    metrics = row.metrics
    return {
        "value": row.value,
        "ok": row.ok,
        "error": row.error,
        "n_components": row.n_components,
        "passband_ripple_db": metrics.passband_ripple_db if metrics else None,
        "stopband_attenuation_db": (
            metrics.stopband_attenuation_db if metrics else None
        ),
        "min_return_loss_db": metrics.min_return_loss_db if metrics else None,
        "group_delay_ripple_s": (metrics.group_delay_ripple_s if metrics else None),
        "note": row.note,
    }

def _print_sweep_human(axis: SweepAxis, rows: list[DesignSweepRow]) -> None:
    print(f"Design sweep — {axis.value}")
    print(
        f"  {'Value':>12s}  {'OK':3s} {'N':>3s} {'Ripple dB':>10s} "
        f"{'Stop dB':>9s} {'RL dB':>7s} {'GD ps':>8s}  Note"
    )
    for row in rows:
        if not row.ok:
            print(f"  {str(row.value):>12s}  no   —  {row.error}")
            continue
        metrics = row.metrics
        ripple = (
            ""
            if metrics is None or metrics.passband_ripple_db is None
            else f"{metrics.passband_ripple_db:.3f}"
        )
        stop = (
            ""
            if metrics is None or metrics.stopband_attenuation_db is None
            else f"{metrics.stopband_attenuation_db:.1f}"
        )
        rl = (
            ""
            if metrics is None or metrics.min_return_loss_db is None
            else f"{metrics.min_return_loss_db:.1f}"
        )
        gd = (
            ""
            if metrics is None or metrics.group_delay_ripple_s is None
            else f"{metrics.group_delay_ripple_s * 1e12:.1f}"
        )
        print(
            f"  {str(row.value):>12s}  yes {row.n_components:3d} "
            f"{ripple:>10s} {stop:>9s} {rl:>7s} {gd:>8s}  {row.note or ''}"
        )

def _write_sweep_csv(rows: list[DesignSweepRow], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(
            [
                "value",
                "ok",
                "error",
                "n_components",
                "passband_ripple_db",
                "stopband_attenuation_db",
                "min_return_loss_db",
                "group_delay_ripple_s",
                "note",
            ]
        )
        for row in rows:
            metrics = row.metrics
            writer.writerow(
                [
                    row.value,
                    row.ok,
                    row.error or "",
                    row.n_components,
                    _fmt_metric(
                        None if metrics is None else metrics.passband_ripple_db
                    ),
                    _fmt_metric(
                        None if metrics is None else metrics.stopband_attenuation_db
                    ),
                    _fmt_metric(
                        None if metrics is None else metrics.min_return_loss_db
                    ),
                    _fmt_metric(
                        None if metrics is None else metrics.group_delay_ripple_s
                    ),
                    row.note or "",
                ]
            )

