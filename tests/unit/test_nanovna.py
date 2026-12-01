"""NanoVNA serial protocol, dialog and measurement integration."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
import serial
from PySide6.QtWidgets import QApplication

from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.gui.i18n import Language, set_language
from filterdesk.io.touchstone import TouchstoneData
from filterdesk.services.nanovna import (
    NanoVnaError,
    NanoVnaPort,
    NanoVnaSweep,
    _floats,
    _NanoVnaSerial,
    _pairs,
    _quads,
    available_ports,
    read_nanovna_sweep,
)
from filterdesk.services.vna_measurement import VnaMeasurementMetadata


class _FakeSerial:
    instances: list[_FakeSerial] = []

    def __init__(self, *args: object, **kwargs: object) -> None:
        self.timeout = 0.5
        self.written: list[str] = []
        self._response = b""
        _FakeSerial.instances.append(self)

    def reset_input_buffer(self) -> None:
        return None

    def write(self, data: bytes) -> int:
        command = data.decode("ascii").strip()
        self.written.append(command)
        self._response = self._response_for(command)
        return len(data)

    def read_until(self, expected: bytes) -> bytes:
        return self._response + expected

    def close(self) -> None:
        return None

    def _response_for(self, command: str) -> bytes:
        if command == "":
            return b""
        if command == "version":
            return b"0.8.0\r\n"
        if command == "help":
            return b"scan sweep frequencies data version help\r\n"
        if command.startswith("sweep "):
            return b""
        if command == "frequencies":
            return self._frequencies(11)
        if command in ("data 0", "data 1"):
            offset = 0.0 if command == "data 0" else 1.0
            return "\r\n".join(
                f"{i + offset} {-(i + offset)}" for i in range(11)
            ).encode("ascii")
        if command.startswith("scan ") and command.endswith("0b001"):
            return self._frequencies(11)
        if command.startswith("scan ") and command.endswith("0b110"):
            return "\r\n".join(
                f"{i} {-i} {i + 1} {-(i + 1)}" for i in range(11)
            ).encode("ascii")
        return b""

    @staticmethod
    def _frequencies(points: int) -> bytes:
        return "\r\n".join(str(7_000_000 + i) for i in range(points)).encode(
            "ascii"
        )


class _ShortSweepSerial(_FakeSerial):
    def _response_for(self, command: str) -> bytes:
        if command == "frequencies":
            return b"7000000\r\n7001000\r\n7002000"
        if command in ("data 0", "data 1"):
            return b"1 0\r\n2 0\r\n3 0"
        return super()._response_for(command)


class _ShortScanSerial(_ShortSweepSerial):
    def _response_for(self, command: str) -> bytes:
        if command.startswith("scan "):
            return b"1 0 2 0"
        return super()._response_for(command)


class _CommandFailureSerial(_FakeSerial):
    def _response_for(self, command: str) -> bytes:
        if command == "help":
            return b"sweep data frequencies version\r\n"
        return super()._response_for(command)

    def write(self, data: bytes) -> int:
        if data.startswith(b"sweep"):
            raise OSError("write failed")
        return super().write(data)


def test_available_ports_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "filterdesk.services.nanovna.list_ports.comports", lambda: []
    )
    assert available_ports() == []


def test_read_classic_sweep(monkeypatch: pytest.MonkeyPatch) -> None:
    _FakeSerial.instances.clear()
    monkeypatch.setattr("filterdesk.services.nanovna.serial.Serial", _FakeSerial)
    sweep = read_nanovna_sweep(
        "COM1", start_hz=7e6, stop_hz=7.3e6, points=11
    )
    assert sweep.method == "sweep"
    assert sweep.data.n_ports == 2
    assert sweep.data.n_points == 11
    assert sweep.data.s[0, 0, 0] == complex(0, 0)
    assert sweep.data.s[0, 1, 0] == complex(1, -1)
    assert "NanoVNA" in sweep.metadata.vna_model
    assert "S12/S22" in sweep.metadata.notes
    assert sweep.name.startswith("NanoVNA")


def test_scan_fallback_when_classic_returns_wrong_length(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "filterdesk.services.nanovna.serial.Serial", _ShortSweepSerial
    )
    sweep = read_nanovna_sweep(
        "COM1", start_hz=7e6, stop_hz=7.3e6, points=11
    )
    assert sweep.method == "scan"
    assert sweep.data.n_points == 11


def test_read_errors_are_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    class _SilentSerial(_FakeSerial):
        def read_until(self, expected: bytes) -> bytes:
            return b""

    monkeypatch.setattr("filterdesk.services.nanovna.serial.Serial", _SilentSerial)
    with pytest.raises(NanoVnaError, match="did not answer"):
        read_nanovna_sweep("COM1", start_hz=7e6, stop_hz=7.3e6, points=11)


def test_nanovna_port_label_falls_back_to_device() -> None:
    assert NanoVnaPort("COM1", "", "").label == "COM1"
    assert NanoVnaPort("COM1", "NanoVNA-H", "").label == "NanoVNA-H (COM1)"


def test_available_ports_prefers_likely_adapters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    entries = [
        SimpleNamespace(
            device="COM9", description="Generic UART", hwid="VID:PID=0001"
        ),
        SimpleNamespace(
            device="COM1", description="NanoVNA-H", hwid="VID:PID=0483"
        ),
    ]
    monkeypatch.setattr(
        "filterdesk.services.nanovna.list_ports.comports", lambda: entries
    )
    ports = available_ports()
    assert [port.device for port in ports] == ["COM1", "COM9"]
    assert ports[0].likely is True
    assert ports[1].likely is False
    assert ports[0].label == "NanoVNA-H (COM1)"


@pytest.mark.parametrize(
    ("overrides", "match"),
    [
        ({"port": ""}, "serial port is required"),
        ({"baudrate": 0}, "baud rate must be positive"),
        ({"start_hz": 0.0}, "0 < start < stop"),
        ({"stop_hz": 7e6}, "0 < start < stop"),
        ({"points": 10}, "between 11 and 1024"),
    ],
)
def test_read_rejects_invalid_arguments(
    overrides: dict[str, object], match: str
) -> None:
    arguments: dict[str, object] = {
        "port": "COM1",
        "start_hz": 7e6,
        "stop_hz": 7.3e6,
        "points": 11,
    }
    arguments.update(overrides)
    with pytest.raises(NanoVnaError, match=match):
        read_nanovna_sweep(**arguments)  # type: ignore[arg-type]


def test_open_failure_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    def _fail(*args: object, **kwargs: object) -> None:
        raise OSError("busy")

    monkeypatch.setattr("filterdesk.services.nanovna.serial.Serial", _fail)
    with pytest.raises(NanoVnaError, match="cannot open COM1: busy"):
        read_nanovna_sweep("COM1", start_hz=7e6, stop_hz=7.3e6, points=11)


def test_close_ignores_serial_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    class _BadCloseSerial(_FakeSerial):
        def close(self) -> None:
            raise serial.SerialException("close failed")

    monkeypatch.setattr(
        "filterdesk.services.nanovna.serial.Serial", _BadCloseSerial
    )
    with _NanoVnaSerial("COM1", 115200, 0.5) as client:
        assert client is not None


def test_command_failure_is_reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "filterdesk.services.nanovna.serial.Serial", _CommandFailureSerial
    )
    with pytest.raises(NanoVnaError, match="write failed"):
        read_nanovna_sweep("COM1", start_hz=7e6, stop_hz=7.3e6, points=11)


def test_scan_fallback_failure_reports_both_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "filterdesk.services.nanovna.serial.Serial", _ShortScanSerial
    )
    with pytest.raises(
        NanoVnaError, match="classic sweep returned.*scan returned"
    ):
        read_nanovna_sweep("COM1", start_hz=7e6, stop_hz=7.3e6, points=11)


def test_parse_helpers_skip_invalid_rows() -> None:
    assert _floats(["1, 2", "bad 3"]).tolist() == [1.0, 2.0, 3.0]
    assert _pairs(["1 2", "bad", "3 4 5", "x y"]).tolist() == [
        complex(1, 2),
        complex(3, 4),
    ]
    s11, s21 = _quads(["1 2 3 4", "bad", "1 2 3", "x y z w"])
    assert s11.tolist() == [complex(1, 2)]
    assert s21.tolist() == [complex(3, 4)]


def test_nanovna_dialog_lists_ports(monkeypatch: pytest.MonkeyPatch) -> None:
    from filterdesk.gui import nanovna_dialog as module

    monkeypatch.setattr(
        module,
        "available_ports",
        lambda: [NanoVnaPort("COM7", "NanoVNA-H", "USB VID:PID", True)],
    )
    app = QApplication.instance() or QApplication([])
    dialog = module.NanoVnaDialog(
        sweep=SweepConfig(
            f_start_hz=7e6,
            f_stop_hz=7.3e6,
            n_points=101,
            spacing=SweepSpacing.LOGARITHMIC,
        )
    )
    assert dialog._port.currentData() == "COM7"
    from filterdesk.domain.units import parse_si

    assert parse_si(dialog._start.text()) == 7e6
    assert parse_si(dialog._stop.text()) == 7.3e6
    dialog.close()
    assert app is not None


def test_nanovna_dialog_titles_follow_language(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from filterdesk.gui import nanovna_dialog as module

    monkeypatch.setattr(module, "available_ports", lambda: [])
    app = QApplication.instance() or QApplication([])
    try:
        set_language(Language.ES)
        dialog = module.NanoVnaDialog()
        assert dialog._read_button.text() == "Leer barrido"
        dialog.close()
    finally:
        set_language(Language.EN)
    assert app is not None


def test_main_window_stores_nanovna_measurement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from filterdesk.gui import main_window as mw
    from filterdesk.services.session import DesignSession

    app = QApplication.instance() or QApplication([])
    frequency = np.asarray([7.0e6, 7.1e6, 7.2e6])
    s = np.zeros((3, 2, 2), dtype=np.complex128)
    s[:, 0, 0] = 0.1
    s[:, 1, 0] = 0.9
    data = TouchstoneData(frequency_hz=frequency, s=s)
    sweep = NanoVnaSweep(
        data=data,
        port="COM1",
        firmware="0.8.0",
        method="sweep",
        metadata=VnaMeasurementMetadata(vna_model="NanoVNA (0.8.0)"),
    )
    monkeypatch.setattr(mw.QMessageBox, "information", lambda *a, **k: None)
    window = mw.MainWindow(DesignSession(), auto_run=False)
    window._on_nanovna_loaded(sweep)
    assert len(window._session.measurements) == 1
    assert window._session.measurements[0].name.startswith("NanoVNA")
    window.close()
    assert app is not None


def test_main_window_exports_measurement_with_metadata(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from filterdesk.gui import main_window as mw
    from filterdesk.io.touchstone import read_touchstone
    from filterdesk.services.measurements import MeasurementRecord
    from filterdesk.services.session import DesignSession
    from filterdesk.services.vna_measurement import read_vna_metadata

    app = QApplication.instance() or QApplication([])
    window = mw.MainWindow(DesignSession(), auto_run=False)
    record = MeasurementRecord.from_arrays(
        name="captured.s2p",
        frequency_hz=(100e6, 110e6, 120e6),
        s11=(0.1, 0.2, 0.3),
        s21=(0.9, 0.8, 0.7),
        s12=(0.9, 0.8, 0.7),
        s22=(0.1, 0.2, 0.3),
        metadata=VnaMeasurementMetadata(
            vna_model="NanoVNA",
            calibration="SOLT",
            reference_plane="connector",
        ),
    )
    window._session.add_measurement(record)
    path = tmp_path / "captured.s2p"
    monkeypatch.setattr(
        mw.QFileDialog,
        "getSaveFileName",
        lambda *args, **kwargs: (str(path), ""),
    )
    window._export_measurement(0)
    assert path.is_file()
    assert (tmp_path / "captured.s2p.vna.json").is_file()

    loaded = read_touchstone(path)
    assert loaded.frequency_hz == pytest.approx(record.frequency_hz)
    assert loaded.s[:, 1, 0] == pytest.approx(record.s21)
    metadata = read_vna_metadata(path)
    assert metadata.calibration == "SOLT"
    assert metadata.reference_plane == "connector"
    window.close()
    assert app is not None
