"""CLI parser registration: systems."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from filterdesk.analysis.types import SweepSpacing
from filterdesk.cli.parser_common import (
    _add_montecarlo_args,
)
from filterdesk.components_std import (
    ESeries,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
)


def register_systems(sub: Any) -> None:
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


__all__ = ["register_systems"]
