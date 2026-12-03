"""Cavity physical-dimensions GUI dialog."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.services.cavity import CavityFilterConfig, design_cavity_filter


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


def test_physical_dialog_geometry_apply_and_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui import cavity_dialog
    from filterdesk.gui import cavity_physical_dialog as module

    app = QApplication.instance() or QApplication([])
    dialog = module.CavityPhysicalDialog(_filter_design())
    assert dialog.design is not None
    assert dialog._geometry.rowCount() == 14
    assert dialog._couplings.rowCount() == 2
    assert dialog._use_button.isEnabled()
    assert dialog._export_button.isEnabled()

    dialog._length.setText("400")
    dialog._run()
    assert dialog.design is not None
    assert dialog.design.tuning_gap_mm == pytest.approx(0.40325, abs=0.001)

    dialog._length.setText("")
    dialog._gap.setText("1")
    dialog._run()
    assert dialog.design is not None
    assert dialog.design.length_mm == pytest.approx(468.0, abs=0.1)

    emitted: list[float] = []
    dialog.estimated_qu_selected.connect(emitted.append)
    dialog._use_button.click()
    assert emitted and emitted[0] == pytest.approx(dialog.design.unloaded_q)

    output = tmp_path / "physical.json"
    monkeypatch.setattr(
        module.QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(output), ""),
    )
    dialog._export()
    assert output.is_file()
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["kind"] == "coaxial-cavity"
    assert payload["wave"] == "quarter"
    dialog.close()

    main = cavity_dialog.CavityDialog()
    main._apply_estimated_qu(1234.5)
    assert main.design is not None
    assert main.design.config.qu == pytest.approx(1234.5)
    main.close()
    assert app is not None


def test_physical_dialog_rejects_length_and_gap() -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui import cavity_physical_dialog as module

    app = QApplication.instance() or QApplication([])
    dialog = module.CavityPhysicalDialog(_filter_design())
    dialog._length.setText("400")
    dialog._gap.setText("1")
    dialog._run()
    assert dialog.design is None
    assert not dialog._export_button.isEnabled()
    assert "error" not in dialog._status.text().lower()
    assert dialog._status.text()

    dialog._wave.setCurrentIndex(1)  # half-wave ignores length/gap fields
    dialog._run()
    assert dialog.design is not None
    assert dialog.design.config.wave.value == "half"
    assert dialog.design.tuning_gap_mm is None
    dialog.close()
    assert app is not None
