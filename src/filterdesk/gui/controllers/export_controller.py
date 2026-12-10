"""Export actions for the main window.

The controller owns the file dialogs and IO calls; ``MainWindow`` only wires
menu actions and status text.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QMessageBox, QWidget

from filterdesk.domain.naming import default_filename, default_stem
from filterdesk.gui.controllers.common import exc_text
from filterdesk.gui.i18n import tr
from filterdesk.gui.widgets import BuildSheetDialog
from filterdesk.io.build_sheet import write_build_sheet
from filterdesk.io.csv_export import export_csv
from filterdesk.io.qucs import write_qucs_schematic
from filterdesk.io.spice import write_ltspice_asc, write_spice_netlist
from filterdesk.io.touchstone import write_touchstone_s2p
from filterdesk.plotting import get_plot_backend
from filterdesk.services.session import DEFAULT_TITLE, DesignSession

_BUILD_SHEET_SUFFIXES: dict[str, tuple[str, ...]] = {
    "csv": (".csv",),
    "html": (".html", ".htm"),
    "md": (".md", ".markdown"),
}


def build_sheet_path(path: str, selected_filter: str) -> Path:
    """Align the export extension with the filter the user picked."""
    target = Path(path)
    suffix = target.suffix.lower()
    if selected_filter.startswith("All files"):
        if suffix in {s for group in _BUILD_SHEET_SUFFIXES.values() for s in group}:
            return target
        return target if suffix else target.with_suffix(".md")
    if "CSV" in selected_filter:
        allowed = _BUILD_SHEET_SUFFIXES["csv"]
    elif "HTML" in selected_filter:
        allowed = _BUILD_SHEET_SUFFIXES["html"]
    else:
        allowed = _BUILD_SHEET_SUFFIXES["md"]
    if suffix in allowed:
        return target
    return target.with_suffix(allowed[0])


class ExportController:
    """Export Smith/CSV/Touchstone/SPICE/LTspice/Qucs and build sheets."""

    def __init__(
        self,
        session_getter: Callable[[], DesignSession],
        parent: QWidget,
        *,
        set_status: Callable[[str], None],
        file_dialog: Callable[[], type[QFileDialog]] | None = None,
        build_sheet_dialog: Callable[[], type[BuildSheetDialog]] | None = None,
    ) -> None:
        self._session = session_getter
        self._parent = parent
        self._set_status = set_status
        self._file_dialog: Callable[[], type[QFileDialog]] = file_dialog or (
            lambda: QFileDialog
        )
        self._build_sheet_dialog: Callable[[], type[BuildSheetDialog]] = (
            build_sheet_dialog or (lambda: BuildSheetDialog)
        )

    def export_title(self) -> str:
        """Title for exported files: project name, else a spec-derived fallback."""
        session = self._session()
        title = session.title.strip()
        if title and title != DEFAULT_TITLE:
            return title
        return default_stem(session.spec)

    def export_smith_chart(self) -> None:
        session = self._session()
        result = session.analysis
        if result is None:
            QMessageBox.information(
                self._parent,
                tr("Export Smith chart"),
                tr("Analyze a design first (Design → Synthesize + Analyze)."),
            )
            return
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export Smith chart"),
            default_filename(session.spec, suffix=".png"),
            "PNG (*.png);;SVG (*.svg);;PDF (*.pdf)",
        )
        if not path:
            return
        if Path(path).suffix.lower() not in {
            ".png",
            ".svg",
            ".pdf",
            ".jpg",
            ".jpeg",
            ".tif",
            ".tiff",
        }:
            path += ".png"
        try:
            get_plot_backend().save_smith_chart(
                result,
                path,
                markers=session.markers,
                title="Smith chart — S11 / S22",
            )
            self._set_status(tr("Wrote {path}", path=path))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))

    def export_csv(self) -> None:
        session = self._session()
        result = session.analysis
        if result is None:
            QMessageBox.information(
                self._parent,
                tr("Export CSV"),
                tr("Analyze a design first (Design → Synthesize + Analyze)."),
            )
            return
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export CSV"),
            default_filename(session.spec, suffix=".csv"),
            "CSV (*.csv);;All files (*)",
        )
        if not path:
            return
        spec = session.spec
        try:
            export_csv(
                result,
                path,
                comment=(
                    f"family={spec.family.value} order={spec.order} "
                    f"{spec.response.value} backend={result.backend}"
                ),
            )
            self._set_status(tr("Wrote {path}", path=path))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))

    def export_touchstone(self) -> None:
        session = self._session()
        result = session.analysis
        if result is None:
            QMessageBox.information(
                self._parent,
                tr("Export Touchstone"),
                tr("Analyze a design first (Design → Synthesize + Analyze)."),
            )
            return
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export Touchstone (.s2p)"),
            default_filename(session.spec, suffix=".s2p"),
            "Touchstone (*.s2p);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".s2p"):
            path += ".s2p"
        spec = session.spec
        try:
            write_touchstone_s2p(
                result,
                path,
                comment=f"family={spec.family.value} order={spec.order}",
            )
            self._set_status(tr("Wrote {path}", path=path))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))

    def export_spice(self) -> None:
        session = self._session()
        circuit = session.circuit
        if circuit is None:
            QMessageBox.information(
                self._parent, tr("Export SPICE"), tr("Synthesize a circuit first.")
            )
            return
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export SPICE netlist"),
            default_filename(session.spec, suffix=".net"),
            "SPICE netlist (*.net *.cir);;All files (*)",
        )
        if not path:
            return
        try:
            write_spice_netlist(
                circuit,
                path,
                title=self.export_title(),
                ac=session.sweep,
            )
            self._set_status(tr("Wrote {path}", path=path))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))

    def export_asc(self) -> None:
        session = self._session()
        circuit = session.circuit
        if circuit is None:
            QMessageBox.information(
                self._parent, tr("Export LTspice"), tr("Synthesize a circuit first.")
            )
            return
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export LTspice schematic"),
            default_filename(session.spec, suffix=".asc"),
            "LTspice schematic (*.asc);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".asc"):
            path += ".asc"
        try:
            write_ltspice_asc(
                circuit,
                path,
                title=self.export_title(),
                ac=session.sweep,
            )
            self._set_status(tr("Wrote {path}", path=path))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))

    def export_qucs(self) -> None:
        session = self._session()
        circuit = session.circuit
        if circuit is None:
            QMessageBox.information(
                self._parent, tr("Export Qucs"), tr("Synthesize a circuit first.")
            )
            return
        path, _ = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export Qucs schematic"),
            default_filename(session.spec, suffix=".sch"),
            "Qucs schematic (*.sch);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".sch"):
            path += ".sch"
        try:
            write_qucs_schematic(
                circuit,
                path,
                title=self.export_title(),
                sweep=session.sweep,
            )
            self._set_status(tr("Wrote {path}", path=path))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))

    def export_build_sheet(self) -> None:
        session = self._session()
        circuit = session.circuit
        if circuit is None:
            QMessageBox.information(
                self._parent,
                tr("Export build sheet"),
                tr("Synthesize a circuit first."),
            )
            return
        options = self._build_sheet_dialog().ask(self._parent)
        if options is None:
            return
        series, group = options
        path, selected = self._file_dialog().getSaveFileName(
            self._parent,
            tr("Export build sheet / BOM"),
            default_filename(session.spec, suffix="_bom.md"),
            "Build sheet (*.md);;BOM CSV (*.csv);;HTML (*.html);;All files (*)",
        )
        if not path:
            return
        target = build_sheet_path(path, selected)
        tolerances = {
            ref: tol.tolerance_pct for ref, tol in session.element_tolerances.items()
        }
        try:
            write_build_sheet(
                circuit,
                target,
                spec=session.spec,
                tolerances=tolerances,
                stress=session.compute_stress(),
                power_w=session.power_w,
                harmonics=session.compute_harmonics(),
                title=self.export_title(),
                series=series,
                group=group,
            )
            self._set_status(tr("Wrote {path}", path=target))
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self._parent, tr("Export failed"), exc_text(exc))


__all__ = ["ExportController", "build_sheet_path"]
