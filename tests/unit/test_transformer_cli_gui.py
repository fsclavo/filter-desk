"""Transformer/balun CLI and dialog coverage (backed by design_balun)."""

from __future__ import annotations

import json

import pytest

from filterdesk.__main__ import main


def test_transformer_topology_is_public() -> None:
    from filterdesk.components_std import TransformerTopology
    from filterdesk.components_std.transformer_topology import (
        TransformerTopology as Direct,
    )

    assert TransformerTopology is Direct


def test_cli_transformer_options_and_topology(capsys) -> None:
    assert (
        main(
            [
                "transformer",
                "--z-low",
                "50",
                "--z-high",
                "2500",
                "--core",
                "FT240-43",
                "--frequency",
                "7M",
                "--power",
                "100",
                "--topology",
                "isolated",
                "--f-max",
                "28M",
                "--show-options",
                "--json",
            ]
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["topology"] == "isolated"
    assert payload["total_turns"] == 24
    option_turns = [
        (o["n_low"], o["n_high"], o["total_turns"]) for o in payload["options"]
    ]
    assert option_turns == [(2, 14, 16), (3, 21, 24), (4, 28, 32)]
    assert payload["options"][2]["hf_caution"] is True


def test_transformer_dialog_options_and_topology(qtbot) -> None:
    from PySide6.QtWidgets import QHeaderView

    from filterdesk.gui.widgets import TransformerDialog

    dialog = TransformerDialog()
    qtbot.addWidget(dialog)
    assert dialog._tabs.count() == 2
    assert [dialog._tabs.tabText(i) for i in range(2)] == ["Design", "Model"]
    for index, core in enumerate(dialog._cores):
        if core.name == "FT240-43":
            dialog._core.setCurrentIndex(index)
            break
    dialog._z_high.setText("2500")
    dialog._frequency.setText("7M")
    dialog._frequency_max.setText("28M")
    dialog._power.setText("100")
    dialog._recompute()
    assert dialog._topology.currentText() == "autotransformer"
    assert len(dialog._options) == 3
    assert dialog.current_design() is not None
    assert dialog.current_design().n_primary == 3
    assert dialog._options_table.rowCount() == 3
    assert dialog._options_table.horizontalHeaderItem(5).text() == "Bsat/B"
    assert dialog._options_table.horizontalHeaderItem(6).text() == "DCR low/high"
    assert dialog._options_table.item(0, 6).text() != "-"
    assert dialog._options_table.horizontalHeaderItem(8).text() == "Flags"
    assert dialog._options_table.wordWrap()
    assert (
        dialog._options_table.horizontalHeader().sectionResizeMode(8)
        == QHeaderView.ResizeMode.Stretch
    )
    assert "LF" in dialog._flags_legend.text()
    assert "THERMAL" in dialog._flags_legend.text()
    flags = dialog._options_table.item(2, 8).text()
    assert "HF" in flags
    assert "THERMAL" not in flags
    assert any("high-flux" in note for note in dialog.current_design().notes)
    assert dialog._options_table.item(2, 8).toolTip().startswith(flags)
    dialog._options_table.selectRow(2)
    design = dialog.current_design()
    assert design is not None
    assert design.total_turns == 28
    assert design.hf_caution
    dialog._topology.setCurrentText("isolated")
    dialog._recompute()
    assert dialog.current_design() is not None
    assert dialog.current_design().total_turns in {16, 24, 32}


def test_cli_transformer_json(capsys) -> None:
    assert (
        main(
            [
                "transformer",
                "--kind",
                "unun",
                "--z-low",
                "50",
                "--z-high",
                "200",
                "--core",
                "FT50-43",
                "--frequency",
                "3.5M",
                "--power",
                "10",
                "--json",
            ]
        )
        == 0
    )
    payload = json.loads(capsys.readouterr().out)
    assert payload["impedance_ratio"] == pytest.approx(4.0)
    assert payload["n_low"] == 5 and payload["n_high"] == 10
    assert payload["kind"] == "unun"
    assert payload["core"] == "FT50-43"
    assert payload["topology"] == "autotransformer"
    assert any("autotransformer" in note for note in payload["notes"])


def test_cli_transformer_text_and_error(capsys) -> None:
    assert (
        main(
            [
                "transformer",
                "--z-low",
                "50",
                "--z-high",
                "50",
                "--core",
                "FT50-43",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "Turns:" in out and "Wire:" in out
    assert (
        main(["transformer", "--z-low", "0", "--z-high", "50", "--core", "FT50-43"])
        == 2
    )
    assert "error:" in capsys.readouterr().err


def test_transformer_dialog_live_values(qtbot) -> None:
    from filterdesk.gui.widgets import TransformerDialog

    dialog = TransformerDialog()
    qtbot.addWidget(dialog)
    design = dialog.current_design()
    assert design is not None
    assert design.impedance_ratio == pytest.approx(4.0)
    dialog._z_high.setText("450")
    dialog._recompute()
    design = dialog.current_design()
    assert design is not None
    assert design.impedance_ratio == pytest.approx(9.0)
    dialog._z_high.setText("bad")
    dialog._recompute()
    assert dialog.current_design() is None
