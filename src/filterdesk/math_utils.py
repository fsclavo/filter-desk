"""Small shared numeric primitives.

The helpers make dB semantics explicit: ``amplitude_db`` is the signed
20·log10 magnitude, while ``attenuation_db`` is its positive attenuation
counterpart. Keeping the two names separate avoids accidental sign changes in
reports and metrics.
"""

from __future__ import annotations

import math
from typing import overload

import numpy as np
from numpy.typing import NDArray

C0 = 299_792_458.0


@overload
def amplitude_db(
    value: float | complex | np.generic, *, floor: float = 1e-15
) -> float: ...


@overload
def amplitude_db(
    value: NDArray[np.generic], *, floor: float = 1e-15
) -> NDArray[np.float64]: ...


def amplitude_db(
    value: float | complex | np.generic | NDArray[np.generic],
    *,
    floor: float = 1e-15,
) -> float | NDArray[np.float64]:
    """Return ``20*log10(|value|)``, clamped to ``floor``."""
    array = np.asarray(value)
    if array.ndim == 0:
        return 20.0 * math.log10(max(abs(complex(array)), floor))
    return np.asarray(
        20.0 * np.log10(np.maximum(np.abs(array), floor)),
        dtype=np.float64,
    )


@overload
def attenuation_db(
    value: float | complex | np.generic, *, floor: float = 1e-15
) -> float: ...


@overload
def attenuation_db(
    value: NDArray[np.generic], *, floor: float = 1e-15
) -> NDArray[np.float64]: ...


def attenuation_db(
    value: float | complex | np.generic | NDArray[np.generic],
    *,
    floor: float = 1e-15,
) -> float | NDArray[np.float64]:
    """Return positive attenuation ``-20*log10(|value|)``."""
    result = amplitude_db(value, floor=floor)
    return -result


@overload
def power_db(value: float | complex | np.generic, *, floor: float = 1e-30) -> float: ...


@overload
def power_db(
    value: NDArray[np.generic], *, floor: float = 1e-30
) -> NDArray[np.float64]: ...


def power_db(
    value: float | complex | np.generic | NDArray[np.generic],
    *,
    floor: float = 1e-30,
) -> float | NDArray[np.float64]:
    """Return ``10*log10(|value|)`` for power-like quantities."""
    array = np.asarray(value)
    if array.ndim == 0:
        return 10.0 * math.log10(max(abs(complex(array)), floor))
    return np.asarray(10.0 * np.log10(np.maximum(np.abs(array), floor)))


__all__ = ["C0", "amplitude_db", "attenuation_db", "power_db"]
