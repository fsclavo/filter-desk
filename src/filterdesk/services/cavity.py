"""All-pole cavity-filter coupling-matrix synthesis.

The model is the standard normalized coupling matrix for a synchronously tuned
bandpass filter. It computes the inter-resonator coupling coefficients, the
input/output external Q and the 2-port S-parameters, including an optional
uniform unloaded Q. It does **not** synthesize physical cavity dimensions,
tuning screws, EM coupling or thermal behaviour.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from filterdesk.analysis.multiport import SParameters
from filterdesk.analysis.types import SweepConfig
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.synthesis.families.butterworth import butterworth_g_values
from filterdesk.synthesis.families.chebyshev_i import chebyshev_type_i_g_values

_MAX_ORDER = 12
_SUPPORTED = frozenset(
    {ApproximationFamily.BUTTERWORTH, ApproximationFamily.CHEBYSHEV_TYPE_I}
)


class CavityFilterError(ValueError):
    """Raised for an invalid cavity-filter request."""


@dataclass(frozen=True, slots=True)
class CavityFilterConfig:
    """Synchronous all-pole bandpass cavity-filter requirements.

    ``bandwidth_hz`` follows the prototype convention: 3 dB for Butterworth
    and the ripple edge for Chebyshev-I. ``qu`` is the uniform unloaded Q of
    every resonator; ``None`` means ideal lossless resonators. ``z0_ohm`` is
    the equal source/load reference impedance used for the exported
    S-parameters.
    """

    center_hz: float
    bandwidth_hz: float
    order: int = 3
    family: ApproximationFamily = ApproximationFamily.CHEBYSHEV_TYPE_I
    ripple_db: float | None = 0.1
    qu: float | None = None
    z0_ohm: float = 50.0

    def __post_init__(self) -> None:
        if self.center_hz <= 0.0:
            raise CavityFilterError("center_hz must be > 0")
        if self.bandwidth_hz <= 0.0:
            raise CavityFilterError("bandwidth_hz must be > 0")
        if self.bandwidth_hz >= 2.0 * self.center_hz:
            raise CavityFilterError("bandwidth must be below 2*center")
        if not 1 <= self.order <= _MAX_ORDER:
            raise CavityFilterError(f"order must be in 1..{_MAX_ORDER}")
        if self.family not in _SUPPORTED:
            raise CavityFilterError(
                "cavity synthesis supports Butterworth and Chebyshev-I"
            )
        if self.family is ApproximationFamily.CHEBYSHEV_TYPE_I:
            if self.ripple_db is None or self.ripple_db <= 0.0:
                raise CavityFilterError("Chebyshev-I needs ripple_db > 0")
        if self.qu is not None and self.qu <= 0.0:
            raise CavityFilterError("qu must be > 0 when provided")
        if self.z0_ohm <= 0.0:
            raise CavityFilterError("z0_ohm must be > 0")


@dataclass(frozen=True, slots=True)
class CavityCoupling:
    """One inter-resonator coupling (``index`` is 1-based)."""

    index: int
    k: float
    m: float


@dataclass(frozen=True, slots=True)
class CavityFilterDesign:
    config: CavityFilterConfig
    sweep: SweepConfig
    network: SParameters
    g_values: tuple[float, ...]
    coupling_matrix: tuple[tuple[float, ...], ...]
    couplings: tuple[CavityCoupling, ...]
    qe_in: float
    qe_out: float
    center_il_db: float
    warnings: tuple[str, ...] = ()
    meta: dict[str, object] = field(default_factory=dict)

    def summary(self) -> str:
        family = (
            "Butterworth"
            if self.config.family is ApproximationFamily.BUTTERWORTH
            else "Chebyshev-I"
        )
        ripple = (
            f", {family}"
            if self.config.family is ApproximationFamily.BUTTERWORTH
            else f", {family} {self.config.ripple_db:g} dB"
        )
        fbw = self.config.bandwidth_hz / self.config.center_hz
        return (
            f"Cavity coupling-matrix BPF: {self.config.order} resonators, "
            f"{self.config.center_hz / 1e6:.4g} MHz, "
            f"BW {self.config.bandwidth_hz / 1e6:.4g} MHz, "
            f"FBW {100.0 * fbw:.3g} %{ripple}, "
            f"Qe {self.qe_in:.4g}/{self.qe_out:.4g}, "
            f"center IL {self.center_il_db:.3g} dB"
        )


def _g_values(config: CavityFilterConfig) -> tuple[float, ...]:
    if config.family is ApproximationFamily.BUTTERWORTH:
        return butterworth_g_values(config.order)
    assert config.ripple_db is not None
    return chebyshev_type_i_g_values(config.order, config.ripple_db)


def _couplings(
    g: tuple[float, ...], fbw: float
) -> tuple[tuple[CavityCoupling, ...], tuple[tuple[float, ...], ...]]:
    order = len(g) - 2
    rows = [[0.0 for _ in range(order)] for _ in range(order)]
    couplings: list[CavityCoupling] = []
    for index in range(1, order):
        m = 1.0 / math.sqrt(g[index] * g[index + 1])
        rows[index - 1][index] = m
        rows[index][index - 1] = m
        couplings.append(CavityCoupling(index=index, k=fbw * m, m=m))
    return tuple(couplings), tuple(tuple(row) for row in rows)


def _response(
    frequencies: NDArray[np.float64],
    config: CavityFilterConfig,
    couplings: tuple[CavityCoupling, ...],
    qe_in: float,
    qe_out: float,
) -> NDArray[np.complex128]:
    """Return S(f) with shape ``(points, 2, 2)``.

    ``qe_in``/``qe_out`` are the **scaled** external quality factors
    ``g0*g1`` and ``gN*gN+1`` used by the normalized coupling matrix. The
    user-facing external Q values are ``qe / FBW``.
    """
    order = config.order
    fbw = config.bandwidth_hz / config.center_hz
    matrix = np.zeros((order, order), dtype=np.float64)
    for coupling in couplings:
        index = coupling.index - 1
        matrix[index, index + 1] = coupling.m
        matrix[index + 1, index] = coupling.m

    response = np.empty((frequencies.size, 2, 2), dtype=np.complex128)
    identity = np.eye(order, dtype=np.complex128)
    # Port-2 reference phase that aligns the normalized coupling-matrix
    # response with the ladder/S-parameter convention used elsewhere.
    port_phase = -((-1j) ** (order - 1))
    for point, frequency in enumerate(frequencies):
        p = 1j * (frequency / config.center_hz - config.center_hz / frequency)
        a = p / fbw * identity - 1j * matrix
        a[0, 0] += 1.0 / qe_in
        a[-1, -1] += 1.0 / qe_out
        if config.qu is not None:
            a += (1.0 / (config.qu * fbw)) * identity
        try:
            inverse = np.linalg.inv(a)
        except np.linalg.LinAlgError as exc:
            raise CavityFilterError(
                f"coupling matrix is singular at {frequency:.6g} Hz"
            ) from exc
        s21 = (
            port_phase
            * -2.0
            / math.sqrt(qe_in * qe_out)
            * inverse[-1, 0]
        )
        s11 = 1.0 - 2.0 / qe_in * inverse[0, 0]
        s22 = (
            port_phase
            * port_phase
            * (1.0 - 2.0 / qe_out * inverse[-1, -1])
        )
        response[point, 0, 0] = s11
        response[point, 1, 0] = s21
        response[point, 0, 1] = s21
        response[point, 1, 1] = s22
    return response


def design_cavity_filter(
    config: CavityFilterConfig, sweep: SweepConfig
) -> CavityFilterDesign:
    """Synthesize an all-pole cavity-filter coupling matrix and response."""
    g = _g_values(config)
    order = config.order
    fbw = config.bandwidth_hz / config.center_hz
    couplings, matrix = _couplings(g, fbw)
    qe_in_scaled = g[0] * g[1]
    qe_out_scaled = g[order] * g[order + 1]
    qe_in = qe_in_scaled / fbw
    qe_out = qe_out_scaled / fbw

    frequencies = np.asarray(sweep.frequencies_hz(), dtype=np.float64)
    response = _response(
        frequencies, config, couplings, qe_in_scaled, qe_out_scaled
    )
    network = SParameters(
        frequency_hz=frequencies,
        s=response,
        z0_ohm=config.z0_ohm,
        source="cavity-coupling-matrix",
    )

    center = np.asarray([config.center_hz], dtype=np.float64)
    center_s21 = _response(
        center, config, couplings, qe_in_scaled, qe_out_scaled
    )[0, 1, 0]
    magnitude = abs(center_s21)
    center_il_db = (
        -20.0 * math.log10(magnitude) if magnitude > 1e-15 else float("inf")
    )
    if abs(center_il_db) < 1e-12:
        center_il_db = 0.0

    warnings: list[str] = [
        "Electrical coupling-matrix model only: no physical cavity dimensions, "
        "tuning screws, EM coupling or thermal drift. Verify the physical "
        "design with an EM solver or VNA.",
    ]
    if config.qu is None:
        warnings.append(
            "Ideal lossless resonators (Qu not specified); no resistive loss "
            "is added to the coupling matrix."
        )
    else:
        warnings.append(
            f"Uniform unloaded Q = {config.qu:g}; resonator loss is applied as "
            "a diagonal coupling-matrix term."
        )
    if fbw > 0.1:
        warnings.append(
            f"Fractional bandwidth {100.0 * fbw:.3g} % is above 10 %; the "
            "narrowband coupling-matrix model may lose accuracy."
        )
    if config.family is ApproximationFamily.CHEBYSHEV_TYPE_I and order % 2 == 0:
        warnings.append(
            "Even-order Chebyshev-I has unequal external Q at the two ports; "
            "the response matches the ideal transformer realization."
        )

    return CavityFilterDesign(
        config=config,
        sweep=sweep,
        network=network,
        g_values=g,
        coupling_matrix=matrix,
        couplings=couplings,
        qe_in=qe_in,
        qe_out=qe_out,
        center_il_db=center_il_db,
        warnings=tuple(warnings),
        meta={
            "fbw": fbw,
            "model": "all-pole coupling matrix",
            "loss_model": (
                "lossless" if config.qu is None else "uniform unloaded Q"
            ),
            "confidence": "electrical-only",
        },
    )


__all__ = [
    "CavityCoupling",
    "CavityFilterConfig",
    "CavityFilterDesign",
    "CavityFilterError",
    "design_cavity_filter",
]
