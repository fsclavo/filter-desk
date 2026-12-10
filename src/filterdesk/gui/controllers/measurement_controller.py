"""Measurement import/history/export actions for the main window."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QThread
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox, QWidget

from filterdesk.gui.controllers.common import exc_text
from filterdesk.gui.i18n import tr
from filterdesk.gui.nanovna_dialog import NanoVnaDialog
from filterdesk.gui.panels.measurements_panel import MeasurementsPanel
from filterdesk.gui.panels.plot_panel import PlotPanel
from filterdesk.gui.widgets import MeasurementDetailsDialog
from filterdesk.gui.workers import start_import_thread
from filterdesk.io.touchstone import TouchstoneData, TouchstoneError
from filterdesk.services.compare import CompareError, compare_results
from filterdesk.services.measurements import MeasurementRecord, write_measurement
from filterdesk.services.nanovna import NanoVnaSweep
from filterdesk.services.session import DesignSession
from filterdesk.services.vna_measurement import (
    VnaMeasurementMetadata,
    read_vna_metadata,
)


class MeasurementController:
    """Own measured-data import, history actions and measurement export."""

    def __init__(
        self,
        *,
        session_getter: Callable[[], DesignSession],
        parent: QWidget,
        measurements_panel: MeasurementsPanel,
        plots: PlotPanel,
        measured_action: QAction,
        set_status: Callable[[str], None],
        run_vna_tuning: Callable[[], None],
        stop_thread: Callable[[QThread | None, int], None],
        file_dialog: Callable[[], type[QFileDialog]] | None = None,
    ) -> None:
        self._session = session_getter
        self._parent = parent
        self._measurements_panel = measurements_panel
        self._plots = plots
        self._measured_action = measured_action
        self._set_status = set_status
        self._run_vna_tuning = run_vna_tuning
        self._stop_thread = stop_thread
        self._file_dialog: Callable[[], type[QFileDialog]] = file_dialog or (
            lambda: QFileDialog
        )
        self._import_thread: QThread | None = None

    def import_touchstone(self) -> None:
        path, _ = self._file_dialog().getOpenFileName(
            self._parent,
            tr("Import Touchstone"),
            "",
            "Touchstone (*.s1p *.s2p *.s3p *.snp *.ts);;All files (*)",
        )
        if not path:
            return
        self._stop_thread(self._import_thread, 500)
        thread, _worker = start_import_thread(
            path, self.on_touchstone_loaded, self.on_touchstone_failed
        )
        self._import_thread = thread
        thread.start()
        self._set_status(tr("Importing measured data…"))

    def on_touchstone_loaded(self, data: object) -> None:
        assert isinstance(data, TouchstoneData)
        name = Path(data.source).name if data.source else "measured"
        try:
            data.to_analysis_result()
        except TouchstoneError as exc:
            QMessageBox.information(
                self._parent,
                tr("Import Touchstone"),
                f"Loaded {name}\n{data.summary()}\n\n"
                f"Compare/overlay currently supports 2-port data only ({exc}).",
            )
            return
        metadata = VnaMeasurementMetadata()
        if data.source:
            try:
                metadata = read_vna_metadata(data.source)
            except (OSError, ValueError):
                pass
        self.store_measurement(data, name, metadata, tr("Import Touchstone"))

    def import_nanovna(self) -> None:
        session = self._session()
        dialog = NanoVnaDialog(self._parent, session.sweep)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        sweep = dialog.sweep
        if sweep is None:
            return
        self.on_nanovna_loaded(sweep)

    def on_nanovna_loaded(self, sweep: NanoVnaSweep) -> None:
        self.store_measurement(
            sweep.data, sweep.name, sweep.metadata, tr("NanoVNA sweep")
        )

    def store_measurement(
        self,
        data: TouchstoneData,
        name: str,
        metadata: VnaMeasurementMetadata,
        title: str,
    ) -> None:
        session = self._session()
        result = data.to_analysis_result()
        record = MeasurementRecord.from_arrays(
            name=name,
            source=data.source or "",
            z0_ohm=data.z0_ohm,
            frequency_hz=data.frequency_hz,
            s11=data.s[:, 0, 0],
            s21=data.s[:, 1, 0],
            s12=data.s[:, 0, 1],
            s22=data.s[:, 1, 1],
            metadata=metadata,
        )
        session.add_measurement(record)
        self._measurements_panel.set_records(
            session.measurements, session.active_measurement
        )
        self._plots.set_measured(session.measured, session.measured_name or "")
        self._measured_action.setChecked(True)
        detail = f"Imported measured data from {name}\n{data.summary()}"
        if metadata.summary():
            detail += f"\n{metadata.summary()}"
        if session.analysis is not None:
            try:
                cmp = compare_results(session.analysis, result)
            except CompareError as exc:
                detail += f"\n\nCompare unavailable: {exc}"
            else:
                detail += f"\n\nCompare (overlap band):\n{cmp.summary()}"
        self._set_status(f"Imported {name}: {data.summary()}")
        QMessageBox.information(self._parent, title, detail)

    def use_measurement(self, index: int) -> None:
        session = self._session()
        try:
            session.activate_measurement(index)
        except IndexError:
            return
        self._measurements_panel.set_records(
            session.measurements, session.active_measurement
        )
        self._plots.set_measured(session.measured, session.measured_name or "")
        self._measured_action.setChecked(True)
        self._set_status(
            tr(
                "Active measurement: {name}",
                name=session.measured_name or "",
            )
        )

    def show_measurement_details(self, index: int) -> None:
        session = self._session()
        if not 0 <= index < len(session.measurements):
            return
        dialog = MeasurementDetailsDialog(
            session.measurements[index],
            session.analysis,
            self._parent,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        updated = dialog.updated_record()
        session.measurements[index] = updated
        if session.active_measurement == index:
            session.activate_measurement(index)
        else:
            session.dirty = True
        self._measurements_panel.set_records(
            session.measurements, session.active_measurement
        )
        self._set_status(tr("Updated measurement metadata: {name}", name=updated.name))

    def export_measurement(self, index: int) -> None:
        session = self._session()
        if not 0 <= index < len(session.measurements):
            return
        record = session.measurements[index]
        default_name = "".join(
            char if char.isalnum() or char in "-_." else "_" for char in record.name
        )
        if not default_name.lower().endswith(".s2p"):
            default_name += ".s2p"
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export measurement (.s2p)…"),
            default_name,
            "Touchstone (*.s2p);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".s2p"):
            path += ".s2p"
        try:
            target, sidecar = write_measurement(record, path)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))
            return
        self._set_status(
            tr("Wrote {path} and {metadata}", path=target, metadata=sidecar)
        )

    def tune_measurement(self, index: int) -> None:
        session = self._session()
        if not 0 <= index < len(session.measurements):
            return
        self.use_measurement(index)
        self._run_vna_tuning()

    def delete_measurement(self, index: int) -> None:
        session = self._session()
        try:
            session.remove_measurement(index)
        except IndexError:
            return
        self._measurements_panel.set_records(
            session.measurements, session.active_measurement
        )
        self._plots.set_measured(session.measured, session.measured_name or "")

    def clear_measurements(self) -> None:
        session = self._session()
        if not session.measurements:
            return
        answer = QMessageBox.question(
            self._parent,
            tr("Clear measurements"),
            tr("Delete all stored measurements from this project?"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        session.clear_measurements()
        self._measurements_panel.set_records([], None)
        self._plots.set_measured(None, "")
        self._measured_action.setChecked(False)

    def on_touchstone_failed(self, message: str) -> None:
        QMessageBox.critical(self._parent, tr("Import Touchstone"), message)

    def stop_pending_import(self) -> None:
        self._stop_thread(self._import_thread, 500)


__all__ = ["MeasurementController"]
