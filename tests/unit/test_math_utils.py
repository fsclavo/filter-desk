"""Shared dB and physical-constant helpers."""

from __future__ import annotations

import numpy as np
import pytest

from filterdesk.math_utils import C0, amplitude_db, attenuation_db, power_db


def test_amplitude_and_attenuation_have_explicit_signs() -> None:
    assert amplitude_db(0.1) == pytest.approx(-20.0)
    assert attenuation_db(0.1) == pytest.approx(20.0)
    assert amplitude_db(0.0) == pytest.approx(-300.0)  # floor 1e-15
    assert attenuation_db(0.0) == pytest.approx(300.0)


def test_array_helpers_preserve_shape() -> None:
    values = np.asarray([1.0, 0.1, 0.01])
    amplitude = amplitude_db(values)
    attenuation = attenuation_db(values)
    assert amplitude.shape == values.shape
    assert np.allclose(amplitude, [0.0, -20.0, -40.0])
    assert np.allclose(attenuation, -amplitude)
    assert power_db(100.0) == pytest.approx(20.0)


def test_c0_is_the_shared_vacuum_constant() -> None:
    assert C0 == pytest.approx(299_792_458.0)
