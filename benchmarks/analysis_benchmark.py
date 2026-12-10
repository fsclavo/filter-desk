"""Reproducible NFR-3 benchmark for the analysis engines.

NFR-3 targets a 2-port, 2048-point analysis in roughly 50–200 ms on a mid-range
CPU. This script is intentionally a benchmark, not a CI gate.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from dataclasses import asdict, dataclass

from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.circuit import Circuit
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.synthesis import synthesize


@dataclass(frozen=True, slots=True)
class Timing:
    backend: str
    points: int
    repeats: int
    min_ms: float
    median_ms: float
    max_ms: float


def build_circuit(order: int = 5, cutoff_hz: float = 100e6) -> Circuit:
    spec = FilterSpec(
        family=ApproximationFamily.CHEBYSHEV_TYPE_I,
        response=FilterResponse.LOW_PASS,
        order=order,
        cutoff_hz=cutoff_hz,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
        cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
        passband_ripple_db=0.1,
    )
    return synthesize(spec).circuit


def measure(
    *,
    backend: str,
    points: int,
    repeats: int,
    order: int,
) -> Timing:
    circuit = build_circuit(order=order)
    sweep = SweepConfig(
        f_start_hz=1e6,
        f_stop_hz=1e9,
        n_points=points,
        spacing=SweepSpacing.LOGARITHMIC,
    )
    analyze_circuit(circuit, sweep, backend=backend)  # warm-up
    samples: list[float] = []
    for _ in range(repeats):
        started = time.perf_counter()
        analyze_circuit(circuit, sweep, backend=backend)
        samples.append((time.perf_counter() - started) * 1000.0)
    return Timing(
        backend=backend,
        points=points,
        repeats=repeats,
        min_ms=min(samples),
        median_ms=statistics.median(samples),
        max_ms=max(samples),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--points", type=int, default=2048)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--order", type=int, default=5)
    parser.add_argument(
        "--backend",
        action="append",
        choices=["abcd", "skrf"],
        help="Backend to measure; repeat for both (default: both).",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    backends = args.backend or ["abcd", "skrf"]
    timings = [
        measure(
            backend=backend,
            points=args.points,
            repeats=args.repeats,
            order=args.order,
        )
        for backend in backends
    ]
    if args.json:
        print(json.dumps([asdict(timing) for timing in timings], indent=2))
        return 0
    print(f"NFR-3 target: ~50–200 ms (order {args.order}, {args.points} points)")
    for timing in timings:
        print(
            f"{timing.backend:5s}: min {timing.min_ms:8.2f} ms  "
            f"median {timing.median_ms:8.2f} ms  "
            f"max {timing.max_ms:8.2f} ms"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
