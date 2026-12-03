"""CLI core commands: synthesis, analysis and file conversion."""

from __future__ import annotations

import argparse
import json
import sys

from filterdesk.analysis.adapters.abcd_ladder import AnalysisError
from filterdesk.analysis.compliance import (
    check_spec_compliance,
)
from filterdesk.analysis.derived import (
    group_delay_s,
    insertion_loss_db,
    mag_db,
    return_loss_db,
    vswr,
)
from filterdesk.analysis.harmonics import (
    HarmonicError,
    HarmonicReport,
    compute_harmonics,
)
from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.stress import (
    StressError,
    StressReport,
    compute_stress_sweep,
)
from filterdesk.cli.options import (
    _default_sweep,
    _microstrip_substrate,
    _nonideal_kwargs,
    _spec_from_cli,
)
from filterdesk.cli.output import (
    _emit_synthesis_note,
    _harmonics_to_json,
    _print_analysis_human,
    _print_compliance,
    _print_harmonics,
    _print_snap_report,
    _print_stress,
    _print_synth_human,
    _snap_to_json,
    _stress_frequency,
    _stress_sweep_frequencies,
    _stress_to_json,
    _synth_to_json,
)
from filterdesk.components_std import (
    ESeries,
    SnapStrategy,
    nonidealize_circuit,
    snap_circuit,
)
from filterdesk.domain.circuit import (
    MicrostripLineElement,
    MicrostripStubElement,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
    FilterResponse,
)
from filterdesk.domain.specs import (
    SpecValidationError,
    filter_spec_to_mapping,
)
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.io.build_sheet import (
    write_build_sheet,
)
from filterdesk.io.csv_export import (
    CsvExportError,
    analysis_from_touchstone,
    export_csv,
)
from filterdesk.io.qucs import write_qucs_schematic
from filterdesk.io.spice import (
    write_ltspice_asc,
    write_spice_netlist,
)
from filterdesk.io.touchstone import (
    TouchstoneError,
    read_touchstone,
    write_touchstone_s2p,
)
from filterdesk.plotting import get_plot_backend
from filterdesk.services.bands import (
    ALL_PRESETS,
)
from filterdesk.services.compare import CompareError, compare_results
from filterdesk.services.session import default_sweep_for_spec
from filterdesk.synthesis import synthesis_note, synthesize
from filterdesk.synthesis.api import SynthesisResult
from filterdesk.synthesis.distributed import (
    DistributedSynthesisError,
    design_distributed_highpass,
    design_distributed_highpass_shunt,
    design_distributed_lowpass,
)
from filterdesk.synthesis.order_estimate import (
    OrderEstimateError,
    estimate_minimum_order,
)


def run_analyze(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        synth = synthesize(spec)
        _emit_synthesis_note(spec)
        nonideal = _nonideal_kwargs(args)
        loss_model = getattr(args, "inductor_loss_model", None)
        if nonideal or loss_model is not None:
            synth = SynthesisResult(
                spec=synth.spec,
                prototype=synth.prototype,
                circuit=nonidealize_circuit(
                    synth.circuit,
                    **nonideal,
                    inductor_loss_model=loss_model or "constant",
                ),
            )
        sweep = _default_sweep(spec, args)
        analysis = analyze_circuit(synth.circuit, sweep, backend=str(args.backend))
    except (
        SpecValidationError,
        AnalysisError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    s21 = mag_db(analysis.s21)
    s11 = mag_db(analysis.s11)
    gd = group_delay_s(analysis.frequency_hz, analysis.s21)
    vs = vswr(analysis)

    stress: StressReport | None = None
    if args.power > 0.0:
        stress_freq = _stress_frequency(spec)
        if stress_freq is not None:
            try:
                stress = compute_stress_sweep(
                    synth.circuit,
                    power_w=args.power,
                    frequencies_hz=_stress_sweep_frequencies(analysis),
                    reference_hz=stress_freq,
                )
            except StressError:
                stress = None

    harmonics: HarmonicReport | None = None
    if args.harmonics or args.harmonics_f0 is not None:
        f0 = (
            parse_si(str(args.harmonics_f0))
            if args.harmonics_f0
            else _stress_frequency(spec)
        )
        if f0 is not None and f0 > 0.0:
            try:
                harmonics = compute_harmonics(analysis, f0)
            except HarmonicError:
                harmonics = None
    if args.export_s2p is not None:
        write_touchstone_s2p(
            analysis,
            args.export_s2p,
            comment=f"family={spec.family.value} order={spec.order}",
        )
        print(f"Wrote {args.export_s2p}", file=sys.stderr)

    if args.export_smith is not None:
        get_plot_backend().save_smith_chart(
            analysis,
            args.export_smith,
            title=(
                f"Smith — {spec.family.value} n={spec.order} {spec.response.value}"
            ),
        )
        print(f"Wrote {args.export_smith}", file=sys.stderr)

    if args.export_csv is not None:
        export_csv(
            analysis,
            args.export_csv,
            comment=(
                f"family={spec.family.value} order={spec.order} "
                f"{spec.response.value} backend={analysis.backend}"
            ),
        )
        print(f"Wrote {args.export_csv}", file=sys.stderr)

    if args.export_spice is not None:
        write_spice_netlist(
            synth.circuit,
            args.export_spice,
            title=(f"{spec.family.value} n={spec.order} {spec.response.value}"),
            ac=sweep,
        )
        print(f"Wrote {args.export_spice}", file=sys.stderr)

    if args.export_asc is not None:
        write_ltspice_asc(
            synth.circuit,
            args.export_asc,
            title=f"{spec.family.value} n={spec.order} {spec.response.value}",
            ac=sweep,
        )
        print(f"Wrote {args.export_asc}", file=sys.stderr)

    if args.export_qucs is not None:
        write_qucs_schematic(
            synth.circuit,
            args.export_qucs,
            title=f"{spec.family.value} n={spec.order} {spec.response.value}",
            sweep=sweep,
        )
        print(f"Wrote {args.export_qucs}", file=sys.stderr)

    if args.export_build_sheet is not None:
        bom_series = ESeries(args.bom_series) if args.bom_series else None
        bom_columns = (
            tuple(
                column.strip()
                for column in args.bom_columns.split(",")
                if column.strip()
            )
            if args.bom_columns
            else None
        )
        write_build_sheet(
            synth.circuit,
            args.export_build_sheet,
            spec=spec,
            stress=stress,
            power_w=args.power,
            harmonics=harmonics,
            title=f"{spec.family.value} n={spec.order} {spec.response.value}",
            series=bom_series,
            group=bool(args.bom_group),
            columns=bom_columns,
        )
        print(f"Wrote {args.export_build_sheet}", file=sys.stderr)

    compliance = check_spec_compliance(spec, synth.circuit) if args.check else None

    if args.json:
        n = analysis.frequency_hz.shape[0]
        idxs = sorted({0, n // 4, n // 2, 3 * n // 4, n - 1})
        samples = []
        for i in idxs:
            samples.append(
                {
                    "frequency_hz": float(analysis.frequency_hz[i]),
                    "s21_db": float(s21[i]),
                    "s11_db": float(s11[i]),
                    "vswr": float(vs[i]),
                    "group_delay_s": float(gd[i]),
                    "il_db": float(insertion_loss_db(analysis)[i]),
                    "rl_db": float(return_loss_db(analysis)[i]),
                }
            )
        payload = {
            "spec": filter_spec_to_mapping(spec),
            "backend": analysis.backend,
            "n_points": n,
            "samples": samples,
        }
        note = synthesis_note(spec)
        if note is not None:
            payload["note"] = note
        if compliance is not None:
            payload["compliance"] = compliance.to_mapping()
        if nonideal:
            payload["nonideal"] = nonideal
        if stress is not None:
            payload["stress"] = _stress_to_json(stress)
        if harmonics is not None:
            payload["harmonics"] = _harmonics_to_json(harmonics)
        print(json.dumps(payload, indent=2))
    else:
        _print_analysis_human(
            synth,
            analysis.backend,
            analysis.frequency_hz.shape[0],
            [float(x) for x in s21],
            [float(x) for x in s11],
            [float(x) for x in analysis.frequency_hz],
            [float(x) * 1e9 for x in gd],
            [float(x) for x in vs],
        )
        if stress is not None:
            _print_stress(stress)
        if harmonics is not None:
            _print_harmonics(harmonics)
        if compliance is not None:
            _print_compliance(compliance)
    return 0


def run_gui_command(args: argparse.Namespace) -> int:
    from filterdesk.gui import run_gui

    return run_gui()


def run_snap(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        result = synthesize(spec)
        _emit_synthesis_note(spec)
        snapped_circuit, report = snap_circuit(
            result.circuit, ESeries(args.series), SnapStrategy(args.strategy)
        )
        snapped_result = SynthesisResult(
            spec=result.spec,
            prototype=result.prototype,
            circuit=snapped_circuit,
        )
    except (SpecValidationError, OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(_snap_to_json(snapped_result, report), indent=2))
    else:
        _print_snap_report(report)
        _print_synth_human(snapped_result)
    return 0


def run_compare(args: argparse.Namespace) -> int:
    try:
        sim = read_touchstone(args.simulated).to_analysis_result()
        mea = read_touchstone(args.measured).to_analysis_result()
    except (TouchstoneError, OSError) as exc:
        print(f"compare failed: {exc}", file=sys.stderr)
        return 2
    try:
        cmp = compare_results(sim, mea)
    except CompareError as exc:
        print(f"compare failed: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(
            json.dumps(
                {
                    "n_points": cmp.n_points,
                    "f_min_hz": cmp.f_min_hz,
                    "f_max_hz": cmp.f_max_hz,
                    "s21_db_rms_error": cmp.s21_db_rms_error,
                    "s21_db_max_error": cmp.s21_db_max_error,
                    "s11_db_rms_error": cmp.s11_db_rms_error,
                    "s11_db_max_error": cmp.s11_db_max_error,
                },
                indent=2,
            )
        )
    else:
        print(cmp.summary())
    return 0


def run_estimate_order(args: argparse.Namespace) -> int:
    response = FilterResponse(args.response)
    band = response in (
        FilterResponse.BAND_PASS,
        FilterResponse.BAND_STOP,
    )
    band_kwargs: dict[str, float] = {}
    try:
        if band:
            if args.pass_band is None or args.stop_band is None:
                raise OrderEstimateError(
                    "band-pass/band-stop require --pass-band and --stop-band"
                )
            band_kwargs = {
                "f_pass_low_hz": parse_si(str(args.pass_band[0])),
                "f_pass_high_hz": parse_si(str(args.pass_band[1])),
                "f_stop_low_hz": parse_si(str(args.stop_band[0])),
                "f_stop_high_hz": parse_si(str(args.stop_band[1])),
            }
            scalar_kwargs: dict[str, float] = {}
        else:
            if args.f_pass is None or args.f_stop is None:
                raise OrderEstimateError(
                    "low-pass/high-pass require --f-pass and --f-stop"
                )
            scalar_kwargs = {
                "f_pass_hz": parse_si(str(args.f_pass)),
                "f_stop_hz": parse_si(str(args.f_stop)),
            }
        estimate = estimate_minimum_order(
            ApproximationFamily(args.family),
            response,
            passband_attenuation_db=float(args.ap),
            stopband_attenuation_db=float(args.as_db),
            **scalar_kwargs,
            **band_kwargs,
        )
    except (OrderEstimateError, SpecValidationError, ValueError) as exc:
        print(f"estimate-order failed: {exc}", file=sys.stderr)
        return 1
    if args.json:
        estimate_payload: dict[str, object] = {
            "order": estimate.order,
            "family": estimate.family.value,
            "response": estimate.response.value,
            "passband_attenuation_db": estimate.passband_attenuation_db,
            "stopband_attenuation_db": estimate.stopband_attenuation_db,
            "omega_ratio": estimate.omega_ratio,
            "natural_freq_hz": estimate.natural_freq_hz,
            "notes": estimate.notes,
        }
        if band:
            estimate_payload.update(
                {
                    "f_pass_low_hz": estimate.f_pass_low_hz,
                    "f_pass_high_hz": estimate.f_pass_high_hz,
                    "f_stop_low_hz": estimate.f_stop_low_hz,
                    "f_stop_high_hz": estimate.f_stop_high_hz,
                    "natural_freq_low_hz": estimate.natural_freq_low_hz,
                    "natural_freq_high_hz": estimate.natural_freq_high_hz,
                }
            )
        else:
            estimate_payload.update(
                {
                    "f_pass_hz": estimate.f_pass_hz,
                    "f_stop_hz": estimate.f_stop_hz,
                }
            )
        print(json.dumps(estimate_payload, indent=2))
    else:
        print(f"Minimum order: {estimate.order}")
        print(f"Family:        {estimate.family.value}")
        print(f"Response:      {estimate.response.value}")
        if band:
            print(
                "Passband:      "
                f"{format_engineering(estimate.f_pass_low_hz or 0.0, 'Hz')}"
                " – "
                f"{format_engineering(estimate.f_pass_high_hz or 0.0, 'Hz')}"
            )
            print(
                "Stopband:      "
                f"{format_engineering(estimate.f_stop_low_hz or 0.0, 'Hz')}"
                " – "
                f"{format_engineering(estimate.f_stop_high_hz or 0.0, 'Hz')}"
            )
        else:
            print(f"f_pass:        {format_engineering(estimate.f_pass_hz, 'Hz')}")
            print(f"f_stop:        {format_engineering(estimate.f_stop_hz, 'Hz')}")
        print(f"Ap:            {estimate.passband_attenuation_db:g} dB")
        print(f"As:            {estimate.stopband_attenuation_db:g} dB")
        print(f"Ωs ratio:      {estimate.omega_ratio:.6g}")
        print(
            f"Natural f:     {format_engineering(estimate.natural_freq_hz, 'Hz')}"
        )
        print(f"Notes:         {estimate.notes}")
    return 0


def run_distributed(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        dist_substrate = _microstrip_substrate(args)
        if spec.response == FilterResponse.LOW_PASS:
            if args.realization != "series":
                raise DistributedSynthesisError(
                    "--realization shunt applies only to high-pass designs"
                )
            dist_design = design_distributed_lowpass(
                spec,
                dist_substrate,
                electrical_length_deg=float(args.angle),
                z0_min_ohm=float(args.z0_min),
                z0_max_ohm=float(args.z0_max),
            )
        elif spec.response == FilterResponse.HIGH_PASS:
            if args.realization == "shunt":
                dist_design = design_distributed_highpass_shunt(
                    spec,
                    dist_substrate,
                    z0_min_ohm=float(args.z0_min),
                    z0_max_ohm=float(args.z0_max),
                )
            else:
                dist_design = design_distributed_highpass(
                    spec,
                    dist_substrate,
                    z0_min_ohm=float(args.z0_min),
                    z0_max_ohm=float(args.z0_max),
                )
        else:
            raise DistributedSynthesisError(
                "distributed synthesis supports low-pass and high-pass only"
            )
        dist_sweep = default_sweep_for_spec(spec)
        dist_result = analyze_circuit(
            dist_design.circuit, dist_sweep, backend="abcd"
        )
        if args.export_s2p is not None:
            write_touchstone_s2p(
                dist_result,
                args.export_s2p,
                comment="FilterDesk distributed microstrip realization",
            )
            print(f"Wrote {args.export_s2p}", file=sys.stderr)
        if args.export_build_sheet is not None:
            write_build_sheet(
                dist_design.circuit,
                args.export_build_sheet,
                spec=spec,
                title="Distributed microstrip realization",
            )
            print(f"Wrote {args.export_build_sheet}", file=sys.stderr)
    except (
        DistributedSynthesisError,
        SpecValidationError,
        OSError,
        json.JSONDecodeError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    dist_line_rows = [
        {
            "ref": el.id,
            "role": el.role.value,
            "type": el.element_type.value,
            "stub_kind": (
                el.stub_kind.value
                if isinstance(el, MicrostripStubElement)
                else None
            ),
            "z0_ohm": el.z0_ohm,
            "width_mm": el.width_mm,
            "length_mm": el.length_m * 1e3,
            "angle_deg": el.angle_deg,
            "substrate": el.substrate,
        }
        for el in dist_design.circuit.elements
        if isinstance(el, (MicrostripLineElement, MicrostripStubElement))
    ]
    if args.json:
        print(
            json.dumps(
                {
                    "spec": filter_spec_to_mapping(spec),
                    "substrate": dist_design.substrate.name,
                    "electrical_length_deg": dist_design.electrical_length_deg,
                    "realization": dist_design.meta.get("realization", "series"),
                    "practicality": dist_design.meta.get("practicality"),
                    "warnings": list(dist_design.warnings),
                    "lines": dist_line_rows,
                },
                indent=2,
            )
        )
    else:
        response_label = (
            "LP"
            if spec.response == FilterResponse.LOW_PASS
            else (
                "HP (all-shunt microstrip)"
                if args.realization == "shunt"
                else "HP"
            )
        )
        if spec.response == FilterResponse.HIGH_PASS:
            if (
                dist_design.meta.get("realization")
                == "optimum_distributed_highpass"
            ):
                length_text = (
                    "optimum-distributed exact, "
                    f"theta={dist_design.electrical_length_deg:g} deg"
                )
            else:
                length_text = "stub Z0 fitted, theta=45 deg"
        else:
            length_text = (
                "per-section lengths optimized"
                if dist_design.optimized
                else f"theta={dist_design.electrical_length_deg:g} deg"
            )
        print(
            f"Distributed {response_label}: {spec.family.value}, "
            f"order {spec.order}, {dist_design.substrate.name}, {length_text}"
        )
        practicality = dist_design.meta.get("practicality")
        if isinstance(practicality, dict):
            print(f"Practicality: {practicality.get('summary')}")
            for warning in practicality.get("warnings", []):
                print(f"  warning: {warning}")
            for suggestion in practicality.get("suggestions", []):
                print(f"  suggestion: {suggestion}")
        for dist_line in dist_line_rows:
            print(
                f"  {dist_line['ref']}: Z0={dist_line['z0_ohm']:.4g} ohm, "
                f"W={dist_line['width_mm']:.3g} mm, "
                f"L={dist_line['length_mm']:.4g} mm"
            )
        for dist_warning in dist_design.warnings:
            print(f"  warning: {dist_warning}", file=sys.stderr)
    return 0


def run_synthesize(args: argparse.Namespace) -> int:
    try:
        spec = _spec_from_cli(args)
        result = synthesize(spec)
        _emit_synthesis_note(spec)
    except (SpecValidationError, OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    compliance = check_spec_compliance(spec, result.circuit) if args.check else None
    if args.json:
        payload = _synth_to_json(result)
        if compliance is not None:
            payload["compliance"] = compliance.to_mapping()
        print(json.dumps(payload, indent=2))
    else:
        _print_synth_human(result)
        if compliance is not None:
            _print_compliance(compliance)
    return 0


def run_to_csv(args: argparse.Namespace) -> int:
    columns = tuple(
        name.strip() for name in str(args.columns).split(",") if name.strip()
    )
    try:
        data = read_touchstone(args.input)
        analysis_result = analysis_from_touchstone(data)
        export_csv(
            analysis_result,
            args.output,
            columns=columns,
            comment=f"source={args.input}",
        )
    except (
        TouchstoneError,
        CsvExportError,
        OSError,
        ValueError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Wrote {args.output}", file=sys.stderr)
    return 0


def run_bands(args: argparse.Namespace) -> int:
    for preset in ALL_PRESETS:
        print(
            f"  {preset.name:14s} "
            f"{format_engineering(preset.low_hz, 'Hz', digits=4)} – "
            f"{format_engineering(preset.high_hz, 'Hz', digits=4)}  "
            f"(center {format_engineering(preset.center_hz, 'Hz', digits=4)})"
        )
    return 0

