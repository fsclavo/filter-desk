"""Cavity filter GUI dialog."""

from __future__ import annotations

from pathlib import Path

import pytest

from filterdesk.domain.units import parse_si
from filterdesk.io.touchstone import read_sparameters


def test_cavity_dialog_design_plot_and_export(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui import cavity_dialog as module

    app = QApplication.instance() or QApplication([])
    dialog = module.CavityDialog()
    assert dialog.design is not None
    assert dialog.design.config.order == 3
    assert dialog._table.rowCount() == 2
    assert dialog._export_button.isEnabled()
    assert dialog._physical_button.isEnabled()
    assert dialog._calibration_button.isEnabled()
    x_data, y_data = dialog._s21_curve.getData()
    assert x_data is not None and len(x_data) > 0
    assert y_data is not None and len(y_data) == len(x_data)

    dialog._center.setText("145M")
    dialog._bandwidth.setText("1M")
    dialog._sync_sweep()
    assert parse_si(dialog._f_start.text()) == pytest.approx(135e6)
    assert parse_si(dialog._f_stop.text()) == pytest.approx(155e6)

    dialog._order.setValue(5)
    dialog._run_design()
    assert dialog.design is not None
    assert dialog.design.config.order == 5
    assert dialog._table.rowCount() == 4

    dialog._family.setCurrentIndex(1)  # Butterworth
    assert dialog.design is not None
    assert dialog.design.config.family.value == "butterworth"
    assert not dialog._ripple.isEnabled()

    dialog._qu.setText("500")
    dialog._run_design()
    assert dialog.design is not None
    assert dialog.design.center_il_db > 0.0

    dialog._bandwidth.setText("500M")
    dialog._run_design()
    assert dialog.design is None
    assert not dialog._export_button.isEnabled()
    assert not dialog._physical_button.isEnabled()
    assert not dialog._calibration_button.isEnabled()
    x_data, _ = dialog._s21_curve.getData()
    assert x_data is None or len(x_data) == 0

    dialog._bandwidth.setText("1M")
    dialog._run_design()
    assert dialog.design is not None
    output = tmp_path / "cavity.s2p"
    monkeypatch.setattr(
        module.QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(output), ""),
    )
    dialog._export()
    assert output.is_file()
    assert read_sparameters(output).n_ports == 2
    dialog.close()
    assert app is not None
