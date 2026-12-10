"""CLI parser registration: analysis."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from filterdesk.analysis.types import SweepSpacing
from filterdesk.cli.parser_common import (
    _add_spec_args,
)
from filterdesk.montecarlo import (
    ToleranceDistribution,
)
from filterdesk.optimization import (
    OptimizeMethod,
)
from filterdesk.services.design_sweep import (
    SweepAxis,
)


def register_analysis(sub: Any) -> None:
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


__all__ = ["register_analysis"]
