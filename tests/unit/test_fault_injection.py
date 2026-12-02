"""Targeted fault-injection tests at hardware and filesystem boundaries.

These tests deliberately inject the failures that real deployments see
(disconnected serial devices, unreadable/truncated files, malformed project
documents) and assert that the boundary returns a controlled error instead of
crashing or leaving partial state. They complement the happy-path unit tests;
no production failpoints are added.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
import serial

from filterdesk.analysis.multiport import SParameters
from filterdesk.domain.project import Project
from filterdesk.io.native import load_project, save_project
from filterdesk.io.touchstone import (
    TouchstoneError,
    read_touchstone,
    write_sparameters,
)
from filterdesk.services.nanovna import (
    NanoVnaError,
    _NanoVnaSerial,
    read_nanovna_sweep,
)


class _PromptSerial:
    """Fake serial port that answers the initial prompt like a NanoVNA."""

    instances: list[_PromptSerial] = []

    def __init__(self, *args: object, **kwargs: object) -> None:
        self.timeout = 0.5
        self.writes: list[bytes] = []
        _PromptSerial.instances.append(self)

    def reset_input_buffer(self) -> None:
        return None

    def write(self, data: bytes) -> int:
        self.writes.append(data)
        return len(data)

    def read_until(self, expected: bytes) -> bytes:
        if self.writes and self.writes[-1] == b"\r":
            return b"ch>"
        return b""

    def close(self) -> None:
        return None


class _SyncReadFaultSerial(_PromptSerial):
    def read_until(self, expected: bytes) -> bytes:
        raise serial.SerialException("device disconnected")


class _CommandReadFaultSerial(_PromptSerial):
    def read_until(self, expected: bytes) -> bytes:
        if self.writes and self.writes[-1] == b"\r":
            return b"ch>"
        raise serial.SerialException("read timeout")


class _CloseFaultSerial(_PromptSerial):
    def close(self) -> None:
        raise OSError("close failed")


def _network() -> SParameters:
    frequency = np.array([1e6, 2e6, 3e6])
    s = np.zeros((3, 2, 2), dtype=np.complex128)
    s[:, 0, 0] = 0.1
    s[:, 1, 0] = 0.9
    s[:, 0, 1] = 0.9
    s[:, 1, 1] = 0.2
    return SParameters(frequency_hz=frequency, s=s, z0_ohm=50.0)


def test_touchstone_read_filesystem_fault_is_wrapped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "unreadable.s2p"

    def _deny(self: Path, *args: object, **kwargs: object) -> str:
        raise PermissionError("permission denied")

    monkeypatch.setattr(Path, "read_text", _deny)
    with pytest.raises(TouchstoneError, match="cannot read .*unreadable.s2p"):
        read_touchstone(path)


def test_touchstone_truncated_record_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "truncated.s2p"
    # A 2-port record needs 1 + 2*2*2 = 9 values per frequency.
    path.write_text("# HZ S RI R 50\n1e6 0.1 0 0.2 0 0.3 0\n", encoding="utf-8")
    with pytest.raises(TouchstoneError, match="data length"):
        read_touchstone(path)


def test_touchstone_write_fault_does_not_create_partial_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "network.s2p"

    def _deny(self: Path, *args: object, **kwargs: object) -> int:
        raise PermissionError("read-only filesystem")

    monkeypatch.setattr(Path, "write_text", _deny)
    with pytest.raises(OSError, match="read-only filesystem"):
        write_sparameters(_network(), path)
    assert not path.exists()


def test_project_load_rejects_truncated_json(tmp_path: Path) -> None:
    path = tmp_path / "truncated.filterdesk.json"
    path.write_text('{"format_version": 2', encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        load_project(path)


def test_project_load_rejects_non_object_root(tmp_path: Path) -> None:
    path = tmp_path / "array.filterdesk.json"
    path.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError) as exc:
        load_project(path)
    assert str(exc.value) == "project root must be a JSON object"


def test_project_save_write_fault_propagates(tmp_path: Path) -> None:
    path = tmp_path / "missing-dir" / "project.filterdesk.json"
    with pytest.raises(OSError):
        save_project(Project(), path)


def test_nanovna_sync_disconnect_is_reported_as_nanovna_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "filterdesk.services.nanovna.serial.Serial", _SyncReadFaultSerial
    )
    with pytest.raises(
        NanoVnaError, match="cannot open COM1: device disconnected"
    ):
        read_nanovna_sweep("COM1", start_hz=7e6, stop_hz=7.3e6, points=11)


def test_nanovna_command_read_timeout_is_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "filterdesk.services.nanovna.serial.Serial", _CommandReadFaultSerial
    )
    with pytest.raises(
        NanoVnaError, match="NanoVNA command failed \\(version\\): read timeout"
    ):
        read_nanovna_sweep("COM1", start_hz=7e6, stop_hz=7.3e6, points=11)


def test_nanovna_close_ignores_oserror(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "filterdesk.services.nanovna.serial.Serial", _CloseFaultSerial
    )
    with _NanoVnaSerial("COM1", 115200, 0.5) as client:
        assert client is not None
