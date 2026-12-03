"""CLI network, component and VNA commands."""

from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

from filterdesk.analysis.four_port import (
    FourPortError,
    four_port_metrics,
    mixed_mode_4port,
)
from filterdesk.analysis.multiport import MultiportError, SParameters
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.cli.options import (
    _spec_from_cli,
)
from filterdesk.components_std import (
    STARTER_PARTS,
    ComponentLibraryError,
    model_from_curve_csv,
    read_component_library,
    read_curve_csv,
    search_parts,
    write_component_library,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
)
from filterdesk.domain.units import parse_si
from filterdesk.io.touchstone import (
    TouchstoneError,
    read_sparameters,
    read_touchstone,
    write_sparameters,
)
from filterdesk.services.cavity import (
    CavityFilterConfig,
    CavityFilterError,
    design_cavity_filter,
)
from filterdesk.services.cavity_calibration import (
    CalibrationError,
    calibrate,
    read_calibration_csv,
    requests_from_mapping,
)
from filterdesk.services.cavity_physical import (
    CavityPhysicalError,
    CavityWave,
    CoaxialCavityConfig,
    design_coaxial_cavity,
)
from filterdesk.services.circulator import (
    CirculatorConfig,
    CirculatorError,
    design_circulator,
    design_isolator,
)
from filterdesk.services.coupled_layout import (
    CoupledLayoutError,
    build_coupled_layout,
    render_coupled_layout_dxf,
    render_coupled_layout_svg,
)
from filterdesk.services.coupled_line import (
    CoupledLineBpfConfig,
    CoupledLineError,
    design_coupled_line_bpf,
)
from filterdesk.services.coupled_pcb import (
    check_layout_drc,
    write_layout_gerber,
)
from filterdesk.services.model_comparison import compare_model_curve
from filterdesk.services.vna_measurement import (
    metadata_path_for,
    read_vna_metadata,
)
from filterdesk.services.vna_tuning import (
    VnaBoundMode,
    VnaTuningConfig,
    VnaTuningError,
    fit_circuit_to_measurement,
)
from filterdesk.synthesis import synthesize


def run_components(args: argparse.Namespace) -> int:
    try:
        catalog_parts = (
            read_component_library(args.library)
            if args.library is not None
            else STARTER_PARTS
        )
        if args.export is not None:
            write_component_library(catalog_parts, args.export)
            print(f"Wrote {args.export}", file=sys.stderr)
        selected = search_parts(
            catalog_parts, kind=args.kind, query=str(args.search)
        )
    except (ComponentLibraryError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "library": None if args.library is None else str(args.library),
                    "count": len(selected),
                    "parts": [
                        {
                            "id": part.id,
                            "manufacturer": part.manufacturer,
                            "mpn": part.mpn,
                            "kind": part.kind,
                            "value_si": part.value_si,
                            "value": part.value_text,
                            "package": part.package,
                            "tolerance_pct": part.tolerance_pct,
                            "voltage_v": part.voltage_v,
                            "current_a": part.current_a,
                            "dcr_ohm": part.dcr_ohm,
                            "srf_hz": part.srf_hz,
                            "q_min": part.q_min,
                            "esr_ohm": part.esr_ohm,
                            "esl_h": part.esl_h,
                            "source": part.source,
                            "notes": part.notes,
                            "model": (
                                None
                                if part.model is None
                                else part.model.to_mapping()
                            ),
                        }
                        for part in selected
                    ],
                },
                indent=2,
            )
        )
    else:
        for part in selected:
            print(
                f"{part.kind:10s} {part.value_text:10s} "
                f"{part.mpn:28s} {part.manufacturer:10s} "
                f"{part.package:6s}"
            )
        print(f"{len(selected)} part(s)", file=sys.stderr)
    return 0


def run_component_curve(args: argparse.Namespace) -> int:
    try:
        library_parts = read_component_library(args.library)
        target = next(
            (part for part in library_parts if part.mpn == args.part),
            None,
        )
        if target is None:
            raise ComponentLibraryError(f"unknown part {args.part}")
        model = model_from_curve_csv(
            args.csv,
            model_id=args.model_id or f"{target.mpn}-{args.curve}",
            curve=args.curve,
            confidence=args.confidence,
            notes=args.notes,
        )
        updated = replace(target, model=model)
        new_parts = tuple(
            updated if part.id == target.id else part
            for part in library_parts
        )
        write_component_library(new_parts, args.output)
    except (ComponentLibraryError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    points = model.q_points if args.curve == "q" else model.esr_points
    if args.json:
        print(
            json.dumps(
                {
                    "part": target.mpn,
                    "curve": args.curve,
                    "points": len(points),
                    "output": str(args.output),
                    "model": model.to_mapping(),
                },
                indent=2,
            )
        )
    else:
        print(
            f"Imported {len(points)} {args.curve} points into "
            f"{target.mpn}; wrote {args.output}",
            file=sys.stderr,
        )
    return 0


def run_mixed_mode(args: argparse.Namespace) -> int:
    try:
        data = read_touchstone(args.path)
        if data.n_ports != 4:
            raise FourPortError(
                f"mixed-mode requires a 4-port file (got {data.n_ports})"
            )
        mixed_report = mixed_mode_4port(
            data.s, data.frequency_hz, z0_ohm=data.z0_ohm
        )
        metrics = four_port_metrics(
            data.s, data.frequency_hz, z0_ohm=data.z0_ohm
        )
    except (TouchstoneError, FourPortError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        def _complex_matrix(
            matrix: NDArray[np.complex128],
        ) -> list[list[list[list[float]]]]:
            return [
                [
                    [[float(value.real), float(value.imag)] for value in row]
                    for row in plane
                ]
                for plane in matrix
            ]

        print(
            json.dumps(
                {
                    "source": data.source,
                    "n_ports": data.n_ports,
                    "n_points": data.n_points,
                    "frequency_hz": data.frequency_hz.tolist(),
                    "z0_ohm": mixed_report.z0_single_ended_ohm,
                    "z0_diff_ohm": mixed_report.z0_diff_ohm,
                    "z0_common_ohm": mixed_report.z0_common_ohm,
                    "sdd": _complex_matrix(mixed_report.sdd),
                    "sdc": _complex_matrix(mixed_report.sdc),
                    "scd": _complex_matrix(mixed_report.scd),
                    "scc": _complex_matrix(mixed_report.scc),
                    "metrics": metrics.to_mapping(),
                },
                indent=2,
            )
        )
    else:
        print(data.summary())
        print(
            f"mixed-mode refs: Zd={mixed_report.z0_diff_ohm:g} ohm, "
            f"Zc={mixed_report.z0_common_ohm:g} ohm"
        )
        print(metrics.summary())
        print("Frequency(Hz)  Sdd21(dB)  Sdc21(dB)  Scd21(dB)  Scc21(dB)")
        for index, freq in enumerate(mixed_report.frequency_hz):
            values = (
                mixed_report.sdd[index, 1, 0],
                mixed_report.sdc[index, 1, 0],
                mixed_report.scd[index, 1, 0],
                mixed_report.scc[index, 1, 0],
            )
            dbs = [
                20.0 * math.log10(max(float(np.abs(value)), 1e-15))
                for value in values
            ]
            print(
                f"{freq:12.6g}  {dbs[0]:10.2f}  {dbs[1]:10.2f}  "
                f"{dbs[2]:10.2f}  {dbs[3]:10.2f}"
            )
    return 0


def run_network(args: argparse.Namespace) -> int:
    try:
        if args.network_command == "info":
            network = read_sparameters(args.path)
            if args.json:
                print(
                    json.dumps(
                        {
                            "source": network.source,
                            "n_ports": network.n_ports,
                            "n_points": network.n_points,
                            "f_min_hz": float(network.frequency_hz[0]),
                            "f_max_hz": float(network.frequency_hz[-1]),
                            "z0_ohm": network.z0_ohm,
                            "max_abs_s": float(np.max(np.abs(network.s))),
                        },
                        indent=2,
                    )
                )
            else:
                print(network.summary())
                if network.source:
                    print(f"source: {network.source}")
                print(f"max |S|: {float(np.max(np.abs(network.s))):.6g}")
            return 0
        if args.network_command == "renumber":
            network = read_sparameters(args.path)
            order = tuple(
                int(part.strip()) for part in args.order.split(",") if part.strip()
            )
            network_result = network.port_renumber(order)
        elif args.network_command == "terminate":
            network = read_sparameters(args.path)
            text = args.load.strip().lower()
            if text in {"open", "inf", "infinity"}:
                load = complex(math.inf)
            elif text in {"short", "0"}:
                load = 0j
            else:
                load = complex(parse_si(text))
            network_result = network.terminate(
                args.port, z_load_ohm=load
            )
        elif args.network_command == "combine":
            network_result = SParameters.parallel_branches(
                [read_sparameters(path) for path in args.branches]
            )
        elif args.network_command == "cascade":
            networks = [read_sparameters(path) for path in args.branches]
            if any(network.n_ports != 2 for network in networks):
                raise MultiportError("cascade requires 2-port networks")
            network_result = networks[0]
            for branch in networks[1:]:
                network_result = network_result.cascade(branch)
        elif args.network_command == "connect":
            network_result = SParameters.connect(
                (read_sparameters(args.left), read_sparameters(args.right)),
                ((0, args.left_port, 1, args.right_port),),
            )
        else:  # pragma: no cover - argparse enforces the subcommand
            raise MultiportError(f"unknown network command: {args.network_command}")
        write_sparameters(network_result, args.output)
        print(f"Wrote {args.output}", file=sys.stderr)
    except (MultiportError, TouchstoneError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def run_circulator(args: argparse.Namespace) -> int:
    try:
        circulator_config = CirculatorConfig(
            insertion_loss_db=float(args.insertion_loss),
            isolation_db=float(args.isolation),
            return_loss_db=float(args.return_loss),
            z0_ohm=parse_si(str(args.z0)),
        )
        circulator_sweep = SweepConfig(
            f_start_hz=parse_si(str(args.f_start)),
            f_stop_hz=parse_si(str(args.f_stop)),
            n_points=int(args.points),
            spacing=SweepSpacing(str(args.spacing)),
        )
        circulator_design = (
            design_circulator(circulator_config, circulator_sweep)
            if args.command == "circulator"
            else design_isolator(circulator_config, circulator_sweep)
        )
        write_sparameters(circulator_design.network, args.output)
        if args.json:
            print(
                json.dumps(
                    {
                        "kind": args.command,
                        "output": str(args.output),
                        "n_ports": circulator_design.network.n_ports,
                        "n_points": circulator_design.network.n_points,
                        "z0_ohm": circulator_design.network.z0_ohm,
                        "insertion_loss_db": circulator_config.insertion_loss_db,
                        "isolation_db": circulator_config.isolation_db,
                        "return_loss_db": circulator_config.return_loss_db,
                    },
                    indent=2,
                )
            )
        else:
            print(circulator_design.summary())
            print(f"Wrote {args.output}", file=sys.stderr)
    except (CirculatorError, MultiportError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def run_coupled_line(args: argparse.Namespace) -> int:
    try:
        coupled_center = parse_si(str(args.center))
        coupled_bw = parse_si(str(args.bandwidth))
        coupled_config = CoupledLineBpfConfig(
            center_hz=coupled_center,
            bandwidth_hz=coupled_bw,
            order=int(args.order),
            family=ApproximationFamily(str(args.family)),
            ripple_db=float(args.ripple),
            z0_ohm=parse_si(str(args.z0)),
        )
        coupled_start = (
            parse_si(str(args.f_start))
            if args.f_start is not None
            else max(coupled_center - 2.0 * coupled_bw, coupled_center / 10.0)
        )
        coupled_stop = (
            parse_si(str(args.f_stop))
            if args.f_stop is not None
            else coupled_center + 2.0 * coupled_bw
        )
        coupled_sweep = SweepConfig(
            f_start_hz=coupled_start,
            f_stop_hz=coupled_stop,
            n_points=int(args.points),
            spacing=SweepSpacing(str(args.spacing)),
        )
        coupled_design = design_coupled_line_bpf(
            coupled_config, coupled_sweep, substrate=str(args.substrate)
        )
        write_sparameters(coupled_design.network, args.output)
        if args.layout_output is not None and args.layout is None:
            raise CoupledLayoutError(
                "--layout-output requires --layout"
            )
        layout = None
        layout_mode = args.layout or (
            "hairpin" if args.gerber_dir is not None else None
        )
        if layout_mode is not None:
            layout = build_coupled_layout(coupled_design, layout_mode)
        if (
            args.layout is not None
            and args.layout_output is None
            and args.gerber_dir is None
        ):
            raise CoupledLayoutError(
                "--layout requires --layout-output or --gerber-dir"
            )
        if args.layout_output is not None:
            assert layout is not None
            if args.layout_output.suffix.lower() == ".dxf":
                layout_text = render_coupled_layout_dxf(layout)
            else:
                layout_text = render_coupled_layout_svg(layout)
            args.layout_output.write_text(layout_text, encoding="utf-8")
        gerber_paths: tuple[Path, Path, Path] | None = None
        drc_summary = None
        if args.gerber_dir is not None:
            assert layout is not None
            drc_report = check_layout_drc(layout)
            drc_summary = drc_report.summary()
            if not drc_report.ok:
                raise CoupledLayoutError(drc_summary)
            gerber_paths = write_layout_gerber(
                layout,
                args.gerber_dir,
                stem=args.output.stem or "filterdesk",
            )
        if args.json:
            print(
                json.dumps(
                    {
                        "kind": "coupled-line",
                        "output": str(args.output),
                        "n_ports": coupled_design.network.n_ports,
                        "n_points": coupled_design.network.n_points,
                        "center_hz": coupled_config.center_hz,
                        "bandwidth_hz": coupled_config.bandwidth_hz,
                        "order": coupled_config.order,
                        "family": coupled_config.family.value,
                        "sections": [
                            {
                                "index": section.index,
                                "j_norm": section.j_norm,
                                "z0e_ohm": section.z0e_ohm,
                                "z0o_ohm": section.z0o_ohm,
                                "coupling": section.coupling,
                                "width_mm": section.width_mm,
                                "gap_mm": section.gap_mm,
                                "eeff_even": section.eeff_even,
                                "eeff_odd": section.eeff_odd,
                            }
                            for section in coupled_design.sections
                        ],
                        "warnings": list(coupled_design.warnings),
                        "layout": None if layout is None else layout.mode.value,
                        "layout_output": (
                            None
                            if args.layout_output is None
                            else str(args.layout_output)
                        ),
                        "routed": None if layout is None else layout.routed,
                        "drc": drc_summary,
                        "gerber": (
                            None
                            if gerber_paths is None
                            else [str(path) for path in gerber_paths]
                        ),
                    },
                    indent=2,
                )
            )
        else:
            print(coupled_design.summary())
            for section in coupled_design.sections:
                print(
                    f"  section {section.index}: "
                    f"Z0e={section.z0e_ohm:.3f} ohm, "
                    f"Z0o={section.z0o_ohm:.3f} ohm, "
                    f"k={section.coupling:.4f}, "
                    f"W={section.width_mm:.3f} mm, "
                    f"S={section.gap_mm:.3f} mm"
                )
            for warning in coupled_design.warnings:
                print(f"warning: {warning}", file=sys.stderr)
            print(f"Wrote {args.output}", file=sys.stderr)
            if args.layout is not None and args.layout_output is not None:
                print(f"Wrote {args.layout_output}", file=sys.stderr)
            if gerber_paths is not None:
                for path in gerber_paths:
                    print(f"Wrote {path}", file=sys.stderr)
            if drc_summary is not None:
                print(drc_summary, file=sys.stderr)
    except (
        CoupledLayoutError,
        CoupledLineError,
        MultiportError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def run_cavity(args: argparse.Namespace) -> int:
    try:
        center = parse_si(str(args.center))
        bandwidth = parse_si(str(args.bandwidth))
        config = CavityFilterConfig(
            center_hz=center,
            bandwidth_hz=bandwidth,
            order=int(args.order),
            family=ApproximationFamily(str(args.family)),
            ripple_db=(
                float(args.ripple) if args.ripple is not None else None
            ),
            qu=float(args.qu) if args.qu is not None else None,
            z0_ohm=parse_si(str(args.z0)),
        )
        start = (
            parse_si(str(args.f_start))
            if args.f_start is not None
            else max(center - 10.0 * bandwidth, center / 10.0)
        )
        stop = (
            parse_si(str(args.f_stop))
            if args.f_stop is not None
            else center + 10.0 * bandwidth
        )
        sweep = SweepConfig(
            f_start_hz=start,
            f_stop_hz=stop,
            n_points=int(args.points),
            spacing=SweepSpacing(str(args.spacing)),
        )
        design = design_cavity_filter(config, sweep)
        physical = None
        physical_requested = bool(
            args.physical
            or args.physical_output is not None
            or args.inner_diameter is not None
            or args.tuning_gap is not None
            or args.length is not None
            or args.wave != "quarter"
            or args.outer_diameter not in (None, "50")
            or args.metal_conductivity not in (None, "5.8e7")
            or args.dielectric_er not in (None, "1.0")
            or args.loss_tangent not in (None, "0.0")
        )
        if physical_requested:
            physical = design_coaxial_cavity(
                design,
                CoaxialCavityConfig(
                    wave=CavityWave(str(args.wave)),
                    outer_diameter_mm=parse_si(str(args.outer_diameter)),
                    inner_diameter_mm=(
                        parse_si(str(args.inner_diameter))
                        if args.inner_diameter is not None
                        else None
                    ),
                    z0_ohm=parse_si(str(args.z0)),
                    conductivity_s_m=parse_si(
                        str(args.metal_conductivity)
                    ),
                    dielectric_er=parse_si(str(args.dielectric_er)),
                    loss_tangent=parse_si(str(args.loss_tangent)),
                    tuning_gap_mm=(
                        parse_si(str(args.tuning_gap))
                        if args.tuning_gap is not None
                        else None
                    ),
                    length_mm=(
                        parse_si(str(args.length))
                        if args.length is not None
                        else None
                    ),
                ),
            )
            if config.qu is None:
                design = physical.estimated_design
        write_sparameters(design.network, args.output)
        if args.physical_output is not None and physical is not None:
            args.physical_output.write_text(
                json.dumps(physical.to_mapping(), indent=2) + "\n",
                encoding="utf-8",
            )
    except (
        CavityFilterError,
        CavityPhysicalError,
        MultiportError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "kind": "cavity",
                    "output": str(args.output),
                    "center_hz": config.center_hz,
                    "bandwidth_hz": config.bandwidth_hz,
                    "order": config.order,
                    "family": config.family.value,
                    "ripple_db": (
                        config.ripple_db
                        if config.family is ApproximationFamily.CHEBYSHEV_TYPE_I
                        else None
                    ),
                    "qu": config.qu,
                    "s2p_qu": design.config.qu,
                    "z0_ohm": config.z0_ohm,
                    "fbw": design.meta["fbw"],
                    "g_values": list(design.g_values),
                    "couplings": [
                        {
                            "index": coupling.index,
                            "k": coupling.k,
                            "m": coupling.m,
                        }
                        for coupling in design.couplings
                    ],
                    "coupling_matrix": [
                        list(row) for row in design.coupling_matrix
                    ],
                    "qe_in": design.qe_in,
                    "qe_out": design.qe_out,
                    "center_il_db": design.center_il_db,
                    "n_points": design.network.n_points,
                    "warnings": list(
                        design.warnings
                        if physical is None
                        else physical.warnings
                    ),
                    "physical": (
                        None if physical is None else physical.to_mapping()
                    ),
                },
                indent=2,
            )
        )
    else:
        print(design.summary())
        for coupling in design.couplings:
            print(
                f"  k{coupling.index}{coupling.index + 1} = "
                f"{coupling.k:.6g} (m={coupling.m:.6g})"
            )
        if not design.couplings:
            print("  single resonator: no inter-resonator coupling")
        if physical is not None:
            print(physical.summary())
            for target in physical.coupling_targets:
                print(
                    f"  coupling {target.index}-{target.index + 1}: "
                    f"k={target.k:.6g}, "
                    f"BW={target.coupling_bandwidth_hz / 1e6:.6g} MHz"
                )
            if config.qu is None:
                print(
                    "  using the estimated physical Qu for the exported .s2p"
                )
            for warning in physical.warnings:
                print(f"warning: {warning}", file=sys.stderr)
        else:
            for warning in design.warnings:
                print(f"warning: {warning}", file=sys.stderr)
        print(f"Wrote {args.output}", file=sys.stderr)
        if physical is not None and args.physical_output is not None:
            print(f"Wrote {args.physical_output}", file=sys.stderr)
    return 0


def run_cavity_calibrate(args: argparse.Namespace) -> int:
    try:
        curves = read_calibration_csv(args.csv)
        target_data = json.loads(args.target.read_text(encoding="utf-8"))
        if not isinstance(target_data, dict):
            raise CalibrationError("target JSON must be an object")
        result = calibrate(curves, requests_from_mapping(target_data))
    except (CalibrationError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.to_mapping(), indent=2))
    else:
        print(result.summary())
        for target in result.targets:
            if target.dimension_mm is None:
                dimension = "-"
            else:
                dimension = f"{target.dimension_mm:.6g} mm"
            suffix = " (extrapolated)" if target.extrapolated else ""
            print(
                f"  {target.label}: target {target.target:.6g} -> "
                f"{dimension}{suffix}"
            )
        for warning in result.warnings:
            print(f"warning: {warning}", file=sys.stderr)
    if any(target.dimension_mm is None for target in result.targets):
        return 2
    return 0


def run_component_compare(args: argparse.Namespace) -> int:
    try:
        library_parts = read_component_library(args.library)
        target = next(
            (part for part in library_parts if part.mpn == args.part),
            None,
        )
        if target is None:
            raise ComponentLibraryError(f"unknown part {args.part}")
        if target.model is None:
            raise ComponentLibraryError(
                f"part {target.mpn} has no model curve"
            )
        measured_points = read_curve_csv(args.csv)
        comparison = compare_model_curve(
            target.model,
            measured_points,
            curve=args.curve,
            part_mpn=target.mpn,
        )
    except (ComponentLibraryError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "part": comparison.part_mpn,
                    "curve": comparison.curve,
                    "model_id": comparison.model_id,
                    "model_min_hz": comparison.model_min_hz,
                    "model_max_hz": comparison.model_max_hz,
                    "overlap_points": comparison.overlap_points,
                    "extrapolated_points": comparison.extrapolated_points,
                    "rms_error": comparison.rms_error,
                    "max_abs_error": comparison.max_abs_error,
                    "mean_abs_relative_error_pct": (
                        comparison.mean_abs_relative_error_pct
                    ),
                    "points": [
                        {
                            "frequency_hz": point.frequency_hz,
                            "measured": point.measured,
                            "predicted": point.predicted,
                            "error": point.error,
                            "relative_error_pct": point.relative_error_pct,
                            "extrapolated": point.extrapolated,
                        }
                        for point in comparison.points
                    ],
                    "summary": comparison.summary(),
                },
                indent=2,
            )
        )
    else:
        print(comparison.summary())
        print("frequency_hz measured model error rel_pct range")
        for point in comparison.points:
            relative = (
                "n/a"
                if point.relative_error_pct is None
                else f"{point.relative_error_pct:.4g}"
            )
            location = "outside" if point.extrapolated else "inside"
            print(
                f"{point.frequency_hz:.6g} "
                f"{point.measured:.6g} "
                f"{point.predicted:.6g} "
                f"{point.error:+.6g} "
                f"{relative} {location}"
            )
    return 0


def run_touchstone_info(args: argparse.Namespace) -> int:
    try:
        data = read_touchstone(args.path)
    except (TouchstoneError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        f = data.frequency_hz
        print(
            json.dumps(
                {
                    "source": data.source,
                    "n_ports": data.n_ports,
                    "n_points": data.n_points,
                    "f_min_hz": float(f.min()),
                    "f_max_hz": float(f.max()),
                    "z0_ohm": data.z0_ohm,
                    "freq_unit": data.freq_unit,
                    "data_format": data.data_format,
                    "comments": data.comments,
                },
                indent=2,
            )
        )
    else:
        print(data.summary())
        if data.source:
            print(f"source: {data.source}")
    return 0


def run_tune_vna(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        data = read_touchstone(args.measured)
        measured = data.to_analysis_result()
        holdout = None
        if args.holdout is not None:
            holdout = read_touchstone(args.holdout).to_analysis_result()
        meta_path = args.metadata
        if meta_path is None:
            candidate = metadata_path_for(args.measured)
            meta_path = candidate if candidate.exists() else None
        metadata = None if meta_path is None else read_vna_metadata(meta_path)
        nominal = synthesize(spec)
        cfg = VnaTuningConfig(
            bound_pct=float(args.bound),
            bound_mode=VnaBoundMode(str(args.bound_mode)),
            max_points=int(args.max_points),
            max_nfev=int(args.max_nfev),
            global_starts=int(args.global_starts),
            fit_s11=not args.no_s11,
            fit_s21=not args.no_s21,
            fit_phase=bool(args.fit_phase),
            phase_weight=float(args.phase_weight),
            phase_min_db=float(args.phase_min_db),
            max_delay_ns=float(args.max_delay_ns),
            f_min_hz=parse_si(str(args.f_min)) if args.f_min else None,
            f_max_hz=parse_si(str(args.f_max)) if args.f_max else None,
        )
        tuned = fit_circuit_to_measurement(
            nominal.circuit, measured, cfg, holdout=holdout
        )
    except (VnaTuningError, TouchstoneError, OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "initial_rms_db": tuned.initial_rms_db,
                    "final_rms_db": tuned.final_rms_db,
                    "improvement_db": tuned.improvement_db,
                    "initial_rms_s11_db": tuned.initial_rms_s11_db,
                    "final_rms_s11_db": tuned.final_rms_s11_db,
                    "initial_rms_s21_db": tuned.initial_rms_s21_db,
                    "final_rms_s21_db": tuned.final_rms_s21_db,
                    "success": tuned.success,
                    "message": tuned.message,
                    "n_evaluations": tuned.n_evaluations,
                    "n_points": int(tuned.frequency_hz.size),
                    "holdout_rms_db": tuned.holdout_rms_db,
                    "holdout_rms_s11_db": tuned.holdout_rms_s11_db,
                    "holdout_rms_s21_db": tuned.holdout_rms_s21_db,
                    "holdout_points": tuned.holdout_points,
                    "quality_notes": list(tuned.quality_notes),
                    "metadata": (
                        None
                        if metadata is None
                        else {
                            "vna_model": metadata.vna_model,
                            "calibration": metadata.calibration,
                            "reference_plane": metadata.reference_plane,
                            "cables": metadata.cables,
                            "connectors": metadata.connectors,
                            "terminations": metadata.terminations,
                            "fixture": metadata.fixture,
                            "temperature_c": metadata.temperature_c,
                            "measured_at": metadata.measured_at,
                            "operator": metadata.operator,
                            "notes": metadata.notes,
                        }
                    ),
                    "bound_mode": tuned.bound_mode.value,
                    "n_starts": tuned.n_starts,
                    "delay_s": tuned.delay_s,
                    "phase_s11_deg": tuned.phase_s11_deg,
                    "phase_s21_deg": tuned.phase_s21_deg,
                    "components": [
                        {"ref": ref, "initial": float(a), "final": float(b)}
                        for ref, a, b in zip(
                            tuned.refs,
                            tuned.initial_values,
                            tuned.final_values,
                            strict=True,
                        )
                    ],
                },
                indent=2,
            )
        )
        return 0
    print(
        f"VNA fit: {tuned.initial_rms_db:.3f} -> {tuned.final_rms_db:.3f} dB RMS "
        f"({tuned.improvement_db:+.3f} dB, {tuned.n_evaluations} evaluations, "
        f"{tuned.frequency_hz.size} points)"
    )
    print(
        f"  S21 {tuned.initial_rms_s21_db:.3f} -> {tuned.final_rms_s21_db:.3f} dB, "
        f"S11 {tuned.initial_rms_s11_db:.3f} -> {tuned.final_rms_s11_db:.3f} dB"
    )
    if tuned.delay_s is not None:
        print(
            f"  Phase model: delay {tuned.delay_s * 1e9:.3f} ns, "
            f"S21 {tuned.phase_s21_deg or 0.0:+.2f} deg, "
            f"S11 {tuned.phase_s11_deg or 0.0:+.2f} deg"
        )
    if tuned.holdout_rms_db is not None:
        print(
            f"  Holdout: {tuned.holdout_rms_db:.3f} dB RMS "
            f"({tuned.holdout_points} points)"
        )
    if tuned.quality_notes:
        print(f"  quality: {'; '.join(tuned.quality_notes)}")
    if metadata is not None:
        print(f"  metadata: {metadata.summary()}")
    for ref, initial, final in zip(
        tuned.refs, tuned.initial_values, tuned.final_values, strict=True
    ):
        pct = (final / initial - 1.0) * 100.0
        print(f"  {ref}: {initial:.6g} -> {final:.6g} ({pct:+.2f}%)")
    return 0

