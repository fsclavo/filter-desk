"""CLI analysis and optimization commands."""

from __future__ import annotations

import argparse
import json
import sys

from filterdesk.analysis.adapters.abcd_ladder import AnalysisError
from filterdesk.analysis.sensitivity import sensitivity
from filterdesk.cli.options import (
    _default_sweep,
    _element_tolerances_from_cli,
    _objectives_from_cli,
    _spec_from_cli,
)
from filterdesk.cli.output import (
    _emit_synthesis_note,
    _mc_to_json,
    _optimize_to_json,
    _print_mc_human,
    _print_optimize_human,
    _print_sensitivity_human,
    _print_sweep_human,
    _sensitivity_to_json,
    _sweep_row_json,
    _write_sweep_csv,
)
from filterdesk.domain.overlays import LimitRegion, limits_from_mapping
from filterdesk.domain.specs import (
    SpecValidationError,
)
from filterdesk.domain.units import parse_si
from filterdesk.montecarlo import (
    MonteCarloConfig,
    ToleranceDistribution,
    run_monte_carlo,
)
from filterdesk.optimization import (
    OptimizationConfig,
    OptimizeMethod,
    optimize_circuit,
)
from filterdesk.services.design_sweep import (
    DesignSweepConfig,
    SweepAxis,
    parse_values,
    run_design_sweep,
)
from filterdesk.synthesis import synthesize


def run_montecarlo(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        synth = synthesize(spec)
        _emit_synthesis_note(spec)
        sweep = _default_sweep(spec, args)
        limits = None
        if args.limits is not None:
            data = json.loads(args.limits.read_text(encoding="utf-8"))
            limits = limits_from_mapping(data)
        config = MonteCarloConfig(
            n_trials=int(args.trials),
            tolerance_pct=float(args.tol),
            distribution=ToleranceDistribution(args.distribution),
            seed=args.seed,
            overrides=_element_tolerances_from_cli(args.element_tol),
        )
        mc_result = run_monte_carlo(synth.circuit, sweep, config, limits=limits)
    except (
        SpecValidationError,
        AnalysisError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(_mc_to_json(spec, mc_result), indent=2))
    else:
        _print_mc_human(spec, mc_result)
    return 0


def run_sensitivity(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        synth = synthesize(spec)
        _emit_synthesis_note(spec)
        sweep = _default_sweep(spec, args)
        sens_limits: list[LimitRegion] = []
        if args.limits is not None:
            data = json.loads(args.limits.read_text(encoding="utf-8"))
            sens_limits = limits_from_mapping(data)
        sens_objectives = _objectives_from_cli(args.objective)
        sens_band: tuple[float, float] | None = None
        if args.band_range is not None:
            sens_band = (
                parse_si(str(args.band_range[0])),
                parse_si(str(args.band_range[1])),
            )
        sens_report = sensitivity(
            synth.circuit,
            sweep,
            limits=sens_limits,
            objectives=sens_objectives,
            relative_step_pct=float(args.relative_step),
            backend=str(args.backend),
            band=sens_band,
        )
    except (
        SpecValidationError,
        AnalysisError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(_sensitivity_to_json(sens_report), indent=2))
    else:
        _print_sensitivity_human(sens_report)
    return 0


def run_optimize(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        synth = synthesize(spec)
        _emit_synthesis_note(spec)
        sweep = _default_sweep(spec, args)
        opt_limits: list[LimitRegion] = []
        if args.limits is not None:
            data = json.loads(args.limits.read_text(encoding="utf-8"))
            opt_limits = limits_from_mapping(data)
        objectives = _objectives_from_cli(args.objective)
        if not opt_limits and not objectives:
            raise SpecValidationError(
                "provide --limits and/or at least one --objective"
            )
        opt_config = OptimizationConfig(
            method=OptimizeMethod(args.method),
            bound_pct=float(args.bound),
            max_iter=int(args.max_iter),
            seed=args.seed,
            objectives=tuple(objectives),
        )
        opt_result = optimize_circuit(synth.circuit, sweep, opt_limits, opt_config)
    except (
        SpecValidationError,
        AnalysisError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(_optimize_to_json(opt_result), indent=2))
    else:
        _print_optimize_human(opt_result)
    return 0


def run_sweep(args: argparse.Namespace) -> int:
    try:
        base = _spec_from_cli(args)
        axis = SweepAxis(args.axis)
        values = parse_values(axis, args.values)
        passband = (
            (
                parse_si(str(args.pass_band[0])),
                parse_si(str(args.pass_band[1])),
            )
            if args.pass_band is not None
            else None
        )
        stopband = (
            (
                parse_si(str(args.stop_band[0])),
                parse_si(str(args.stop_band[1])),
            )
            if args.stop_band is not None
            else None
        )
        sweep_config = DesignSweepConfig(
            base_spec=base,
            axis=axis,
            values=values,
            points=int(args.points),
            passband=passband,
            stopband=stopband,
        )
        sweep_rows = run_design_sweep(sweep_config)
    except (
        SpecValidationError,
        AnalysisError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.csv is not None:
        _write_sweep_csv(sweep_rows, args.csv)
        print(f"Wrote {args.csv}", file=sys.stderr)
    if args.json:
        print(
            json.dumps(
                {
                    "axis": axis.value,
                    "values": list(values),
                    "rows": [_sweep_row_json(row) for row in sweep_rows],
                },
                indent=2,
            )
        )
    else:
        _print_sweep_human(axis, sweep_rows)
    return 0

