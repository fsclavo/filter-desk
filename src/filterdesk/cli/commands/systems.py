"""CLI diplexer, duplexer and multiplexer commands."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import cast

from filterdesk.analysis.adapters.abcd_ladder import AnalysisError
from filterdesk.analysis.multiport import SParameters
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.cli.system import (
    _montecarlo_report,
    _montecarlo_to_json,
    _print_montecarlo,
    _print_system_sensitivity,
    _sensitivity_report,
    _system_sensitivity_to_json,
    _write_system_build_sheet,
)
from filterdesk.components_std import (
    ESeries,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
)
from filterdesk.domain.specs import (
    SpecValidationError,
    filter_spec_to_mapping,
)
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.io.touchstone import (
    write_sparameters,
)
from filterdesk.services.diplexer import (
    BandDiplexerConfig,
    BandDiplexerDesign,
    DiplexerConfig,
    DiplexerDesign,
    DiplexerError,
    design_band_diplexer,
    design_diplexer,
)
from filterdesk.services.duplexer import (
    DuplexerConfig,
    DuplexerDesign,
    DuplexerError,
    design_duplexer,
)
from filterdesk.services.multiplexer import (
    MultiplexerBand,
    MultiplexerConfig,
    MultiplexerDesign,
    MultiplexerError,
    design_multiplexer,
)
from filterdesk.services.system_sensitivity import (
    SystemSensitivityReport,
)
from filterdesk.services.system_snap import (
    SystemSnapResult,
    snap_system_design,
)


def run_diplexer(args: argparse.Namespace) -> int:
    try:
        low_cutoff = parse_si(str(args.low_cutoff))
        high_cutoff = parse_si(str(args.high_cutoff))
        f_start = (
            parse_si(str(args.f_start))
            if args.f_start is not None
            else low_cutoff / 10.0
        )
        f_stop = (
            parse_si(str(args.f_stop))
            if args.f_stop is not None
            else high_cutoff * 10.0
        )
        diplexer_config = DiplexerConfig(
            low_cutoff_hz=low_cutoff,
            high_cutoff_hz=high_cutoff,
            order=int(args.order),
            family=ApproximationFamily(str(args.family)),
            ripple_db=args.ripple,
            stopband_attenuation_db=args.stopband_att,
            z0_ohm=parse_si(str(args.z0)),
        )
        diplexer_design = design_diplexer(
            diplexer_config,
            SweepConfig(
                f_start_hz=f_start,
                f_stop_hz=f_stop,
                n_points=int(args.points),
                spacing=SweepSpacing(str(args.spacing)),
            ),
            backend=str(args.backend),
        )
        dip_snap: SystemSnapResult | None = None
        if args.bom_series is not None:
            dip_snap = snap_system_design(
                diplexer_design, ESeries(args.bom_series)
            )
            diplexer_design = cast(DiplexerDesign, dip_snap.design)
        dip_sensitivity: SystemSensitivityReport | None = None
        if args.sensitivity is not None:
            dip_sensitivity = _sensitivity_report(
                diplexer_design, float(args.sensitivity)
            )
        dip_mc = _montecarlo_report(diplexer_design, args)
        write_sparameters(diplexer_design.network, args.output)
        if args.low_output is not None:
            write_sparameters(
                SParameters.from_analysis(diplexer_design.low_analysis),
                args.low_output,
            )
        if args.high_output is not None:
            write_sparameters(
                SParameters.from_analysis(diplexer_design.high_analysis),
                args.high_output,
            )
        if args.export_build_sheet is not None:
            _write_system_build_sheet(
                diplexer_design,
                args.export_build_sheet,
                bool(args.bom_group),
                dip_snap,
            )
    except (
        DiplexerError,
        SpecValidationError,
        AnalysisError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    metrics = diplexer_design.metrics
    if args.json:
        print(
            json.dumps(
                {
                    "network": {
                        "n_ports": diplexer_design.network.n_ports,
                        "n_points": diplexer_design.network.n_points,
                        "f_min_hz": float(diplexer_design.network.frequency_hz[0]),
                        "f_max_hz": float(diplexer_design.network.frequency_hz[-1]),
                        "z0_ohm": diplexer_design.network.z0_ohm,
                    },
                    "low_spec": filter_spec_to_mapping(diplexer_design.low_spec),
                    "high_spec": filter_spec_to_mapping(diplexer_design.high_spec),
                    "metrics": {
                        "low_band_hz": list(metrics.low_band_hz),
                        "high_band_hz": list(metrics.high_band_hz),
                        "low_insertion_loss_db": metrics.low_insertion_loss_db,
                        "low_out_of_band_db": metrics.low_out_of_band_db,
                        "low_return_loss_db": metrics.low_return_loss_db,
                        "high_insertion_loss_db": metrics.high_insertion_loss_db,
                        "high_out_of_band_db": metrics.high_out_of_band_db,
                        "high_return_loss_db": metrics.high_return_loss_db,
                        "crossover_hz": metrics.crossover_hz,
                    },
                    **(
                        {
                            "sensitivity": _system_sensitivity_to_json(
                                dip_sensitivity
                            )
                        }
                        if dip_sensitivity is not None
                        else {}
                    ),
                    **(
                        {"montecarlo": _montecarlo_to_json(dip_mc)}
                        if dip_mc is not None
                        else {}
                    ),
                },
                indent=2,
            )
        )
    else:
        low_text = format_engineering(diplexer_config.low_cutoff_hz, "Hz")
        high_text = format_engineering(diplexer_config.high_cutoff_hz, "Hz")
        print(
            f"Diplexer {low_text} LPF + {high_text} HPF, "
            f"{diplexer_config.order}th order, "
            f"Z0={diplexer_config.z0_ohm:g} Ohm"
        )
        print(f"  {metrics.summary()}")
        if dip_sensitivity is not None:
            _print_system_sensitivity(dip_sensitivity)
        if dip_mc is not None:
            _print_montecarlo(dip_mc)
        print(f"  Wrote {args.output}")
    return 0


def run_multiplexer(args: argparse.Namespace) -> int:
    try:
        bands: list[MultiplexerBand] = []
        for raw in args.band:
            parts = str(raw).split(":", 2)
            if len(parts) != 3 or not parts[0].strip():
                raise MultiplexerError(
                    f"invalid --band {raw!r}; use LABEL:CENTER:BANDWIDTH"
                )
            bands.append(
                MultiplexerBand(
                    parts[0].strip(),
                    parse_si(parts[1].strip()),
                    parse_si(parts[2].strip()),
                )
            )
        centers = [band.center_hz for band in bands]
        f_start = (
            parse_si(str(args.f_start))
            if args.f_start is not None
            else min(centers) / 2.0
        )
        f_stop = (
            parse_si(str(args.f_stop))
            if args.f_stop is not None
            else max(centers) * 2.0
        )
        multiplexer_config = MultiplexerConfig(
            bands=tuple(bands),
            order=int(args.order),
            family=ApproximationFamily(str(args.family)),
            ripple_db=args.ripple,
            stopband_attenuation_db=args.stopband_att,
            z0_ohm=parse_si(str(args.z0)),
        )
        multiplexer_design = design_multiplexer(
            multiplexer_config,
            SweepConfig(
                f_start_hz=f_start,
                f_stop_hz=f_stop,
                n_points=int(args.points),
                spacing=SweepSpacing(str(args.spacing)),
            ),
            backend=str(args.backend),
        )
        mux_snap: SystemSnapResult | None = None
        if args.bom_series is not None:
            mux_snap = snap_system_design(
                multiplexer_design, ESeries(args.bom_series)
            )
            multiplexer_design = cast(MultiplexerDesign, mux_snap.design)
        mux_sensitivity: SystemSensitivityReport | None = None
        if args.sensitivity is not None:
            mux_sensitivity = _sensitivity_report(
                multiplexer_design, float(args.sensitivity)
            )
        mux_mc = _montecarlo_report(multiplexer_design, args)
        write_sparameters(multiplexer_design.network, args.output)
        for raw in args.branch_output:
            if "=" not in str(raw):
                raise MultiplexerError(
                    f"invalid --branch-output {raw!r}; use LABEL=PATH"
                )
            label, path_text = str(raw).split("=", 1)
            branch_analysis = multiplexer_design.analysis_for(label.strip())
            if branch_analysis is None:
                raise MultiplexerError(f"unknown branch label {label!r}")
            write_sparameters(
                SParameters.from_analysis(branch_analysis), Path(path_text)
            )
        if args.export_build_sheet is not None:
            _write_system_build_sheet(
                multiplexer_design,
                args.export_build_sheet,
                bool(args.bom_group),
                mux_snap,
            )
    except (
        MultiplexerError,
        DiplexerError,
        SpecValidationError,
        AnalysisError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    mux_metrics = multiplexer_design.metrics
    if args.json:
        print(
            json.dumps(
                {
                    "network": {
                        "n_ports": multiplexer_design.network.n_ports,
                        "n_points": multiplexer_design.network.n_points,
                        "f_min_hz": float(
                            multiplexer_design.network.frequency_hz[0]
                        ),
                        "f_max_hz": float(
                            multiplexer_design.network.frequency_hz[-1]
                        ),
                        "z0_ohm": multiplexer_design.network.z0_ohm,
                    },
                    "bands": [
                        {
                            "label": band.label,
                            "center_hz": band.center_hz,
                            "bandwidth_hz": band.bandwidth_hz,
                            "band_hz": list(metrics.band_hz),
                            "insertion_loss_db": metrics.insertion_loss_db,
                            "out_of_band_db": metrics.out_of_band_db,
                            "return_loss_db": metrics.return_loss_db,
                        }
                        for band, metrics in zip(
                            multiplexer_design.bands,
                            mux_metrics.bands,
                            strict=True,
                        )
                    ],
                    "crossovers_hz": list(mux_metrics.crossovers_hz),
                    **(
                        {
                            "sensitivity": _system_sensitivity_to_json(
                                mux_sensitivity
                            )
                        }
                        if mux_sensitivity is not None
                        else {}
                    ),
                    **(
                        {"montecarlo": _montecarlo_to_json(mux_mc)}
                        if mux_mc is not None
                        else {}
                    ),
                },
                indent=2,
            )
        )
    else:
        labels = ", ".join(band.label for band in multiplexer_design.bands)
        print(
            f"LC multiplexer, order {multiplexer_design.config.order}, "
            f"{len(multiplexer_design.bands)} bands ({labels})"
        )
        print(f"  {mux_metrics.summary()}")
        if mux_sensitivity is not None:
            _print_system_sensitivity(mux_sensitivity)
        if mux_mc is not None:
            _print_montecarlo(mux_mc)
        print(f"  Wrote {args.output}")
    return 0


def run_duplexer(args: argparse.Namespace) -> int:
    try:
        tx_center = parse_si(str(args.tx_center))
        rx_center = parse_si(str(args.rx_center))
        f_start = (
            parse_si(str(args.f_start))
            if args.f_start is not None
            else min(tx_center, rx_center) / 2.0
        )
        f_stop = (
            parse_si(str(args.f_stop))
            if args.f_stop is not None
            else max(tx_center, rx_center) * 2.0
        )
        duplexer_config = DuplexerConfig(
            tx_center_hz=tx_center,
            tx_bandwidth_hz=parse_si(str(args.tx_bw)),
            rx_center_hz=rx_center,
            rx_bandwidth_hz=parse_si(str(args.rx_bw)),
            order=None if args.order is None else int(args.order),
            min_order=int(args.min_order),
            max_order=int(args.max_order),
            family=ApproximationFamily(str(args.family)),
            ripple_db=args.ripple,
            stopband_attenuation_db=args.stopband_att,
            z0_ohm=parse_si(str(args.z0)),
            min_isolation_db=float(args.min_isolation),
            max_insertion_loss_db=float(args.max_il),
        )
        duplexer_design = design_duplexer(
            duplexer_config,
            SweepConfig(
                f_start_hz=f_start,
                f_stop_hz=f_stop,
                n_points=int(args.points),
                spacing=SweepSpacing(str(args.spacing)),
            ),
            backend=str(args.backend),
        )
        dx_snap: SystemSnapResult | None = None
        if args.bom_series is not None:
            dx_snap = snap_system_design(
                duplexer_design, ESeries(args.bom_series)
            )
            duplexer_design = cast(DuplexerDesign, dx_snap.design)
        dx_sensitivity: SystemSensitivityReport | None = None
        if args.sensitivity is not None:
            dx_sensitivity = _sensitivity_report(
                duplexer_design, float(args.sensitivity)
            )
        dx_mc = _montecarlo_report(duplexer_design, args)
        write_sparameters(duplexer_design.network, args.output)
        if args.tx_output is not None:
            write_sparameters(
                SParameters.from_analysis(duplexer_design.tx_analysis),
                args.tx_output,
            )
        if args.rx_output is not None:
            write_sparameters(
                SParameters.from_analysis(duplexer_design.rx_analysis),
                args.rx_output,
            )
        if args.export_build_sheet is not None:
            _write_system_build_sheet(
                duplexer_design,
                args.export_build_sheet,
                bool(args.bom_group),
                dx_snap,
            )
    except (
        DuplexerError,
        DiplexerError,
        SpecValidationError,
        AnalysisError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    duplexer_metrics = duplexer_design.metrics
    if args.json:
        print(
            json.dumps(
                {
                    "network": {
                        "n_ports": duplexer_design.network.n_ports,
                        "n_points": duplexer_design.network.n_points,
                        "f_min_hz": float(
                            duplexer_design.network.frequency_hz[0]
                        ),
                        "f_max_hz": float(
                            duplexer_design.network.frequency_hz[-1]
                        ),
                        "z0_ohm": duplexer_design.network.z0_ohm,
                    },
                    "selected_order": duplexer_design.selected_order,
                    "attempted_orders": list(
                        duplexer_design.attempted_orders
                    ),
                    "tx_spec": filter_spec_to_mapping(
                        duplexer_design.tx_spec
                    ),
                    "rx_spec": filter_spec_to_mapping(
                        duplexer_design.rx_spec
                    ),
                    "metrics": {
                        "tx_band_hz": list(duplexer_metrics.tx_band_hz),
                        "rx_band_hz": list(duplexer_metrics.rx_band_hz),
                        "tx_insertion_loss_db": (
                            duplexer_metrics.tx_insertion_loss_db
                        ),
                        "rx_insertion_loss_db": (
                            duplexer_metrics.rx_insertion_loss_db
                        ),
                        "tx_return_loss_db": (
                            duplexer_metrics.tx_return_loss_db
                        ),
                        "rx_return_loss_db": (
                            duplexer_metrics.rx_return_loss_db
                        ),
                        "tx_band_isolation_db": (
                            duplexer_metrics.tx_band_isolation_db
                        ),
                        "rx_band_isolation_db": (
                            duplexer_metrics.rx_band_isolation_db
                        ),
                        "worst_isolation_db": (
                            duplexer_metrics.worst_isolation_db
                        ),
                        "target_isolation_db": (
                            duplexer_metrics.target_isolation_db
                        ),
                        "max_insertion_loss_db": (
                            duplexer_metrics.max_insertion_loss_db
                        ),
                        "meets_target": duplexer_metrics.meets_target,
                    },
                    **(
                        {"sensitivity": _system_sensitivity_to_json(dx_sensitivity)}
                        if dx_sensitivity is not None
                        else {}
                    ),
                    **(
                        {"montecarlo": _montecarlo_to_json(dx_mc)}
                        if dx_mc is not None
                        else {}
                    ),
                },
                indent=2,
            )
        )
    else:
        print(
            f"LC duplexer, order {duplexer_design.selected_order} "
            f"(attempted {', '.join(map(str, duplexer_design.attempted_orders))})"
        )
        print(f"  {duplexer_metrics.summary()}")
        if dx_sensitivity is not None:
            _print_system_sensitivity(dx_sensitivity)
        if dx_mc is not None:
            _print_montecarlo(dx_mc)
        print(f"  Wrote {args.output}")
    return 0


def run_triplexer(args: argparse.Namespace) -> int:
    try:
        low_center = parse_si(str(args.low_center))
        high_center = parse_si(str(args.high_center))
        f_start = (
            parse_si(str(args.f_start))
            if args.f_start is not None
            else low_center / 2.0
        )
        f_stop = (
            parse_si(str(args.f_stop))
            if args.f_stop is not None
            else high_center * 2.0
        )
        triplexer_config = MultiplexerConfig(
            bands=(
                MultiplexerBand(
                    "low", low_center, parse_si(str(args.low_bw))
                ),
                MultiplexerBand(
                    "mid",
                    parse_si(str(args.mid_center)),
                    parse_si(str(args.mid_bw)),
                ),
                MultiplexerBand(
                    "high", high_center, parse_si(str(args.high_bw))
                ),
            ),
            order=int(args.order),
            family=ApproximationFamily(str(args.family)),
            ripple_db=args.ripple,
            stopband_attenuation_db=args.stopband_att,
            z0_ohm=parse_si(str(args.z0)),
        )
        triplexer_design = design_multiplexer(
            triplexer_config,
            SweepConfig(
                f_start_hz=f_start,
                f_stop_hz=f_stop,
                n_points=int(args.points),
                spacing=SweepSpacing(str(args.spacing)),
            ),
            backend=str(args.backend),
        )
        tri_snap: SystemSnapResult | None = None
        if args.bom_series is not None:
            tri_snap = snap_system_design(
                triplexer_design, ESeries(args.bom_series)
            )
            triplexer_design = cast(MultiplexerDesign, tri_snap.design)
        tri_sensitivity: SystemSensitivityReport | None = None
        if args.sensitivity is not None:
            tri_sensitivity = _sensitivity_report(
                triplexer_design, float(args.sensitivity)
            )
        tri_mc = _montecarlo_report(triplexer_design, args)
        write_sparameters(triplexer_design.network, args.output)
        branch_paths = {
            "low": args.low_output,
            "mid": args.mid_output,
            "high": args.high_output,
        }
        for label, path in branch_paths.items():
            if path is None:
                continue
            branch_analysis = triplexer_design.analysis_for(label)
            if branch_analysis is not None:
                write_sparameters(
                    SParameters.from_analysis(branch_analysis), path
                )
        if args.export_build_sheet is not None:
            _write_system_build_sheet(
                triplexer_design,
                args.export_build_sheet,
                bool(args.bom_group),
                tri_snap,
            )
    except (
        MultiplexerError,
        DiplexerError,
        SpecValidationError,
        AnalysisError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    triplexer_metrics = triplexer_design.metrics
    if args.json:
        print(
            json.dumps(
                {
                    "network": {
                        "n_ports": triplexer_design.network.n_ports,
                        "n_points": triplexer_design.network.n_points,
                        "f_min_hz": float(
                            triplexer_design.network.frequency_hz[0]
                        ),
                        "f_max_hz": float(
                            triplexer_design.network.frequency_hz[-1]
                        ),
                        "z0_ohm": triplexer_design.network.z0_ohm,
                    },
                    "bands": [
                        {
                            "label": band.label,
                            "center_hz": band.center_hz,
                            "bandwidth_hz": band.bandwidth_hz,
                            "band_hz": list(metrics.band_hz),
                            "insertion_loss_db": metrics.insertion_loss_db,
                            "out_of_band_db": metrics.out_of_band_db,
                            "return_loss_db": metrics.return_loss_db,
                        }
                        for band, metrics in zip(
                            triplexer_design.bands,
                            triplexer_metrics.bands,
                            strict=True,
                        )
                    ],
                    "crossovers_hz": list(triplexer_metrics.crossovers_hz),
                    **(
                        {
                            "sensitivity": _system_sensitivity_to_json(
                                tri_sensitivity
                            )
                        }
                        if tri_sensitivity is not None
                        else {}
                    ),
                    **(
                        {"montecarlo": _montecarlo_to_json(tri_mc)}
                        if tri_mc is not None
                        else {}
                    ),
                },
                indent=2,
            )
        )
    else:
        print(
            f"LC triplexer, order {triplexer_design.config.order}, "
            f"{len(triplexer_design.bands)} bands"
        )
        print(f"  {triplexer_metrics.summary()}")
        if tri_sensitivity is not None:
            _print_system_sensitivity(tri_sensitivity)
        if tri_mc is not None:
            _print_montecarlo(tri_mc)
        print(f"  Wrote {args.output}")
    return 0


def run_band_diplexer(args: argparse.Namespace) -> int:
    try:
        low_center = parse_si(str(args.low_center))
        high_center = parse_si(str(args.high_center))
        f_start = (
            parse_si(str(args.f_start))
            if args.f_start is not None
            else low_center / 2.0
        )
        f_stop = (
            parse_si(str(args.f_stop))
            if args.f_stop is not None
            else high_center * 2.0
        )
        band_config = BandDiplexerConfig(
            low_center_hz=low_center,
            high_center_hz=high_center,
            low_bandwidth_hz=parse_si(str(args.low_bw)),
            high_bandwidth_hz=parse_si(str(args.high_bw)),
            order=int(args.order),
            family=ApproximationFamily(str(args.family)),
            ripple_db=args.ripple,
            stopband_attenuation_db=args.stopband_att,
            z0_ohm=parse_si(str(args.z0)),
        )
        band_design = design_band_diplexer(
            band_config,
            SweepConfig(
                f_start_hz=f_start,
                f_stop_hz=f_stop,
                n_points=int(args.points),
                spacing=SweepSpacing(str(args.spacing)),
            ),
            backend=str(args.backend),
        )
        band_snap: SystemSnapResult | None = None
        if args.bom_series is not None:
            band_snap = snap_system_design(
                band_design, ESeries(args.bom_series)
            )
            band_design = cast(BandDiplexerDesign, band_snap.design)
        band_sensitivity: SystemSensitivityReport | None = None
        if args.sensitivity is not None:
            band_sensitivity = _sensitivity_report(
                band_design, float(args.sensitivity)
            )
        band_mc = _montecarlo_report(band_design, args)
        write_sparameters(band_design.network, args.output)
        if args.low_output is not None:
            write_sparameters(
                SParameters.from_analysis(band_design.low_analysis),
                args.low_output,
            )
        if args.high_output is not None:
            write_sparameters(
                SParameters.from_analysis(band_design.high_analysis),
                args.high_output,
            )
        if args.export_build_sheet is not None:
            _write_system_build_sheet(
                band_design,
                args.export_build_sheet,
                bool(args.bom_group),
                band_snap,
            )
    except (
        DiplexerError,
        SpecValidationError,
        AnalysisError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    band_metrics = band_design.metrics
    if args.json:
        print(
            json.dumps(
                {
                    "network": {
                        "n_ports": band_design.network.n_ports,
                        "n_points": band_design.network.n_points,
                        "f_min_hz": float(band_design.network.frequency_hz[0]),
                        "f_max_hz": float(band_design.network.frequency_hz[-1]),
                        "z0_ohm": band_design.network.z0_ohm,
                    },
                    "low_spec": filter_spec_to_mapping(band_design.low_spec),
                    "high_spec": filter_spec_to_mapping(band_design.high_spec),
                    "metrics": {
                        "low_band_hz": list(band_metrics.low_band_hz),
                        "high_band_hz": list(band_metrics.high_band_hz),
                        "low_insertion_loss_db": (
                            band_metrics.low_insertion_loss_db
                        ),
                        "low_out_of_band_db": band_metrics.low_out_of_band_db,
                        "low_return_loss_db": band_metrics.low_return_loss_db,
                        "high_insertion_loss_db": (
                            band_metrics.high_insertion_loss_db
                        ),
                        "high_out_of_band_db": band_metrics.high_out_of_band_db,
                        "high_return_loss_db": band_metrics.high_return_loss_db,
                        "crossover_hz": band_metrics.crossover_hz,
                    },
                    **(
                        {
                            "sensitivity": _system_sensitivity_to_json(
                                band_sensitivity
                            )
                        }
                        if band_sensitivity is not None
                        else {}
                    ),
                    **(
                        {"montecarlo": _montecarlo_to_json(band_mc)}
                        if band_mc is not None
                        else {}
                    ),
                },
                indent=2,
            )
        )
    else:
        low_text = format_engineering(band_config.low_center_hz, "Hz")
        high_text = format_engineering(band_config.high_center_hz, "Hz")
        low_bw = format_engineering(band_config.low_bandwidth_hz, "Hz")
        high_bw = format_engineering(band_config.high_bandwidth_hz, "Hz")
        print(
            f"Band diplexer {low_text} ({low_bw}) + {high_text} ({high_bw}), "
            f"{band_config.order}th order, Z0={band_config.z0_ohm:g} Ohm"
        )
        print(f"  {band_metrics.summary()}")
        if band_sensitivity is not None:
            _print_system_sensitivity(band_sensitivity)
        if band_mc is not None:
            _print_montecarlo(band_mc)
        print(f"  Wrote {args.output}")
    return 0

