"""GUI integration for distributed microstrip elements."""

from __future__ import annotations

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")


def _spec() -> object:
    from filterdesk.domain.enums import (
        ApproximationFamily,
        CutoffDefinition,
        FilterResponse,
        TopologyId,
    )
    from filterdesk.domain.specs import FilterSpec

    return FilterSpec(
        family=ApproximationFamily.BUTTERWORTH,
        response=FilterResponse.LOW_PASS,
        order=3,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
        cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
        cutoff_hz=100e6,
    )


def test_distributed_dialog_builds_preview() -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.widgets import DistributedSynthesisDialog

    _ = QApplication.instance() or QApplication([])
    dialog = DistributedSynthesisDialog(_spec())  # type: ignore[arg-type]
    design = dialog.design()
    assert design is not None
    assert len(design.circuit.elements) == 3
    assert "TL1" in dialog._preview.text()
    assert "Z0=" in dialog._preview.text()
    dialog.close()


def _highpass_spec() -> object:
    from filterdesk.domain.enums import (
        ApproximationFamily,
        CutoffDefinition,
        FilterResponse,
        TopologyId,
    )
    from filterdesk.domain.specs import FilterSpec

    return FilterSpec(
        family=ApproximationFamily.CHEBYSHEV_TYPE_I,
        response=FilterResponse.HIGH_PASS,
        order=3,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_HP_SERIES_C_INPUT,
        cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
        cutoff_hz=100e6,
        passband_ripple_db=0.1,
    )


def test_distributed_dialog_builds_highpass_preview() -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.widgets import DistributedSynthesisDialog

    _ = QApplication.instance() or QApplication([])
    dialog = DistributedSynthesisDialog(_highpass_spec())  # type: ignore[arg-type]
    design = dialog.design()
    assert design is not None
    assert len(design.circuit.elements) == 3
    assert "series open stub" in dialog._preview.text()
    assert not dialog._angle.isEnabled()
    dialog.close()


def test_distributed_dialog_shunt_uses_background_worker(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from dataclasses import replace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialogButtonBox

    from filterdesk.gui import workers
    from filterdesk.gui.widgets import DistributedSynthesisDialog
    from filterdesk.synthesis.distributed import (
        design_distributed_highpass,
    )

    def _fake_shunt(spec, substrate, **kwargs):
        design = design_distributed_highpass(spec, substrate, **kwargs)
        return replace(
            design,
            meta={**design.meta, "realization": "shunt_stub_microstrip"},
        )

    monkeypatch.setattr(
        workers, "design_distributed_highpass_shunt", _fake_shunt
    )
    app = QApplication.instance() or QApplication([])
    dialog = DistributedSynthesisDialog(_highpass_spec())  # type: ignore[arg-type]
    dialog._realization.setCurrentIndex(1)
    assert dialog.design() is None
    assert not dialog._buttons.button(
        QDialogButtonBox.StandardButton.Ok
    ).isEnabled()
    dialog._compute_button.click()
    for _ in range(500):
        app.processEvents()
        if dialog.design() is not None:
            break
        QTest.qWait(10)
    assert dialog.design() is not None, (
        dialog._preview.text(),
        dialog._busy,
        dialog._signals,
    )
    assert dialog.design().meta["realization"] == "shunt_stub_microstrip"
    assert not dialog._busy
    assert not dialog._angle.isEnabled()
    assert dialog._realization.isEnabled()
    dialog.close()


def test_distributed_dialog_shunt_explains_unsupported_order() -> None:
    from dataclasses import replace

    from PySide6.QtWidgets import QApplication, QDialogButtonBox

    from filterdesk.gui.widgets import DistributedSynthesisDialog

    _ = QApplication.instance() or QApplication([])
    spec = replace(_highpass_spec(), order=4)
    dialog = DistributedSynthesisDialog(spec)  # type: ignore[arg-type]
    dialog._realization.setCurrentIndex(1)
    assert dialog.design() is None
    assert "order 3" in dialog._preview.text()
    assert "order 5" in dialog._preview.text()
    assert "4" in dialog._preview.text()
    assert not dialog._compute_button.isEnabled()
    assert not dialog._buttons.button(
        QDialogButtonBox.StandardButton.Ok
    ).isEnabled()
    assert dialog._signals is None
    dialog._realization.setCurrentIndex(0)
    assert dialog._compute_button.isEnabled()
    assert dialog.design() is not None
    dialog.close()


def test_distributed_dialog_shunt_order5_rejects_wrong_ripple() -> None:
    from dataclasses import replace

    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.widgets import DistributedSynthesisDialog

    _ = QApplication.instance() or QApplication([])
    spec = replace(_highpass_spec(), order=5, passband_ripple_db=0.01)
    dialog = DistributedSynthesisDialog(spec)  # type: ignore[arg-type]
    dialog._realization.setCurrentIndex(1)
    assert dialog.design() is None
    assert "0.1 dB" in dialog._preview.text()
    assert not dialog._compute_button.isEnabled()
    dialog.close()


def test_distributed_dialog_shunt_order5_uses_exact_synthesis() -> None:
    from dataclasses import replace

    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialogButtonBox

    from filterdesk.gui.widgets import DistributedSynthesisDialog

    app = QApplication.instance() or QApplication([])
    spec = replace(_highpass_spec(), order=5)
    dialog = DistributedSynthesisDialog(spec)  # type: ignore[arg-type]
    dialog._realization.setCurrentIndex(1)
    assert "optimum-distributed" in dialog._preview.text()
    assert dialog._compute_button.isEnabled()
    assert not dialog._buttons.button(
        QDialogButtonBox.StandardButton.Ok
    ).isEnabled()
    assert dialog._signals is None
    dialog._z_min.setText("50")
    dialog._compute_button.click()
    for _ in range(500):
        app.processEvents()
        if dialog.design() is not None:
            break
        QTest.qWait(10)
    design = dialog.design()
    assert design is not None, dialog._preview.text()
    assert design.meta["realization"] == "optimum_distributed_highpass"
    assert design.meta["stub_count"] == 5
    assert design.meta["response_order"] == 9
    assert "outside the requested" in dialog._preview.text()
    assert "Not practical" in dialog._practicality.text()
    assert "mm" in dialog._practicality.text()
    assert not dialog._busy
    assert dialog._buttons.button(
        QDialogButtonBox.StandardButton.Ok
    ).isEnabled()
    dialog.close()


def test_component_table_and_schematic_accept_distributed() -> None:
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.panels.component_table import ComponentTablePanel
    from filterdesk.gui.panels.schematic_view import SchematicPanel
    from filterdesk.synthesis.distributed import design_distributed_lowpass

    _ = QApplication.instance() or QApplication([])
    design = design_distributed_lowpass(_spec(), "FR4")  # type: ignore[arg-type]

    table = ComponentTablePanel()
    table.set_circuit(design.circuit)
    assert table._table.rowCount() == 3
    assert table._table.item(0, 2).text() == "microstrip_line"
    assert not (
        table._table.item(0, 3).flags()
        & __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.ItemFlag.ItemIsEditable
    )

    schematic = SchematicPanel()
    schematic.set_circuit(design.circuit)
    assert set(schematic._groups) == {"TL1", "TL2", "TL3"}

    table.close()
    schematic.close()


def test_filter_confidence_adds_distributed() -> None:
    from filterdesk.confidence import filter_confidence_items
    from filterdesk.synthesis.distributed import design_distributed_lowpass

    design = design_distributed_lowpass(_spec(), "FR4")  # type: ignore[arg-type]
    keys = {item.key for item in filter_confidence_items(design.circuit)}
    assert "distributed" in keys


def test_transformer_dialog_exports_ruthroff_spice(tmp_path, monkeypatch) -> None:
    from PySide6.QtWidgets import QApplication, QFileDialog

    from filterdesk.gui.widgets import TransformerDialog

    _ = QApplication.instance() or QApplication([])
    dialog = TransformerDialog()
    dialog._kind.setCurrentText("ruthroff")
    dialog._z_low.setText("50")
    dialog._z_high.setText("200")
    dialog._frequency.setText("3.5M")
    dialog._frequency_max.setText("30M")
    dialog._power.setText("5")
    dialog._line_z0.setText("100")
    dialog._line_length.setText("0.5")
    dialog._recompute()
    assert dialog._export_tlt_button.isEnabled()

    target = tmp_path / "ruthroff.cir"
    monkeypatch.setattr(
        QFileDialog,
        "getSaveFileName",
        staticmethod(lambda *args, **kwargs: (str(target), "")),
    )
    dialog._export_tlt_spice()
    assert target.is_file()
    assert "TL1 in 0 0 outm" in target.read_text(encoding="utf-8")
    dialog.close()
