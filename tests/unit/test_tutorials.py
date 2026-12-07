"""Guided tutorial content and dialog."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication

from filterdesk.domain.enums import FilterResponse
from filterdesk.gui.i18n import Language, set_language
from filterdesk.gui.tutorials import (
    BUILD_GUIDES,
    TUTORIALS,
    TutorialDialog,
)
from filterdesk.services.build_guides import (
    GUIDE_2M_DIPLEXER,
    GUIDE_2M_LPF,
    GUIDE_6M_BPF,
    GUIDE_6M_LPF,
    GUIDE_10M_BPF,
    GUIDE_10M_LPF,
    GUIDE_20M_BPF,
    GUIDE_20M_LPF,
    GUIDE_70CM_LPF,
    GUIDE_80M_BPF,
    GUIDE_80M_LPF,
)
from filterdesk.services.examples import (
    BUILTIN_EXAMPLES,
    get_example,
    load_filter_example,
    load_system_example,
)
from filterdesk.services.system_project import SystemProject


def test_tutorial_catalog_is_bilingual_and_complete() -> None:
    assert len(TUTORIALS) >= 3
    assert len({tutorial.title for tutorial in TUTORIALS}) == len(TUTORIALS)
    for tutorial in TUTORIALS:
        assert tutorial.title_es
        assert "<ol>" in tutorial.html
        assert "<ol>" in tutorial.html_es
        assert tutorial.commands


def test_build_guides_are_bilingual_and_actionable() -> None:
    assert len(BUILD_GUIDES) >= 15
    assert len({guide.title for guide in BUILD_GUIDES}) == len(BUILD_GUIDES)
    for guide in BUILD_GUIDES:
        assert guide.title_es
        assert "<ol>" in guide.html
        assert "<ol>" in guide.html_es
        assert guide.spec is not None or guide.example is not None or guide.tool
    assert any(guide.spec is not None for guide in BUILD_GUIDES)
    assert any(guide.tool is not None for guide in BUILD_GUIDES)
    titles = {guide.title for guide in BUILD_GUIDES}
    assert GUIDE_80M_LPF.title in titles
    assert GUIDE_20M_LPF.title in titles
    assert GUIDE_10M_LPF.title in titles
    assert GUIDE_6M_LPF.title in titles
    assert GUIDE_2M_LPF.title in titles
    assert GUIDE_70CM_LPF.title in titles
    assert GUIDE_80M_BPF.title in titles
    assert GUIDE_20M_BPF.title in titles
    assert GUIDE_10M_BPF.title in titles
    assert GUIDE_6M_BPF.title in titles
    assert GUIDE_2M_DIPLEXER.title in titles


def test_build_guide_dialog_loads_specification() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = TutorialDialog(initial_section="guides")
    assert dialog._list.count() == len(BUILD_GUIDES)
    assert not dialog._load_button.isHidden()
    received: list[object] = []
    dialog.spec_requested.connect(received.append)
    dialog._list.setCurrentRow(0)
    dialog._load_spec()
    assert received == [BUILD_GUIDES[0].spec]
    dialog.close()
    assert app is not None


def test_build_guide_dialog_requests_build_sheet() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = TutorialDialog(initial_section="guides")
    dialog._list.setCurrentRow(0)
    assert dialog._build_button.isEnabled()
    received: list[bool] = []
    dialog.build_sheet_requested.connect(lambda: received.append(True))
    dialog._build_sheet()
    assert received == [True]
    dialog.close()
    assert app is not None


def test_build_guide_dialog_opens_tool() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = TutorialDialog(initial_section="guides")
    tool_index = next(
        index for index, guide in enumerate(BUILD_GUIDES) if guide.tool
    )
    dialog._list.setCurrentRow(tool_index)
    received: list[str] = []
    dialog.tool_requested.connect(received.append)
    dialog._open_tool()
    assert received == [BUILD_GUIDES[tool_index].tool]
    dialog.close()
    assert app is not None


def test_tutorial_dialog_shows_content_and_copies_commands() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = TutorialDialog()
    assert dialog._list.count() == len(TUTORIALS)
    assert dialog._browser.toHtml()
    dialog._copy_commands()
    assert QApplication.clipboard().text() == TUTORIALS[0].commands[0]
    dialog.close()
    assert app is not None


def test_tutorial_titles_follow_language() -> None:
    app = QApplication.instance() or QApplication([])
    try:
        set_language(Language.ES)
        dialog = TutorialDialog()
        assert dialog._list.item(0).text() == TUTORIALS[0].title_es
        dialog.close()
    finally:
        set_language(Language.EN)
    assert app is not None


def test_tutorial_examples_are_bundled_and_load() -> None:
    ids = {example.id for example in BUILTIN_EXAMPLES}
    assert {tutorial.example for tutorial in TUTORIALS} <= ids
    for example in BUILTIN_EXAMPLES:
        if example.kind == "filter":
            project = load_filter_example(example)
            assert project.specification is not None
            assert project.circuit is not None
        else:
            project = load_system_example(example)
            assert project.kind == "lp-hp"
            assert project.low_cutoff_hz == 144e6
            assert project.high_cutoff_hz == 148e6


def test_tutorial_dialog_emits_example_request() -> None:
    app = QApplication.instance() or QApplication([])
    dialog = TutorialDialog()
    received: list[str] = []
    dialog.example_requested.connect(received.append)
    dialog._open_example()
    assert received == ["rx40m"]
    dialog.close()
    assert app is not None


def test_main_window_loads_guide_spec(monkeypatch: pytest.MonkeyPatch) -> None:
    from filterdesk.gui import main_window as mw
    from filterdesk.services.session import DesignSession

    app = QApplication.instance() or QApplication([])
    window = mw.MainWindow(DesignSession(), auto_run=False)
    monkeypatch.setattr(window, "_run_analyze", lambda: None)
    spec = BUILD_GUIDES[0].spec
    assert spec is not None
    window._load_guide_spec(spec)
    assert window._session.spec == spec
    assert window._session.circuit is not None
    window.close()
    assert app is not None


def test_main_window_opens_diplexer_guide_tool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from filterdesk.gui import main_window as mw
    from filterdesk.services.session import DesignSession

    app = QApplication.instance() or QApplication([])
    window = mw.MainWindow(DesignSession(), auto_run=False)
    opened: list[bool] = []
    monkeypatch.setattr(window, "_run_diplexer", lambda: opened.append(True))
    window._open_guide_tool("diplexer")
    assert opened == [True]
    window.close()
    assert app is not None


def test_design_menu_opens_build_guides(monkeypatch: pytest.MonkeyPatch) -> None:
    from filterdesk.gui import main_window as mw
    from filterdesk.services.session import DesignSession

    app = QApplication.instance() or QApplication([])
    window = mw.MainWindow(DesignSession(), auto_run=False)
    menus = {
        action.text(): action.menu()
        for action in window.menuBar().actions()
        if action.menu()
    }
    design_menu = menus["&Design"]
    guided = next(
        action
        for action in design_menu.actions()
        if action.text() == "&Guided build…"
    )
    opened: list[bool] = []
    monkeypatch.setattr(window, "_show_guides", lambda: opened.append(True))
    guided.trigger()
    assert opened == [True]
    window.close()
    assert app is not None


def test_open_filter_tutorial_example(monkeypatch: pytest.MonkeyPatch) -> None:
    from filterdesk.gui import main_window as mw
    from filterdesk.services.session import DesignSession

    app = QApplication.instance() or QApplication([])
    window = mw.MainWindow(DesignSession(), auto_run=False)
    monkeypatch.setattr(window, "_run_analyze", lambda: None)
    window._open_tutorial_example("rx40m")
    assert window._session.spec is not None
    assert window._session.spec.response is FilterResponse.BAND_PASS
    assert window._session.title.startswith("Tutorial 1")
    window.close()
    assert app is not None


def test_open_system_tutorial_example(monkeypatch: pytest.MonkeyPatch) -> None:
    from filterdesk.gui import main_window as mw
    from filterdesk.services.session import DesignSession

    app = QApplication.instance() or QApplication([])
    seen: list[SystemProject | None] = []

    class _FakeDialog:
        def __init__(
            self, parent: object = None, project: SystemProject | None = None
        ) -> None:
            seen.append(project)

        def exec(self) -> None:
            return None

    monkeypatch.setattr(mw, "DiplexerDialog", _FakeDialog)
    window = mw.MainWindow(DesignSession(), auto_run=False)
    window._open_tutorial_example("diplexer2m")
    assert seen
    assert seen[0] is not None
    assert seen[0].kind == "lp-hp"
    window.close()
    assert app is not None


def test_diplexer_dialog_opens_builtin_example() -> None:
    from filterdesk.gui.widgets import DiplexerDialog

    app = QApplication.instance() or QApplication([])
    example = get_example("diplexer2m")
    dialog = DiplexerDialog(project=load_system_example(example))
    assert dialog._mode.currentData() == "lp-hp"
    assert dialog._project_path.text() == "built-in example"
    assert dialog.current_design() is not None
    dialog.close()
    assert app is not None
