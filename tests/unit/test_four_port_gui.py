"""4-port mixed-mode GUI asymmetry metrics."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from filterdesk.analysis.multiport import SParameters
from filterdesk.io.touchstone import write_sparameters


def _thru_pairs() -> np.ndarray:
    s = np.zeros((1, 4, 4), dtype=complex)
    s[0, 2, 0] = 1.0
    s[0, 3, 1] = 1.0
    s[0, 0, 2] = 1.0
    s[0, 1, 3] = 1.0
    return s


def test_four_port_dialog_shows_asymmetry_metrics(tmp_path: Path) -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.widgets import FourPortMixedModeDialog

    app = QApplication.instance() or QApplication([])
    path = tmp_path / "thru.s4p"
    write_sparameters(
        SParameters(frequency_hz=np.array([100e6]), s=_thru_pairs()),
        path,
    )
    dialog = FourPortMixedModeDialog()
    assert dialog.load_path(path)
    assert dialog._report is not None
    assert dialog._metrics is not None
    assert dialog._metrics_summary.text()
    assert dialog._asymmetry.rowCount() == 1
    assert dialog._asymmetry.item(0, 0).text()
    assert dialog._asymmetry.item(0, 1).text() == "0.000"
    dialog.close()
    assert app is not None
