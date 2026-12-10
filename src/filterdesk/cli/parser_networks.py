"""CLI parser registration: networks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from filterdesk.analysis.types import SweepSpacing
from filterdesk.cli.parser_common import (
    _add_spec_args,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
)
from filterdesk.services.vna_tuning import (
    VnaBoundMode,
)


def register_networks(sub: Any) -> None:
    components = sub.add_parser(
        "components",
        help="List/search the curated component catalog or an imported library",
    )
    components.add_argument("--kind", choices=["capacitor", "inductor"], default=None)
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
    component_curve.add_argument("--part", required=True, help="MPN to update")
    component_curve.add_argument("--curve", choices=["q", "esr"], required=True)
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
    component_compare.add_argument("--curve", choices=["q", "esr"], required=True)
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


__all__ = ["register_networks"]
