"""Derived RF metrics from S-parameters."""

from __future__ import annotations

import numpy as np
import pytest

from filterdesk.analysis.derived import (
    attach_group_delay,
    group_delay_s,
    insertion_loss_db,
    mag_db,
    phase_deg,
    phase_rad,
    return_loss_db,
    vswr,
)
from filterdesk.analysis.types import AnalysisResult


def _result() -> AnalysisResult:
    frequency = np.array([1e6, 2e6, 4e6], dtype=float)
    s11 = np.array([0.5 + 0j, 0.0 + 0j, 2.0 + 0j])
    s21 = np.array(
        [10.0 ** (-3.0 / 20.0), 1.0 + 0j, 10.0 ** (-40.0 / 20.0)]
    )
    s22 = np.array([0.25 + 0j, 0.5 + 0j, 0.75 + 0j])
    z = np.full(frequency.shape, 50.0 + 0j)
    return AnalysisResult(
        frequency_hz=frequency,
        s11=s11,
        s21=s21,
        s12=s21.copy(),
        s22=s22,
        zin_ohm=z,
        zout_ohm=z,
        z0_source_ohm=50.0,
        z0_load_ohm=50.0,
        backend="test",
    )


def test_mag_db_scales_and_floors_zero() -> None:
    values = np.array([1.0 + 0j, 0.1 + 0j, 0.0 + 0j])
    np.testing.assert_allclose(mag_db(values), [0.0, -20.0, -600.0])


def test_insertion_loss_is_negative_s21_db() -> None:
    np.testing.assert_allclose(
        insertion_loss_db(_result()), [3.0, 0.0, 40.0], atol=1e-12
    )


def test_return_loss_selects_port() -> None:
    port1 = return_loss_db(_result())
    port2 = return_loss_db(_result(), port=2)
    np.testing.assert_allclose(port1[0], -20.0 * np.log10(0.5), atol=1e-12)
    np.testing.assert_allclose(port1[1], 600.0, atol=1e-12)
    np.testing.assert_allclose(port2[0], -20.0 * np.log10(0.25), atol=1e-12)
    np.testing.assert_allclose(port2[2], -20.0 * np.log10(0.75), atol=1e-12)


def test_vswr_selects_port_and_clamps_high_gamma() -> None:
    port1 = vswr(_result())
    port2 = vswr(_result(), port=2)
    assert port1[0] == pytest.approx(3.0)
    assert port1[1] == pytest.approx(1.0)
    assert port1[2] == pytest.approx(1.999999999e9)
    assert port2[0] == pytest.approx(5.0 / 3.0)
    assert port2[2] == pytest.approx(7.0)


def test_phase_helpers_use_degrees_and_radians() -> None:
    values = np.array([1j, -1.0 + 0j, -1j])
    np.testing.assert_allclose(phase_deg(values), [90.0, 180.0, -90.0])
    np.testing.assert_allclose(
        phase_rad(values), [np.pi / 2.0, np.pi, -np.pi / 2.0]
    )


def test_group_delay_of_linear_phase_on_nonuniform_grid() -> None:
    frequency = np.array([1.0, 2.0, 4.0])
    delay = 0.1
    s21 = np.exp(-2j * np.pi * frequency * delay)
    np.testing.assert_allclose(
        group_delay_s(frequency, s21), [delay, delay, delay], atol=1e-12
    )


def test_attach_group_delay_matches_helper() -> None:
    result = _result()
    delay = 0.1
    result.s21 = np.exp(-2j * np.pi * result.frequency_hz * delay)
    np.testing.assert_allclose(
        attach_group_delay(result),
        group_delay_s(result.frequency_hz, result.s21),
    )
