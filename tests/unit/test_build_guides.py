"""Build-guide links and build-sheet notes."""

from __future__ import annotations

from pathlib import Path

import pytest

from filterdesk.io.build_sheet import write_build_sheet
from filterdesk.services.bands import BandKind, band_preset_spec, find_band
from filterdesk.services.build_guides import (
    GUIDE_2M_DIPLEXER,
    GUIDE_2M_LPF,
    GUIDE_6M_BPF,
    GUIDE_6M_LPF,
    GUIDE_10M_BPF,
    GUIDE_10M_LPF,
    GUIDE_20M_BPF,
    GUIDE_20M_LPF,
    GUIDE_40M_BPF,
    GUIDE_40M_LPF,
    GUIDE_70CM_LPF,
    GUIDE_80M_BPF,
    GUIDE_80M_LPF,
    build_guide_note,
    diplexer_guide_note,
    guide_for_spec,
)
from filterdesk.synthesis import synthesize


def test_guide_for_spec_maps_common_ham_bands() -> None:
    assert (
        guide_for_spec(band_preset_spec(find_band("40 m"), BandKind.LPF))
        is GUIDE_40M_LPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("40 m"), BandKind.BPF))
        is GUIDE_40M_BPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("20 m"), BandKind.BPF))
        is GUIDE_20M_BPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("80 m"), BandKind.LPF))
        is GUIDE_80M_LPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("20 m"), BandKind.LPF))
        is GUIDE_20M_LPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("10 m"), BandKind.LPF))
        is GUIDE_10M_LPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("80 m"), BandKind.BPF))
        is GUIDE_80M_BPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("6 m"), BandKind.LPF))
        is GUIDE_6M_LPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("2 m"), BandKind.LPF))
        is GUIDE_2M_LPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("70 cm"), BandKind.LPF))
        is GUIDE_70CM_LPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("10 m"), BandKind.BPF))
        is GUIDE_10M_BPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("6 m"), BandKind.BPF))
        is GUIDE_6M_BPF
    )
    assert (
        guide_for_spec(band_preset_spec(find_band("30 m"), BandKind.LPF))
        is None
    )


def test_build_sheet_includes_guide_note(tmp_path: Path) -> None:
    spec = band_preset_spec(find_band("40 m"), BandKind.BPF)
    target = tmp_path / "rx40m.md"
    write_build_sheet(
        synthesize(spec).circuit,
        target,
        spec=spec,
        title="40 m preselector",
    )
    text = target.read_text(encoding="utf-8")
    assert "Build guide:" in text
    assert GUIDE_40M_BPF.title in text
    assert "Guided build" in text


def test_build_guide_note_is_optional() -> None:
    assert build_guide_note(None) is None
    assert (
        build_guide_note(
            band_preset_spec(find_band("30 m"), BandKind.LPF)
        )
        is None
    )


def test_diplexer_guide_note_matches_2m() -> None:
    note = diplexer_guide_note(144e6, 148e6)
    assert note is not None
    assert GUIDE_2M_DIPLEXER.title in note
    assert diplexer_guide_note(100e6, 200e6) is None


def test_2m_diplexer_build_sheet_includes_guide(tmp_path: Path) -> None:
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from filterdesk.gui.widgets import DiplexerDialog

    app = QApplication.instance() or QApplication([])
    dialog = DiplexerDialog()
    dialog._low_cutoff.setText("144M")
    dialog._high_cutoff.setText("148M")
    dialog._points.setValue(101)
    assert dialog.design()
    target = tmp_path / "diplexer_2m.md"
    assert dialog.export_build_sheet(target)
    text = target.read_text(encoding="utf-8")
    assert GUIDE_2M_DIPLEXER.title in text
    dialog.close()
    assert app is not None
