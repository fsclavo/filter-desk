"""Response plots using PyQtGraph with cursor, markers, limits, and Smith."""

from __future__ import annotations

from html import escape
from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QEvent, QObject, QPoint, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMenu,
    QSizePolicy,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from filterdesk.analysis.derived import group_delay_s, mag_db, phase_deg, vswr
from filterdesk.analysis.types import AnalysisResult
from filterdesk.confidence import ConfidenceItem
from filterdesk.domain.overlays import LimitMetric, LimitRegion, Marker
from filterdesk.domain.units import format_engineering
from filterdesk.gui.i18n import tr
from filterdesk.gui.panels.smith_chart import SmithChartWidget
from filterdesk.gui.plot_axes import freq_plot as _freq_plot
from filterdesk.gui.theme import (
    ThemeColors,
    apply_plot_font,
    apply_plot_theme,
)
from filterdesk.gui.widgets import ConfidenceStrip
from filterdesk.services.compare import measured_at_frequency, wrap_degrees

if TYPE_CHECKING:
    from filterdesk.montecarlo import MonteCarloResult



_MARKER_COLORS = (
    "#ff7f0e",
    "#17becf",
    "#bcbd22",
    "#e377c2",
    "#8c564b",
    "#7f7f7f",
    "#aec7e8",
    "#ffbb78",
)


class PlotPanel(QWidget):
    cursor_frequency_changed = Signal(float)  # Hz at last mouse snap
    markers_changed = Signal(object)  # list[Marker] after a drag finishes

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        pg.setConfigOptions(antialias=True)
        self._result: AnalysisResult | None = None
        self._measured: AnalysisResult | None = None
        self._measured_name = ""
        self._show_measured = True
        self._measured_legend_visible = True
        self._mc_result: MonteCarloResult | None = None
        self._show_mc = True
        self._harmonic_freqs: list[float] = []
        self._harmonic_lines: list[pg.InfiniteLine] = []
        self._show_harmonics = True
        self._freq = np.array([], dtype=float)
        self._s21_db = np.array([], dtype=float)
        self._s11_db = np.array([], dtype=float)
        self._vswr = np.array([], dtype=float)
        self._gd = np.array([], dtype=float)
        self._phase21 = np.array([], dtype=float)
        self._phase11 = np.array([], dtype=float)
        self._s22_db = np.array([], dtype=float)
        self._s12_db = np.array([], dtype=float)
        self._zin_abs = np.array([], dtype=float)
        self._zin_re = np.array([], dtype=float)
        self._zin_im = np.array([], dtype=float)
        self._zout_abs = np.array([], dtype=float)
        self._cursor_freq_hz: float | None = None
        self._markers: list[Marker] = []
        self._limits: list[LimitRegion] = []
        self._marker_items: list[list[pg.InfiniteLine]] = []
        self._limit_items: list[tuple[pg.PlotWidget, pg.GraphicsObject]] = []
        self._marker_syncing = False
        self._drag_marker_index: int | None = None
        self._drag_start_freq: float | None = None

        self._tabs = QTabWidget()
        self._mag = _freq_plot("|S21| / |S11| (dB)")
        self._mag.setLabel("left", tr("Magnitude"), units="dB")
        self._mag.addLegend()
        self._curve_s21 = self._mag.plot(pen=pg.mkPen("#1f77b4", width=2), name="S21")
        self._curve_s11 = self._mag.plot(pen=pg.mkPen("#d62728", width=2), name="S11")
        dash = Qt.PenStyle.DashLine
        self._curve_s21_meas = self._mag.plot(
            pen=pg.mkPen("#1f77b4", width=1.4, style=dash), name=tr("S21 meas")
        )
        self._curve_s11_meas = self._mag.plot(
            pen=pg.mkPen("#d62728", width=1.4, style=dash), name=tr("S11 meas")
        )
        self._curve_mc_min = self._mag.plot(
            pen=pg.mkPen("#7f7f7f", width=1, style=dash)
        )
        self._curve_mc_max = self._mag.plot(
            pen=pg.mkPen("#7f7f7f", width=1, style=dash)
        )
        self._mc_fill: pg.FillBetweenItem | None = None

        self._vswr_plot = _freq_plot("VSWR")
        self._vswr_plot.setLabel("left", "VSWR")
        self._curve_vswr = self._vswr_plot.plot(pen=pg.mkPen("#2ca02c", width=2))
        self._curve_vswr_meas = self._vswr_plot.plot(
            pen=pg.mkPen("#2ca02c", width=1.4, style=dash)
        )

        self._gd_plot = _freq_plot(tr("Group delay"))
        self._gd_plot.setLabel("left", tr("Group delay"), units="s")
        self._curve_gd = self._gd_plot.plot(pen=pg.mkPen("#9467bd", width=2))

        self._phase_plot = _freq_plot(tr("Phase"))
        self._phase_plot.setLabel("left", tr("Phase"), units="deg")
        self._phase_plot.addLegend()
        self._curve_phase21 = self._phase_plot.plot(
            pen=pg.mkPen("#1f77b4", width=2), name="∠S21"
        )
        self._curve_phase11 = self._phase_plot.plot(
            pen=pg.mkPen("#d62728", width=2), name="∠S11"
        )
        self._curve_phase21_meas = self._phase_plot.plot(
            pen=pg.mkPen("#1f77b4", width=1.4, style=dash), name=tr("∠S21 meas")
        )
        self._curve_phase11_meas = self._phase_plot.plot(
            pen=pg.mkPen("#d62728", width=1.4, style=dash), name=tr("∠S11 meas")
        )

        self._rev_plot = _freq_plot("|S22| / |S12| (dB)")
        self._rev_plot.setLabel("left", tr("Magnitude"), units="dB")
        self._rev_plot.addLegend()
        self._curve_s22 = self._rev_plot.plot(
            pen=pg.mkPen("#ff7f0e", width=2), name="S22"
        )
        self._curve_s12 = self._rev_plot.plot(
            pen=pg.mkPen("#17becf", width=2), name="S12"
        )
        self._curve_s22_meas = self._rev_plot.plot(
            pen=pg.mkPen("#ff7f0e", width=1.4, style=dash), name=tr("S22 meas")
        )
        self._curve_s12_meas = self._rev_plot.plot(
            pen=pg.mkPen("#17becf", width=1.4, style=dash), name=tr("S12 meas")
        )

        self._z_plot = _freq_plot(tr("Impedance"))
        self._z_plot.setLabel("left", tr("Impedance"), units="Ω")
        self._z_plot.addLegend()
        self._curve_zin_abs = self._z_plot.plot(
            pen=pg.mkPen("#1f77b4", width=2), name="|Zin|"
        )
        self._curve_zin_re = self._z_plot.plot(
            pen=pg.mkPen("#d62728", width=1.6), name="Re(Zin)"
        )
        self._curve_zin_im = self._z_plot.plot(
            pen=pg.mkPen("#2ca02c", width=1.6), name="Im(Zin)"
        )
        self._curve_zout_abs = self._z_plot.plot(
            pen=pg.mkPen("#9467bd", width=1.6, style=dash), name="|Zout|"
        )
        self._curve_zin_abs_meas = self._z_plot.plot(
            pen=pg.mkPen("#1f77b4", width=1.2, style=dash), name=tr("|Zin| meas")
        )

        self._smith = SmithChartWidget()
        self._smith.cursor_frequency_changed.connect(self._on_smith_cursor)
        self._smith.markers_moving.connect(self._on_smith_markers_moving)
        self._smith.markers_changed.connect(self._on_smith_markers_changed)

        self._plots = (
            self._mag,
            self._rev_plot,
            self._phase_plot,
            self._vswr_plot,
            self._gd_plot,
            self._z_plot,
        )
        self._cursors: list[pg.InfiniteLine] = []
        for plot in self._plots:
            plot.setLogMode(x=True, y=False)
            vline = pg.InfiniteLine(
                angle=90,
                movable=False,
                pen=pg.mkPen("#cccccc", width=1, style=Qt.PenStyle.DashLine),
            )
            vline.setVisible(False)
            plot.addItem(vline)
            self._cursors.append(vline)
            proxy = pg.SignalProxy(
                plot.scene().sigMouseMoved,
                rateLimit=40,
                slot=lambda evt, p=plot: self._on_mouse_moved(p, evt),
            )
            plot._filterdesk_proxy = proxy

        self._tabs.addTab(self._mag, tr("Magnitude"))
        self._tabs.addTab(self._rev_plot, "S12 / S22")
        self._tabs.addTab(self._phase_plot, tr("Phase"))
        self._tabs.addTab(self._vswr_plot, "VSWR")
        self._tabs.addTab(self._gd_plot, tr("Group delay"))
        self._tabs.addTab(self._z_plot, tr("Impedance"))
        self._tabs.addTab(self._smith, "Smith")
        tab_tips = (
            tr("Transmission and reflection magnitude versus frequency."),
            tr("Reverse transmission (S12) and output reflection (S22)."),
            tr("S21 and S11 phase versus frequency."),
            tr("Input voltage standing-wave ratio (VSWR)."),
            tr("Group delay from the slope of S21 phase (-dφ/dω)."),
            tr("Input and output impedance versus frequency."),
            tr("Smith chart of S11 (and S22 for 2-port data)."),
        )
        for index, tip in enumerate(tab_tips):
            self._tabs.setTabToolTip(index, tip)
        self._tabs.currentChanged.connect(self._on_tab_changed)

        self._readout = QLabel(
            tr(
                "Move the mouse over a plot to read values; "
                "drag marker lines to move them."
            )
        )
        self._readout_full_text = self._readout.text()
        self._readout_details_text = self._readout_full_text
        self._readout.setWordWrap(False)
        self._readout.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed
        )
        self._readout.installEventFilter(self)
        self._readout.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._readout.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self._readout.customContextMenuRequested.connect(
            self._show_readout_menu
        )

        self._confidence_strip = ConfidenceStrip()
        layout = QVBoxLayout(self)
        layout.addWidget(self._confidence_strip)
        layout.addWidget(self._tabs)
        layout.addWidget(self._readout)
        self._apply_measured_legend(False)

    def cursor_frequency_hz(self) -> float | None:
        return self._cursor_freq_hz

    def set_markers(self, markers: list[Marker]) -> None:
        self._markers = list(markers)
        self._redraw_markers()
        self._smith.set_markers(markers)

    def set_limits(self, limits: list[LimitRegion]) -> None:
        self._limits = list(limits)
        self._redraw_limits()
        self._smith.set_limits(limits)

    def set_measured(self, result: AnalysisResult | None, name: str = "") -> None:
        self._measured = result
        self._measured_name = name or ""
        self._update_measured()

    def set_measured_visible(self, visible: bool) -> None:
        self._show_measured = bool(visible)
        self._update_measured()

    def has_measured(self) -> bool:
        return self._measured is not None

    def set_monte_carlo(self, result: MonteCarloResult | None) -> None:
        self._mc_result = result
        self._update_monte_carlo()

    def set_monte_carlo_visible(self, visible: bool) -> None:
        self._show_mc = bool(visible)
        self._update_monte_carlo()

    def has_monte_carlo(self) -> bool:
        return self._mc_result is not None

    def set_harmonics(self, frequencies_hz: list[float]) -> None:
        self._harmonic_freqs = list(frequencies_hz)
        self._redraw_harmonics()

    def set_harmonics_visible(self, visible: bool) -> None:
        self._show_harmonics = bool(visible)
        self._redraw_harmonics()

    def set_confidence_items(self, items: tuple[ConfidenceItem, ...]) -> None:
        self._confidence_strip.set_items(items)

    def set_theme(self, colors: ThemeColors) -> None:
        """Apply theme colours to every plot and the Smith chart."""
        for plot in self._plots:
            apply_plot_theme(plot, colors)
        self._smith.set_theme(colors)

    def set_font(self, font: QFont) -> None:
        """Scale plot titles, axes, ticks, legends and the readout."""
        for plot in self._plots:
            apply_plot_font(plot, font)
        self._smith.set_font(font)
        self._elide_readout()

    def _redraw_harmonics(self) -> None:
        for line in self._harmonic_lines:
            self._mag.removeItem(line)
        self._harmonic_lines.clear()
        if not self._show_harmonics:
            return
        pen = pg.mkPen("#ff9f1c", width=1, style=Qt.PenStyle.DotLine)
        for freq in self._harmonic_freqs:
            if not np.isfinite(freq) or freq <= 0.0:
                continue
            line = pg.InfiniteLine(angle=90, movable=False, pen=pen)
            line.setPos(float(np.log10(freq)))  # magnitude plot uses a log x-axis
            self._mag.addItem(line)
            self._harmonic_lines.append(line)

    def _update_monte_carlo(self) -> None:
        mc = self._mc_result
        if mc is None or not self._show_mc:
            if self._mc_fill is not None:
                self._mag.removeItem(self._mc_fill)
                self._mc_fill = None
            empty = np.array([], dtype=float)
            self._curve_mc_min.setData(empty, empty)
            self._curve_mc_max.setData(empty, empty)
            return
        if self._mc_fill is None:
            self._mc_fill = pg.FillBetweenItem(
                self._curve_mc_min,
                self._curve_mc_max,
                brush=pg.mkBrush(127, 127, 127, 55),
            )
            self._mag.addItem(self._mc_fill)
        f = np.asarray(mc.frequency_hz, dtype=float)
        self._curve_mc_min.setData(f, np.asarray(mc.s21_db_min, dtype=float))
        self._curve_mc_max.setData(f, np.asarray(mc.s21_db_max, dtype=float))
        self._mc_fill.setVisible(True)

    def _measured_readout_bits(
        self,
        freq_hz: float,
        *,
        s21: float,
        s11: float,
        vswr_value: float,
        phase21: float,
    ) -> str:
        if self._measured is None or not self._show_measured:
            return ""
        sample = measured_at_frequency(self._measured, freq_hz)
        if sample is None:
            return tr("   | meas: —")
        return tr(
            "   | meas: S21={s21:.2f} dB (Δ{ds21:+.2f}), "
            "S11={s11:.2f} dB (Δ{ds11:+.2f}), "
            "VSWR={vswr:.3f} (Δ{dvswr:+.3f}), "
            "∠S21={phase:.1f}° (Δ{dphase:+.1f}°)",
            s21=sample.s21_db,
            ds21=s21 - sample.s21_db,
            s11=sample.s11_db,
            ds11=s11 - sample.s11_db,
            vswr=sample.vswr,
            dvswr=vswr_value - sample.vswr,
            phase=sample.phase_s21_deg,
            dphase=wrap_degrees(phase21 - sample.phase_s21_deg),
        )

    def _mc_readout_bits(self, freq_hz: float) -> str:
        """Cursor readout segment for the Monte-Carlo envelope at ``freq_hz``."""
        mc = self._mc_result
        if mc is None or not self._show_mc:
            return ""
        f_mc = np.asarray(mc.frequency_hz, dtype=float)
        if not f_mc.size:
            return ""
        j = int(np.argmin(np.abs(f_mc - freq_hz)))
        lo = float(mc.s21_db_min[j])
        hi = float(mc.s21_db_max[j])
        return tr(
            "   | MC S21 {lo:.3f} … {hi:.3f} dB (spread {spread:.3f}, "
            "p05…p95 {p05:.3f}…{p95:.3f})",
            lo=lo,
            hi=hi,
            spread=hi - lo,
            p05=float(mc.s21_db_p05[j]),
            p95=float(mc.s21_db_p95[j]),
        )

    def _apply_measured_legend(self, visible: bool) -> None:
        """Show the "meas" legend entries only when measured data is displayed."""
        if visible == self._measured_legend_visible:
            return
        self._measured_legend_visible = visible
        entries = (
            (
                self._mag,
                (
                    (self._curve_s21_meas, "S21 meas"),
                    (self._curve_s11_meas, "S11 meas"),
                ),
            ),
            (
                self._phase_plot,
                (
                    (self._curve_phase21_meas, "∠S21 meas"),
                    (self._curve_phase11_meas, "∠S11 meas"),
                ),
            ),
            (
                self._rev_plot,
                (
                    (self._curve_s22_meas, "S22 meas"),
                    (self._curve_s12_meas, "S12 meas"),
                ),
            ),
            (
                self._z_plot,
                ((self._curve_zin_abs_meas, "|Zin| meas"),),
            ),
        )
        for plot, items in entries:
            legend = plot.plotItem.legend
            if legend is None:
                continue
            for curve, name in items:
                if visible:
                    legend.addItem(curve, name)
                else:
                    legend.removeItem(curve)

    def _update_measured(self) -> None:
        empty = np.array([], dtype=float)
        measured = self._measured
        self._apply_measured_legend(measured is not None and self._show_measured)
        if measured is None or not self._show_measured:
            self._curve_s21_meas.setData(empty, empty)
            self._curve_s11_meas.setData(empty, empty)
            self._curve_vswr_meas.setData(empty, empty)
            self._curve_phase21_meas.setData(empty, empty)
            self._curve_phase11_meas.setData(empty, empty)
            self._curve_s22_meas.setData(empty, empty)
            self._curve_s12_meas.setData(empty, empty)
            self._curve_zin_abs_meas.setData(empty, empty)
            self._smith.set_measured_s_params(empty, empty, None)
            return
        fm = np.asarray(measured.frequency_hz, dtype=float)
        self._curve_s21_meas.setData(fm, np.asarray(mag_db(measured.s21)))
        self._curve_s11_meas.setData(fm, np.asarray(mag_db(measured.s11)))
        self._curve_vswr_meas.setData(fm, np.asarray(vswr(measured)))
        self._curve_phase21_meas.setData(fm, np.asarray(phase_deg(measured.s21)))
        self._curve_phase11_meas.setData(fm, np.asarray(phase_deg(measured.s11)))
        self._curve_s22_meas.setData(fm, np.asarray(mag_db(measured.s22)))
        self._curve_s12_meas.setData(fm, np.asarray(mag_db(measured.s12)))
        self._curve_zin_abs_meas.setData(fm, np.asarray(np.abs(measured.zin_ohm)))
        self._smith.set_measured_s_params(fm, measured.s11, measured.s22)

    def frequency_range(self) -> tuple[float, float] | None:
        """First/last frequency of the current result, if any."""
        if self._freq.size < 2:
            return None
        return float(self._freq[0]), float(self._freq[-1])

    def auto_range(self) -> None:
        """Fit every Cartesian plot once without leaving auto-range latched."""
        if not self.isVisible():
            return
        for plot in self._plots:
            plot.getViewBox().autoRange(padding=0.05)

    def set_result(self, result: AnalysisResult | None) -> None:
        self._result = result
        if result is None:
            empty = np.array([])
            self._freq = empty
            self._s21_db = empty
            self._s11_db = empty
            self._vswr = empty
            self._gd = empty
            self._phase21 = empty
            self._phase11 = empty
            self._s22_db = empty
            self._s12_db = empty
            self._zin_abs = empty
            self._zin_re = empty
            self._zin_im = empty
            self._zout_abs = empty
            self._curve_s21.setData(empty, empty)
            self._curve_s11.setData(empty, empty)
            self._curve_vswr.setData(empty, empty)
            self._curve_gd.setData(empty, empty)
            self._curve_phase21.setData(empty, empty)
            self._curve_phase11.setData(empty, empty)
            self._curve_s22.setData(empty, empty)
            self._curve_s12.setData(empty, empty)
            self._curve_zin_abs.setData(empty, empty)
            self._curve_zin_re.setData(empty, empty)
            self._curve_zin_im.setData(empty, empty)
            self._curve_zout_abs.setData(empty, empty)
            self._smith.clear()
            for cursor in self._cursors:
                cursor.setVisible(False)
            self._set_readout(tr("No analysis result."))
            self._redraw_markers()
            self._redraw_limits()
            self._update_measured()
            return

        for cursor in self._cursors:
            cursor.setVisible(False)
        self._cursor_freq_hz = None
        f = np.asarray(result.frequency_hz, dtype=float)
        self._freq = f
        self._s21_db = np.asarray(mag_db(result.s21), dtype=float)
        self._s11_db = np.asarray(mag_db(result.s11), dtype=float)
        self._vswr = np.asarray(vswr(result), dtype=float)
        self._gd = np.asarray(
            group_delay_s(result.frequency_hz, result.s21), dtype=float
        )
        self._phase21 = np.asarray(phase_deg(result.s21), dtype=float)
        self._phase11 = np.asarray(phase_deg(result.s11), dtype=float)
        self._s22_db = np.asarray(mag_db(result.s22), dtype=float)
        self._s12_db = np.asarray(mag_db(result.s12), dtype=float)
        zin = np.asarray(result.zin_ohm, dtype=complex)
        zout = np.asarray(result.zout_ohm, dtype=complex)
        self._zin_abs = np.asarray(np.abs(zin), dtype=float)
        self._zin_re = np.asarray(zin.real, dtype=float)
        self._zin_im = np.asarray(zin.imag, dtype=float)
        self._zout_abs = np.asarray(np.abs(zout), dtype=float)
        self._curve_s21.setData(f, self._s21_db)
        self._curve_s11.setData(f, self._s11_db)
        self._curve_vswr.setData(f, self._vswr)
        self._curve_gd.setData(f, self._gd)
        self._curve_phase21.setData(f, self._phase21)
        self._curve_phase11.setData(f, self._phase11)
        self._curve_s22.setData(f, self._s22_db)
        self._curve_s12.setData(f, self._s12_db)
        self._curve_zin_abs.setData(f, self._zin_abs)
        self._curve_zin_re.setData(f, self._zin_re)
        self._curve_zin_im.setData(f, self._zin_im)
        self._curve_zout_abs.setData(f, self._zout_abs)
        self._smith.set_s_params(
            f,
            result.s11,
            result.s22,
            z0_source_ohm=result.z0_source_ohm,
            z0_load_ohm=result.z0_load_ohm,
        )
        self._smith.set_markers(self._markers)
        details = tr(
            "Move the mouse over a plot to read frequency and values "
            "(snaps to nearest sweep point). Drag marker lines or Smith "
            "spots to move them; bind a marker to a landmark (cutoff / "
            "f_center / bandwidth) in the Markers dock to retune the design "
            "by dragging. Smith: S11 red, S22 blue; green/purple = S11 "
            "start/stop."
        )
        if self._measured is not None and self._show_measured:
            label = self._measured_name or "measured"
            details += tr("  Dashed = {label} overlay.", label=label)
        if self._mc_result is not None and self._show_mc:
            details += tr("  Grey band = Monte-Carlo envelope (hover for min…max).")
        self._set_readout(
            tr(
                "Move the mouse over a plot to read values; "
                "drag marker lines to move them."
            ),
            details,
        )
        self._redraw_markers()
        self._redraw_limits()
        self._update_measured()

    def _x_pos(self, freq_hz: float, plot: pg.PlotWidget) -> float:
        log_x = bool(plot.getPlotItem().getAxis("bottom").logMode)
        return float(np.log10(freq_hz)) if log_x else float(freq_hz)

    def _view_x_to_freq(self, x_view: float, plot: pg.PlotWidget) -> float | None:
        log_x = bool(plot.getPlotItem().getAxis("bottom").logMode)
        freq = 10.0**x_view if log_x else x_view
        if not np.isfinite(freq) or freq <= 0.0:
            return None
        if self._freq.size:
            idx = int(np.argmin(np.abs(self._freq - freq)))
            return float(self._freq[idx])
        return float(freq)

    def _plot_for_line(self, line: pg.InfiniteLine) -> pg.PlotWidget:
        scene = line.scene()
        for plot in self._plots:
            if plot.scene() is scene:
                return plot
        return self._plots[0]

    def _sync_cartesian_marker_positions(self, markers: list[Marker]) -> None:
        self._markers = list(markers)
        if len(self._marker_items) != len(self._markers):
            self._redraw_markers()
            return
        self._marker_syncing = True
        try:
            for index, marker in enumerate(self._markers):
                for plot, line in zip(
                    self._plots, self._marker_items[index], strict=True
                ):
                    line.setPos(self._x_pos(marker.frequency_hz, plot))
        finally:
            self._marker_syncing = False

    def _on_smith_markers_moving(self, markers: object) -> None:
        if self._marker_syncing:
            return
        assert isinstance(markers, list)
        self._sync_cartesian_marker_positions(markers)

    def _on_smith_markers_changed(self, markers: object) -> None:
        if self._marker_syncing:
            return
        assert isinstance(markers, list)
        self._sync_cartesian_marker_positions(markers)
        self.markers_changed.emit(list(self._markers))

    def _apply_marker_frequency(self, index: int, freq_hz: float) -> None:
        old = self._markers[index]
        self._markers[index] = Marker(
            id=old.id,
            frequency_hz=freq_hz,
            label=old.label,
            landmark=old.landmark,
        )
        self._marker_syncing = True
        try:
            for plot, line in zip(self._plots, self._marker_items[index], strict=True):
                line.setPos(self._x_pos(freq_hz, plot))
        finally:
            self._marker_syncing = False
        self._smith.set_markers(self._markers)
        self._cursor_freq_hz = freq_hz
        self.cursor_frequency_changed.emit(freq_hz)

    def _on_marker_line_moved(self, line: pg.InfiniteLine) -> None:
        if self._marker_syncing:
            return
        index = getattr(line, "_filterdesk_marker_index", None)
        if not isinstance(index, int) or not (0 <= index < len(self._markers)):
            return
        if self._drag_marker_index is None:
            self._drag_marker_index = index
            self._drag_start_freq = self._markers[index].frequency_hz
        plot = self._plot_for_line(line)
        freq = self._view_x_to_freq(float(line.value()), plot)
        if freq is None:
            return
        self._apply_marker_frequency(index, freq)

    def _on_marker_line_finished(self, line: pg.InfiniteLine) -> None:
        if self._marker_syncing:
            return
        self._on_marker_line_moved(line)
        index = self._drag_marker_index
        start = self._drag_start_freq
        self._drag_marker_index = None
        self._drag_start_freq = None
        if index is None or start is None:
            return
        if index >= len(self._markers):
            return
        new_freq = self._markers[index].frequency_hz
        if abs(new_freq - start) <= max(1e-12, 1e-15 * max(abs(start), abs(new_freq))):
            return
        self.markers_changed.emit(list(self._markers))

    def _redraw_markers(self) -> None:
        for group in self._marker_items:
            for item in group:
                for plot in self._plots:
                    plot.removeItem(item)
        self._marker_items.clear()
        self._drag_marker_index = None
        self._drag_start_freq = None
        for i, marker in enumerate(self._markers):
            color = _MARKER_COLORS[i % len(_MARKER_COLORS)]
            lines: list[pg.InfiniteLine] = []
            for plot in self._plots:
                line = pg.InfiniteLine(
                    pos=self._x_pos(marker.frequency_hz, plot),
                    angle=90,
                    movable=True,
                    pen=pg.mkPen(color, width=1.5),
                    label=marker.id if plot is self._mag else None,
                    labelOpts={"position": 0.92, "color": color},
                )
                line._filterdesk_marker_index = i
                line.sigPositionChanged.connect(self._on_marker_line_moved)
                line.sigPositionChangeFinished.connect(self._on_marker_line_finished)
                plot.addItem(line)
                lines.append(line)
            self._marker_items.append(lines)

    def _redraw_limits(self) -> None:
        for plot, item in self._limit_items:
            plot.removeItem(item)
        self._limit_items.clear()
        for lim in self._limits:
            if not lim.enabled:
                continue
            if lim.metric in (LimitMetric.S21_DB, LimitMetric.S11_DB):
                plot = self._mag
                x0 = self._x_pos(lim.f_low_hz, plot)
                x1 = self._x_pos(lim.f_high_hz, plot)
                region = pg.LinearRegionItem(
                    values=(x0, x1),
                    movable=False,
                    brush=pg.mkBrush(255, 200, 0, 40),
                    pen=pg.mkPen("#ffbb00", width=1),
                )
                region.setZValue(-10)
                plot.addItem(region)
                self._limit_items.append((plot, region))
                for y in (lim.y_max, lim.y_min):
                    if y is None:
                        continue
                    h = pg.InfiniteLine(
                        pos=y,
                        angle=0,
                        movable=False,
                        pen=pg.mkPen("#ff9900", width=1, style=Qt.PenStyle.DotLine),
                    )
                    plot.addItem(h)
                    self._limit_items.append((plot, h))
            elif lim.metric == LimitMetric.VSWR:
                plot = self._vswr_plot
                x0 = self._x_pos(lim.f_low_hz, plot)
                x1 = self._x_pos(lim.f_high_hz, plot)
                region = pg.LinearRegionItem(
                    values=(x0, x1),
                    movable=False,
                    brush=pg.mkBrush(255, 200, 0, 40),
                )
                plot.addItem(region)
                self._limit_items.append((plot, region))
                for y in (lim.y_max, lim.y_min):
                    if y is None:
                        continue
                    h = pg.InfiniteLine(
                        pos=y,
                        angle=0,
                        movable=False,
                        pen=pg.mkPen("#ff9900", width=1, style=Qt.PenStyle.DotLine),
                    )
                    plot.addItem(h)
                    self._limit_items.append((plot, h))

    def _on_smith_cursor(self, f_hz: float) -> None:
        self._cursor_freq_hz = float(f_hz)
        self.cursor_frequency_changed.emit(float(f_hz))
        if self._freq.size == 0:
            return
        idx = int(np.argmin(np.abs(self._freq - f_hz)))
        x_cursor = float(np.log10(self._freq[idx]))
        for cursor in self._cursors:
            cursor.setPos(x_cursor)
            cursor.setVisible(True)
        self._set_smith_readout(idx)

    def _on_mouse_moved(self, plot: pg.PlotWidget, event: object) -> None:
        if self._freq.size == 0:
            return
        if isinstance(event, tuple) and event:
            pos = event[0]
        else:
            pos = event
        if not hasattr(pos, "x"):
            return
        mouse_point = plot.plotItem.vb.mapSceneToView(pos)
        x_view = float(mouse_point.x())
        log_x = bool(plot.getPlotItem().getAxis("bottom").logMode)
        freq = 10.0**x_view if log_x else x_view
        if not np.isfinite(freq) or freq <= 0.0:
            return
        idx = int(np.argmin(np.abs(self._freq - freq)))
        f_hz = float(self._freq[idx])
        self._cursor_freq_hz = f_hz
        self.cursor_frequency_changed.emit(f_hz)
        x_cursor = float(np.log10(f_hz)) if log_x else f_hz
        for cursor in self._cursors:
            cursor.setPos(x_cursor)
            cursor.setVisible(True)

        self._set_cursor_readout(idx)

    def _on_tab_changed(self, _index: int) -> None:
        if self._cursor_freq_hz is None or self._freq.size == 0:
            return
        idx = int(np.argmin(np.abs(self._freq - self._cursor_freq_hz)))
        self._set_cursor_readout(idx)

    def _set_cursor_readout(self, idx: int) -> None:
        if not 0 <= idx < self._freq.size:
            return
        if self._tabs.currentWidget() is self._smith:
            self._set_smith_readout(idx)
            return
        compact, full = self._readout_texts(idx)
        self._set_readout(compact, full)

    def _set_smith_readout(self, idx: int) -> None:
        self._set_readout(
            self._smith.compact_readout_at_index(idx),
            self._smith.readout_at_index(idx),
        )

    def _readout_texts(self, idx: int) -> tuple[str, str]:
        f_hz = float(self._freq[idx])
        s21 = float(self._s21_db[idx])
        s11 = float(self._s11_db[idx])
        s22 = float(self._s22_db[idx])
        s12 = float(self._s12_db[idx])
        vs = float(self._vswr[idx])
        gd = float(self._gd[idx])
        ph21 = float(self._phase21[idx])
        ph11 = float(self._phase11[idx])
        zin_abs = float(self._zin_abs[idx])
        zin_re = float(self._zin_re[idx])
        zin_im = float(self._zin_im[idx])
        zout_abs = float(self._zout_abs[idx])
        freq = format_engineering(f_hz, "Hz", digits=6)
        mc_bits = self._mc_readout_bits(f_hz)
        measured_bits = self._measured_readout_bits(
            f_hz, s21=s21, s11=s11, vswr_value=vs, phase21=ph21
        )
        marker_bits = ""
        if self._markers:
            parts = [
                f"{m.id}@{format_engineering(m.frequency_hz, 'Hz', digits=4)}"
                for m in self._markers
            ]
            marker_bits = tr("   | markers: ") + ", ".join(parts)
        full = (
            f"f = {freq}   "
            f"S21 = {s21:.3f} dB   "
            f"S11 = {s11:.3f} dB   "
            f"S22 = {s22:.3f} dB   "
            f"S12 = {s12:.3f} dB   "
            f"VSWR = {vs:.3f}   "
            f"GD = {format_engineering(gd, 's', digits=4)}   "
            f"∠S21 = {ph21:.1f}°   "
            f"|Zin| = {zin_abs:.2f} Ω"
            f"{mc_bits}"
            f"{measured_bits}"
            f"{marker_bits}"
        )

        # Tab order: Magnitude, S12/S22, Phase, VSWR, GD, Z, Smith.
        tab = self._tabs.currentIndex()
        if tab == 0:
            compact = (
                f"f {freq}  S21 {s21:.2f} dB  S11 {s11:.2f} dB  "
                f"VSWR {vs:.2f}"
            )
        elif tab == 1:
            compact = f"f {freq}  S12 {s12:.2f} dB  S22 {s22:.2f} dB"
        elif tab == 2:
            compact = f"f {freq}  ∠S21 {ph21:.1f}°  ∠S11 {ph11:.1f}°"
        elif tab == 3:
            compact = f"f {freq}  VSWR {vs:.2f}"
        elif tab == 4:
            compact = f"f {freq}  GD {format_engineering(gd, 's', digits=4)}"
        elif tab == 5:
            compact = (
                f"f {freq}  |Zin| {zin_abs:.2f} Ω  "
                f"Re(Zin) {zin_re:.2f} Ω  Im(Zin) {zin_im:.2f} Ω  "
                f"|Zout| {zout_abs:.2f} Ω"
            )
        else:
            return (
                self._smith.compact_readout_at_index(idx),
                self._smith.readout_at_index(idx),
            )
        compact += self._compact_measured_bits(
            tab, f_hz, s21=s21, s11=s11, vswr_value=vs, phase21=ph21
        )
        compact += self._compact_mc_bits(tab, f_hz)
        return compact, full

    def _compact_measured_bits(
        self,
        tab: int,
        f_hz: float,
        *,
        s21: float,
        s11: float,
        vswr_value: float,
        phase21: float,
    ) -> str:
        if tab not in (0, 2, 3):
            return ""
        if self._measured is None or not self._show_measured:
            return ""
        sample = measured_at_frequency(self._measured, f_hz)
        if sample is None:
            return tr("   | meas: —")
        if tab == 0:
            return tr(
                "   | meas ΔS21 {ds21:+.2f} ΔS11 {ds11:+.2f}",
                ds21=s21 - sample.s21_db,
                ds11=s11 - sample.s11_db,
            )
        if tab == 2:
            return tr(
                "   | meas Δ∠S21 {dphase:+.1f}°",
                dphase=wrap_degrees(phase21 - sample.phase_s21_deg),
            )
        return tr(
            "   | meas ΔVSWR {dvswr:+.3f}",
            dvswr=vswr_value - sample.vswr,
        )

    def _compact_mc_bits(self, tab: int, f_hz: float) -> str:
        if tab != 0 or self._mc_result is None or not self._show_mc:
            return ""
        f_mc = np.asarray(self._mc_result.frequency_hz, dtype=float)
        if not f_mc.size:
            return ""
        j = int(np.argmin(np.abs(f_mc - f_hz)))
        lo = float(self._mc_result.s21_db_min[j])
        hi = float(self._mc_result.s21_db_max[j])
        return f"   | MC {lo:.2f}…{hi:.2f}"

    def _set_readout(self, text: str, tooltip: str | None = None) -> None:
        self._readout_full_text = text
        self._readout_details_text = text if tooltip is None else tooltip
        self._readout.setToolTip(
            f"<p>{escape(self._readout_details_text)}</p>"
        )
        self._elide_readout()

    def _show_readout_menu(self, pos: QPoint) -> None:
        menu = QMenu(self)
        copy_values = menu.addAction(tr("Copy displayed values"))
        copy_all = menu.addAction(tr("Copy all values"))
        copy_all.setEnabled(
            self._readout_details_text != self._readout_full_text
        )
        chosen = menu.exec(self._readout.mapToGlobal(pos))
        if chosen is copy_values:
            self._copy_readout(full=False)
        elif chosen is copy_all:
            self._copy_readout(full=True)

    def _copy_readout(self, *, full: bool = False) -> None:
        text = (
            self._readout_details_text
            if full
            else self._readout_full_text
        )
        QApplication.clipboard().setText(text)

    def _elide_readout(self) -> None:
        text = self._readout_full_text
        width = self._readout.width()
        if width <= 1:
            self._readout.setText(text)
            return
        self._readout.setText(
            self._readout.fontMetrics().elidedText(
                text, Qt.TextElideMode.ElideRight, max(0, width - 2)
            )
        )

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._readout and event.type() in (
            QEvent.Type.Resize,
            QEvent.Type.FontChange,
        ):
            self._elide_readout()
        return super().eventFilter(watched, event)
