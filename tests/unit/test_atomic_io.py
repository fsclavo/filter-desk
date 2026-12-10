"""Atomic project writes and failure handling."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from filterdesk.io.atomic import atomic_write_text


def test_atomic_write_creates_file_and_keeps_one_backup(tmp_path: Path) -> None:
    target = tmp_path / "demo.json"

    atomic_write_text(target, '{"old": 1}\n')
    assert target.read_text(encoding="utf-8") == '{"old": 1}\n'
    assert not (tmp_path / "demo.json.bak").exists()

    atomic_write_text(target, '{"new": 2}\n')
    assert target.read_text(encoding="utf-8") == '{"new": 2}\n'
    assert (tmp_path / "demo.json.bak").read_text(encoding="utf-8") == '{"old": 1}\n'
    assert sorted(path.name for path in tmp_path.iterdir()) == [
        "demo.json",
        "demo.json.bak",
    ]


def test_atomic_write_replace_failure_keeps_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "demo.json"
    atomic_write_text(target, "old\n")

    def fail_replace(source: object, destination: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("filterdesk.io.atomic.os.replace", fail_replace)
    with pytest.raises(OSError, match="disk full"):
        atomic_write_text(target, "new\n")

    assert target.read_text(encoding="utf-8") == "old\n"
    assert not any(path.suffix == ".tmp" for path in tmp_path.iterdir())


def test_atomic_write_fsync_failure_keeps_original(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    target = tmp_path / "demo.json"
    atomic_write_text(target, "old\n")

    real_fsync = os.fsync
    calls = 0

    def fail_first_fsync(fd: int) -> None:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("fsync failed")
        real_fsync(fd)

    monkeypatch.setattr("filterdesk.io.atomic.os.fsync", fail_first_fsync)
    with pytest.raises(OSError, match="fsync failed"):
        atomic_write_text(target, "new\n")

    assert target.read_text(encoding="utf-8") == "old\n"
    assert not any(path.suffix == ".tmp" for path in tmp_path.iterdir())


def test_atomic_write_without_backup_replaces_target(tmp_path: Path) -> None:
    target = tmp_path / "demo.json"
    atomic_write_text(target, "old\n")
    atomic_write_text(target, "new\n", backup=False)

    assert target.read_text(encoding="utf-8") == "new\n"
    assert not (tmp_path / "demo.json.bak").exists()
