"""CLI standalone calculators."""

from __future__ import annotations

import argparse
import json
import math
import sys

from filterdesk.analysis.common_mode import CommonModeError, common_mode_sweep
from filterdesk.analysis.mixed_mode import MixedModeError, mixed_mode_balun
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.cli.options import (
    _microstrip_substrate,
)
from filterdesk.components_std import (
    AirCoilError,
    AttenuatorError,
    AttenuatorKind,
    BalunError,
    BalunKind,
    CoaxStubError,
    CoaxStubKind,
    MatchingError,
    MatchingTopology,
    MicrostripError,
    StubKind,
    ToroidError,
    TransformerTopology,
    coax_stub_response,
    design_air_coil,
    design_attenuator,
    design_balun,
    design_balun_options,
    design_coax_stub,
    design_matching,
    design_microstrip,
    design_quarter_wave_transformer,
    design_stub,
    design_toroid,
    find_core,
    list_cores,
    make_custom_core,
)
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.io.spice import (
    write_tlt_spice_netlist,
)


def run_match(args: argparse.Namespace) -> int:
    try:
        match_design = design_matching(
            parse_si(str(args.z0)),
            parse_si(str(args.rl)),
            parse_si(str(args.xl)),
            parse_si(str(args.f)),
            MatchingTopology(args.topology),
            args.q,
        )
    except (MatchingError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "topology": match_design.topology.value,
                    "frequency_hz": match_design.frequency_hz,
                    "source_ohm": match_design.source_ohm,
                    "load_r_ohm": match_design.load_r_ohm,
                    "load_x_ohm": match_design.load_x_ohm,
                    "q": match_design.q,
                    "input_impedance_ohm": [
                        match_design.input_impedance_ohm.real,
                        match_design.input_impedance_ohm.imag,
                    ],
                    "elements": [
                        {"role": e.role.value, "kind": e.kind, "value": e.value}
                        for e in match_design.elements
                    ],
                },
                indent=2,
            )
        )
    else:
        print(
            f"{match_design.topology.value.upper()} match "
            f"{match_design.source_ohm:g} -> {match_design.load_r_ohm:g}"
            f"{match_design.load_x_ohm:+g}j @ "
            f"{format_engineering(match_design.frequency_hz, 'Hz', digits=4)}:"
        )
        for e in match_design.elements:
            unit = "H" if e.kind == "L" else "F"
            print(
                f"  {e.role.value:6s} {e.kind} = "
                f"{format_engineering(e.value, unit, digits=4)}"
            )
        print(
            f"  Zin = {match_design.input_impedance_ohm.real:.4g}"
            f"{match_design.input_impedance_ohm.imag:+g}j Ohm"
        )
    return 0


def run_microstrip(args: argparse.Namespace) -> int:
    try:
        substrate = _microstrip_substrate(args)
        frequency = parse_si(str(args.frequency))
        if args.command == "microstrip":
            line = design_microstrip(
                parse_si(str(args.z0)),
                substrate,
                frequency,
                length_m=parse_si(str(args.length)),
            )
            payload = {
                "kind": "microstrip",
                "substrate": substrate.name,
                "er": substrate.er,
                "h_mm": substrate.h_mm,
                "tan_delta": substrate.tan_delta,
                "z0_ohm": line.z0_ohm,
                "width_mm": line.width_mm,
                "eeff": line.eeff,
                "wavelength_m": line.wavelength_m,
                "quarter_wave_m": line.quarter_wave_m,
                "length_m": line.length_m,
                "length_deg": line.electrical_length_deg(),
                "conductor_loss_db_per_m": line.conductor_loss_db_per_m,
                "dielectric_loss_db_per_m": line.dielectric_loss_db_per_m,
                "loss_db_per_m": line.loss_db_per_m,
                "loss_db": line.loss_db(),
            }
            if args.json:
                print(json.dumps(payload, indent=2))
                return 0
            print(
                f"Microstrip on {substrate.name} "
                f"(er={substrate.er:g}, h={substrate.h_mm:g} mm)"
            )
            print(
                f"  Z0 = {line.z0_ohm:.2f} Ohm -> W = {line.width_mm:.3f} mm, "
                f"eeff = {line.eeff:.3f}"
            )
            print(
                f"  lambda_g = {line.wavelength_m * 1000.0:.2f} mm, "
                f"lambda_g/4 = {line.quarter_wave_m * 1000.0:.2f} mm"
            )
            print(
                f"  Loss = {line.loss_db_per_m:.3f} dB/m "
                f"(conductor {line.conductor_loss_db_per_m:.3f} + "
                f"dielectric {line.dielectric_loss_db_per_m:.3f})"
            )
            if line.length_m:
                print(
                    f"  Length {line.length_m * 1000.0:.2f} mm = "
                    f"{line.electrical_length_deg():.1f} deg, "
                    f"loss {line.loss_db():.4f} dB"
                )
            return 0
        if args.command == "qwt":
            qwt_design = design_quarter_wave_transformer(
                parse_si(str(args.z_low)),
                parse_si(str(args.z_high)),
                substrate,
                frequency,
            )
            payload = {
                "kind": "quarter_wave_transformer",
                "substrate": substrate.name,
                "z_low_ohm": qwt_design.z_low_ohm,
                "z_high_ohm": qwt_design.z_high_ohm,
                "z0_ohm": qwt_design.z0_ohm,
                "width_mm": qwt_design.line.width_mm,
                "length_m": qwt_design.line.length_m,
                "eeff": qwt_design.line.eeff,
                "loss_db": qwt_design.line.loss_db(),
            }
            if args.json:
                print(json.dumps(payload, indent=2))
                return 0
            print(
                f"Quarter-wave transformer {qwt_design.z_low_ohm:g} -> "
                f"{qwt_design.z_high_ohm:g} Ohm on {substrate.name}"
            )
            print(
                f"  Z0 = {qwt_design.z0_ohm:.2f} Ohm -> "
                f"W = {qwt_design.line.width_mm:.3f} mm, "
                f"length = {qwt_design.line.length_m * 1000.0:.2f} mm"
            )
            print(f"  Loss = {qwt_design.line.loss_db():.4f} dB")
            return 0
        stub_design = design_stub(
            parse_si(str(args.z0)),
            float(args.angle),
            substrate,
            frequency,
            kind=StubKind(str(args.kind)),
        )
        zin = stub_design.input_impedance_ohm()
        payload = {
            "kind": "stub",
            "stub_kind": stub_design.kind.value,
            "substrate": substrate.name,
            "z0_ohm": stub_design.line.z0_ohm,
            "angle_deg": stub_design.angle_deg,
            "width_mm": stub_design.line.width_mm,
            "length_m": stub_design.line.length_m,
            "eeff": stub_design.line.eeff,
            "zin_real_ohm": zin.real,
            "zin_imag_ohm": zin.imag,
            "loss_db": stub_design.line.loss_db(),
        }
        if args.json:
            print(json.dumps(payload, indent=2))
            return 0
        print(
            f"{stub_design.kind.value.capitalize()} stub "
            f"{stub_design.angle_deg:g} deg, Z0 = {stub_design.line.z0_ohm:.2f} "
            f"Ohm on {substrate.name}"
        )
        print(
            f"  W = {stub_design.line.width_mm:.3f} mm, "
            f"length = {stub_design.line.length_m * 1000.0:.2f} mm"
        )
        print(
            f"  Zin = {zin.real:.3f} "
            f"{zin.imag:+.3f}j Ohm, loss = {stub_design.line.loss_db():.4f} dB"
        )
        return 0
    except (MicrostripError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    raise AssertionError("unreachable")


def run_transformer(args: argparse.Namespace) -> int:
    try:
        core = find_core(str(args.core))
        f_min = parse_si(str(args.frequency))
        f_max = parse_si(str(args.f_max)) if args.f_max else f_min * 10.0
        tr_design = design_balun(
            core,
            kind=BalunKind(str(args.kind)),
            z_unbalanced_ohm=parse_si(str(args.z_low)),
            z_balanced_ohm=parse_si(str(args.z_high)),
            f_min_hz=f_min,
            f_max_hz=f_max,
            power_w=float(args.power),
            topology=TransformerTopology(str(args.topology)),
            coupling=float(args.coupling),
            tan_delta=float(args.tan_delta),
            winding_capacitance_f=float(args.winding_c),
            line_z0_ohm=args.line_z0,
            line_length_m=args.line_length,
            velocity_factor=float(args.vf),
            line_loss_db_per_m=float(args.line_loss),
            reactance_factor=float(args.reactance_factor),
            current_density_a_mm2=float(args.current_density),
        )
    except (BalunError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    options = (
        design_balun_options(
            core,
            kind=BalunKind(str(args.kind)),
            z_unbalanced_ohm=parse_si(str(args.z_low)),
            z_balanced_ohm=parse_si(str(args.z_high)),
            f_min_hz=f_min,
            f_max_hz=f_max,
            power_w=float(args.power),
            topology=TransformerTopology(str(args.topology)),
            coupling=float(args.coupling),
            tan_delta=float(args.tan_delta),
            winding_capacitance_f=float(args.winding_c),
            line_z0_ohm=args.line_z0,
            line_length_m=args.line_length,
            velocity_factor=float(args.vf),
            line_loss_db_per_m=float(args.line_loss),
            reactance_factor=float(args.reactance_factor),
            current_density_a_mm2=float(args.current_density),
        )
        if args.show_options
        else []
    )
    tr_freqs = [f_min * (f_max / f_min) ** (index / 4.0) for index in range(5)]
    cm_report = None
    if tr_design.kind is BalunKind.CHOKE:
        try:
            cm_report = common_mode_sweep(tr_design.to_spec(), tr_freqs)
        except CommonModeError:
            cm_report = None
    mm_report = None
    try:
        mm_report = mixed_mode_balun(tr_design.to_spec(), tr_freqs)
    except MixedModeError:
        mm_report = None
    if args.export_spice is not None:
        try:
            write_tlt_spice_netlist(
                tr_design.to_spec(),
                args.export_spice,
                ac=SweepConfig(
                    f_start_hz=f_min,
                    f_stop_hz=f_max,
                    n_points=101,
                    spacing=SweepSpacing.LOGARITHMIC,
                ),
            )
            print(f"Wrote {args.export_spice}", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001
            print(f"error: {exc}", file=sys.stderr)
            return 2
    if args.json:
        payload = {
            "kind": tr_design.kind.value,
            "topology": tr_design.topology.value,
            "core": tr_design.core.name,
            "z_low_ohm": tr_design.z_unbalanced_ohm,
            "z_high_ohm": tr_design.z_balanced_ohm,
            "z_unbalanced_ohm": tr_design.z_unbalanced_ohm,
            "z_balanced_ohm": tr_design.z_balanced_ohm,
            "impedance_ratio": tr_design.impedance_ratio,
            "ratio_text": tr_design.ratio_text,
            "turns_ratio": tr_design.actual_turns_ratio,
            "n_low": tr_design.n_primary,
            "n_high": tr_design.n_secondary,
            "n_primary": tr_design.n_primary,
            "n_secondary": tr_design.n_secondary,
            "total_turns": tr_design.total_turns,
            "reactance_ratio": tr_design.reactance_ratio,
            "hf_caution": tr_design.hf_caution,
            "thermal_caution": tr_design.thermal_caution,
            "thermal_text": tr_design.thermal_text,
            "core_loss_w": tr_design.core_loss_w,
            "copper_loss_w": tr_design.copper_loss_w,
            "total_loss_w": tr_design.total_loss_w,
            "temperature_rise_c": tr_design.temperature_rise_c,
            "hot_temperature_c": tr_design.hot_temperature_c,
            "bsat_margin_hot": tr_design.bsat_margin_hot,
            "power_density_w_cm3": tr_design.power_density_w_cm3,
            "warnings": list(tr_design.warnings),
            "status": tr_design.status_text,
            "magnetizing_inductance_h": tr_design.magnetizing_inductance_h,
            "leakage_inductance_h": tr_design.leakage_inductance_h,
            "core_loss_ohm": tr_design.core_loss_ohm,
            "common_mode_impedance_ohm": tr_design.common_mode_impedance_ohm,
            "common_mode_attenuation_db": (tr_design.common_mode_attenuation_db),
            "common_mode_sweep": (
                []
                if cm_report is None
                else [
                    {
                        "frequency_hz": point.frequency_hz,
                        "zcm_ohm": abs(point.impedance_ohm),
                        "attenuation_db": point.attenuation_db,
                    }
                    for point in cm_report.points
                ]
            ),
            "mixed_mode": (
                []
                if mm_report is None
                else [
                    {
                        "frequency_hz": float(freq),
                        "sdd21_db": 20.0
                        * math.log10(max(abs(complex(s21)), 1e-15)),
                        "scc": abs(complex(scc)),
                    }
                    for freq, s21, scc in zip(
                        mm_report.frequency_hz,
                        mm_report.sdd[:, 1, 0],
                        mm_report.scc,
                        strict=True,
                    )
                ]
            ),
            "z0_line_ohm": tr_design.z0_line_ohm,
            "length_m": tr_design.length_m,
            "v_low_rms": tr_design.v_unbalanced_rms,
            "v_high_rms": tr_design.v_balanced_rms,
            "i_low_rms_a": tr_design.i_unbalanced_rms_a,
            "i_high_rms_a": tr_design.i_balanced_rms_a,
            "b_peak_t": tr_design.b_peak_t,
            "bsat_margin": tr_design.bsat_margin,
            "saturated": tr_design.saturated,
            "awg_low": tr_design.awg_primary,
            "awg_high": tr_design.awg_secondary,
            "dcr_primary_ohm": tr_design.dcr_primary_ohm,
            "dcr_secondary_ohm": tr_design.dcr_secondary_ohm,
            "winding_option": tr_design.to_spec().winding_option,
            "awg_primary": tr_design.awg_primary,
            "awg_secondary": tr_design.awg_secondary,
            "fit_awg": tr_design.fit.awg,
            "fit_diameter_mm": tr_design.fit.diameter_mm,
            "notes": list(tr_design.notes),
            "options": [
                {
                    "n_low": d.n_primary,
                    "n_high": d.n_secondary,
                    "n_primary": d.n_primary,
                    "n_secondary": d.n_secondary,
                    "total_turns": d.total_turns,
                    "magnetizing_inductance_h": d.magnetizing_inductance_h,
                    "leakage_inductance_h": d.leakage_inductance_h,
                    "reactance_ratio": d.reactance_ratio,
                    "b_peak_t": d.b_peak_t,
                    "bsat_margin": d.bsat_margin,
                    "fit_awg": d.fit.awg,
                    "hf_caution": d.hf_caution,
                    "thermal_caution": d.thermal_caution,
                    "thermal_text": d.thermal_text,
                    "total_loss_w": d.total_loss_w,
                    "status": d.status_text,
                }
                for d in options
            ]
            if args.show_options
            else [],
        }
        print(json.dumps(payload, indent=2))
        return 0
    print(
        f"{tr_design.kind.value}: {tr_design.z_unbalanced_ohm:g} -> "
        f"{tr_design.z_balanced_ohm:g} Ohm on {tr_design.core.name}"
    )
    tr_spec = tr_design.to_spec()
    if tr_spec.guanella_line_count is not None:
        line_text = f", {tr_spec.guanella_line_count}-line Guanella"
    elif tr_spec.kind == "ruthroff":
        line_text = ", Ruthroff 1:4 bootstrap"
    else:
        line_text = ""
    print(
        f"  Topology: {tr_design.topology.value}, "
        f"total turns {tr_design.total_turns}{line_text}"
    )
    if tr_design.common_mode_impedance_ohm > 0.0:
        print(f"  Zcm(fmin) = {tr_design.common_mode_impedance_ohm:.4g} Ohm")
    print(
        f"  Turns: low={tr_design.n_primary}, high={tr_design.n_secondary} "
        f"({tr_design.ratio_text}, X_Lm/Z {tr_design.reactance_ratio:.2f})"
    )
    print(
        "  Lm (low side) = "
        f"{format_engineering(tr_design.magnetizing_inductance_h, 'H', digits=4)}"
    )
    if tr_design.core_loss_ohm is not None:
        lk = format_engineering(tr_design.leakage_inductance_h, "H", digits=4)
        print(f"  Lk = {lk}, Rp = {tr_design.core_loss_ohm:.4g} Ohm")
    print(
        f"  V low/high = {tr_design.v_unbalanced_rms:.3g} / "
        f"{tr_design.v_balanced_rms:.3g} Vrms"
    )
    print(
        f"  I low/high = {tr_design.i_unbalanced_rms_a:.3g} / "
        f"{tr_design.i_balanced_rms_a:.3g} Arms"
    )
    if tr_design.b_peak_t is not None:
        b_txt = f"{tr_design.b_peak_t * 1000.0:.1f} mT"
        if tr_design.bsat_margin is not None:
            b_txt += f" (Bsat/B={tr_design.bsat_margin:.2f})"
        print(f"  Bpk = {b_txt}")
    print(
        f"  Wire: low AWG {tr_design.awg_primary}, high AWG "
        f"{tr_design.awg_secondary}; single-layer fit AWG "
        f"{tr_design.fit.awg}"
    )
    if (
        tr_design.dcr_primary_ohm is not None
        and tr_design.dcr_secondary_ohm is not None
    ):
        print(
            f"  DCR low/high = {tr_design.dcr_primary_ohm:.4g} / "
            f"{tr_design.dcr_secondary_ohm:.4g} Ohm; "
            f"option {tr_design.to_spec().winding_option}"
        )
    if tr_design.total_loss_w is not None:
        print(
            f"  Loss: core {tr_design.core_loss_w:.2f} W, copper "
            f"{tr_design.copper_loss_w:.3f} W, total "
            f"{tr_design.total_loss_w:.2f} W; hot {tr_design.thermal_text}"
        )
    print(f"  status: {tr_design.status_text}")
    for note in tr_design.notes:
        print(f"  note: {note}")
    return 0


def run_air_coil(args: argparse.Namespace) -> int:
    try:
        awg = args.awg
        wire_mm = args.wire_mm
        if awg is None and wire_mm is None:
            awg = 24
        enamel_mm = 0.0 if args.bare_wire else args.enamel_mm
        air_design = design_air_coil(
            diameter_mm=float(args.diameter),
            awg=awg,
            wire_diameter_mm=wire_mm,
            enamel_build_mm=enamel_mm,
            inductance_h=(
                parse_si(str(args.inductance))
                if args.inductance is not None
                else None
            ),
            turns=args.turns,
        )
    except (AirCoilError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "diameter_mm": air_design.diameter_mm,
                    "awg": air_design.awg,
                    "wire_diameter_mm": air_design.wire_diameter_mm,
                    "enamel_build_mm": air_design.enamel_build_mm,
                    "overall_diameter_mm": air_design.overall_diameter_mm,
                    "turns_exact": air_design.turns_exact,
                    "turns": air_design.turns,
                    "turns_below": air_design.turns_below,
                    "inductance_h": air_design.inductance_h,
                    "inductance_below_h": air_design.inductance_below_h,
                    "target_inductance_h": air_design.target_inductance_h,
                    "length_mm": air_design.length_mm,
                    "length_to_diameter": air_design.length_to_diameter,
                    "wire_length_m": air_design.wire_length_m,
                    "resistance_ohm": air_design.resistance_ohm,
                    "short_coil": air_design.short_coil,
                },
                indent=2,
            )
        )
        return 0
    print(
        f"Air-core solenoid D = {air_design.diameter_mm:g} mm, "
        f"wire {air_design.wire_diameter_mm:.3f} mm bare / "
        f"{air_design.overall_diameter_mm:.3f} mm over enamel "
        f"(AWG {air_design.awg} eq.)"
    )
    if air_design.target_inductance_h is not None:
        print(
            "  Target L = "
            f"{format_engineering(air_design.target_inductance_h, 'H', digits=4)}"
        )
    print(f"  Turns: {air_design.turns_exact:.2f} -> {air_design.turns}")
    if air_design.turns_below < air_design.turns:
        print(
            f"  Closest below: {air_design.turns_below} -> "
            f"{format_engineering(air_design.inductance_below_h, 'H', digits=6)}"
        )
    print(f"  L = {format_engineering(air_design.inductance_h, 'H', digits=6)}")
    short = " (short coil: formula less accurate)" if air_design.short_coil else ""
    print(
        f"  Coil length = {air_design.length_mm:.2f} mm "
        f"(L/D = {air_design.length_to_diameter:.2f}){short}"
    )
    print(f"  Wire length ~ {air_design.wire_length_m:.3f} m")
    print(f"  R_DC = {air_design.resistance_ohm:.4f} Ohm")
    print("  note: SRF/Q not modelled (single close-wound layer)")
    return 0


def run_coax_stub(args: argparse.Namespace) -> int:
    try:
        coax_design = design_coax_stub(
            parse_si(str(args.z0)),
            parse_si(str(args.frequency)),
            float(args.vf),
            kind=CoaxStubKind(str(args.kind)),
            loss_db_per_m=float(args.loss),
            cable=args.cable,
        )
        coax_response = coax_stub_response(
            coax_design, line_z0_ohm=parse_si(str(args.line_z0))
        )
    except (CoaxStubError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    payload = {
        "kind": coax_design.kind.value,
        "cable": coax_design.cable.name if coax_design.cable else None,
        "frequency_hz": coax_design.frequency_hz,
        "z0_ohm": coax_design.z0_ohm,
        "velocity_factor": coax_design.velocity_factor,
        "electrical_length_deg": coax_design.electrical_length_deg,
        "wavelength_m": coax_design.wavelength_m,
        "length_m": coax_design.length_m,
        "loss_db_per_m": coax_design.loss_db_per_m,
        "loss_db": coax_design.loss_db,
        "line_z0_ohm": coax_response.line_z0_ohm,
        "notch_depth_db": coax_response.notch_depth_db,
        "bandwidth_3db_hz": coax_response.bandwidth_3db_hz,
        "loaded_q": coax_response.loaded_q,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
        return 0
    print(
        f"Coax {coax_design.kind.value} notch at "
        f"{format_engineering(coax_design.frequency_hz, 'Hz')}"
    )
    print(
        f"  Z0 = {coax_design.z0_ohm:g} Ohm, vf = "
        f"{coax_design.velocity_factor:g}"
    )
    print(
        f"  Length = {coax_design.length_m * 1000.0:.2f} mm "
        f"({coax_design.electrical_length_deg:g} deg), "
        f"lambda = {coax_design.wavelength_m * 1000.0:.2f} mm"
    )
    print(f"  Loss estimate = {coax_design.loss_db:.4f} dB")
    if coax_design.cable is not None:
        print(f"  Cable preset = {coax_design.cable.name}")
    print(
        f"  Notch depth = {coax_response.notch_depth_db:.1f} dB, "
        f"-3 dB BW = "
        f"{format_engineering(coax_response.bandwidth_3db_hz or 0.0, 'Hz')}, "
        f"Q = {coax_response.loaded_q:.2f}"
        if coax_response.loaded_q is not None
        else f"  Notch depth = {coax_response.notch_depth_db:.1f} dB"
    )
    return 0


def run_toroid(args: argparse.Namespace) -> int:
    if args.list:
        for core in list_cores():
            print(
                f"  {core.name:9s} {core.kind:11s} mix {core.material:>2s}  "
                f"AL={core.al_nh:6.1f} nH/N^2  "
                f"{core.od_mm:6.2f} x {core.id_mm:6.2f} x "
                f"{core.height_mm:5.2f} mm"
            )
        return 0
    try:
        if args.core is not None:
            core = find_core(str(args.core))
        elif args.al is not None:
            core = make_custom_core(
                "custom",
                float(args.al),
                od_mm=float(args.od or 0.0),
                id_mm=float(args.id or 0.0),
                height_mm=float(args.height or 0.0),
                bsat_t=args.bsat,
            )
        else:
            print(
                "error: supply --core NAME or --al AL (or --list)",
                file=sys.stderr,
            )
            return 2
        toroid = design_toroid(
            core,
            inductance_h=(
                parse_si(str(args.inductance))
                if args.inductance is not None
                else None
            ),
            turns=args.turns,
            current_a=float(args.current),
        )
    except (ToroidError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(
            json.dumps(
                {
                    "core": {
                        "name": core.name,
                        "kind": core.kind,
                        "material": core.material,
                        "color": core.color,
                        "al_nh": core.al_nh,
                        "od_mm": core.od_mm,
                        "id_mm": core.id_mm,
                        "height_mm": core.height_mm,
                        "ae_mm2": core.ae_mm2,
                        "bsat_t": core.bsat_t,
                    },
                    "turns_exact": toroid.turns_exact,
                    "turns": toroid.turns,
                    "inductance_h": toroid.inductance_h,
                    "target_inductance_h": toroid.target_inductance_h,
                    "wire": {
                        "fits": toroid.wire.fits,
                        "awg": toroid.wire.awg,
                        "diameter_mm": toroid.wire.diameter_mm,
                        "max_diameter_mm": toroid.wire.max_diameter_mm,
                        "fill_ratio": toroid.wire.fill_ratio,
                    },
                    "wire_length_m": toroid.wire_length_m,
                    "flux_density_t": toroid.flux_density_t,
                    "saturation_ratio": toroid.saturation_ratio,
                    "saturated": toroid.saturated,
                },
                indent=2,
            )
        )
        return 0

    print(
        f"{core.name}  ({core.kind}, mix {core.material}, AL={core.al_nh:g} nH/N^2)"
    )
    if toroid.target_inductance_h is not None:
        print(
            "  Target L = "
            f"{format_engineering(toroid.target_inductance_h, 'H', digits=4)}"
        )
    print(f"  Turns: {toroid.turns_exact:.2f} -> {toroid.turns}")
    print(f"  L = {format_engineering(toroid.inductance_h, 'H', digits=6)}")
    if toroid.wire.fits:
        print(
            f"  Wire: AWG {toroid.wire.awg} "
            f"({toroid.wire.diameter_mm:.3f} mm), "
            f"max {toroid.wire.max_diameter_mm:.3f} mm, "
            f"fill {(toroid.wire.fill_ratio or 0.0) * 100:.0f}%"
        )
    else:
        print(
            "  Wire: does not fit in one layer "
            f"(max {toroid.wire.max_diameter_mm:.3f} mm)"
        )
    if toroid.wire_length_m > 0.0:
        print(f"  Wire length ~ {toroid.wire_length_m:.3f} m")
    if toroid.flux_density_t is not None:
        print(f"  Bpk = {toroid.flux_density_t * 1000.0:.1f} mT")
        if toroid.saturation_ratio is not None:
            flag = "  SATURATED" if toroid.saturated else ""
            print(f"  B/Bsat = {toroid.saturation_ratio:.2f}{flag}")
    return 0


def run_attenuator(args: argparse.Namespace) -> int:
    try:
        design = design_attenuator(
            float(args.db), parse_si(str(args.z0)), AttenuatorKind(args.kind)
        )
    except (AttenuatorError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.json:
        print(
            json.dumps(
                {
                    "kind": design.kind.value,
                    "attenuation_db": design.attenuation_db,
                    "z0_ohm": design.z0_ohm,
                    "r_series_ohm": design.r_series_ohm,
                    "r_shunt_ohm": design.r_shunt_ohm,
                },
                indent=2,
            )
        )
    else:
        print(
            f"{design.kind.value.upper()} pad {design.attenuation_db:g} dB @ "
            f"{design.z0_ohm:g} Ohm:"
        )
        print(
            f"  series R = "
            f"{format_engineering(design.r_series_ohm, 'Ohm', digits=4)}"
        )
        print(
            f"  shunt  R = "
            f"{format_engineering(design.r_shunt_ohm, 'Ohm', digits=4)}"
        )
    return 0

