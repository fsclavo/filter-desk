"""Cavity coupling calibration GUI dialog."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.services.cavity import CavityFilterConfig, design_cavity_filter

_CSV = """\
dimension_mm,quantity,value
1.0,k,0.004
2.0,k,0.006
3.0,k,0.008
4.0,qe_in,250
6.0,qe_in,150
4.0,qe_out,250
6.0,qe_out,150
"""


def _filter_design():
    return design_cavity_filter(
        CavityFilterConfig(
            center_hz=145e6,
            bandwidth_hz=1e6,
            order=3,
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            ripple_db=0.1,
        ),
        SweepConfig(135e6, 155e6, 401, SweepSpacing.LINEAR),
    )


def test_calibration_dialog_load_plot_and_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui import cavity_calibration_dialog as module

    app = QApplication.instance() or QApplication([])
    dialog = module.CavityCalibrationDialog(_filter_design())
    assert dialog.calibration is None
    assert dialog._table.rowCount() == 0
    assert not dialog._export_button.isEnabled()

    csv_path = tmp_path / "calibration.csv"
    csv_path.write_text(_CSV, encoding="utf-8")
    monkeypatch.setattr(
        module.QFileDialog,
        "getOpenFileName",
        lambda *args, **kwargs: (str(csv_path), ""),
    )
    dialog._load_csv()
    assert dialog.calibration is not None
    assert dialog._table.rowCount() == 4
    assert dialog._export_button.isEnabled()
    for curve in dialog._curves.values():
        x_data, y_data = curve.getData()
        assert x_data is not None and len(x_data) >= 2
        assert y_data is not None and len(y_data) == len(x_data)

    output = tmp_path / "calibration.json"
    monkeypatch.setattr(
        module.QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(output), ""),
    )
    dialog._export()
    assert output.is_file()
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["kind"] == "cavity-calibration"
    assert len(payload["targets"]) == 4
    dialog.close()
    assert app is not None


def test_calibration_dialog_invalid_csv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui import cavity_calibration_dialog as module

    app = QApplication.instance() or QApplication([])
    dialog = module.CavityCalibrationDialog(_filter_design())
    bad = tmp_path / "bad.csv"
    bad.write_text("dimension_mm,quantity,value\n1,k,0.1\n", encoding="utf-8")
    monkeypatch.setattr(
        module.QFileDialog,
        "getOpenFileName",
        lambda *args, **kwargs: (str(bad), ""),
    )
    dialog._load_csv()
    assert dialog.calibration is None
    assert not dialog._export_button.isEnabled()
    assert dialog._status.text()
    dialog.close()
    assert app is not None
