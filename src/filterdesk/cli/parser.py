"""CLI argument parser."""

from __future__ import annotations

import argparse
from pathlib import Path

from filterdesk import __version__
from filterdesk.analysis.types import SweepSpacing
from filterdesk.components_std import (
    AttenuatorKind,
    BalunKind,
    CoaxStubKind,
    ESeries,
    MatchingTopology,
    SnapStrategy,
    TransformerTopology,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
    FilterResponse,
    TopologyId,
)
from filterdesk.io.csv_export import (
    COLUMNS,
)
from filterdesk.montecarlo import (
    ToleranceDistribution,
)
from filterdesk.optimization import (
    OptimizeMethod,
)
from filterdesk.services.bands import (
    BandKind,
)
from filterdesk.services.design_sweep import (
    SweepAxis,
)
from filterdesk.services.vna_tuning import (
    VnaBoundMode,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="filterdesk",
        description=(
            "FilterDesk: passive lumped-element RF filter synthesis and analysis."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"filterdesk {__version__}",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    sub = parser.add_subparsers(dest="command")

    syn = sub.add_parser(
        "synthesize",
        help="Synthesize a filter from a JSON spec or CLI parameters",
    )
    _add_spec_args(syn)
    syn.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON (spec + prototype + components)",
    )
    syn.add_argument(
        "--check",
        action="store_true",
        help="Analyze the result and check it meets the requested specification",
    )

    ana = sub.add_parser(
        "analyze",
        help="Synthesize (unless circuit-only later) and analyze frequency response",
    )
    _add_spec_args(ana)
    ana.add_argument("--f-start", default=None, help="Sweep start (Hz), e.g. 10M")
    ana.add_argument("--f-stop", default=None, help="Sweep stop (Hz), e.g. 1G")
    ana.add_argument("--points", type=int, default=2048, help="Number of points")
    ana.add_argument(
        "--spacing",
        choices=[s.value for s in SweepSpacing],
        default=SweepSpacing.LOGARITHMIC.value,
        help="Frequency spacing",
    )
    ana.add_argument(
        "--backend",
        choices=["abcd", "skrf"],
        default="abcd",
        help="Analysis backend",
    )
    ana.add_argument(
        "--inductor-q",
        type=float,
        default=None,
        help="Apply finite unloaded Q to inductors (needs --q-frequency)",
    )
    ana.add_argument(
        "--q-frequency",
        default=None,
        help="Reference frequency for --inductor-q, e.g. 100M",
    )
    ana.add_argument(
        "--inductor-dcr",
        default=None,
        help="Add series resistance to inductors, e.g. 0.5 (ohm)",
    )
    ana.add_argument(
        "--inductor-cpar",
        default=None,
        help="Inductor parasitic parallel capacitance, e.g. 0.2p",
    )
    ana.add_argument(
        "--capacitor-esr",
        default=None,
        help="Capacitor equivalent series resistance, e.g. 0.05",
    )
    ana.add_argument(
        "--capacitor-esl",
        default=None,
        help="Capacitor equivalent series inductance, e.g. 0.5n",
    )
    ana.add_argument(
        "--inductor-srf",
        default=None,
        help="Inductor self-resonant frequency, e.g. 500M",
    )
    ana.add_argument(
        "--inductor-loss-model",
        choices=["constant", "dc_skin"],
        default=None,
        help="Inductor resistance model (constant or rising with sqrt(f))",
    )
    ana.add_argument(
        "--inductor-dc-current",
        default=None,
        help="DC bias current for inductance derating, e.g. 5",
    )
    ana.add_argument(
        "--inductor-i-sat",
        default=None,
        help="Inductor saturation current, e.g. 8",
    )
    ana.add_argument(
        "--export-s2p",
        type=Path,
        default=None,
        help="Write Touchstone .s2p to this path",
    )
    ana.add_argument(
        "--export-smith",
        type=Path,
        default=None,
        help="Write Smith chart image (.png/.svg/.pdf) to this path",
    )
    ana.add_argument(
        "--export-csv",
        type=Path,
        default=None,
        help="Write trace CSV (frequency, S21/S11 dB, VSWR, …) to this path",
    )
    ana.add_argument(
        "--export-spice",
        type=Path,
        default=None,
        help="Write an LTspice-compatible SPICE netlist to this path",
    )
    ana.add_argument(
        "--export-asc",
        type=Path,
        default=None,
        help="Write an LTspice .asc schematic to this path",
    )
    ana.add_argument(
        "--export-qucs",
        type=Path,
        default=None,
        help="Write a simulation-ready Qucs .sch schematic to this path",
    )
    ana.add_argument(
        "--export-build-sheet",
        type=Path,
        default=None,
        help="Write a BOM/build sheet to this path (.csv, .md or .html)",
    )
    ana.add_argument(
        "--bom-series",
        choices=[s.value for s in ESeries],
        default=None,
        help="Snap L/C to this E-series in the build sheet",
    )
    ana.add_argument(
        "--bom-group",
        action="store_true",
        help="Group identical parts (combined refs + quantity) in the build sheet",
    )
    ana.add_argument(
        "--bom-columns",
        default=None,
        help="Comma-separated BOM columns for .csv (default: full set)",
    )
    ana.add_argument(
        "--power",
        type=float,
        default=0.0,
        help="Source available power (W) for the per-element nodal stress analysis",
    )
    ana.add_argument(
        "--harmonics",
        action="store_true",
        help="Print |S21| and suppression at harmonics of the band landmark",
    )
    ana.add_argument(
        "--harmonics-f0",
        default=None,
        help="Fundamental frequency (Hz) for the harmonic readout, e.g. 7.1M",
    )
    ana.add_argument(
        "--check",
        action="store_true",
        help="Check the analyzed response against the requested specification",
    )
    ana.add_argument(
        "--json",
        action="store_true",
        help="Emit JSON summary (checkpoints + arrays truncated)",
    )

    sub.add_parser(
        "gui",
        help="Launch the FilterDesk desktop GUI",
    )

    sub.add_parser(
        "bands",
        help="List amateur band presets (160 m–70 cm)",
    )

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
    coax.add_argument(
        "--loss", type=float, default=0.0, help="Cable loss in dB/m"
    )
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

    dist = sub.add_parser(
        "distributed",
        help="Microstrip distributed LP (stepped) or HP (stub) realization",
    )
    _add_spec_args(dist)
    _add_microstrip_substrate(dist)
    dist.add_argument(
        "--angle",
        type=float,
        default=30.0,
        help="LP electrical length at cutoff (degrees; HP uses 45 deg stubs)",
    )
    dist.add_argument("--z0-min", type=float, default=10.0, help="Minimum line Z0")
    dist.add_argument("--z0-max", type=float, default=250.0, help="Maximum line Z0")
    dist.add_argument(
        "--realization",
        choices=["series", "shunt"],
        default="series",
        help=(
            "HP realization: series stubs (ideal) or all-shunt microstrip "
            "(order 3 numerical, order 5 exact optimum-distributed "
            "Chebyshev-I 0.1 dB)"
        ),
    )
    dist.add_argument(
        "--export-s2p",
        type=Path,
        default=None,
        help="Write the distributed response as Touchstone .s2p",
    )
    dist.add_argument(
        "--export-build-sheet",
        type=Path,
        default=None,
        help="Write a distributed BOM/build sheet (.csv/.md/.html)",
    )
    dist.add_argument("--json", action="store_true", help="Emit JSON")

    snap = sub.add_parser(
        "snap",
        help="Synthesize a filter and snap component values to an E-series",
    )
    _add_spec_args(snap)
    snap.add_argument(
        "--series",
        choices=[s.value for s in ESeries],
        default=ESeries.E24.value,
        help="Preferred number series (IEC 60063)",
    )
    snap.add_argument(
        "--strategy",
        choices=[s.value for s in SnapStrategy],
        default=SnapStrategy.INDEPENDENT.value,
        help="Snap strategy for L/C (and resonators)",
    )
    snap.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON (snap report + snapped components)",
    )

    mc = sub.add_parser(
        "montecarlo",
        help="Tolerance Monte-Carlo sweep over a synthesized filter",
    )
    _add_spec_args(mc)
    mc.add_argument("--f-start", default=None, help="Sweep start (Hz), e.g. 10M")
    mc.add_argument("--f-stop", default=None, help="Sweep stop (Hz), e.g. 1G")
    mc.add_argument("--points", type=int, default=512, help="Number of points")
    mc.add_argument(
        "--spacing",
        choices=[s.value for s in SweepSpacing],
        default=SweepSpacing.LOGARITHMIC.value,
        help="Frequency spacing",
    )
    mc.add_argument(
        "--trials", type=int, default=1000, help="Number of Monte-Carlo trials"
    )
    mc.add_argument(
        "--tol", type=float, default=1.0, help="Relative tolerance in percent"
    )
    mc.add_argument(
        "--distribution",
        choices=[d.value for d in ToleranceDistribution],
        default=ToleranceDistribution.UNIFORM.value,
        help="Tolerance distribution",
    )
    mc.add_argument("--seed", type=int, default=None, help="RNG seed")
    mc.add_argument(
        "--element-tol",
        action="append",
        default=[],
        metavar="REF=PCT",
        help="Per-component tolerance override (repeatable), e.g. L1=2 C2=5",
    )
    mc.add_argument(
        "--limits",
        type=Path,
        default=None,
        help="JSON file with a list of limit regions (for yield)",
    )
    mc.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON (envelope summary + yield)",
    )

    opt = sub.add_parser(
        "optimize",
        help="Tune component values to satisfy limit regions (FR-P4)",
    )
    _add_spec_args(opt)
    opt.add_argument("--f-start", default=None, help="Sweep start (Hz), e.g. 10M")
    opt.add_argument("--f-stop", default=None, help="Sweep stop (Hz), e.g. 1G")
    opt.add_argument("--points", type=int, default=512, help="Number of points")
    opt.add_argument(
        "--spacing",
        choices=[s.value for s in SweepSpacing],
        default=SweepSpacing.LOGARITHMIC.value,
        help="Frequency spacing",
    )
    opt.add_argument(
        "--limits",
        type=Path,
        default=None,
        help="JSON file with a list of limit regions",
    )
    opt.add_argument(
        "--objective",
        action="append",
        default=[],
        metavar="TYPE:LO:HI[:TARGET]",
        help=(
            "Composable objective (repeatable): "
            "passband:LO:HI, stopband:LO:HI:ATT, returnloss:LO:HI:RL"
        ),
    )
    opt.add_argument(
        "--method",
        choices=[m.value for m in OptimizeMethod],
        default=OptimizeMethod.LEAST_SQUARES.value,
        help="Optimization method",
    )
    opt.add_argument(
        "--bound",
        type=float,
        default=0.2,
        help="Per-component relative bound (fraction, e.g. 0.2 = ±20%%)",
    )
    opt.add_argument(
        "--max-iter", type=int, default=200, help="Maximum solver iterations"
    )
    opt.add_argument(
        "--seed",
        type=int,
        default=None,
        help="RNG seed for the global methods (DE / dual annealing)",
    )
    opt.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON (costs + tuned values)",
    )

    sens = sub.add_parser(
        "sensitivity",
        help="Rank component values by their effect on |S21| / limit margins",
    )
    _add_spec_args(sens)
    sens.add_argument("--f-start", default=None, help="Sweep start (Hz), e.g. 10M")
    sens.add_argument("--f-stop", default=None, help="Sweep stop (Hz), e.g. 1G")
    sens.add_argument("--points", type=int, default=512, help="Number of points")
    sens.add_argument(
        "--spacing",
        choices=[s.value for s in SweepSpacing],
        default=SweepSpacing.LOGARITHMIC.value,
        help="Frequency spacing",
    )
    sens.add_argument(
        "--backend",
        choices=["abcd", "skrf"],
        default="abcd",
        help="Analysis backend",
    )
    sens.add_argument(
        "--limits",
        type=Path,
        default=None,
        help="JSON file with a list of limit regions (enables tuning guidance)",
    )
    sens.add_argument(
        "--objective",
        action="append",
        default=[],
        metavar="TYPE:LO:HI[:TARGET]",
        help=(
            "Composable objective (repeatable): "
            "passband:LO:HI, stopband:LO:HI:ATT, returnloss:LO:HI:RL"
        ),
    )
    sens.add_argument(
        "--relative-step",
        type=float,
        default=1.0,
        help="Finite-difference step in percent (default 1)",
    )
    sens.add_argument(
        "--band-range",
        nargs=2,
        metavar=("LOW", "HIGH"),
        default=None,
        help="Restrict statistics to a frequency interval, e.g. --band-range 130M 150M",
    )
    sens.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON",
    )

    sweep = sub.add_parser(
        "sweep",
        help="Sweep a design parameter into a comparison table",
    )
    _add_spec_args(sweep)
    sweep.add_argument(
        "--axis",
        required=True,
        choices=[axis.value for axis in SweepAxis],
        help="Parameter to sweep",
    )
    sweep.add_argument(
        "--values",
        required=True,
        help="Comma-separated values, e.g. 3,5,7,9 or butterworth,chebyshev_type_i",
    )
    sweep.add_argument("--points", type=int, default=512, help="Sweep points")
    sweep.add_argument(
        "--pass-band",
        nargs=2,
        metavar=("LOW", "HIGH"),
        default=None,
        help="Passband for the metrics (default: derived from the spec)",
    )
    sweep.add_argument(
        "--stop-band",
        nargs=2,
        metavar=("LOW", "HIGH"),
        default=None,
        help="Stopband for the metrics (default: derived from the spec)",
    )
    sweep.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Write the comparison table to this CSV path",
    )
    sweep.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON",
    )

    tocsv = sub.add_parser(
        "to-csv",
        help="Convert a Touchstone file (.s2p) to trace CSV",
    )
    tocsv.add_argument("input", type=Path, help="Input Touchstone file")
    tocsv.add_argument("output", type=Path, help="Output CSV path")
    tocsv.add_argument(
        "--columns",
        default=",".join(COLUMNS),
        help="Comma-separated column names (default: standard set)",
    )

    est = sub.add_parser(
        "estimate-order",
        help="Estimate minimum order from Ap/As and pass/stop frequencies",
    )
    est.add_argument(
        "--family",
        required=True,
        choices=[
            ApproximationFamily.BUTTERWORTH.value,
            ApproximationFamily.CHEBYSHEV_TYPE_I.value,
            ApproximationFamily.CHEBYSHEV_TYPE_II.value,
            ApproximationFamily.ELLIPTIC.value,
            ApproximationFamily.BESSEL.value,
            ApproximationFamily.GAUSSIAN.value,
            ApproximationFamily.LEGENDRE.value,
        ],
        help="Approximation family",
    )
    est.add_argument(
        "--response",
        required=True,
        choices=[r.value for r in FilterResponse],
        help="LP, HP, BP, or BS",
    )
    est.add_argument(
        "--f-pass",
        default=None,
        help="Passband edge (Hz, LP/HP), e.g. 1M",
    )
    est.add_argument(
        "--f-stop",
        default=None,
        help="Stopband edge (Hz, LP/HP), e.g. 2M",
    )
    est.add_argument(
        "--pass-band",
        nargs=2,
        metavar=("LOW", "HIGH"),
        default=None,
        help="Passband edges (Hz, BP/BS), e.g. --pass-band 0.9M 1.1M",
    )
    est.add_argument(
        "--stop-band",
        nargs=2,
        metavar=("LOW", "HIGH"),
        default=None,
        help="Stopband edges (Hz, BP/BS), e.g. --stop-band 0.7M 1.4M",
    )
    est.add_argument(
        "--ap",
        type=float,
        required=True,
        help="Passband attenuation / ripple Ap (dB)",
    )
    est.add_argument(
        "--as",
        dest="as_db",
        type=float,
        required=True,
        help="Stopband attenuation As (dB)",
    )
    est.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON",
    )

    components = sub.add_parser(
        "components",
        help="List/search the curated component catalog or an imported library",
    )
    components.add_argument(
        "--kind", choices=["capacitor", "inductor"], default=None
    )
    components.add_argument("--search", default="")
    components.add_argument("--library", type=Path, default=None)
    components.add_argument("--export", type=Path, default=None)
    components.add_argument("--json", action="store_true")

    component_curve = sub.add_parser(
        "component-curve",
        help="Import a Q/ESR curve CSV into a component library",
    )
    component_curve.add_argument(
        "--library", type=Path, required=True, help="Input component library"
    )
    component_curve.add_argument(
        "--part", required=True, help="MPN to update"
    )
    component_curve.add_argument(
        "--curve", choices=["q", "esr"], required=True
    )
    component_curve.add_argument(
        "--csv", type=Path, required=True, help="Two-column frequency,value CSV"
    )
    component_curve.add_argument(
        "--output", type=Path, required=True, help="Output component library"
    )
    component_curve.add_argument(
        "--confidence",
        choices=["datasheet", "measured", "vendor", "estimated"],
        default="measured",
    )
    component_curve.add_argument("--model-id", default="")
    component_curve.add_argument("--notes", default="")
    component_curve.add_argument("--json", action="store_true")

    component_compare = sub.add_parser(
        "component-compare",
        help="Compare a manufacturer Q/ESR model with a measured CSV curve",
    )
    component_compare.add_argument(
        "--library", type=Path, required=True, help="Input component library"
    )
    component_compare.add_argument(
        "--part", required=True, help="MPN with a model curve"
    )
    component_compare.add_argument(
        "--curve", choices=["q", "esr"], required=True
    )
    component_compare.add_argument(
        "--csv", type=Path, required=True, help="Measured two-column CSV"
    )
    component_compare.add_argument("--json", action="store_true")

    tsinfo = sub.add_parser(
        "touchstone-info",
        help="Inspect a Touchstone file (.sNp)",
    )
    tsinfo.add_argument("path", type=Path, help="Touchstone file path")
    tsinfo.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON",
    )

    network = sub.add_parser(
        "network",
        help="N-port file operations (info, renumber, terminate, combine, connect)",
    )
    network_sub = network.add_subparsers(dest="network_command", required=True)
    net_info = network_sub.add_parser("info", help="Inspect an .sNp file")
    net_info.add_argument("path", type=Path, help="Touchstone file path")
    net_info.add_argument("--json", action="store_true", help="Emit JSON")
    net_renumber = network_sub.add_parser(
        "renumber", help="Permute the ports of an .sNp file"
    )
    net_renumber.add_argument("path", type=Path, help="Input .sNp file")
    net_renumber.add_argument(
        "--order",
        required=True,
        help="Old port for each new port, e.g. 2,1 or 3,1,2",
    )
    net_renumber.add_argument("--output", type=Path, required=True)
    net_terminate = network_sub.add_parser(
        "terminate", help="Terminate one port and write the reduced .sNp"
    )
    net_terminate.add_argument("path", type=Path, help="Input .sNp file")
    net_terminate.add_argument("--port", type=int, required=True)
    net_terminate.add_argument(
        "--load",
        default="50",
        help="Load in ohm (SI suffix allowed), 'open' or 'short'",
    )
    net_terminate.add_argument("--output", type=Path, required=True)
    net_combine = network_sub.add_parser(
        "combine",
        help="Parallel-combine 2-port branches at a common input port",
    )
    net_combine.add_argument(
        "branches", type=Path, nargs="+", help="Two or more 2-port .sNp files"
    )
    net_combine.add_argument("--output", type=Path, required=True)
    net_cascade = network_sub.add_parser(
        "cascade", help="Cascade two or more 2-port .sNp networks"
    )
    net_cascade.add_argument(
        "branches", type=Path, nargs="+", help="Two or more 2-port .sNp files"
    )
    net_cascade.add_argument("--output", type=Path, required=True)
    net_connect = network_sub.add_parser(
        "connect", help="Connect one port pair between two .sNp networks"
    )
    net_connect.add_argument("left", type=Path)
    net_connect.add_argument("right", type=Path)
    net_connect.add_argument("--left-port", type=int, required=True)
    net_connect.add_argument("--right-port", type=int, required=True)
    net_connect.add_argument("--output", type=Path, required=True)

    circulator = sub.add_parser(
        "circulator",
        help="Build a 3-port ideal circulator model and write .s3p",
    )
    circulator.add_argument("--insertion-loss", type=float, default=0.5)
    circulator.add_argument("--isolation", type=float, default=30.0)
    circulator.add_argument("--return-loss", type=float, default=20.0)
    circulator.add_argument("--z0", default="50")
    circulator.add_argument("--f-start", default="100M")
    circulator.add_argument("--f-stop", default="200M")
    circulator.add_argument("--points", type=int, default=401)
    circulator.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="logarithmic"
    )
    circulator.add_argument("--output", type=Path, required=True)
    circulator.add_argument("--json", action="store_true")

    isolator = sub.add_parser(
        "isolator",
        help="Terminate port 3 of the circulator model and write .s2p",
    )
    isolator.add_argument("--insertion-loss", type=float, default=0.5)
    isolator.add_argument("--isolation", type=float, default=30.0)
    isolator.add_argument("--return-loss", type=float, default=20.0)
    isolator.add_argument("--z0", default="50")
    isolator.add_argument("--f-start", default="100M")
    isolator.add_argument("--f-stop", default="200M")
    isolator.add_argument("--points", type=int, default=401)
    isolator.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="logarithmic"
    )
    isolator.add_argument("--output", type=Path, required=True)
    isolator.add_argument("--json", action="store_true")

    coupled = sub.add_parser(
        "coupled-line",
        help="Synthesize an ideal parallel-coupled-line bandpass filter",
    )
    coupled.add_argument("--center", default="100M")
    coupled.add_argument("--bandwidth", default="10M")
    coupled.add_argument("--order", type=int, default=3)
    coupled.add_argument(
        "--family",
        choices=[
            ApproximationFamily.BUTTERWORTH.value,
            ApproximationFamily.CHEBYSHEV_TYPE_I.value,
        ],
        default=ApproximationFamily.CHEBYSHEV_TYPE_I.value,
    )
    coupled.add_argument("--ripple", type=float, default=0.1)
    coupled.add_argument("--z0", default="50")
    coupled.add_argument("--substrate", default="FR4")
    coupled.add_argument("--f-start", default=None)
    coupled.add_argument("--f-stop", default=None)
    coupled.add_argument("--points", type=int, default=2001)
    coupled.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="linear"
    )
    coupled.add_argument("--output", type=Path, required=True)
    coupled.add_argument(
        "--layout",
        choices=["edge", "hairpin", "interdigital"],
        default=None,
        help="Write a routed or sketch layout SVG/DXF (requires --layout-output)",
    )
    coupled.add_argument("--layout-output", type=Path, default=None)
    coupled.add_argument(
        "--gerber-dir",
        type=Path,
        default=None,
        help=(
            "Write routed copper/outline Gerber and drill files "
            "(default layout: hairpin)"
        ),
    )
    coupled.add_argument("--json", action="store_true")

    cavity = sub.add_parser(
        "cavity",
        help="Synthesize an all-pole cavity coupling-matrix bandpass filter",
    )
    cavity.add_argument("--center", default="100M")
    cavity.add_argument("--bandwidth", default="1M")
    cavity.add_argument("--order", type=int, default=3)
    cavity.add_argument(
        "--family",
        choices=[
            ApproximationFamily.BUTTERWORTH.value,
            ApproximationFamily.CHEBYSHEV_TYPE_I.value,
        ],
        default=ApproximationFamily.CHEBYSHEV_TYPE_I.value,
    )
    cavity.add_argument("--ripple", type=float, default=0.1)
    cavity.add_argument(
        "--qu",
        type=float,
        default=None,
        help="Uniform unloaded Q per resonator (omit for lossless)",
    )
    cavity.add_argument("--z0", default="50")
    cavity.add_argument("--f-start", default=None)
    cavity.add_argument("--f-stop", default=None)
    cavity.add_argument("--points", type=int, default=2001)
    cavity.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="linear"
    )
    cavity.add_argument("--output", type=Path, required=True)
    cavity.add_argument(
        "--physical",
        action="store_true",
        help="Add first-order coaxial cavity dimensions and estimated Qu",
    )
    cavity.add_argument(
        "--wave",
        choices=["quarter", "half"],
        default="quarter",
        help="Quarter-wave (tunable gap) or half-wave coaxial resonator",
    )
    cavity.add_argument(
        "--outer-diameter",
        default="50",
        help="Outer conductor inner diameter in mm",
    )
    cavity.add_argument(
        "--inner-diameter",
        default=None,
        help="Inner conductor diameter in mm (default: derive from --z0)",
    )
    cavity.add_argument(
        "--metal-conductivity",
        default="5.8e7",
        help="Conductor conductivity in S/m (default: copper)",
    )
    cavity.add_argument("--dielectric-er", default="1.0")
    cavity.add_argument("--loss-tangent", default="0.0")
    cavity.add_argument(
        "--tuning-gap",
        default=None,
        help="Top tuning gap in mm (quarter-wave only)",
    )
    cavity.add_argument(
        "--length",
        default=None,
        help="Inner conductor length in mm (quarter-wave only)",
    )
    cavity.add_argument(
        "--physical-output",
        type=Path,
        default=None,
        help="Write the physical geometry/Q estimate as JSON",
    )
    cavity.add_argument("--json", action="store_true")

    calibrate = sub.add_parser(
        "cavity-calibrate",
        help="Invert a coupling/Q calibration table for cavity targets",
    )
    calibrate.add_argument(
        "--csv",
        type=Path,
        required=True,
        help="CSV with dimension_mm,quantity,value (k, qe_in, qe_out)",
    )
    calibrate.add_argument(
        "--target",
        type=Path,
        required=True,
        help="JSON from 'filterdesk cavity --json' or physical output",
    )
    calibrate.add_argument("--json", action="store_true")

    diplexer = sub.add_parser(
        "diplexer",
        help="Design an LPF+HPF diplexer and write its 3-port network",
    )
    diplexer.add_argument("--low-cutoff", required=True, help="Low-pass cutoff")
    diplexer.add_argument("--high-cutoff", required=True, help="High-pass cutoff")
    diplexer.add_argument("--order", type=int, default=5)
    diplexer.add_argument(
        "--family",
        choices=[family.value for family in ApproximationFamily],
        default=ApproximationFamily.CHEBYSHEV_TYPE_I.value,
    )
    diplexer.add_argument("--ripple", type=float, default=None)
    diplexer.add_argument("--stopband-att", type=float, default=None)
    diplexer.add_argument("--z0", default="50")
    diplexer.add_argument("--f-start", default=None)
    diplexer.add_argument("--f-stop", default=None)
    diplexer.add_argument("--points", type=int, default=2001)
    diplexer.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="logarithmic"
    )
    diplexer.add_argument("--backend", choices=["abcd", "skrf"], default="abcd")
    diplexer.add_argument("--output", type=Path, required=True)
    diplexer.add_argument("--low-output", type=Path, default=None)
    diplexer.add_argument("--high-output", type=Path, default=None)
    diplexer.add_argument("--json", action="store_true")
    diplexer.add_argument(
        "--sensitivity",
        type=float,
        default=None,
        help="Run deterministic ±PCT component sensitivity",
    )
    _add_montecarlo_args(diplexer)
    diplexer.add_argument("--export-build-sheet", type=Path, default=None)
    diplexer.add_argument(
        "--bom-series",
        choices=[s.value for s in ESeries],
        default=None,
        help="Snap branches and reanalyze the combined system",
    )
    diplexer.add_argument("--bom-group", action="store_true")

    band_diplexer = sub.add_parser(
        "band-diplexer",
        help="Design a BPF+BPF diplexer and write its 3-port network",
    )
    band_diplexer.add_argument("--low-center", required=True)
    band_diplexer.add_argument("--low-bw", required=True)
    band_diplexer.add_argument("--high-center", required=True)
    band_diplexer.add_argument("--high-bw", required=True)
    band_diplexer.add_argument("--order", type=int, default=5)
    band_diplexer.add_argument(
        "--family",
        choices=[family.value for family in ApproximationFamily],
        default=ApproximationFamily.CHEBYSHEV_TYPE_I.value,
    )
    band_diplexer.add_argument("--ripple", type=float, default=None)
    band_diplexer.add_argument("--stopband-att", type=float, default=None)
    band_diplexer.add_argument("--z0", default="50")
    band_diplexer.add_argument("--f-start", default=None)
    band_diplexer.add_argument("--f-stop", default=None)
    band_diplexer.add_argument("--points", type=int, default=2001)
    band_diplexer.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="logarithmic"
    )
    band_diplexer.add_argument("--backend", choices=["abcd", "skrf"], default="abcd")
    band_diplexer.add_argument("--output", type=Path, required=True)
    band_diplexer.add_argument("--low-output", type=Path, default=None)
    band_diplexer.add_argument("--high-output", type=Path, default=None)
    band_diplexer.add_argument("--json", action="store_true")
    band_diplexer.add_argument(
        "--sensitivity",
        type=float,
        default=None,
        help="Run deterministic ±PCT component sensitivity",
    )
    _add_montecarlo_args(band_diplexer)
    band_diplexer.add_argument("--export-build-sheet", type=Path, default=None)
    band_diplexer.add_argument(
        "--bom-series",
        choices=[s.value for s in ESeries],
        default=None,
        help="Snap branches and reanalyze the combined system",
    )
    band_diplexer.add_argument("--bom-group", action="store_true")

    duplexer = sub.add_parser(
        "duplexer",
        help="Design an LC TX/RX duplexer with isolation metrics",
    )
    duplexer.add_argument("--tx-center", required=True)
    duplexer.add_argument("--tx-bw", required=True)
    duplexer.add_argument("--rx-center", required=True)
    duplexer.add_argument("--rx-bw", required=True)
    duplexer.add_argument("--min-isolation", type=float, default=60.0)
    duplexer.add_argument("--max-il", type=float, default=3.0)
    duplexer.add_argument("--order", type=int, default=None)
    duplexer.add_argument("--min-order", type=int, default=3)
    duplexer.add_argument("--max-order", type=int, default=9)
    duplexer.add_argument(
        "--family",
        choices=[family.value for family in ApproximationFamily],
        default=ApproximationFamily.CHEBYSHEV_TYPE_I.value,
    )
    duplexer.add_argument("--ripple", type=float, default=None)
    duplexer.add_argument("--stopband-att", type=float, default=None)
    duplexer.add_argument("--z0", default="50")
    duplexer.add_argument("--f-start", default=None)
    duplexer.add_argument("--f-stop", default=None)
    duplexer.add_argument("--points", type=int, default=4001)
    duplexer.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="logarithmic"
    )
    duplexer.add_argument("--backend", choices=["abcd", "skrf"], default="abcd")
    duplexer.add_argument("--output", type=Path, required=True)
    duplexer.add_argument("--tx-output", type=Path, default=None)
    duplexer.add_argument("--rx-output", type=Path, default=None)
    duplexer.add_argument("--json", action="store_true")
    duplexer.add_argument(
        "--sensitivity",
        type=float,
        default=None,
        help="Run deterministic ±PCT component sensitivity",
    )
    _add_montecarlo_args(duplexer)
    duplexer.add_argument("--export-build-sheet", type=Path, default=None)
    duplexer.add_argument(
        "--bom-series",
        choices=[s.value for s in ESeries],
        default=None,
        help="Snap branches and reanalyze the combined system",
    )
    duplexer.add_argument("--bom-group", action="store_true")

    triplexer = sub.add_parser(
        "triplexer",
        help="Design a three-band BPF triplexer and write its 4-port network",
    )
    triplexer.add_argument("--low-center", required=True)
    triplexer.add_argument("--low-bw", required=True)
    triplexer.add_argument("--mid-center", required=True)
    triplexer.add_argument("--mid-bw", required=True)
    triplexer.add_argument("--high-center", required=True)
    triplexer.add_argument("--high-bw", required=True)
    triplexer.add_argument("--order", type=int, default=5)
    triplexer.add_argument(
        "--family",
        choices=[family.value for family in ApproximationFamily],
        default=ApproximationFamily.CHEBYSHEV_TYPE_I.value,
    )
    triplexer.add_argument("--ripple", type=float, default=None)
    triplexer.add_argument("--stopband-att", type=float, default=None)
    triplexer.add_argument("--z0", default="50")
    triplexer.add_argument("--f-start", default=None)
    triplexer.add_argument("--f-stop", default=None)
    triplexer.add_argument("--points", type=int, default=4001)
    triplexer.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="logarithmic"
    )
    triplexer.add_argument("--backend", choices=["abcd", "skrf"], default="abcd")
    triplexer.add_argument("--output", type=Path, required=True)
    triplexer.add_argument("--low-output", type=Path, default=None)
    triplexer.add_argument("--mid-output", type=Path, default=None)
    triplexer.add_argument("--high-output", type=Path, default=None)
    triplexer.add_argument("--json", action="store_true")
    triplexer.add_argument(
        "--sensitivity",
        type=float,
        default=None,
        help="Run deterministic ±PCT component sensitivity",
    )
    _add_montecarlo_args(triplexer)
    triplexer.add_argument("--export-build-sheet", type=Path, default=None)
    triplexer.add_argument(
        "--bom-series",
        choices=[s.value for s in ESeries],
        default=None,
        help="Snap branches and reanalyze the combined system",
    )
    triplexer.add_argument("--bom-group", action="store_true")

    multiplexer = sub.add_parser(
        "multiplexer",
        help="Design an N-band BPF multiplexer and write its .sNp network",
    )
    multiplexer.add_argument(
        "--band",
        action="append",
        required=True,
        help="Band as LABEL:CENTER:BANDWIDTH, repeat 2+ times",
    )
    multiplexer.add_argument("--order", type=int, default=5)
    multiplexer.add_argument(
        "--family",
        choices=[family.value for family in ApproximationFamily],
        default=ApproximationFamily.CHEBYSHEV_TYPE_I.value,
    )
    multiplexer.add_argument("--ripple", type=float, default=None)
    multiplexer.add_argument("--stopband-att", type=float, default=None)
    multiplexer.add_argument("--z0", default="50")
    multiplexer.add_argument("--f-start", default=None)
    multiplexer.add_argument("--f-stop", default=None)
    multiplexer.add_argument("--points", type=int, default=4001)
    multiplexer.add_argument(
        "--spacing", choices=[s.value for s in SweepSpacing], default="logarithmic"
    )
    multiplexer.add_argument("--backend", choices=["abcd", "skrf"], default="abcd")
    multiplexer.add_argument("--output", type=Path, required=True)
    multiplexer.add_argument(
        "--branch-output",
        action="append",
        default=[],
        help="Optional branch output as LABEL=PATH, repeatable",
    )
    multiplexer.add_argument("--export-build-sheet", type=Path, default=None)
    multiplexer.add_argument(
        "--bom-series",
        choices=[s.value for s in ESeries],
        default=None,
        help="Snap branches and reanalyze the combined system",
    )
    multiplexer.add_argument("--bom-group", action="store_true")
    multiplexer.add_argument("--json", action="store_true")
    multiplexer.add_argument(
        "--sensitivity",
        type=float,
        default=None,
        help="Run deterministic ±PCT component sensitivity",
    )
    _add_montecarlo_args(multiplexer)

    mixed = sub.add_parser(
        "mixed-mode",
        help="Mixed-mode analysis of a 4-port Touchstone file",
    )
    mixed.add_argument("path", type=Path, help="4-port Touchstone file (.s4p)")
    mixed.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON",
    )

    cmpp = sub.add_parser(
        "compare",
        help="Compare two Touchstone results (simulated vs measured)",
    )
    cmpp.add_argument("simulated", type=Path, help="Simulated .s2p")
    cmpp.add_argument("measured", type=Path, help="Measured .s2p")
    cmpp.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON",
    )

    tune = sub.add_parser(
        "tune-vna",
        help="Synthesize a design and trim L/C values to a measured .s2p",
    )
    tune.add_argument("measured", type=Path, help="Measured Touchstone .s2p")
    tune.add_argument(
        "--holdout",
        type=Path,
        default=None,
        help="Optional second capture evaluated only after fitting",
    )
    tune.add_argument(
        "--metadata",
        type=Path,
        default=None,
        help="VNA metadata JSON (default: <measured>.vna.json if present)",
    )
    _add_spec_args(tune)
    tune.add_argument(
        "--bound", type=float, default=0.2, help="Local trim bound (default 0.2)"
    )
    tune.add_argument(
        "--bound-mode",
        choices=[m.value for m in VnaBoundMode],
        default=VnaBoundMode.LOCAL.value,
        help="Component search box: local, wide or multi-start global",
    )
    tune.add_argument(
        "--global-starts",
        type=int,
        default=6,
        help="Multi-start count for --bound-mode global",
    )
    tune.add_argument(
        "--max-points", type=int, default=401, help="Measured points used in fit"
    )
    tune.add_argument(
        "--max-nfev", type=int, default=200, help="Maximum function evaluations"
    )
    tune.add_argument(
        "--f-min", default=None, help="Fit band start (default: measured start)"
    )
    tune.add_argument(
        "--f-max", default=None, help="Fit band stop (default: measured stop)"
    )
    tune.add_argument("--no-s11", action="store_true", help="Do not fit S11")
    tune.add_argument("--no-s21", action="store_true", help="Do not fit S21")
    tune.add_argument(
        "--fit-phase",
        action="store_true",
        help="Fit phase too (adds delay and phase offsets)",
    )
    tune.add_argument(
        "--phase-weight", type=float, default=1.0, help="Phase residual weight"
    )
    tune.add_argument(
        "--phase-min-db",
        type=float,
        default=-40.0,
        help="Only fit phase where measured magnitude is above this",
    )
    tune.add_argument(
        "--max-delay-ns",
        type=float,
        default=1000.0,
        help="Maximum absolute reference-plane delay for phase fitting (ns)",
    )
    tune.add_argument("--json", action="store_true", help="Emit machine-readable JSON")
    return parser

def _add_spec_args(p: argparse.ArgumentParser) -> None:
    p.add_argument(
        "--spec",
        type=Path,
        help="Path to specification JSON (golden format)",
    )
    p.add_argument(
        "--band",
        help="Amateur band preset, e.g. 40m (overrides family/response/order)",
    )
    p.add_argument(
        "--band-kind",
        choices=[k.value for k in BandKind],
        default=BandKind.LPF.value,
        help="Band preset filter kind (with --band)",
    )
    p.add_argument(
        "--family",
        choices=[f.value for f in ApproximationFamily],
        help="Approximation family",
    )
    p.add_argument(
        "--response",
        choices=[r.value for r in FilterResponse],
        help="Filter response type",
    )
    p.add_argument("--order", type=int, help="Filter order")
    p.add_argument(
        "--cutoff",
        help="Cutoff frequency (Hz) for LP/HP, e.g. 140M",
    )
    p.add_argument(
        "--f-center",
        help="Center frequency (Hz) for BP/BS, e.g. 100M",
    )
    p.add_argument(
        "--bandwidth",
        help="Bandwidth (Hz) for BP/BS, e.g. 20M",
    )
    p.add_argument(
        "--ripple",
        type=float,
        help="Passband ripple Ap dB (Cheby I / elliptic)",
    )
    p.add_argument(
        "--stopband-att",
        type=float,
        help="Stopband attenuation As dB (Cheby II / elliptic)",
    )
    p.add_argument(
        "--m",
        type=float,
        help="M-derived parameter m in (0,1)",
    )
    p.add_argument("--zs", default="50", help="Source impedance (ohm)")
    p.add_argument("--zl", default="50", help="Load impedance (ohm)")
    p.add_argument(
        "--topology",
        choices=[t.value for t in TopologyId],
        help="Ladder topology id",
    )

def _add_montecarlo_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--montecarlo",
        action="store_true",
        help="Run system Monte-Carlo tolerance/yield analysis",
    )
    parser.add_argument("--mc-trials", type=int, default=200)
    parser.add_argument("--mc-tol", type=float, default=2.0)
    parser.add_argument(
        "--mc-distribution",
        choices=[d.value for d in ToleranceDistribution],
        default=ToleranceDistribution.UNIFORM.value,
    )
    parser.add_argument("--mc-seed", type=int, default=None)
    parser.add_argument("--mc-max-il", type=float, default=3.0)
    parser.add_argument("--mc-max-oob", type=float, default=-15.0)

def _add_microstrip_substrate(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--substrate", default="FR4", help="Built-in substrate")
    parser.add_argument("--er", type=float, default=None, help="Override er")
    parser.add_argument("--h", type=float, default=None, help="Substrate height (mm)")
    parser.add_argument(
        "--tan-delta", type=float, default=None, help="Override loss tangent"
    )
    parser.add_argument("--t", type=float, default=None, help="Copper thickness (mm)")
    parser.add_argument(
        "--roughness", type=float, default=None, help="Copper roughness (um rms)"
    )


__all__ = ["build_parser"]
