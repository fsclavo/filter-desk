"""Shared headless analysis pipeline and CLI parity."""

from __future__ import annotations

import json

import pytest

from filterdesk.__main__ import build_parser, main
from filterdesk.analysis.derived import (
    group_delay_s,
    insertion_loss_db,
    mag_db,
    return_loss_db,
    vswr,
)
from filterdesk.cli.options import _spec_from_cli, analysis_options_from_args
from filterdesk.domain.specs import filter_spec_to_mapping
from filterdesk.services.analysis_pipeline import (
    AnalysisOptions,
    run_analysis_pipeline,
)

ANALYZE_ARGS = [
    "analyze",
    "--family",
    "butterworth",
    "--response",
    "low_pass",
    "--order",
    "3",
    "--cutoff",
    "100M",
    "--points",
    "64",
    "--power",
    "10",
    "--harmonics",
    "--harmonics-f0",
    "100M",
    "--inductor-dcr",
    "0.1",
    "--capacitor-esr",
    "0.05",
    "--check",
    "--json",
]


def _bundle():
    args = build_parser().parse_args(ANALYZE_ARGS)
    spec = _spec_from_cli(args)
    options = analysis_options_from_args(args)
    return spec, options, run_analysis_pipeline(spec, options)


def test_pipeline_applies_options_and_derived_reports() -> None:
    _, options, bundle = _bundle()

    assert isinstance(options, AnalysisOptions)
    assert bundle.spec.order == 3
    assert bundle.analysis.frequency_hz.shape[0] == 64
    assert bundle.analysis.backend == "ladder_abcd"
    assert dict(bundle.nonideal) == {
        "inductor_dcr_ohm": 0.1,
        "capacitor_esr_ohm": 0.05,
    }
    assert bundle.stress is not None
    assert bundle.harmonics is not None
    assert bundle.compliance is not None


def test_cli_json_matches_shared_pipeline(capsys, monkeypatch) -> None:
    # Keep the test independent of terminal language settings.
    monkeypatch.setenv("LANG", "C")
    spec, _options, bundle = _bundle()

    assert main(ANALYZE_ARGS) == 0
    payload = json.loads(capsys.readouterr().out)

    assert payload["spec"] == filter_spec_to_mapping(spec)
    assert payload["backend"] == bundle.analysis.backend
    assert payload["n_points"] == bundle.analysis.frequency_hz.shape[0]
    assert payload["nonideal"] == dict(bundle.nonideal)
    assert payload["compliance"] == bundle.compliance.to_mapping()
    assert "stress" in payload
    assert "harmonics" in payload

    n = bundle.analysis.frequency_hz.shape[0]
    indices = sorted({0, n // 4, n // 2, 3 * n // 4, n - 1})
    s21 = mag_db(bundle.analysis.s21)
    s11 = mag_db(bundle.analysis.s11)
    gd = group_delay_s(bundle.analysis.frequency_hz, bundle.analysis.s21)
    vs = vswr(bundle.analysis)
    il = insertion_loss_db(bundle.analysis)
    rl = return_loss_db(bundle.analysis)
    for sample, index in zip(payload["samples"], indices, strict=True):
        assert sample["frequency_hz"] == pytest.approx(
            float(bundle.analysis.frequency_hz[index])
        )
        assert sample["s21_db"] == pytest.approx(float(s21[index]))
        assert sample["s11_db"] == pytest.approx(float(s11[index]))
        assert sample["vswr"] == pytest.approx(float(vs[index]))
        assert sample["group_delay_s"] == pytest.approx(float(gd[index]))
        assert sample["il_db"] == pytest.approx(float(il[index]))
        assert sample["rl_db"] == pytest.approx(float(rl[index]))


def test_pipeline_rejects_invalid_options() -> None:
    with pytest.raises(ValueError, match="points"):
        AnalysisOptions(points=0)
    with pytest.raises(ValueError, match="power_w"):
        AnalysisOptions(power_w=-1.0)
    with pytest.raises(ValueError, match="harmonics_f0_hz"):
        AnalysisOptions(harmonics_f0_hz=0.0)
