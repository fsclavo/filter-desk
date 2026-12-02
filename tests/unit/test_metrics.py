"""Band metrics helpers."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pytest

from filterdesk.analysis.derived import group_delay_s
from filterdesk.analysis.metrics import (
    BandMetricsError,
    band_edges,
    band_metrics,
    default_bands,
)
from filterdesk.analysis.types import AnalysisResult
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.specs import FilterSpec


def _result() -> AnalysisResult:
    freq = np.array([1e6, 2e6, 3e6, 10e6, 11e6], dtype=float)
    s21_db = np.array([0.0, -0.5, -1.0, -40.0, -35.0])
    s11_db = np.array([-20.0, -10.0, -15.0, -10.0, -5.0])
    s21 = 10.0 ** (s21_db / 20.0) + 0j
    s11 = 10.0 ** (s11_db / 20.0) + 0j
    z = np.full(freq.shape, 50.0 + 0j)
    return AnalysisResult(
        frequency_hz=freq,
        s11=s11,
        s21=s21,
        s12=s21.copy(),
        s22=s11.copy(),
        zin_ohm=z,
        zout_ohm=z,
        z0_source_ohm=50.0,
        z0_load_ohm=50.0,
        backend="test",
    )


def test_band_metrics_passband_and_stopband() -> None:
    metrics = band_metrics(
        _result(), passband=(1e6, 3e6), stopband=(10e6, 11e6)
    )
    assert metrics.passband_ripple_db == pytest.approx(1.0)
    assert metrics.min_return_loss_db == pytest.approx(10.0)
    assert metrics.stopband_attenuation_db == pytest.approx(35.0)
    assert metrics.group_delay_ripple_s == pytest.approx(0.0)


def test_band_metrics_without_bands() -> None:
    metrics = band_metrics(_result())
    assert metrics.passband_ripple_db is None
    assert metrics.stopband_attenuation_db is None
    assert metrics.min_return_loss_db is None
    assert metrics.group_delay_ripple_s is None


def test_band_metrics_invalid_band() -> None:
    with pytest.raises(BandMetricsError):
        band_metrics(_result(), passband=(3e6, 1e6))
    with pytest.raises(BandMetricsError) as exc:
        band_metrics(_result(), stopband=(0.0, 1e6))
    assert str(exc.value) == "bands need 0 < low < high (Hz)"
    with pytest.raises(BandMetricsError):
        band_metrics(_result(), passband=(1e6, 1e6))

    # A tiny positive lower edge is valid even if it contains no samples.
    metrics = band_metrics(_result(), passband=(0.5, 1.5))
    assert metrics.passband_ripple_db is None


def test_band_metrics_without_samples_returns_none() -> None:
    metrics = band_metrics(
        _result(), passband=(100e6, 200e6), stopband=(300e6, 400e6)
    )
    assert metrics.passband_ripple_db is None
    assert metrics.min_return_loss_db is None
    assert metrics.group_delay_ripple_s is None
    assert metrics.stopband_attenuation_db is None


def test_band_metrics_bands_are_independent() -> None:
    passband_only = band_metrics(_result(), passband=(1e6, 3e6))
    assert passband_only.stopband_attenuation_db is None

    stopband_only = band_metrics(_result(), stopband=(10e6, 11e6))
    assert stopband_only.passband_ripple_db is None
    assert stopband_only.min_return_loss_db is None
    assert stopband_only.group_delay_ripple_s is None


def test_band_metrics_group_delay_ripple() -> None:
    result = _result()
    frequency = result.frequency_hz
    phase = -2.0 * np.pi * (1e-8 * frequency + 1e-16 * frequency**2)
    result.s21 = np.exp(1j * phase)
    result.s12 = result.s21.copy()
    metrics = band_metrics(result, passband=(1e6, 11e6))
    delay = group_delay_s(frequency, result.s21)
    expected = float(delay.max() - delay.min())
    assert expected > 1e-12
    assert metrics.group_delay_ripple_s == pytest.approx(expected)


def _spec(
    response: FilterResponse,
    *,
    cutoff_hz: float = 100e6,
    f_center_hz: float = 100e6,
    bandwidth_hz: float = 20e6,
) -> FilterSpec:
    return FilterSpec(
        family=ApproximationFamily.CHEBYSHEV_TYPE_I,
        response=response,
        order=3,
        cutoff_hz=cutoff_hz,
        f_center_hz=(
            f_center_hz
            if response in (FilterResponse.BAND_PASS, FilterResponse.BAND_STOP)
            else None
        ),
        bandwidth_hz=(
            bandwidth_hz
            if response in (FilterResponse.BAND_PASS, FilterResponse.BAND_STOP)
            else None
        ),
        cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
        passband_ripple_db=0.1,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
    )


@pytest.mark.parametrize(
    "response", [FilterResponse.LOW_PASS, FilterResponse.HIGH_PASS]
)
def test_band_edges_low_and_high_pass(response: FilterResponse) -> None:
    spec = _spec(response, cutoff_hz=140e6)
    assert band_edges(spec) == (140e6, 140e6)


def test_band_edges_requires_center_and_bandwidth() -> None:
    spec = replace(_spec(FilterResponse.BAND_PASS), bandwidth_hz=None)
    with pytest.raises(AssertionError):
        band_edges(spec)


@pytest.mark.parametrize(
    "response", [FilterResponse.BAND_PASS, FilterResponse.BAND_STOP]
)
def test_band_edges_band_responses(response: FilterResponse) -> None:
    f0 = 100e6
    bw = 20e6
    spec = _spec(response, f_center_hz=f0, bandwidth_hz=bw)
    high = 0.5 * (bw + math.sqrt(bw * bw + 4.0 * f0 * f0))
    low = f0 * f0 / high
    assert band_edges(spec) == pytest.approx((low, high))


def test_default_bands_band_pass_and_band_stop() -> None:
    bp = _spec(FilterResponse.BAND_PASS)
    bp_low, bp_high = band_edges(bp)
    assert default_bands(bp) == (
        (bp_low, bp_high),
        (bp_high * 2.0, bp_high * 5.0),
    )

    bs = _spec(FilterResponse.BAND_STOP)
    bs_low, bs_high = band_edges(bs)
    assert default_bands(bs) == (
        (bs_low / 5.0, bs_low / 2.0),
        (bs_low, bs_high),
    )
