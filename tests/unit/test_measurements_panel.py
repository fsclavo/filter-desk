"""Measurements dock control wiring."""

from __future__ import annotations

import os

import pytest

from filterdesk.services.measurements import MeasurementRecord

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")


def _record(name: str) -> MeasurementRecord:
    return MeasurementRecord.from_arrays(
        name=name,
        frequency_hz=(100e6, 110e6),
        s11=(0.1 + 0j, 0.2 + 0j),
        s21=(0.9 + 0j, 0.8 + 0j),
        s12=(0.9 + 0j, 0.8 + 0j),
        s22=(0.1 + 0j, 0.2 + 0j),
    )


def test_measurement_actions_follow_selection() -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.panels.measurements_panel import MeasurementsPanel

    app = QApplication.instance() or QApplication([])
    panel = MeasurementsPanel()
    panel.set_records(
        [_record("one.s2p"), _record("two.s2p")],
        active=1,
    )
    events: list[tuple[str, int]] = []
    panel.use_requested.connect(lambda i: events.append(("use", i)))
    panel.details_requested.connect(lambda i: events.append(("details", i)))
    panel.export_requested.connect(lambda i: events.append(("export", i)))
    panel.tune_requested.connect(lambda i: events.append(("tune", i)))
    panel.delete_requested.connect(lambda i: events.append(("delete", i)))

    panel._use_selected()
    panel._details_selected()
    panel._export_selected()
    panel._tune_selected()
    panel._delete_selected()
    assert events == [
        ("use", 1),
        ("details", 1),
        ("export", 1),
        ("tune", 1),
        ("delete", 1),
    ]

    panel._table.clearSelection()
    panel._use_selected()
    panel._details_selected()
    panel._export_selected()
    panel._tune_selected()
    panel._delete_selected()
    assert len(events) == 5
    panel.close()
    assert app is not None


def test_measurement_import_and_clear_buttons_emit() -> None:
    from PySide6.QtWidgets import QApplication, QPushButton

    from filterdesk.gui.i18n import tr
    from filterdesk.gui.panels.measurements_panel import MeasurementsPanel

    app = QApplication.instance() or QApplication([])
    panel = MeasurementsPanel()
    events: list[str] = []
    panel.import_requested.connect(lambda: events.append("import"))
    panel.clear_requested.connect(lambda: events.append("clear"))
    buttons = {
        button.text(): button for button in panel.findChildren(QPushButton)
    }
    buttons[tr("Import…")].click()
    buttons[tr("Clear")].click()
    assert events == ["import", "clear"]
    panel.close()
    assert app is not None
