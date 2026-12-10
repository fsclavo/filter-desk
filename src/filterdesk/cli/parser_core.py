"""CLI parser registration: core."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from filterdesk.analysis.types import SweepSpacing
from filterdesk.cli.parser_common import (
    _add_microstrip_substrate,
    _add_spec_args,
)
from filterdesk.components_std import (
    ESeries,
    SnapStrategy,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
    FilterResponse,
)
from filterdesk.io.csv_export import (
    COLUMNS,
)


def register_core(sub: Any) -> None:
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


__all__ = ["register_core"]
