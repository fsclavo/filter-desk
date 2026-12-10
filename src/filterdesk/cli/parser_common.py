"""Shared argparse helpers for the CLI command groups."""

from __future__ import annotations

import argparse
from pathlib import Path

from filterdesk.domain.enums import (
    ApproximationFamily,
    FilterResponse,
    TopologyId,
)
from filterdesk.montecarlo import (
    ToleranceDistribution,
)
from filterdesk.services.bands import (
    BandKind,
)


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


__all__ = [
    "_add_microstrip_substrate",
    "_add_montecarlo_args",
    "_add_spec_args",
]
