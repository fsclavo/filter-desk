"""CLI dispatch registry consistency."""

from __future__ import annotations

import sys

import pytest

from filterdesk.__main__ import build_parser, main
from filterdesk.cli.commands import HANDLERS


def _parser_commands() -> set[str]:
    parser = build_parser()
    action = next(action for action in parser._actions if action.dest == "command")
    return set(action.choices)


def test_every_parser_command_has_a_handler() -> None:
    assert set(HANDLERS) == _parser_commands()


def test_every_handler_is_callable() -> None:
    assert all(callable(handler) for handler in HANDLERS.values())


def test_grouped_commands_share_their_handler() -> None:
    assert HANDLERS["qwt"] is HANDLERS["microstrip"] is HANDLERS["stub"]
    assert HANDLERS["isolator"] is HANDLERS["circulator"]


def test_no_arguments_launches_gui(monkeypatch: pytest.MonkeyPatch) -> None:
    from filterdesk import gui

    calls: list[bool] = []
    monkeypatch.setattr(gui, "run_gui", lambda: calls.append(True) or 0)
    monkeypatch.setattr(sys, "argv", ["filterdesk"])
    assert main() == 0
    assert calls == [True]


def test_explicit_empty_args_prints_help(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([]) == 0
    assert "usage:" in capsys.readouterr().out
