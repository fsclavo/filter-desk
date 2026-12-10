"""CLI option and specification helpers."""

from __future__ import annotations

import argparse
import json

from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.components_std import (
    Substrate,
    find_substrate,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.specs import (
    FilterSpec,
    SpecValidationError,
    default_cutoff_definition,
    default_topology,
    filter_spec_from_mapping,
)
from filterdesk.domain.units import parse_si
from filterdesk.montecarlo import (
    ElementTolerance,
)
from filterdesk.optimization import (
    Objective,
    PassbandRipple,
    ReturnLoss,
    StopbandAttenuation,
)
from filterdesk.services.analysis_pipeline import AnalysisOptions
from filterdesk.services.bands import (
    BandKind,
    band_preset_spec,
    find_band,
)
from filterdesk.services.session import default_sweep_for_spec


def _spec_from_cli(args: argparse.Namespace) -> FilterSpec:
    if args.spec is not None:
        data = json.loads(args.spec.read_text(encoding="utf-8"))
        return filter_spec_from_mapping(data)

    band = getattr(args, "band", None)
    if band:
        try:
            return band_preset_spec(
                find_band(band), BandKind(getattr(args, "band_kind", "lpf"))
            )
        except KeyError as exc:
            raise SpecValidationError(str(exc)) from exc

    missing = [
        name
        for name, val in (
            ("--family", args.family),
            ("--response", args.response),
            ("--order", args.order),
        )
        if val is None
    ]
    if missing:
        raise SpecValidationError("provide --spec or all of: " + ", ".join(missing))

    family = ApproximationFamily(args.family)
    response = FilterResponse(args.response)
    topology = (
        TopologyId(args.topology) if args.topology else default_topology(response)
    )
    mapping: dict[str, object] = {
        "family": family.value,
        "response": response.value,
        "order": int(args.order),
        "z_source_ohm": parse_si(str(args.zs)),
        "z_load_ohm": parse_si(str(args.zl)),
        "topology_id": topology.value,
        "cutoff_definition": default_cutoff_definition(family).value,
    }
    if response in (FilterResponse.BAND_PASS, FilterResponse.BAND_STOP):
        if args.f_center is None or args.bandwidth is None:
            raise SpecValidationError(
                "BP/BS requires --f-center and --bandwidth (or --spec)"
            )
        mapping["f_center_hz"] = parse_si(str(args.f_center))
        mapping["bandwidth_hz"] = parse_si(str(args.bandwidth))
    else:
        if args.cutoff is None:
            raise SpecValidationError("LP/HP requires --cutoff (or --spec)")
        mapping["cutoff_hz"] = parse_si(str(args.cutoff))
    if args.ripple is not None:
        mapping["passband_ripple_db"] = float(args.ripple)
    if getattr(args, "stopband_att", None) is not None:
        mapping["stopband_attenuation_db"] = float(args.stopband_att)
    if getattr(args, "m", None) is not None:
        mapping["m_parameter"] = float(args.m)
    return filter_spec_from_mapping(mapping)


def _default_sweep(spec: FilterSpec, args: argparse.Namespace) -> SweepConfig:
    base = default_sweep_for_spec(spec, n_points=int(args.points))
    f_start = parse_si(args.f_start) if args.f_start else base.f_start_hz
    f_stop = parse_si(args.f_stop) if args.f_stop else base.f_stop_hz
    return SweepConfig(
        f_start_hz=f_start,
        f_stop_hz=f_stop,
        n_points=int(args.points),
        spacing=SweepSpacing(args.spacing),
    )


def _objectives_from_cli(entries: list[str]) -> list[Objective]:
    out: list[Objective] = []
    for entry in entries:
        parts = entry.split(":")
        kind = parts[0].strip().lower()
        try:
            if kind == "passband" and len(parts) == 3:
                out.append(PassbandRipple(parse_si(parts[1]), parse_si(parts[2])))
            elif kind == "stopband" and len(parts) == 4:
                out.append(
                    StopbandAttenuation(
                        parse_si(parts[1]), parse_si(parts[2]), float(parts[3])
                    )
                )
            elif kind == "returnloss" and len(parts) == 4:
                out.append(
                    ReturnLoss(parse_si(parts[1]), parse_si(parts[2]), float(parts[3]))
                )
            else:
                raise SpecValidationError(f"invalid --objective {entry!r}")
        except (ValueError, IndexError) as exc:
            raise SpecValidationError(f"invalid --objective {entry!r}: {exc}") from exc
    return out


def _element_tolerances_from_cli(entries: list[str]) -> dict[str, ElementTolerance]:
    out: dict[str, ElementTolerance] = {}
    for entry in entries:
        ref, sep, pct = entry.partition("=")
        if not sep or not ref.strip() or not pct.strip():
            raise SpecValidationError(f"invalid --element-tol {entry!r} (use REF=PCT)")
        out[ref.strip()] = ElementTolerance(float(pct))
    return out


def _nonideal_kwargs(args: argparse.Namespace) -> dict[str, float]:
    """Collect non-ideal analysis flags; returns {} when none are given."""
    kwargs: dict[str, float] = {}
    if getattr(args, "inductor_q", None) is not None:
        kwargs["inductor_q"] = float(args.inductor_q)
        if args.q_frequency is None:
            raise SpecValidationError("--inductor-q requires --q-frequency")
        kwargs["q_frequency_hz"] = parse_si(str(args.q_frequency))
    if getattr(args, "inductor_dcr", None) is not None:
        kwargs["inductor_dcr_ohm"] = parse_si(str(args.inductor_dcr))
    if getattr(args, "inductor_cpar", None) is not None:
        kwargs["inductor_parallel_capacitance_f"] = parse_si(str(args.inductor_cpar))
    if getattr(args, "capacitor_esr", None) is not None:
        kwargs["capacitor_esr_ohm"] = parse_si(str(args.capacitor_esr))
    if getattr(args, "capacitor_esl", None) is not None:
        kwargs["capacitor_esl_h"] = parse_si(str(args.capacitor_esl))
    if getattr(args, "inductor_srf", None) is not None:
        kwargs["inductor_srf_hz"] = parse_si(str(args.inductor_srf))
    if getattr(args, "inductor_dc_current", None) is not None:
        kwargs["inductor_dc_current_a"] = parse_si(str(args.inductor_dc_current))
    if getattr(args, "inductor_i_sat", None) is not None:
        kwargs["inductor_i_sat_a"] = parse_si(str(args.inductor_i_sat))
    return kwargs


def analysis_options_from_args(args: argparse.Namespace) -> AnalysisOptions:
    """Map argparse analysis flags to the shared headless pipeline options."""
    return AnalysisOptions(
        backend=str(args.backend),
        points=int(args.points),
        f_start_hz=parse_si(args.f_start) if args.f_start else None,
        f_stop_hz=parse_si(args.f_stop) if args.f_stop else None,
        spacing=SweepSpacing(args.spacing),
        nonideal=_nonideal_kwargs(args),
        inductor_loss_model=getattr(args, "inductor_loss_model", None),
        power_w=float(args.power),
        harmonics=bool(args.harmonics),
        harmonics_f0_hz=(
            parse_si(str(args.harmonics_f0)) if args.harmonics_f0 else None
        ),
        check_compliance=bool(args.check),
    )


def _microstrip_substrate(args: argparse.Namespace) -> Substrate:
    base = find_substrate(str(args.substrate))
    if all(
        value is None
        for value in (args.er, args.h, args.tan_delta, args.t, args.roughness)
    ):
        return base
    return Substrate(
        name=base.name,
        er=base.er if args.er is None else float(args.er),
        h_mm=base.h_mm if args.h is None else float(args.h),
        tan_delta=base.tan_delta if args.tan_delta is None else float(args.tan_delta),
        t_mm=base.t_mm if args.t is None else float(args.t),
        roughness_um=base.roughness_um
        if args.roughness is None
        else float(args.roughness),
    )
