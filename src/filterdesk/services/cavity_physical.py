"""First-order coaxial cavity geometry and unloaded-Q estimate.

This is a TEM coaxial-resonator model: it computes the inner/outer conductor
diameters, the quarter- or half-wave length, an optional capacitive tuning gap
and the conductor/dielectric unloaded Q. It does **not** synthesize coupling
irises/loops, connectors, surface roughness, radiation or thermal behaviour;
those require EM/VNA work.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import StrEnum

from filterdesk.domain.enums import ApproximationFamily
from filterdesk.services.cavity import (
    CavityFilterDesign,
    design_cavity_filter,
)

_C0 = 299_792_458.0
_MU0 = 4.0 * math.pi * 1e-7
_EPS0 = 8.8541878128e-12
_ETA0 = 376.730313668


class CavityPhysicalError(ValueError):
    """Raised for an invalid coaxial-cavity request."""


class CavityWave(StrEnum):
    QUARTER = "quarter"
    HALF = "half"


@dataclass(frozen=True, slots=True)
class CoaxialCavityConfig:
    """Mechanical and material inputs for a coaxial cavity.

    ``outer_diameter_mm`` is the inner diameter of the outer conductor.
    ``inner_diameter_mm`` is optional; when omitted it is derived from
    ``z0_ohm``. ``length_mm`` and ``tuning_gap_mm`` are alternative ways to
    specify the quarter-wave tuning: provide at most one.
    """

    wave: CavityWave = CavityWave.QUARTER
    outer_diameter_mm: float = 50.0
    inner_diameter_mm: float | None = None
    z0_ohm: float = 50.0
    conductivity_s_m: float = 5.8e7
    dielectric_er: float = 1.0
    loss_tangent: float = 0.0
    tuning_gap_mm: float | None = None
    length_mm: float | None = None

    def __post_init__(self) -> None:
        if self.outer_diameter_mm <= 0.0:
            raise CavityPhysicalError("outer_diameter_mm must be > 0")
        if self.inner_diameter_mm is not None:
            if self.inner_diameter_mm <= 0.0:
                raise CavityPhysicalError("inner_diameter_mm must be > 0")
            if self.inner_diameter_mm >= self.outer_diameter_mm:
                raise CavityPhysicalError(
                    "inner_diameter_mm must be below outer_diameter_mm"
                )
        if self.z0_ohm <= 0.0:
            raise CavityPhysicalError("z0_ohm must be > 0")
        if self.conductivity_s_m <= 0.0:
            raise CavityPhysicalError("conductivity_s_m must be > 0")
        if self.dielectric_er < 1.0:
            raise CavityPhysicalError("dielectric_er must be >= 1")
        if self.loss_tangent < 0.0:
            raise CavityPhysicalError("loss_tangent must be >= 0")
        if self.tuning_gap_mm is not None and self.tuning_gap_mm <= 0.0:
            raise CavityPhysicalError("tuning_gap_mm must be > 0")
        if self.length_mm is not None and self.length_mm <= 0.0:
            raise CavityPhysicalError("length_mm must be > 0")
        if self.tuning_gap_mm is not None and self.length_mm is not None:
            raise CavityPhysicalError(
                "provide length_mm or tuning_gap_mm, not both"
            )
        if self.wave is CavityWave.HALF and (
            self.tuning_gap_mm is not None or self.length_mm is not None
        ):
            raise CavityPhysicalError(
                "half-wave geometry does not model a tuning gap or custom length"
            )


@dataclass(frozen=True, slots=True)
class CavityCouplingTarget:
    """Coupling target for one resonator pair (no physical iris geometry)."""

    index: int
    k: float
    coupling_bandwidth_hz: float


@dataclass(frozen=True, slots=True)
class CoaxialCavityDesign:
    filter_design: CavityFilterDesign
    config: CoaxialCavityConfig
    inner_diameter_mm: float
    outer_diameter_mm: float
    length_mm: float
    overall_height_mm: float
    characteristic_impedance_ohm: float
    tuning_gap_mm: float | None
    tuning_capacitance_pf: float | None
    conductor_q: float
    dielectric_q: float | None
    unloaded_q: float
    estimated_center_il_db: float
    estimated_design: CavityFilterDesign
    coupling_targets: tuple[CavityCouplingTarget, ...]
    warnings: tuple[str, ...] = ()
    meta: dict[str, object] = field(default_factory=dict)

    def summary(self) -> str:
        wave = "λ/4" if self.config.wave is CavityWave.QUARTER else "λ/2"
        gap = (
            ""
            if self.tuning_gap_mm is None
            else f", gap {self.tuning_gap_mm:.3g} mm"
        )
        return (
            f"Coaxial {wave} cavity: {self.filter_design.config.order} "
            f"resonators, OD {self.outer_diameter_mm:.4g} mm, "
            f"ID {self.inner_diameter_mm:.4g} mm, "
            f"length {self.length_mm:.4g} mm{gap}, "
            f"Z0 {self.characteristic_impedance_ohm:.4g} Ω, "
            f"Qu ~{self.unloaded_q:.4g}, "
            f"estimated center IL {self.estimated_center_il_db:.3g} dB"
        )

    def to_mapping(self) -> dict[str, object]:
        config = self.filter_design.config
        return {
            "kind": "coaxial-cavity",
            "center_hz": config.center_hz,
            "bandwidth_hz": config.bandwidth_hz,
            "order": config.order,
            "family": config.family.value,
            "ripple_db": (
                config.ripple_db
                if config.family is ApproximationFamily.CHEBYSHEV_TYPE_I
                else None
            ),
            "design_qu": config.qu,
            "wave": self.config.wave.value,
            "outer_diameter_mm": self.outer_diameter_mm,
            "inner_diameter_mm": self.inner_diameter_mm,
            "length_mm": self.length_mm,
            "overall_height_mm": self.overall_height_mm,
            "tuning_gap_mm": self.tuning_gap_mm,
            "tuning_capacitance_pf": self.tuning_capacitance_pf,
            "z0_ohm": self.characteristic_impedance_ohm,
            "conductivity_s_m": self.config.conductivity_s_m,
            "dielectric_er": self.config.dielectric_er,
            "loss_tangent": self.config.loss_tangent,
            "conductor_q": self.conductor_q,
            "dielectric_q": self.dielectric_q,
            "unloaded_q": self.unloaded_q,
            "estimated_center_il_db": self.estimated_center_il_db,
            "qe_in": self.filter_design.qe_in,
            "qe_out": self.filter_design.qe_out,
            "coupling_targets": [
                {
                    "index": target.index,
                    "k": target.k,
                    "coupling_bandwidth_hz": target.coupling_bandwidth_hz,
                }
                for target in self.coupling_targets
            ],
            "warnings": list(self.warnings),
            "meta": dict(self.meta),
        }


def design_coaxial_cavity(
    filter_design: CavityFilterDesign, config: CoaxialCavityConfig
) -> CoaxialCavityDesign:
    """Estimate coaxial cavity dimensions and unloaded Q from a cavity design.

    The returned ``estimated_design`` is the same coupling matrix re-evaluated
    with the estimated physical unloaded Q, so its insertion loss is a
    first-order mechanical estimate rather than the user's ideal ``Qu``.
    """
    center = filter_design.config.center_hz
    er = config.dielectric_er
    outer_radius_m = config.outer_diameter_mm / 2000.0
    if config.inner_diameter_mm is None:
        inner_radius_m = outer_radius_m / math.exp(
            config.z0_ohm * math.sqrt(er) / 60.0
        )
    else:
        inner_radius_m = config.inner_diameter_mm / 2000.0
    if not 0.0 < inner_radius_m < outer_radius_m:
        raise CavityPhysicalError(
            "inner conductor must fit inside the outer conductor"
        )

    z0_actual = (
        60.0 / math.sqrt(er) * math.log(outer_radius_m / inner_radius_m)
    )
    beta = 2.0 * math.pi * center * math.sqrt(er) / _C0
    quarter_length_m = math.pi / (2.0 * beta)
    half_length_m = math.pi / beta

    tuning_gap_mm: float | None = None
    tuning_capacitance_pf: float | None = None
    if config.wave is CavityWave.HALF:
        length_m = half_length_m
    elif config.length_mm is not None:
        length_m = config.length_mm / 1000.0
        if not 0.0 < length_m < quarter_length_m:
            raise CavityPhysicalError(
                "length_mm must be between 0 and the ideal quarter-wave length"
            )
        tan_bl = math.tan(beta * length_m)
        capacitance_f = 1.0 / (
            2.0 * math.pi * center * z0_actual * tan_bl
        )
        gap_m = (
            _EPS0 * er * math.pi * inner_radius_m**2 / capacitance_f
        )
        tuning_gap_mm = gap_m * 1000.0
        tuning_capacitance_pf = capacitance_f * 1e12
    elif config.tuning_gap_mm is not None:
        gap_m = config.tuning_gap_mm / 1000.0
        capacitance_f = (
            _EPS0 * er * math.pi * inner_radius_m**2 / gap_m
        )
        tan_bl = 1.0 / (
            2.0 * math.pi * center * z0_actual * capacitance_f
        )
        length_m = math.atan(tan_bl) / beta
        if not 0.0 < length_m < quarter_length_m:
            raise CavityPhysicalError(
                "tuning gap gives a non-physical quarter-wave length"
            )
        tuning_gap_mm = config.tuning_gap_mm
        tuning_capacitance_pf = capacitance_f * 1e12
    else:
        length_m = quarter_length_m

    overall_height_mm = length_m * 1000.0 + (tuning_gap_mm or 0.0)

    surface_resistance = math.sqrt(
        math.pi * center * _MU0 / config.conductivity_s_m
    )
    eta = _ETA0 / math.sqrt(er)
    alpha_c = (
        surface_resistance
        / (2.0 * eta * math.log(outer_radius_m / inner_radius_m))
        * (1.0 / inner_radius_m + 1.0 / outer_radius_m)
    )
    conductor_q = beta / (2.0 * alpha_c)
    dielectric_q = (
        None if config.loss_tangent <= 0.0 else 1.0 / config.loss_tangent
    )
    inverse_qu = 1.0 / conductor_q
    if dielectric_q is not None:
        inverse_qu += 1.0 / dielectric_q
    unloaded_q = 1.0 / inverse_qu

    estimated_design = design_cavity_filter(
        replace(filter_design.config, qu=unloaded_q),
        filter_design.sweep,
    )
    coupling_targets = tuple(
        CavityCouplingTarget(
            index=coupling.index,
            k=coupling.k,
            coupling_bandwidth_hz=coupling.k * center,
        )
        for coupling in filter_design.couplings
    )

    warnings: list[str] = [
        "First-order TEM coaxial model: conductor and dielectric Q only; "
        "coupling irises/loops, connectors, surface roughness, radiation and "
        "thermal effects are not modeled.",
        "Coupling hardware dimensions are not synthesized; use the k/Qe "
        "targets with an EM solver or measurement.",
        "No EM or VNA validation; verify the mechanical design before "
        "fabrication.",
    ]
    if config.wave is CavityWave.HALF:
        warnings.append(
            "Half-wave tuning is not modeled; the length is the ideal λ/2 value."
        )
    elif tuning_gap_mm is not None:
        warnings.append(
            "The tuning-gap capacitance uses a parallel-plate approximation; "
            "fringing and the outer conductor are not included."
        )
        if tuning_gap_mm < 0.1 or tuning_gap_mm > 10.0:
            warnings.append(
                f"Estimated tuning gap {tuning_gap_mm:.3g} mm is outside the "
                "0.1–10 mm practical range."
            )
    if config.inner_diameter_mm is not None and abs(
        z0_actual - config.z0_ohm
    ) > 0.05 * config.z0_ohm:
        warnings.append(
            f"Specified inner diameter gives Z0 = {z0_actual:.4g} Ω, not the "
            f"requested {config.z0_ohm:g} Ω."
        )

    return CoaxialCavityDesign(
        filter_design=filter_design,
        config=config,
        inner_diameter_mm=inner_radius_m * 2000.0,
        outer_diameter_mm=config.outer_diameter_mm,
        length_mm=length_m * 1000.0,
        overall_height_mm=overall_height_mm,
        characteristic_impedance_ohm=z0_actual,
        tuning_gap_mm=tuning_gap_mm,
        tuning_capacitance_pf=tuning_capacitance_pf,
        conductor_q=conductor_q,
        dielectric_q=dielectric_q,
        unloaded_q=unloaded_q,
        estimated_center_il_db=estimated_design.center_il_db,
        estimated_design=estimated_design,
        coupling_targets=coupling_targets,
        warnings=tuple(warnings),
        meta={
            "wave": config.wave.value,
            "beta_rad_m": beta,
            "skin_depth_m": surface_resistance / (2.0 * math.pi * center * _MU0),
            "surface_resistance_ohm": surface_resistance,
            "requested_z0_ohm": config.z0_ohm,
            "model": "coaxial TEM cavity",
            "confidence": "estimated; no EM/VNA validation",
        },
    )


__all__ = [
    "CavityCouplingTarget",
    "CavityPhysicalError",
    "CavityWave",
    "CoaxialCavityConfig",
    "CoaxialCavityDesign",
    "design_coaxial_cavity",
]
