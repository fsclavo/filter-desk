"""Project open/save/new/rename actions for the main window."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtGui import QUndoStack
from PySide6.QtWidgets import (
    QFileDialog,
    QInputDialog,
    QMenu,
    QMessageBox,
    QWidget,
)

from filterdesk.domain.naming import default_filename, default_stem
from filterdesk.gui.controllers.common import exc_text, project_stem
from filterdesk.gui.i18n import tr
from filterdesk.gui.recent_files import (
    add_recent,
    clear_recent,
    load_recent,
    prune_missing,
    remove_recent,
)
from filterdesk.io.native import load_project, save_project
from filterdesk.services.session import DEFAULT_TITLE, DesignSession


class ProjectController:
    """Own project lifecycle dialogs and persistence."""

    def __init__(
        self,
        *,
        session_getter: Callable[[], DesignSession],
        set_session: Callable[[DesignSession], None],
        parent: QWidget,
        undo: QUndoStack,
        recent_menu_getter: Callable[[], QMenu | None],
        apply_spec_and_sweep: Callable[[], None],
        load_session_into_ui: Callable[[], None],
        run_analyze: Callable[[], None],
        update_title: Callable[[], None],
        set_status: Callable[[str], None],
        file_dialog: Callable[[], type[QFileDialog]] | None = None,
        input_dialog: Callable[[], type[QInputDialog]] | None = None,
    ) -> None:
        self._session = session_getter
        self._set_session = set_session
        self._parent = parent
        self._undo = undo
        self._recent_menu = recent_menu_getter
        self._apply_spec_and_sweep = apply_spec_and_sweep
        self._load_session_into_ui = load_session_into_ui
        self._run_analyze = run_analyze
        self._update_title = update_title
        self._set_status = set_status
        self._file_dialog: Callable[[], type[QFileDialog]] = file_dialog or (
            lambda: QFileDialog
        )
        self._input_dialog: Callable[[], type[QInputDialog]] = input_dialog or (
            lambda: QInputDialog
        )

    def open_project(self) -> None:
        path, _ = self._file_dialog().getOpenFileName(
            self._parent,
            tr("Open FilterDesk project"),
            "",
            "FilterDesk (*.filterdesk.json *.fdsk.json);;JSON (*.json)",
        )
        if not path:
            return
        self.open_project_path(Path(path))

    def open_project_path(self, path: Path) -> None:
        if not path.is_file():
            remove_recent(path)
            self.refresh_recent_menu()
            QMessageBox.warning(
                self._parent,
                tr("Missing recent project"),
                tr("The file no longer exists:\n{path}", path=path),
            )
            return
        try:
            project = load_project(path)
            session = self._session()
            session.load_project(project, path=str(path))
            self._undo.clear()
            self._load_session_into_ui()
            self._run_analyze()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Open failed"), exc_text(exc))
            return
        add_recent(path)
        self.refresh_recent_menu()

    def open_recent_project(self, path: str) -> None:
        self.open_project_path(Path(path))

    def clear_recent_projects(self) -> None:
        clear_recent()
        self.refresh_recent_menu()

    def refresh_recent_menu(self) -> None:
        menu = self._recent_menu()
        if menu is None:
            return
        menu.clear()
        existing, _missing = prune_missing(load_recent())
        if not existing:
            empty = menu.addAction(tr("No recent projects"))
            empty.setEnabled(False)
            return
        for index, path in enumerate(existing, start=1):
            label = f"{index}. {Path(path).name}".replace("&", "&&")
            action = menu.addAction(label)
            action.setToolTip(path)
            action.triggered.connect(
                lambda _checked=False, item=path: self.open_recent_project(item)
            )
        menu.addSeparator()
        clear_action = menu.addAction(tr("Clear recent projects"))
        clear_action.triggered.connect(self.clear_recent_projects)

    def new_project(self) -> None:
        session = self._session()
        if session.dirty:
            answer = QMessageBox.question(
                self._parent,
                tr("New project"),
                tr("Discard the current unsaved changes?"),
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if answer != QMessageBox.StandardButton.Discard:
                return
        new_session = DesignSession()
        self._set_session(new_session)
        self._undo.clear()
        new_session.synthesize_and_analyze()
        self._load_session_into_ui()

    def rename_project(self) -> None:
        session = self._session()
        current = session.title.strip()
        if not current or current == DEFAULT_TITLE:
            current = default_stem(session.spec)
        text, ok = self._input_dialog().getText(
            self._parent, tr("Rename project"), tr("Project name:"), text=current
        )
        if not ok:
            return
        text = text.strip()
        if not text:
            return
        session.title = text
        session.dirty = True
        self._update_title()

    def save_project(self) -> bool:
        session = self._session()
        if session.path:
            return self.write_project(Path(session.path))
        return self.save_project_as()

    def save_project_as(self) -> bool:
        session = self._session()
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Save FilterDesk project"),
            default_filename(session.spec),
            "FilterDesk (*.filterdesk.json)",
        )
        if not path:
            return False
        if not path.endswith(".json"):
            path += ".filterdesk.json"
        return self.write_project(Path(path))

    def write_project(self, path: Path) -> bool:
        try:
            self._apply_spec_and_sweep()
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(
                self._parent, tr("Invalid specification"), exc_text(exc)
            )
            return False
        session = self._session()
        try:
            if session.title.strip() in ("", DEFAULT_TITLE):
                session.title = project_stem(str(path))
            save_project(session.to_project(), path)
            session.path = str(path)
            session.dirty = False
            self._update_title()
            self._set_status(tr("Saved {path}", path=path))
            add_recent(path)
            self.refresh_recent_menu()
            return True
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Save failed"), exc_text(exc))
            return False


__all__ = ["ProjectController"]
