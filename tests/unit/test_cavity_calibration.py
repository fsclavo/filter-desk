"""Cavity coupling calibration tables and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from filterdesk.__main__ import main
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.services.cavity import CavityFilterConfig, design_cavity_filter
from filterdesk.services.cavity_calibration import (
    CalibrationCurve,
    CalibrationError,
    CalibrationPoint,
    CalibrationRequest,
    calibrate,
    read_calibration_csv,
    requests_for_design,
    requests_from_mapping,
)


def _csv(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "calibration.csv"
    path.write_text(text, encoding="utf-8")
    return path


def _targets(tmp_path: Path) -> Path:
    path = tmp_path / "targets.json"
    path.write_text(
        json.dumps(
            {
                "couplings": [
                    {"index": 1, "k": 0.006339104294053952},
                    {"index": 2, "k": 0.006339104294053952},
                ],
                "qe_in": 149.57617708387627,
                "qe_out": 149.57617708387627,
            }
        ),
        encoding="utf-8",
    )
    return path


_CAL = """\
# Synthetic example only.
dimension_mm,quantity,value
1.0,k,0.004
2.0,k,0.005
3.0,k,0.008
4.0,qe_in,250
6.0,qe_in,150
8.0,qe_in,110
4.0,qe_out,250
6.0,qe_out,150
8.0,qe_out,110
"""


def test_csv_parsing_comments_and_curve_direction(tmp_path: Path) -> None:
    curves = read_calibration_csv(_csv(tmp_path, _CAL))
    assert [curve.quantity for curve in curves] == ["k", "qe_in", "qe_out"]
    k = next(curve for curve in curves if curve.quantity == "k")
    assert k.increasing
    assert k.points[0] == CalibrationPoint(1.0, 0.004)
    qe = next(curve for curve in curves if curve.quantity == "qe_in")
    assert not qe.increasing


def test_duplicate_dimensions_use_median(tmp_path: Path) -> None:
    path = _csv(
        tmp_path,
        "dimension_mm,quantity,value\n"
        "1.0,k,0.004\n"
        "1.0,k,0.006\n"
        "2.0,k,0.008\n",
    )
    curve = read_calibration_csv(path)[0]
    assert curve.points[0].value == pytest.approx(0.005)


def test_inversion_value_at_and_extrapolation() -> None:
    curve = CalibrationCurve(
        quantity="k",
        points=(
            CalibrationPoint(1.0, 0.004),
            CalibrationPoint(2.0, 0.006),
            CalibrationPoint(3.0, 0.008),
        ),
        increasing=True,
    )
    assert curve.value_at(1.5) == pytest.approx(0.005)
    inside = curve.invert(0.007)
    assert inside.dimension_mm == pytest.approx(2.5)
    assert not inside.extrapolated

    low = curve.invert(0.002)
    assert low.dimension_mm is None
    assert low.extrapolated
    assert low.note is not None

    high = curve.invert(0.009)
    assert high.dimension_mm == pytest.approx(3.5)
    assert high.extrapolated

    decreasing = CalibrationCurve(
        quantity="qe_in",
        points=(
            CalibrationPoint(4.0, 250.0),
            CalibrationPoint(6.0, 150.0),
            CalibrationPoint(8.0, 110.0),
        ),
        increasing=False,
    )
    result = decreasing.invert(200.0)
    assert result.dimension_mm == pytest.approx(5.0)
    assert not result.extrapolated
    outside = decreasing.invert(300.0)
    assert outside.extrapolated
    assert outside.dimension_mm == pytest.approx(3.0)


def test_invalid_calibration_tables(tmp_path: Path) -> None:
    with pytest.raises(CalibrationError):
        read_calibration_csv(_csv(tmp_path, ""))
    with pytest.raises(CalibrationError):
        read_calibration_csv(_csv(tmp_path, "dimension_mm,value\n1,0.1\n"))
    with pytest.raises(CalibrationError):
        read_calibration_csv(
            _csv(
                tmp_path,
                "dimension_mm,quantity,value\n1,k,0.1\n2,bogus,0.2\n",
            )
        )
    with pytest.raises(CalibrationError):
        read_calibration_csv(
            _csv(tmp_path, "dimension_mm,quantity,value\n1,k,0.1\n")
        )
    with pytest.raises(CalibrationError):
        read_calibration_csv(
            _csv(
                tmp_path,
                "dimension_mm,quantity,value\n1,k,0.1\n2,k,0.2\n3,k,0.15\n",
            )
        )
    with pytest.raises(CalibrationError):
        read_calibration_csv(
            _csv(
                tmp_path,
                "dimension_mm,quantity,value\n0,k,0.1\n1,k,0.2\n",
            )
        )
    with pytest.raises(CalibrationError):
        read_calibration_csv(
            _csv(
                tmp_path,
                "dimension_mm,quantity,value\n1,k,0.1\n2,k,\n",
            )
        )


def test_requests_from_cavity_and_physical_mappings() -> None:
    requests = requests_from_mapping(
        {
            "couplings": [
                {"index": 1, "k": 0.004},
                {"index": 2, "k": 0.006},
            ],
            "qe_in": 200.0,
            "qe_out": 180.0,
        }
    )
    assert [request.label for request in requests] == [
        "k12",
        "k23",
        "Qe in",
        "Qe out",
    ]
    physical = requests_from_mapping(
        {
            "coupling_targets": [{"index": 1, "k": 0.005}],
            "qe_in": 190.0,
            "qe_out": 170.0,
        }
    )
    assert [request.quantity for request in physical] == [
        "k",
        "qe_in",
        "qe_out",
    ]
    with pytest.raises(CalibrationError):
        requests_from_mapping({"couplings": []})


def test_requests_for_design() -> None:
    design = design_cavity_filter(
        CavityFilterConfig(
            center_hz=145e6,
            bandwidth_hz=1e6,
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(135e6, 155e6, 101, SweepSpacing.LINEAR),
    )
    requests = requests_for_design(design)
    assert [request.quantity for request in requests] == [
        "k",
        "k",
        "qe_in",
        "qe_out",
    ]
    assert requests[0].target == pytest.approx(design.couplings[0].k)
    assert requests[2].target == pytest.approx(design.qe_in)


def test_calibrate_missing_curve_and_warnings(tmp_path: Path) -> None:
    curves = read_calibration_csv(_csv(tmp_path, _CAL))
    result = calibrate(
        curves,
        (
            CalibrationRequest("k", "k12", 0.006),
            CalibrationRequest("qe_out", "Qe out", 300.0),
        ),
    )
    assert result.targets[0].dimension_mm == pytest.approx(2.3333333)
    assert result.targets[1].extrapolated
    assert any("Qe out" in warning for warning in result.warnings)
    missing = calibrate(
        curves,
        (CalibrationRequest("qe_in", "Qe in", 150.0),),
    )
    assert missing.targets[0].dimension_mm == pytest.approx(6.0)
    absent = calibrate(
        (),
        (CalibrationRequest("qe_in", "Qe in", 150.0),),
    )
    assert absent.targets[0].dimension_mm is None
    assert absent.warnings


def test_cli_cavity_calibrate_json_text_and_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    csv_path = _csv(tmp_path, _CAL)
    target_path = _targets(tmp_path)
    code = main(
        [
            "cavity-calibrate",
            "--csv",
            str(csv_path),
            "--target",
            str(target_path),
            "--json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["kind"] == "cavity-calibration"
    assert len(payload["curves"]) == 3
    assert payload["targets"][0]["label"] == "k12"
    assert payload["targets"][0]["dimension_mm"] == pytest.approx(
        2.4463681, abs=1e-5
    )
    assert payload["targets"][2]["dimension_mm"] == pytest.approx(
        6.02119, abs=1e-5
    )

    code = main(
        [
            "cavity-calibrate",
            "--csv",
            str(csv_path),
            "--target",
            str(target_path),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0
    assert "Cavity calibration" in captured.out
    assert "k12" in captured.out
    assert "mm" in captured.out

    partial = _csv(
        tmp_path,
        "dimension_mm,quantity,value\n"
        "1,k,0.004\n2,k,0.006\n",
    )
    code = main(
        [
            "cavity-calibrate",
            "--csv",
            str(partial),
            "--target",
            str(target_path),
        ]
    )
    assert code == 2
    assert "no calibration curve" in capsys.readouterr().err
