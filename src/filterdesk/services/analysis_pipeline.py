"""Shared, headless analysis pipeline for the GUI and CLI.

The pipeline owns the synthesis → non-ideal → sweep → analysis sequence plus
optional stress, harmonics and compliance. It has no Qt or argparse imports, so
both frontends can call the same code without sharing GUI state.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from filterdesk.analysis.compliance import ComplianceResult, check_spec_compliance
from filterdesk.analysis.harmonics import (
    HarmonicError,
    HarmonicReport,
    compute_harmonics,
)
from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.stress import StressError, StressReport, compute_stress_sweep
from filterdesk.analysis.types import AnalysisResult, SweepConfig, SweepSpacing
from filterdesk.components_std import nonidealize_circuit
from filterdesk.domain.circuit import Circuit
from filterdesk.domain.enums import FilterResponse
from filterdesk.domain.specs import FilterSpec
from filterdesk.services.session import default_sweep_for_spec
from filterdesk.synthesis import synthesize
from filterdesk.synthesis.api import SynthesisResult


@dataclass(frozen=True, slots=True)
class AnalysisOptions:
    """Frontend-neutral analysis request."""

    backend: str = "abcd"
    points: int = 1024
    f_start_hz: float | None = None
    f_stop_hz: float | None = None
    spacing: SweepSpacing = SweepSpacing.LOGARITHMIC
    nonideal: Mapping[str, float] = field(default_factory=dict)
    inductor_loss_model: str | None = None
    power_w: float = 0.0
    harmonics: bool = False
    harmonics_f0_hz: float | None = None
    check_compliance: bool = False

    def __post_init__(self) -> None:
        if self.points < 1:
            raise ValueError("points must be >= 1")
        if self.power_w < 0.0:
            raise ValueError("power_w must be >= 0")
        if self.harmonics_f0_hz is not None and self.harmonics_f0_hz <= 0.0:
            raise ValueError("harmonics_f0_hz must be > 0")


@dataclass(frozen=True, slots=True)
class AnalysisBundle:
    """Everything the CLI/GUI need from one analysis request."""

    spec: FilterSpec
    synthesis: SynthesisResult
    sweep: SweepConfig
    analysis: AnalysisResult
    stress: StressReport | None = None
    harmonics: HarmonicReport | None = None
    compliance: ComplianceResult | None = None
    nonideal: Mapping[str, float] = field(default_factory=dict)

    @property
    def circuit(self) -> Circuit:
        return self.synthesis.circuit


def prepare_synthesis(spec: FilterSpec, options: AnalysisOptions) -> SynthesisResult:
    """Synthesize and apply optional non-ideal component models."""
    synthesis = synthesize(spec)
    nonideal = dict(options.nonideal)
    if nonideal or options.inductor_loss_model is not None:
        synthesis = SynthesisResult(
            spec=synthesis.spec,
            prototype=synthesis.prototype,
            circuit=nonidealize_circuit(
                synthesis.circuit,
                **nonideal,
                inductor_loss_model=options.inductor_loss_model or "constant",
            ),
        )
    return synthesis


def build_sweep(spec: FilterSpec, options: AnalysisOptions) -> SweepConfig:
    """Build the analysis sweep, using the default range when not overridden."""
    base = default_sweep_for_spec(spec, n_points=options.points)
    return SweepConfig(
        f_start_hz=options.f_start_hz
        if options.f_start_hz is not None
        else base.f_start_hz,
        f_stop_hz=options.f_stop_hz
        if options.f_stop_hz is not None
        else base.f_stop_hz,
        n_points=options.points,
        spacing=options.spacing,
    )


def analyze_prepared(
    circuit: Circuit,
    sweep: SweepConfig,
    backend: str = "abcd",
) -> AnalysisResult:
    """Analyze an already prepared circuit (used by the GUI worker)."""
    return analyze_circuit(circuit, sweep, backend=backend)


def run_analysis_pipeline(
    spec: FilterSpec,
    options: AnalysisOptions | None = None,
) -> AnalysisBundle:
    """Run synthesis, analysis and the optional derived reports."""
    opts = options or AnalysisOptions()
    synthesis = prepare_synthesis(spec, opts)
    sweep = build_sweep(spec, opts)
    analysis = analyze_prepared(synthesis.circuit, sweep, opts.backend)

    stress: StressReport | None = None
    stress_hz = stress_frequency(spec)
    if opts.power_w > 0.0 and stress_hz is not None:
        try:
            stress = compute_stress_sweep(
                synthesis.circuit,
                power_w=opts.power_w,
                frequencies_hz=stress_sweep_frequencies(analysis),
                reference_hz=stress_hz,
            )
        except StressError:
            stress = None

    harmonics: HarmonicReport | None = None
    if opts.harmonics or opts.harmonics_f0_hz is not None:
        f0 = opts.harmonics_f0_hz or stress_hz
        if f0 is not None and f0 > 0.0:
            try:
                harmonics = compute_harmonics(analysis, f0)
            except HarmonicError:
                harmonics = None

    compliance = (
        check_spec_compliance(spec, synthesis.circuit)
        if opts.check_compliance
        else None
    )
    return AnalysisBundle(
        spec=spec,
        synthesis=synthesis,
        sweep=sweep,
        analysis=analysis,
        stress=stress,
        harmonics=harmonics,
        compliance=compliance,
        nonideal=dict(opts.nonideal),
    )


def stress_frequency(spec: FilterSpec) -> float | None:
    """Reference frequency for power stress and harmonic readout."""
    if spec.response in (FilterResponse.BAND_PASS, FilterResponse.BAND_STOP):
        return spec.f_center_hz
    return spec.cutoff_hz if spec.cutoff_hz > 0.0 else None


def stress_sweep_frequencies(analysis: AnalysisResult) -> tuple[float, ...]:
    """Evenly sample up to 25 positive analysis frequencies for stress."""
    frequencies = [float(f) for f in analysis.frequency_hz if float(f) > 0.0]
    if not frequencies:
        return ()
    count = min(25, len(frequencies))
    if count == 1:
        return (frequencies[0],)
    indices = {
        round(index * (len(frequencies) - 1) / (count - 1)) for index in range(count)
    }
    return tuple(sorted({frequencies[index] for index in indices}))


__all__ = [
    "AnalysisBundle",
    "AnalysisOptions",
    "analyze_prepared",
    "build_sweep",
    "prepare_synthesis",
    "run_analysis_pipeline",
    "stress_frequency",
    "stress_sweep_frequencies",
]
