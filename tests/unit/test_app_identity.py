"""Desktop-file identity used for taskbar/menu icon association."""

from __future__ import annotations

import pytest

pytest.importorskip("PySide6")

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from filterdesk.gui.app import DESKTOP_FILE_NAME, configure_desktop_identity


def test_desktop_identity_matches_installed_desktop_file() -> None:
    app = QApplication.instance() or QApplication([])
    configure_desktop_identity()
    assert DESKTOP_FILE_NAME == "io.github.fsclavo.filterdesk"
    assert QGuiApplication.desktopFileName() == DESKTOP_FILE_NAME
    assert app is not None
