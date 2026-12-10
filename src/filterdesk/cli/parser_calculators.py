"""CLI parser registration: calculators."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from filterdesk.cli.parser_common import (
    _add_microstrip_substrate,
)
from filterdesk.components_std import (
    AttenuatorKind,
    BalunKind,
    CoaxStubKind,
    MatchingTopology,
    TransformerTopology,
)


def register_calculators(sub: Any) -> None:
    atten = sub.add_parser(
        "attenuator",
        help="Design a symmetric T or Pi resistive attenuator",
    )
    atten.add_argument("--db", required=True, type=float, help="Attenuation (dB)")
    atten.add_argument("--z0", default="50", help="System impedance (ohm)")
    atten.add_argument(
        "--kind",
        choices=[k.value for k in AttenuatorKind],
        default=AttenuatorKind.TEE.value,
        help="Pad topology",
    )
    atten.add_argument("--json", action="store_true", help="Emit JSON")

    match = sub.add_parser(
        "match",
        help="Design an L/Pi/T matching network to a complex load",
    )
    match.add_argument("--z0", default="50", help="Source impedance (ohm)")
    match.add_argument("--rl", required=True, help="Load resistance (ohm)")
    match.add_argument("--xl", default="0", help="Load reactance (ohm, +ind/-cap)")
    match.add_argument("--f", required=True, help="Design frequency, e.g. 7.1M")
    match.add_argument(
        "--topology",
        choices=[t.value for t in MatchingTopology],
        default=MatchingTopology.L.value,
        help="Network topology",
    )
    match.add_argument(
        "--q",
        type=float,
        default=None,
        help="Loaded Q (Pi/T only; defaults above the minimum)",
    )
    match.add_argument("--json", action="store_true", help="Emit JSON")

    tor = sub.add_parser(
        "toroid",
        help="Toroid turns / wire / saturation calculator",
    )
    tor.add_argument(
        "--core",
        default=None,
        help="Built-in core name (e.g. T50-2); use --list to see the table",
    )
    tor.add_argument("--al", default=None, help="Custom core AL in nH/N^2")
    tor.add_argument("--od", default=None, help="Custom core outer diameter (mm)")
    tor.add_argument("--id", default=None, help="Custom core inner diameter (mm)")
    tor.add_argument("--height", default=None, help="Custom core height (mm)")
    tor.add_argument("--bsat", type=float, default=None, help="Custom core Bsat (T)")
    tor.add_argument("--inductance", default=None, help="Target inductance, e.g. 1u")
    tor.add_argument(
        "--turns", type=int, default=None, help="Turn count (instead of a target L)"
    )
    tor.add_argument(
        "--current",
        type=float,
        default=0.0,
        help="Peak current (A) for the flux-density estimate",
    )
    tor.add_argument("--list", action="store_true", help="List built-in cores")
    tor.add_argument("--json", action="store_true", help="Emit JSON")

    air = sub.add_parser(
        "air-coil",
        help="Single-layer air-core solenoid calculator",
    )
    air.add_argument("--inductance", default=None, help="Target inductance, e.g. 1u")
    air.add_argument(
        "--turns", type=int, default=None, help="Turn count (instead of a target L)"
    )
    air.add_argument("--diameter", required=True, help="Coil diameter (mm)")
    wire = air.add_mutually_exclusive_group()
    wire.add_argument("--awg", type=int, default=None, help="Wire gauge (AWG 8-40)")
    wire.add_argument(
        "--wire-mm", type=float, default=None, help="Bare wire diameter (mm)"
    )
    enamel = air.add_mutually_exclusive_group()
    enamel.add_argument(
        "--bare-wire", action="store_true", help="Assume bare copper (no enamel)"
    )
    enamel.add_argument(
        "--enamel-mm",
        type=float,
        default=None,
        help="Enamel build (mm); default: typical grade-1 enamelled wire",
    )
    air.add_argument("--json", action="store_true", help="Emit JSON")

    tr = sub.add_parser(
        "transformer",
        help="Design a transformer, unun or balun (model + BOM)",
    )
    tr.add_argument(
        "--kind",
        choices=[k.value for k in BalunKind],
        default=BalunKind.UNUN.value,
        help="Device kind",
    )
    tr.add_argument(
        "--topology",
        choices=[t.value for t in TransformerTopology],
        default=TransformerTopology.AUTOTRANSFORMER.value,
        help="Autotransformer (tapped) or isolated two-winding",
    )
    tr.add_argument(
        "--z-low",
        "--z-unbalanced",
        dest="z_low",
        required=True,
        help="Low-side / unbalanced impedance (ohm)",
    )
    tr.add_argument(
        "--z-high",
        "--z-balanced",
        dest="z_high",
        required=True,
        help="High-side / balanced impedance (ohm)",
    )
    tr.add_argument("--core", required=True, help="Built-in core name, e.g. FT50-43")
    tr.add_argument(
        "--frequency",
        "--f-min",
        dest="frequency",
        default="1M",
        help="Lowest frequency, e.g. 1M",
    )
    tr.add_argument(
        "--f-max",
        default=None,
        help="Highest frequency; default: 10 x f_min",
    )
    tr.add_argument("--power", type=float, default=10.0, help="Power (W)")
    tr.add_argument("--coupling", type=float, default=0.98, help="Winding coupling k")
    tr.add_argument("--tan-delta", type=float, default=0.02, help="Core loss tangent")
    tr.add_argument(
        "--winding-c", type=float, default=0.0, help="Winding capacitance (F)"
    )
    tr.add_argument("--line-z0", type=float, default=None, help="TLT line Z0 (ohm)")
    tr.add_argument("--line-length", type=float, default=None, help="TLT length (m)")
    tr.add_argument("--vf", type=float, default=0.7, help="TLT velocity factor")
    tr.add_argument("--line-loss", type=float, default=0.0, help="TLT loss (dB/m)")
    tr.add_argument(
        "--reactance-factor",
        type=float,
        default=4.0,
        help="Minimum magnetizing reactance / Z_low (default 4)",
    )
    tr.add_argument(
        "--current-density",
        type=float,
        default=4.0,
        help="Wire current density (A/mm^2, default 4)",
    )
    tr.add_argument(
        "--show-options",
        action="store_true",
        help="Include compact/recommended/robust turns options",
    )
    tr.add_argument(
        "--export-spice",
        type=Path,
        default=None,
        help="Write a Guanella/Ruthroff TLT SPICE test netlist to this path",
    )
    tr.add_argument("--json", action="store_true", help="Emit JSON")

    ms = sub.add_parser("microstrip", help="Microstrip line calculator")
    ms.add_argument("--z0", required=True, help="Target characteristic impedance")
    ms.add_argument("--frequency", default="1G", help="Design frequency")
    ms.add_argument("--length", default="0", help="Physical line length (m)")
    _add_microstrip_substrate(ms)
    ms.add_argument("--json", action="store_true", help="Emit JSON")

    qwt = sub.add_parser("qwt", help="Microstrip quarter-wave transformer calculator")
    qwt.add_argument("--z-low", required=True, help="Low impedance")
    qwt.add_argument("--z-high", required=True, help="High impedance")
    qwt.add_argument("--frequency", default="1G", help="Center frequency")
    _add_microstrip_substrate(qwt)
    qwt.add_argument("--json", action="store_true", help="Emit JSON")

    stub = sub.add_parser("stub", help="Microstrip open/short stub calculator")
    stub.add_argument("--z0", required=True, help="Stub characteristic impedance")
    stub.add_argument(
        "--angle", type=float, default=90.0, help="Electrical angle (deg)"
    )
    stub.add_argument("--kind", choices=["open", "short"], default="open")
    stub.add_argument("--frequency", default="1G", help="Design frequency")
    _add_microstrip_substrate(stub)
    stub.add_argument("--json", action="store_true", help="Emit JSON")

    coax = sub.add_parser(
        "coax-stub",
        help="Coaxial quarter-wave/half-wave notch stub calculator",
    )
    coax.add_argument("--z0", default="50", help="Cable Z0 in ohms")
    coax.add_argument("--frequency", required=True, help="Notch frequency")
    coax.add_argument(
        "--vf", type=float, default=0.66, help="Velocity factor (default 0.66)"
    )
    coax.add_argument(
        "--kind",
        choices=[kind.value for kind in CoaxStubKind],
        default=CoaxStubKind.OPEN_QUARTER.value,
        help="open_quarter (lambda/4) or short_half (lambda/2)",
    )
    coax.add_argument("--loss", type=float, default=0.0, help="Cable loss in dB/m")
    coax.add_argument(
        "--cable",
        default=None,
        help="Typical cable preset: RG-58, RG-8X, RG-213, RG-174, "
        "RG-316, LMR-400 or LMR-600",
    )
    coax.add_argument(
        "--line-z0",
        default="50",
        help="Through-line Z0 for the response estimate",
    )
    coax.add_argument("--json", action="store_true", help="Emit JSON")


__all__ = ["register_calculators"]
