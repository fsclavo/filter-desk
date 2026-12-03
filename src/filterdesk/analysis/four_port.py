"""Mixed-mode analysis of a general 4-port single-ended S-matrix.

Ports are grouped as two differential pairs: (1, 2) and (3, 4). The transform
produces the canonical mixed-mode order ``d1, d2, c1, c2`` and exposes the
differential, common-mode and cross-mode blocks. It is a pure S-parameter
transform; it does not create an electromagnetic device model.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray


class FourPortError(ValueError):
    """Raised for invalid 4-port S-parameter data or reference impedances."""


@dataclass(frozen=True, slots=True)
class FourPortMixedMode:
    """Mixed-mode S data for a 4-port network.

    ``sdd``/``scc`` are 2x2 differential/common blocks in mixed-port order
    ``[d1, d2]`` and ``[c1, c2]``. ``sdc`` is differential output vs common
    input; ``scd`` is common output vs differential input.
    """

    frequency_hz: NDArray[np.float64]
    s_mm: NDArray[np.complex128]
    sdd: NDArray[np.complex128]
    sdc: NDArray[np.complex128]
    scd: NDArray[np.complex128]
    scc: NDArray[np.complex128]
    z0_single_ended_ohm: float
    z0_diff_ohm: float
    z0_common_ohm: float
    model: str = "4-port mixed-mode S transform"


def mixed_mode_4port(
    s: NDArray[np.complexfloating],
    frequency_hz: NDArray[np.floating] | list[float],
    *,
    z0_ohm: float = 50.0,
) -> FourPortMixedMode:
    """Transform 4-port single-ended S data to the mixed-mode basis."""
    freq = np.asarray(frequency_hz, dtype=float)
    matrix = np.asarray(s, dtype=np.complex128)
    if freq.ndim != 1 or freq.size == 0 or np.any(freq <= 0.0):
        raise FourPortError("frequency_hz must be a non-empty positive 1-D array")
    if matrix.shape != (freq.size, 4, 4):
        raise FourPortError("s must have shape (n_points, 4, 4)")
    if not math.isfinite(z0_ohm) or z0_ohm <= 0.0:
        raise FourPortError("z0_ohm must be finite and > 0")

    root = 1.0 / math.sqrt(2.0)
    transform = np.array(
        [
            [root, -root, 0.0, 0.0],
            [0.0, 0.0, root, -root],
            [root, root, 0.0, 0.0],
            [0.0, 0.0, root, root],
        ],
        dtype=np.float64,
    )
    s_mm = np.einsum(
        "ij,njk,lk->nil", transform, matrix, transform, optimize=True
    )
    return FourPortMixedMode(
        frequency_hz=freq,
        s_mm=s_mm,
        sdd=s_mm[:, :2, :2],
        sdc=s_mm[:, :2, 2:],
        scd=s_mm[:, 2:, :2],
        scc=s_mm[:, 2:, 2:],
        z0_single_ended_ohm=float(z0_ohm),
        z0_diff_ohm=2.0 * float(z0_ohm),
        z0_common_ohm=0.5 * float(z0_ohm),
    )



@dataclass(frozen=True, slots=True)
class FourPortMetrics:
    """Asymmetry and mode-conversion metrics for a differential 4-port."""

    frequency_hz: NDArray[np.float64]
    differential_il_db: NDArray[np.float64]
    differential_rl_db: NDArray[np.float64]
    common_mode_il_db: NDArray[np.float64]
    cmrr_db: NDArray[np.float64]
    differential_to_common_db: NDArray[np.float64]
    common_to_differential_db: NDArray[np.float64]
    amplitude_imbalance_db: NDArray[np.float64]
    phase_imbalance_deg: NDArray[np.float64]
    output_phase_diff_deg: NDArray[np.float64]
    model: str = "4-port differential asymmetry metrics"

    def worst_case(self) -> dict[str, float]:
        """Return the worst metric and its frequency."""
        if self.frequency_hz.size == 0:  # pragma: no cover - validated upstream
            raise FourPortError("metrics have no frequency points")

        def _pick(values: NDArray[np.float64], *, maximum: bool) -> tuple[float, float]:
            index = int(np.argmax(values) if maximum else np.argmin(values))
            return float(values[index]), float(self.frequency_hz[index])

        cmrr, cmrr_hz = _pick(self.cmrr_db, maximum=False)
        amp_abs = np.abs(self.amplitude_imbalance_db)
        amp, amp_hz = _pick(amp_abs, maximum=True)
        phase_abs = np.abs(self.phase_imbalance_deg)
        phase, phase_hz = _pick(phase_abs, maximum=True)
        il, il_hz = _pick(self.differential_il_db, maximum=True)
        return {
            "worst_cmrr_db": cmrr,
            "worst_cmrr_hz": cmrr_hz,
            "worst_amplitude_imbalance_db": amp,
            "worst_amplitude_imbalance_hz": amp_hz,
            "worst_phase_imbalance_deg": phase,
            "worst_phase_imbalance_hz": phase_hz,
            "max_differential_il_db": il,
            "max_differential_il_hz": il_hz,
        }

    def summary(self) -> str:
        worst = self.worst_case()
        return (
            f"worst CMRR {worst['worst_cmrr_db']:.1f} dB at "
            f"{worst['worst_cmrr_hz'] / 1e6:.4g} MHz; "
            f"worst amplitude imbalance "
            f"{worst['worst_amplitude_imbalance_db']:.2f} dB at "
            f"{worst['worst_amplitude_imbalance_hz'] / 1e6:.4g} MHz; "
            f"worst phase imbalance "
            f"{worst['worst_phase_imbalance_deg']:.1f}° at "
            f"{worst['worst_phase_imbalance_hz'] / 1e6:.4g} MHz; "
            f"max differential IL "
            f"{worst['max_differential_il_db']:.2f} dB at "
            f"{worst['max_differential_il_hz'] / 1e6:.4g} MHz"
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "frequency_hz": self.frequency_hz.tolist(),
            "differential_il_db": self.differential_il_db.tolist(),
            "differential_rl_db": self.differential_rl_db.tolist(),
            "common_mode_il_db": self.common_mode_il_db.tolist(),
            "cmrr_db": self.cmrr_db.tolist(),
            "differential_to_common_db": self.differential_to_common_db.tolist(),
            "common_to_differential_db": self.common_to_differential_db.tolist(),
            "amplitude_imbalance_db": self.amplitude_imbalance_db.tolist(),
            "phase_imbalance_deg": self.phase_imbalance_deg.tolist(),
            "output_phase_diff_deg": self.output_phase_diff_deg.tolist(),
            "worst": self.worst_case(),
        }


def four_port_metrics(
    s: NDArray[np.complexfloating],
    frequency_hz: NDArray[np.floating] | list[float],
    *,
    z0_ohm: float = 50.0,
) -> FourPortMetrics:
    """Quantify differential balance, CMRR and mode conversion of a 4-port."""
    mixed = mixed_mode_4port(s, frequency_hz, z0_ohm=z0_ohm)
    matrix = np.asarray(s, dtype=np.complex128)
    root = 1.0 / math.sqrt(2.0)
    # Output waves for a differential input at pair (1, 2).
    b3 = (matrix[:, 2, 0] - matrix[:, 2, 1]) * root
    b4 = (matrix[:, 3, 0] - matrix[:, 3, 1]) * root
    with np.errstate(divide="ignore", invalid="ignore"):
        amplitude = 20.0 * np.log10(
            np.maximum(np.abs(b3), 1e-15) / np.maximum(np.abs(b4), 1e-15)
        )
        phase_diff = np.degrees(np.angle(b3) - np.angle(b4))
    phase_diff = (phase_diff + 180.0) % 360.0 - 180.0
    phase_imbalance = (phase_diff - 180.0 + 180.0) % 360.0 - 180.0
    def db(value: NDArray[np.complexfloating] | complex) -> NDArray[np.float64]:
        return np.asarray(
            20.0 * np.log10(np.maximum(np.abs(value), 1e-15)), dtype=float
        )

    sdd21 = mixed.sdd[:, 1, 0]
    sdd11 = mixed.sdd[:, 0, 0]
    scd21 = mixed.scd[:, 1, 0]
    sdc21 = mixed.sdc[:, 1, 0]
    scc21 = mixed.scc[:, 1, 0]
    return FourPortMetrics(
        frequency_hz=mixed.frequency_hz,
        differential_il_db=-db(sdd21),
        differential_rl_db=-db(sdd11),
        common_mode_il_db=-db(scc21),
        cmrr_db=db(sdd21) - db(scd21),
        differential_to_common_db=db(scd21),
        common_to_differential_db=db(sdc21),
        amplitude_imbalance_db=np.asarray(amplitude, dtype=float),
        phase_imbalance_deg=np.asarray(phase_imbalance, dtype=float),
        output_phase_diff_deg=np.asarray(phase_diff, dtype=float),
    )


__all__ = [
    "FourPortError",
    "FourPortMetrics",
    "FourPortMixedMode",
    "four_port_metrics",
    "mixed_mode_4port",
]
