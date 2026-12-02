"""Limit-region evaluation and metric traces."""

from __future__ import annotations

from typing import cast

import numpy as np
import pytest

from filterdesk.analysis.derived import mag_db, vswr
from filterdesk.analysis.limits_eval import (
    evaluate_limit,
    evaluate_limits,
    metric_trace,
)
from filterdesk.analysis.types import AnalysisResult
from filterdesk.domain.overlays import LimitMetric, LimitRegion


def _result() -> AnalysisResult:
    frequency = np.array([1e6, 2e6, 3e6], dtype=float)
    s11 = np.array([0.1 + 0j, 0.5 + 0j, 0.9 + 0j])
    s21 = np.array([1.0 + 0j, 0.5 + 0j, 0.1 + 0j])
    s22 = np.array([0.2 + 0j, 0.4 + 0j, 0.6 + 0j])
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


def _limit(
    metric: LimitMetric = LimitMetric.S21_DB,
    *,
    y_min: float | None = None,
    y_max: float | None = None,
    enabled: bool = True,
    id: str = "L1",
) -> LimitRegion:
    return LimitRegion(
        id=id,
        metric=metric,
        f_low_hz=1e6,
        f_high_hz=3e6,
        y_min=y_min,
        y_max=y_max,
        enabled=enabled,
    )


def test_metric_trace_covers_every_limit_metric() -> None:
    result = _result()
    np.testing.assert_allclose(
        metric_trace(result, LimitMetric.S21_DB), mag_db(result.s21)
    )
    np.testing.assert_allclose(
        metric_trace(result, LimitMetric.S11_DB), mag_db(result.s11)
    )
    np.testing.assert_allclose(
        metric_trace(result, LimitMetric.VSWR), vswr(result)
    )
    np.testing.assert_allclose(
        metric_trace(result, LimitMetric.S11_MAG), np.abs(result.s11)
    )
    np.testing.assert_allclose(
        metric_trace(result, LimitMetric.S22_MAG), np.abs(result.s22)
    )


def test_metric_trace_rejects_unknown_metric() -> None:
    with pytest.raises(ValueError, match="unknown metric"):
        metric_trace(_result(), cast(LimitMetric, "not-a-metric"))


def test_evaluate_limit_disabled_or_without_samples_is_none() -> None:
    result = _result()
    assert evaluate_limit(result, _limit(y_max=0.0, enabled=False)) is None

    outside = LimitRegion(
        id="L2",
        metric=LimitMetric.S21_DB,
        f_low_hz=10e6,
        f_high_hz=20e6,
        y_max=0.0,
    )
    assert evaluate_limit(result, outside) is None


def test_evaluate_limit_y_max_and_y_min() -> None:
    result = _result()
    # S21 dB is 0, -6.02, -20 dB over the band.
    assert evaluate_limit(result, _limit(y_max=1.0)) is True
    assert evaluate_limit(result, _limit(y_max=-1.0)) is False
    assert evaluate_limit(result, _limit(y_min=-30.0)) is True
    assert evaluate_limit(result, _limit(y_min=-10.0)) is False
    assert evaluate_limit(result, _limit(y_min=-10.0, y_max=-1.0)) is False
    assert evaluate_limit(result, _limit(y_min=-30.0, y_max=-1.0)) is False

    minimum = float(mag_db(result.s21).min())
    assert evaluate_limit(result, _limit(y_min=minimum)) is True


def test_evaluate_limit_includes_band_endpoints() -> None:
    result = _result()
    # LimitRegion requires f_high > f_low; this band contains only the first
    # sample, including both edges of the selected range.
    first_sample = LimitRegion(
        id="L1",
        metric=LimitMetric.S11_MAG,
        f_low_hz=1e6,
        f_high_hz=1.5e6,
        y_max=0.1,
    )
    assert evaluate_limit(result, first_sample) is True


def test_evaluate_limits_returns_per_id_results() -> None:
    result = _result()
    limits = [
        _limit(y_max=-1.0, id="L1"),
        _limit(y_max=1.0, id="L2"),
        _limit(y_max=0.0, enabled=False, id="L3"),
    ]
    assert evaluate_limits(result, limits) == {
        "L1": False,
        "L2": True,
        "L3": None,
    }
