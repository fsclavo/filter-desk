"""Systems Design dialogs."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from filterdesk.analysis.multiport import SParameters
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.components_std import (
    ESeries,
    LibraryPart,
)
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.domain.units import format_engineering, parse_si
from filterdesk.gui.dialogs.common import (
    EngineeringLineEdit,
    _db,
    _db_array,
    _db_text,
    _form_pair,
    _optional_float,
    _parasitics_text,
)
from filterdesk.gui.dialogs.reports import (
    BuildSheetGroupDialog,
    PartAssignmentDialog,
)
from filterdesk.gui.dialogs.systems_analysis import (
    SystemCompareDialog,
    SystemMonteCarloDialog,
    SystemParasiticsDialog,
    SystemSensitivityDialog,
)
from filterdesk.gui.i18n import family_label, tr
from filterdesk.gui.panels.schematic_view import SchematicPanel
from filterdesk.gui.plot_axes import freq_plot
from filterdesk.gui.report_pdf import write_system_report_pdf
from filterdesk.io.build_sheet import write_multiplexer_build_sheet
from filterdesk.io.touchstone import (
    write_sparameters,
)
from filterdesk.services.build_guides import diplexer_guide_note
from filterdesk.services.diplexer import (
    BandDiplexerConfig,
    BandDiplexerDesign,
    DiplexerConfig,
    DiplexerDesign,
    DiplexerError,
    design_band_diplexer,
    design_diplexer,
)
from filterdesk.services.duplexer import (
    DuplexerConfig,
    DuplexerDesign,
    DuplexerError,
    design_duplexer,
)
from filterdesk.services.multiplexer import (
    MultiplexerBand,
    MultiplexerConfig,
    MultiplexerDesign,
    MultiplexerError,
    design_multiplexer,
)
from filterdesk.services.part_application import (
    PartApplicationError,
    PartApplicationResult,
    apply_assigned_parts,
)
from filterdesk.services.report import system_report
from filterdesk.services.system_ops import (
    SystemKind,
    branch_analyses,
    branches,
    isolation_curve,
    kind,
)
from filterdesk.services.system_parasitics import (
    SystemParasiticsConfig,
    SystemParasiticsResult,
    apply_system_parasitics,
)
from filterdesk.services.system_project import (
    SystemBand,
    SystemProject,
    SystemProjectError,
    read_system_project,
    write_system_project,
)
from filterdesk.services.system_report import render_system_report_html
from filterdesk.services.system_snap import (
    SystemSnapResult,
    snap_system_design,
)


class DiplexerDialog(QDialog):
    """Design and export an LPF+HPF or BPF+BPF diplexer as a 3-port network."""

    def __init__(
        self,
        parent: QWidget | None = None,
        project: SystemProject | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Diplexer / multiplexer designer"))
        self.setMinimumWidth(760)
        self._design: (
            DiplexerDesign
            | BandDiplexerDesign
            | DuplexerDesign
            | MultiplexerDesign
            | None
        ) = None
        self._mode = QComboBox()
        self._mode.addItem(tr("LPF + HPF"), "lp-hp")
        self._mode.addItem(tr("BPF + BPF"), "bp-bp")
        self._mode.addItem(tr("Duplexer TX/RX"), "duplexer")
        self._mode.addItem(tr("Triplexer (3 bands)"), "triplexer")
        self._mode.addItem(tr("Multiplexer (N bands)"), "multiplexer")
        self._project_path = QLabel(tr("unsaved"))
        self._project_path.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._open_project_button = QPushButton(tr("Open system…"))
        self._save_project_button = QPushButton(tr("Save system…"))
        self._open_project_button.clicked.connect(self._open_system_project)
        self._save_project_button.clicked.connect(self._save_system_project)
        self._low_cutoff = EngineeringLineEdit()
        self._low_cutoff.setText("30M")
        self._high_cutoff = EngineeringLineEdit()
        self._high_cutoff.setText("40M")
        self._low_center = EngineeringLineEdit()
        self._low_center.setText("14M")
        self._low_bw = EngineeringLineEdit()
        self._low_bw.setText("300k")
        self._high_center = EngineeringLineEdit()
        self._high_center.setText("21M")
        self._high_bw = EngineeringLineEdit()
        self._high_bw.setText("500k")
        self._tx_center = EngineeringLineEdit()
        self._tx_center.setText("145M")
        self._tx_bw = EngineeringLineEdit()
        self._tx_bw.setText("1M")
        self._rx_center = EngineeringLineEdit()
        self._rx_center.setText("147M")
        self._rx_bw = EngineeringLineEdit()
        self._rx_bw.setText("1M")
        self._min_isolation = EngineeringLineEdit()
        self._min_isolation.setText("60")
        self._max_il = EngineeringLineEdit()
        self._max_il.setText("3")
        self._auto_order = QCheckBox(tr("Auto order"))
        self._auto_order.setChecked(True)
        self._max_order = QSpinBox()
        self._max_order.setRange(1, 12)
        self._max_order.setValue(9)
        self._tri_low_center = EngineeringLineEdit()
        self._tri_low_center.setText("14M")
        self._tri_low_bw = EngineeringLineEdit()
        self._tri_low_bw.setText("300k")
        self._tri_mid_center = EngineeringLineEdit()
        self._tri_mid_center.setText("21M")
        self._tri_mid_bw = EngineeringLineEdit()
        self._tri_mid_bw.setText("500k")
        self._tri_high_center = EngineeringLineEdit()
        self._tri_high_center.setText("28M")
        self._tri_high_bw = EngineeringLineEdit()
        self._tri_high_bw.setText("500k")
        self._multiplexer_table = QTableWidget(3, 3)
        self._multiplexer_table.setHorizontalHeaderLabels(
            [tr("Label"), tr("Center"), tr("Bandwidth")]
        )
        self._multiplexer_table.verticalHeader().setVisible(False)
        self._multiplexer_table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._multiplexer_table.setMinimumHeight(130)
        for row, (label, center, bandwidth) in enumerate(
            (("low", "14M", "300k"), ("mid", "21M", "500k"), ("high", "28M", "500k"))
        ):
            self._multiplexer_table.setItem(row, 0, QTableWidgetItem(label))
            self._multiplexer_table.setItem(row, 1, QTableWidgetItem(center))
            self._multiplexer_table.setItem(row, 2, QTableWidgetItem(bandwidth))
        self._add_band_button = QPushButton(tr("Add band"))
        self._remove_band_button = QPushButton(tr("Remove band"))
        self._add_band_button.clicked.connect(self._add_band_row)
        self._remove_band_button.clicked.connect(self._remove_band_row)
        self._multiplexer_buttons = QWidget()
        mx_buttons_layout = QHBoxLayout(self._multiplexer_buttons)
        mx_buttons_layout.setContentsMargins(0, 0, 0, 0)
        mx_buttons_layout.addWidget(self._add_band_button)
        mx_buttons_layout.addWidget(self._remove_band_button)
        mx_buttons_layout.addStretch(1)
        self._order = QSpinBox()
        self._order.setRange(1, 12)
        self._order.setValue(5)
        self._family = QComboBox()
        for family in ApproximationFamily:
            self._family.addItem(family_label(family), family.value)
        self._ripple = EngineeringLineEdit()
        self._ripple.setText("0.1")
        self._stopband = EngineeringLineEdit()
        self._stopband.setText("40")
        self._z0 = EngineeringLineEdit()
        self._z0.setText("50")
        self._f_start = EngineeringLineEdit()
        self._f_start.setText("1M")
        self._f_stop = EngineeringLineEdit()
        self._f_stop.setText("200M")
        self._points = QSpinBox()
        self._points.setRange(101, 20001)
        self._points.setSingleStep(100)
        self._points.setValue(2001)
        self._snap_series = QComboBox()
        self._snap_series.addItem(tr("None"), None)
        for series in ESeries:
            self._snap_series.addItem(series.value, series.value)
        self._snap_info: SystemSnapResult | None = None
        self._part_assignments: dict[str, LibraryPart] = {}
        self._part_application: PartApplicationResult | None = None
        self._parasitics_config: SystemParasiticsConfig | None = None
        self._parasitics_info: SystemParasiticsResult | None = None
        self._parasitics_button = QPushButton(tr("Parasitics…"))
        self._parasitics_button.clicked.connect(self._configure_parasitics)
        self._parasitics_label = QLabel(tr("off"))
        self._parasitics_label.setWordWrap(True)
        self._summary = QLabel(
            tr("Port 1 = common, port 2 = low band, port 3 = high band.")
        )
        self._summary.setWordWrap(True)
        self._branch_summary = QLabel("-")
        self._branch_summary.setWordWrap(True)
        self._metrics = QTableWidget(0, 2)
        self._metrics.setHorizontalHeaderLabels([tr("Metric"), tr("Value")])
        self._metrics.verticalHeader().setVisible(False)
        self._metrics.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._metrics.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._samples = QTableWidget(0, 4)
        self._samples.setHorizontalHeaderLabels(
            [
                tr("Frequency"),
                tr("Low out S21 (dB)"),
                tr("High out S31 (dB)"),
                tr("Input S11 (dB)"),
            ]
        )
        self._samples.verticalHeader().setVisible(False)
        self._samples.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._samples.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._metrics.setMinimumHeight(150)
        self._samples.setMinimumHeight(180)
        self._metrics_page = QWidget()
        metrics_layout = QVBoxLayout(self._metrics_page)
        metrics_layout.setContentsMargins(0, 0, 0, 0)
        metrics_layout.addWidget(self._metrics)
        metrics_layout.addWidget(self._samples)
        self._plot = freq_plot(tr("Magnitude"))
        self._plot.setLogMode(x=True, y=False)
        self._plot.setLabel("left", tr("Magnitude"), units="dB")
        self._plot.addLegend()
        self._plot.setFixedHeight(300)
        self._output_colors = (
            "#1f77b4",
            "#ff7f0e",
            "#2ca02c",
            "#9467bd",
            "#8c564b",
            "#17becf",
        )
        self._output_curves = [
            self._plot.plot(pen=pg.mkPen(color, width=2))
            for color in self._output_colors
        ]
        self._curve_low = self._output_curves[0]
        self._curve_mid = self._output_curves[1]
        self._curve_high = self._output_curves[2]
        self._curve_input = self._plot.plot(pen=pg.mkPen("#d62728", width=2))
        self._curve_isolation = self._plot.plot(
            pen=pg.mkPen("#7f7f7f", width=1, style=Qt.PenStyle.DashLine)
        )
        self._plot_page = QWidget()
        plot_layout = QVBoxLayout(self._plot_page)
        plot_layout.setContentsMargins(0, 0, 0, 0)
        plot_layout.addWidget(self._plot, 1)
        self._plot_note = QLabel(
            tr("Ideal combined-network response; plot floor -160 dB.")
        )
        self._plot_note.setWordWrap(True)
        plot_layout.addWidget(self._plot_note)
        self._schematic_panels = [SchematicPanel() for _ in range(6)]
        self._schematic_low = self._schematic_panels[0]
        self._schematic_mid = self._schematic_panels[1]
        self._schematic_high = self._schematic_panels[2]
        for panel in self._schematic_panels:
            panel.setMinimumHeight(220)
        self._schematic_tabs = QTabWidget()
        self._schematic_page = QWidget()
        schematic_layout = QVBoxLayout(self._schematic_page)
        schematic_layout.setContentsMargins(0, 0, 0, 0)
        schematic_layout.addWidget(self._schematic_tabs)
        self._export_schematic_button = QPushButton(tr("Export schematic…"))
        self._export_schematic_button.clicked.connect(self._export_schematic)
        self._export_schematic_button.setEnabled(False)
        schematic_layout.addWidget(self._export_schematic_button)
        self._results_tabs = QTabWidget()
        self._results_tabs.addTab(self._metrics_page, tr("Metrics"))
        self._results_tabs.addTab(self._plot_page, tr("Magnitude"))
        self._results_tabs.addTab(self._schematic_page, tr("Schematic"))
        self._results_tabs.setMinimumHeight(340)
        self._schematic_tabs.currentChanged.connect(self._fit_current_schematic)
        self._results_tabs.currentChanged.connect(self._fit_current_schematic)
        self._note = QLabel(
            tr(
                "Ideal common-node LC model: no antenna, cavity, isolation "
                "network, thermal or high-power validation. Check the combined "
                "network response, not each branch alone."
            )
        )
        self._note.setWordWrap(True)
        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._design_button = QPushButton(tr("Design"))
        self._design_button.clicked.connect(self.design)
        self._export_network_button = QPushButton(tr("Export .s3p…"))
        self._export_build_button = QPushButton(tr("Export build sheet…"))
        self._export_report_button = QPushButton(tr("Export report…"))
        self._export_low_button = QPushButton(tr("Export low .s2p…"))
        self._export_high_button = QPushButton(tr("Export high .s2p…"))
        self._export_mid_button = QPushButton(tr("Export mid .s2p…"))
        self._export_mid_button.setVisible(False)
        for button in (
            self._export_network_button,
            self._export_build_button,
            self._export_report_button,
            self._export_low_button,
            self._export_mid_button,
            self._export_high_button,
        ):
            button.setEnabled(False)
        self._export_network_button.clicked.connect(self._export_network)
        self._export_build_button.clicked.connect(self._export_build_sheet)
        self._export_report_button.clicked.connect(self._export_report)
        self._export_low_button.clicked.connect(lambda: self._export_branch("low"))
        self._export_high_button.clicked.connect(lambda: self._export_branch("high"))
        self._export_mid_button.clicked.connect(self._export_mid)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        for button in (
            self._design_button,
            self._export_network_button,
            self._export_build_button,
            self._export_report_button,
            self._export_low_button,
            self._export_mid_button,
            self._export_high_button,
        ):
            buttons.addButton(button, QDialogButtonBox.ButtonRole.ActionRole)
        form = QFormLayout(self)
        self._form = form
        form.setVerticalSpacing(6)
        form.addRow(tr("Type"), self._mode)
        project_row = QWidget()
        project_layout = QHBoxLayout(project_row)
        project_layout.setContentsMargins(0, 0, 0, 0)
        project_layout.addWidget(self._open_project_button)
        project_layout.addWidget(self._save_project_button)
        project_layout.addWidget(self._project_path, 1)
        form.addRow(tr("System project"), project_row)
        self._lp_rows = (self._low_cutoff, self._high_cutoff)
        self._bp_rows = (
            self._low_center,
            self._low_bw,
            self._high_center,
            self._high_bw,
        )
        self._dx_rows = (
            self._tx_center,
            self._tx_bw,
            self._rx_center,
            self._rx_bw,
            self._min_isolation,
            self._max_il,
            self._auto_order,
            self._max_order,
        )
        self._tri_rows = (
            self._tri_low_center,
            self._tri_low_bw,
            self._tri_mid_center,
            self._tri_mid_bw,
            self._tri_high_center,
            self._tri_high_bw,
        )
        self._mx_rows = (self._multiplexer_table, self._multiplexer_buttons)
        form.addRow(tr("Low-pass cutoff"), self._low_cutoff)
        form.addRow(tr("High-pass cutoff"), self._high_cutoff)
        form.addRow(tr("Low band center"), self._low_center)
        form.addRow(tr("Low band bandwidth"), self._low_bw)
        form.addRow(tr("High band center"), self._high_center)
        form.addRow(tr("High band bandwidth"), self._high_bw)
        form.addRow(tr("TX center"), self._tx_center)
        form.addRow(tr("TX bandwidth"), self._tx_bw)
        form.addRow(tr("RX center"), self._rx_center)
        form.addRow(tr("RX bandwidth"), self._rx_bw)
        form.addRow(tr("Minimum isolation (dB)"), self._min_isolation)
        form.addRow(tr("Maximum insertion loss (dB)"), self._max_il)
        form.addRow(self._auto_order)
        form.addRow(tr("Max order"), self._max_order)
        form.addRow(tr("Low band center"), self._tri_low_center)
        form.addRow(tr("Low band bandwidth"), self._tri_low_bw)
        form.addRow(tr("Mid band center"), self._tri_mid_center)
        form.addRow(tr("Mid band bandwidth"), self._tri_mid_bw)
        form.addRow(tr("High band center"), self._tri_high_center)
        form.addRow(tr("High band bandwidth"), self._tri_high_bw)
        form.addRow(tr("Bands"), self._multiplexer_table)
        form.addRow(self._multiplexer_buttons)
        form.addRow(_form_pair(tr("Order"), self._order, tr("Family"), self._family))
        form.addRow(
            _form_pair(
                tr("Ripple (dB)"),
                self._ripple,
                tr("Stopband attenuation (dB)"),
                self._stopband,
            )
        )
        form.addRow(
            _form_pair(
                tr("Reference Z0 (Ohm)"),
                self._z0,
                tr("Points"),
                self._points,
            )
        )
        form.addRow(
            _form_pair(tr("Sweep start"), self._f_start, tr("Sweep stop"), self._f_stop)
        )
        form.addRow(tr("E-series snap"), self._snap_series)
        parasitics_row = QWidget()
        parasitics_layout = QHBoxLayout(parasitics_row)
        parasitics_layout.setContentsMargins(0, 0, 0, 0)
        parasitics_layout.addWidget(self._parasitics_button)
        parasitics_layout.addWidget(self._parasitics_label, 1)
        form.addRow(tr("Parasitics"), parasitics_row)
        self._sensitivity_button = QPushButton(tr("Sensitivity…"))
        self._sensitivity_button.clicked.connect(self._run_sensitivity)
        self._sensitivity_button.setEnabled(False)
        form.addRow(tr("Sensitivity"), self._sensitivity_button)
        self._montecarlo_button = QPushButton(tr("Monte Carlo…"))
        self._montecarlo_button.clicked.connect(self._run_system_montecarlo)
        self._montecarlo_button.setEnabled(False)
        form.addRow(tr("Monte Carlo"), self._montecarlo_button)
        self._assign_parts_button = QPushButton(tr("Assign parts…"))
        self._assign_parts_button.clicked.connect(self._run_assign_parts)
        self._assign_parts_button.setEnabled(False)
        self._apply_parts_button = QPushButton(tr("Apply assigned parts"))
        self._apply_parts_button.clicked.connect(self._run_apply_parts)
        self._apply_parts_button.setEnabled(False)
        parts_row = QWidget()
        parts_layout = QHBoxLayout(parts_row)
        parts_layout.setContentsMargins(0, 0, 0, 0)
        parts_layout.addWidget(self._assign_parts_button)
        parts_layout.addWidget(self._apply_parts_button)
        parts_layout.addStretch(1)
        form.addRow(tr("Real parts"), parts_row)
        self._compare_button = QPushButton(tr("Compare measurements…"))
        self._compare_button.clicked.connect(self._run_compare_measurements)
        self._compare_button.setEnabled(False)
        form.addRow(tr("Measurement compare"), self._compare_button)
        form.addRow(self._summary)
        form.addRow(self._branch_summary)
        form.addRow(self._results_tabs)
        form.addRow(self._note)
        form.addRow(self._status)
        form.addRow(buttons)
        self._mode.currentIndexChanged.connect(self._on_mode_changed)
        self._auto_order.toggled.connect(self._update_order_enabled)
        self._on_mode_changed()
        if project is not None:
            self._apply_system_project(project)
            self._project_path.setText(tr("built-in example"))

    def current_design(
        self,
    ) -> (
        DiplexerDesign | BandDiplexerDesign | DuplexerDesign | MultiplexerDesign | None
    ):
        return self._design

    def _system_project(self) -> SystemProject:
        mode = str(self._mode.currentData())
        bands: tuple[SystemBand, ...] = ()
        if mode == "bp-bp":
            bands = (
                SystemBand(
                    "low",
                    parse_si(self._low_center.text()),
                    parse_si(self._low_bw.text()),
                ),
                SystemBand(
                    "high",
                    parse_si(self._high_center.text()),
                    parse_si(self._high_bw.text()),
                ),
            )
        elif mode == "triplexer":
            bands = (
                SystemBand(
                    "low",
                    parse_si(self._tri_low_center.text()),
                    parse_si(self._tri_low_bw.text()),
                ),
                SystemBand(
                    "mid",
                    parse_si(self._tri_mid_center.text()),
                    parse_si(self._tri_mid_bw.text()),
                ),
                SystemBand(
                    "high",
                    parse_si(self._tri_high_center.text()),
                    parse_si(self._tri_high_bw.text()),
                ),
            )
        elif mode == "multiplexer":
            bands = tuple(
                SystemBand(band.label, band.center_hz, band.bandwidth_hz)
                for band in self._multiplexer_bands()
            )
        snap_data = self._snap_series.currentData()
        return SystemProject(
            kind=mode,
            order=int(self._order.value()),
            family=ApproximationFamily(str(self._family.currentData())),
            ripple_db=_optional_float(self._ripple.text()),
            stopband_attenuation_db=_optional_float(self._stopband.text()),
            z0_ohm=parse_si(self._z0.text()),
            sweep=SweepConfig(
                f_start_hz=parse_si(self._f_start.text()),
                f_stop_hz=parse_si(self._f_stop.text()),
                n_points=int(self._points.value()),
                spacing=SweepSpacing.LOGARITHMIC,
            ),
            snap_series=ESeries(str(snap_data)) if snap_data else None,
            parasitics=self._parasitics_config,
            bands=bands,
            low_cutoff_hz=(
                parse_si(self._low_cutoff.text()) if mode == "lp-hp" else None
            ),
            high_cutoff_hz=(
                parse_si(self._high_cutoff.text()) if mode == "lp-hp" else None
            ),
            tx_center_hz=(
                parse_si(self._tx_center.text()) if mode == "duplexer" else None
            ),
            tx_bandwidth_hz=(
                parse_si(self._tx_bw.text()) if mode == "duplexer" else None
            ),
            rx_center_hz=(
                parse_si(self._rx_center.text()) if mode == "duplexer" else None
            ),
            rx_bandwidth_hz=(
                parse_si(self._rx_bw.text()) if mode == "duplexer" else None
            ),
            min_isolation_db=parse_si(self._min_isolation.text()),
            max_insertion_loss_db=parse_si(self._max_il.text()),
            auto_order=self._auto_order.isChecked(),
            max_order=int(self._max_order.value()),
        )

    def _apply_system_project(self, project: SystemProject) -> None:
        index = self._mode.findData(project.kind)
        if index < 0:
            raise SystemProjectError(f"unsupported kind: {project.kind}")
        self._mode.setCurrentIndex(index)
        self._order.setValue(project.order)
        family_index = self._family.findData(project.family.value)
        if family_index >= 0:
            self._family.setCurrentIndex(family_index)
        self._ripple.setText(
            "" if project.ripple_db is None else f"{project.ripple_db:g}"
        )
        self._stopband.setText(
            ""
            if project.stopband_attenuation_db is None
            else f"{project.stopband_attenuation_db:g}"
        )
        self._z0.setText(f"{project.z0_ohm:g}")
        self._f_start.setText(f"{project.sweep.f_start_hz:g}")
        self._f_stop.setText(f"{project.sweep.f_stop_hz:g}")
        self._points.setValue(project.sweep.n_points)
        snap_index = self._snap_series.findData(
            None if project.snap_series is None else project.snap_series.value
        )
        self._snap_series.setCurrentIndex(max(snap_index, 0))
        self._parasitics_config = project.parasitics
        self._parasitics_label.setText(
            tr("off")
            if project.parasitics is None
            else _parasitics_text(project.parasitics)
        )
        if project.kind == "lp-hp":
            assert project.low_cutoff_hz is not None
            assert project.high_cutoff_hz is not None
            self._low_cutoff.setText(f"{project.low_cutoff_hz:g}")
            self._high_cutoff.setText(f"{project.high_cutoff_hz:g}")
        elif project.kind == "bp-bp":
            self._low_center.setText(f"{project.bands[0].center_hz:g}")
            self._low_bw.setText(f"{project.bands[0].bandwidth_hz:g}")
            self._high_center.setText(f"{project.bands[1].center_hz:g}")
            self._high_bw.setText(f"{project.bands[1].bandwidth_hz:g}")
        elif project.kind == "triplexer":
            self._tri_low_center.setText(f"{project.bands[0].center_hz:g}")
            self._tri_low_bw.setText(f"{project.bands[0].bandwidth_hz:g}")
            self._tri_mid_center.setText(f"{project.bands[1].center_hz:g}")
            self._tri_mid_bw.setText(f"{project.bands[1].bandwidth_hz:g}")
            self._tri_high_center.setText(f"{project.bands[2].center_hz:g}")
            self._tri_high_bw.setText(f"{project.bands[2].bandwidth_hz:g}")
        elif project.kind == "multiplexer":
            self._multiplexer_table.setRowCount(len(project.bands))
            for row, band in enumerate(project.bands):
                self._multiplexer_table.setItem(row, 0, QTableWidgetItem(band.label))
                self._multiplexer_table.setItem(
                    row, 1, QTableWidgetItem(f"{band.center_hz:g}")
                )
                self._multiplexer_table.setItem(
                    row, 2, QTableWidgetItem(f"{band.bandwidth_hz:g}")
                )
        elif project.kind == "duplexer":
            assert project.tx_center_hz is not None
            assert project.tx_bandwidth_hz is not None
            assert project.rx_center_hz is not None
            assert project.rx_bandwidth_hz is not None
            self._tx_center.setText(f"{project.tx_center_hz:g}")
            self._tx_bw.setText(f"{project.tx_bandwidth_hz:g}")
            self._rx_center.setText(f"{project.rx_center_hz:g}")
            self._rx_bw.setText(f"{project.rx_bandwidth_hz:g}")
            self._min_isolation.setText(f"{project.min_isolation_db:g}")
            self._max_il.setText(f"{project.max_insertion_loss_db:g}")
            self._auto_order.setChecked(project.auto_order)
            self._max_order.setValue(project.max_order)
        self._on_mode_changed()
        self.design()

    def _save_system_project(self) -> None:
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Save system project"),
            "system.fdsys.json",
            "FilterDesk system (*.fdsys.json);;JSON (*.json);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith((".fdsys.json", ".json")):
            path += ".fdsys.json"
        try:
            project = self._system_project()
            write_system_project(project, path)
        except (SystemProjectError, OSError, ValueError) as exc:
            QMessageBox.critical(self, tr("System project"), str(exc))
            return
        self._project_path.setText(path)
        self._status.setText(tr("Wrote {path}", path=path))

    def _open_system_project(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(
            self,
            tr("Open system project"),
            "",
            "FilterDesk system (*.fdsys.json);;JSON (*.json);;All files (*)",
        )
        if not path:
            return
        try:
            project = read_system_project(path)
            self._apply_system_project(project)
        except (SystemProjectError, OSError, ValueError) as exc:
            QMessageBox.critical(self, tr("System project"), str(exc))
            return
        self._project_path.setText(path)
        self._status.setText(tr("Opened {path}", path=path))

    def _add_band_row(self) -> None:
        row = self._multiplexer_table.rowCount()
        self._multiplexer_table.insertRow(row)
        self._multiplexer_table.setItem(row, 0, QTableWidgetItem(f"band{row + 1}"))
        self._multiplexer_table.setItem(row, 1, QTableWidgetItem("14M"))
        self._multiplexer_table.setItem(row, 2, QTableWidgetItem("500k"))

    def _remove_band_row(self) -> None:
        if self._multiplexer_table.rowCount() <= 2:
            return
        row = self._multiplexer_table.currentRow()
        if row < 0:
            row = self._multiplexer_table.rowCount() - 1
        self._multiplexer_table.removeRow(row)

    def _multiplexer_bands(self) -> tuple[MultiplexerBand, ...]:
        bands: list[MultiplexerBand] = []
        for row in range(self._multiplexer_table.rowCount()):
            label_item = self._multiplexer_table.item(row, 0)
            center_item = self._multiplexer_table.item(row, 1)
            bandwidth_item = self._multiplexer_table.item(row, 2)
            if label_item is None or center_item is None or bandwidth_item is None:
                raise ValueError("every band needs a label, center and bandwidth")
            label = label_item.text().strip()
            if not label:
                raise ValueError("band labels must not be empty")
            bands.append(
                MultiplexerBand(
                    label,
                    parse_si(center_item.text()),
                    parse_si(bandwidth_item.text()),
                )
            )
        return tuple(bands)

    def _on_mode_changed(self) -> None:
        mode = self._mode.currentData()
        is_duplexer = mode == "duplexer"
        is_triplexer = mode == "triplexer"
        is_multiplexer = mode == "multiplexer"
        if is_duplexer:
            self._summary.setText(tr("Port 1 = antenna, port 2 = TX, port 3 = RX."))
        elif is_triplexer:
            self._summary.setText(
                tr("Port 1 = common, port 2 = low, port 3 = mid, port 4 = high.")
            )
        elif is_multiplexer:
            self._summary.setText(
                tr("Port 1 = common; ports 2…N = bands in frequency order.")
            )
        else:
            self._summary.setText(
                tr("Port 1 = common, port 2 = low band, port 3 = high band.")
            )
        self._set_visible_rows(str(mode))
        self._export_low_button.setVisible(not is_multiplexer)
        self._export_high_button.setVisible(not is_multiplexer)
        self._export_mid_button.setVisible(is_triplexer)
        self._update_order_enabled()
        if is_duplexer:
            low_label = tr("Export TX .s2p…")
            high_label = tr("Export RX .s2p…")
        else:
            low_label = tr("Export low .s2p…")
            high_label = tr("Export high .s2p…")
        self._export_low_button.setText(low_label)
        self._export_high_button.setText(high_label)
        self._samples.setColumnCount(5 if is_triplexer else 4)
        headers = [
            tr("Frequency"),
            tr("Low out S21 (dB)"),
            tr("High out S31 (dB)"),
            tr("Input S11 (dB)"),
        ]
        if is_duplexer:
            headers = [
                tr("Frequency"),
                tr("TX out S21 (dB)"),
                tr("RX out S31 (dB)"),
                tr("Input S11 (dB)"),
            ]
        elif is_triplexer:
            headers = [
                tr("Frequency"),
                tr("Low out S21 (dB)"),
                tr("Mid out S31 (dB)"),
                tr("High out S41 (dB)"),
                tr("Input S11 (dB)"),
            ]
        self._samples.setHorizontalHeaderLabels(headers)
        self._design = None
        self._snap_info = None
        self._part_assignments.clear()
        self._part_application = None
        self._apply_parts_button.setEnabled(False)
        self._parasitics_info = None
        self._set_export_enabled(False)
        self._metrics.setRowCount(0)
        self._samples.setRowCount(0)
        self._branch_summary.setText("-")
        self._status.setText("")
        self._clear_plot()
        self._clear_schematic()
        self._results_tabs.setCurrentIndex(0)

    def _set_visible_rows(self, mode: str) -> None:
        for lp_widget in self._lp_rows:
            self._form.setRowVisible(lp_widget, mode == "lp-hp")
        for bp_widget in self._bp_rows:
            self._form.setRowVisible(bp_widget, mode == "bp-bp")
        for dx_widget in self._dx_rows:
            self._form.setRowVisible(dx_widget, mode == "duplexer")
        for tri_widget in self._tri_rows:
            self._form.setRowVisible(tri_widget, mode == "triplexer")
        for mx_widget in self._mx_rows:
            self._form.setRowVisible(mx_widget, mode == "multiplexer")

    def _update_order_enabled(self) -> None:
        is_duplexer = self._mode.currentData() == "duplexer"
        self._order.setEnabled(not (is_duplexer and self._auto_order.isChecked()))

    def _run_assign_parts(self) -> None:
        if self._design is None:
            return
        dialog = PartAssignmentDialog(self._design, self._part_assignments, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self._part_assignments = dialog.assignments()
        self._part_application = None
        self._apply_parts_button.setEnabled(bool(self._part_assignments))
        self._status.setText(
            tr("Assigned {count} parts.", count=len(self._part_assignments))
        )

    def _run_compare_measurements(self) -> None:
        if self._design is None:
            return
        SystemCompareDialog(self._design, self).exec()

    def _run_apply_parts(self) -> None:
        if self._design is None or not self._part_assignments:
            return
        try:
            result = apply_assigned_parts(self._design, self._part_assignments)
        except PartApplicationError as exc:
            self._status.setText(str(exc))
            return
        self._design = result.design
        self._part_application = result
        self._populate(self._design)
        self._update_plot(self._design)
        self._update_schematic(self._design)
        self._status.setText(
            tr("Applied {count} part models.", count=len(result.applied))
        )

    def _run_system_montecarlo(self) -> None:
        if self._design is None:
            return
        SystemMonteCarloDialog(self._design, self).exec()

    def _run_sensitivity(self) -> None:
        if self._design is None:
            return
        SystemSensitivityDialog(self._design, self).exec()

    def _configure_parasitics(self) -> None:
        config = SystemParasiticsDialog.ask(self)
        if config is None:
            return
        self._parasitics_config = config
        self._parasitics_label.setText(_parasitics_text(config))
        if self._design is not None:
            self.design()

    def design(self) -> bool:
        self._part_assignments.clear()
        self._part_application = None
        self._apply_parts_button.setEnabled(False)
        try:
            family = ApproximationFamily(str(self._family.currentData()))
            order = int(self._order.value())
            ripple = _optional_float(self._ripple.text())
            stopband = _optional_float(self._stopband.text())
            z0 = parse_si(self._z0.text())
            sweep = SweepConfig(
                f_start_hz=parse_si(self._f_start.text()),
                f_stop_hz=parse_si(self._f_stop.text()),
                n_points=int(self._points.value()),
                spacing=SweepSpacing.LOGARITHMIC,
            )
            design: (
                DiplexerDesign | BandDiplexerDesign | DuplexerDesign | MultiplexerDesign
            )
            if self._mode.currentData() == "multiplexer":
                multiplexer_config = MultiplexerConfig(
                    bands=self._multiplexer_bands(),
                    order=order,
                    family=family,
                    ripple_db=ripple,
                    stopband_attenuation_db=stopband,
                    z0_ohm=z0,
                )
                design = design_multiplexer(multiplexer_config, sweep)
            elif self._mode.currentData() == "triplexer":
                multiplexer_config = MultiplexerConfig(
                    bands=(
                        MultiplexerBand(
                            "low",
                            parse_si(self._tri_low_center.text()),
                            parse_si(self._tri_low_bw.text()),
                        ),
                        MultiplexerBand(
                            "mid",
                            parse_si(self._tri_mid_center.text()),
                            parse_si(self._tri_mid_bw.text()),
                        ),
                        MultiplexerBand(
                            "high",
                            parse_si(self._tri_high_center.text()),
                            parse_si(self._tri_high_bw.text()),
                        ),
                    ),
                    order=order,
                    family=family,
                    ripple_db=ripple,
                    stopband_attenuation_db=stopband,
                    z0_ohm=z0,
                )
                design = design_multiplexer(multiplexer_config, sweep)
            elif self._mode.currentData() == "duplexer":
                duplexer_config = DuplexerConfig(
                    tx_center_hz=parse_si(self._tx_center.text()),
                    tx_bandwidth_hz=parse_si(self._tx_bw.text()),
                    rx_center_hz=parse_si(self._rx_center.text()),
                    rx_bandwidth_hz=parse_si(self._rx_bw.text()),
                    order=(
                        None
                        if self._auto_order.isChecked()
                        else int(self._order.value())
                    ),
                    min_order=3,
                    max_order=int(self._max_order.value()),
                    family=family,
                    ripple_db=ripple,
                    stopband_attenuation_db=stopband,
                    z0_ohm=z0,
                    min_isolation_db=parse_si(self._min_isolation.text()),
                    max_insertion_loss_db=parse_si(self._max_il.text()),
                )
                design = design_duplexer(duplexer_config, sweep)
            elif self._mode.currentData() == "bp-bp":
                band_config = BandDiplexerConfig(
                    low_center_hz=parse_si(self._low_center.text()),
                    high_center_hz=parse_si(self._high_center.text()),
                    low_bandwidth_hz=parse_si(self._low_bw.text()),
                    high_bandwidth_hz=parse_si(self._high_bw.text()),
                    order=order,
                    family=family,
                    ripple_db=ripple,
                    stopband_attenuation_db=stopband,
                    z0_ohm=z0,
                )
                design = design_band_diplexer(band_config, sweep)
            else:
                config = DiplexerConfig(
                    low_cutoff_hz=parse_si(self._low_cutoff.text()),
                    high_cutoff_hz=parse_si(self._high_cutoff.text()),
                    order=order,
                    family=family,
                    ripple_db=ripple,
                    stopband_attenuation_db=stopband,
                    z0_ohm=z0,
                )
                design = design_diplexer(config, sweep)
            series_data = self._snap_series.currentData()
            if series_data is not None:
                snap_result = snap_system_design(design, ESeries(str(series_data)))
                design = snap_result.design
                self._snap_info = snap_result
            else:
                self._snap_info = None
            if self._parasitics_config is not None:
                parasitics_result = apply_system_parasitics(
                    design, self._parasitics_config
                )
                design = parasitics_result.design
                self._parasitics_info = parasitics_result
            else:
                self._parasitics_info = None
        except (
            DiplexerError,
            DuplexerError,
            MultiplexerError,
            ValueError,
        ) as exc:
            self._design = None
            self._snap_info = None
            self._parasitics_info = None
            self._set_export_enabled(False)
            self._clear_plot()
            self._clear_schematic()
            self._status.setText(str(exc))
            return False
        self._design = design
        self._populate(design)
        if self._snap_info is not None:
            self._branch_summary.setText(
                self._branch_summary.text()
                + " "
                + tr(
                    "Snapped to {series} (max delta {pct:.2f}%).",
                    series=self._snap_info.series.value,
                    pct=self._snap_info.max_delta_pct,
                )
            )
        if self._parasitics_info is not None:
            self._branch_summary.setText(
                self._branch_summary.text()
                + " "
                + tr(
                    "Parasitics: {model}.",
                    model=_parasitics_text(self._parasitics_info.config),
                )
            )
        self._update_plot(design)
        self._update_schematic(design)
        self._set_export_enabled(True)
        if self._snap_info is not None and self._parasitics_info is not None:
            status = tr("Design complete (E-series snapped, parasitics).")
        elif self._snap_info is not None:
            status = tr("Design complete (E-series snapped).")
        elif self._parasitics_info is not None:
            status = tr("Design complete (parasitics).")
        else:
            status = tr("Design complete.")
        self._status.setText(status)
        return True

    def _guide_note(self) -> str | None:
        if self._design is None:
            return None
        config = getattr(self._design, "config", None)
        low = getattr(config, "low_cutoff_hz", None)
        high = getattr(config, "high_cutoff_hz", None)
        if isinstance(low, (int, float)) and isinstance(high, (int, float)):
            return diplexer_guide_note(float(low), float(high))
        return None

    def export_report(self, path: str | Path) -> bool:
        if self._design is None:
            return False
        report = system_report(self._design)
        schematic_images: list[tuple[str, bytes]] = []
        for branch, panel in zip(report.branches, self._schematic_panels, strict=False):
            try:
                schematic_images.append(
                    (branch.label, panel.render_png_bytes(width=1400, height=700))
                )
            except (OSError, ValueError):
                continue
        notes = list(report.notes)
        if self._snap_info is not None:
            notes.append(
                "Component values snapped to "
                f"{self._snap_info.series.value} "
                f"(max delta {self._snap_info.max_delta_pct:.2f}%)."
            )
        if self._parasitics_info is not None:
            notes.append(
                "Parasitics: " + _parasitics_text(self._parasitics_info.config) + "."
            )
        if self._part_application is not None:
            notes.append(
                "Assigned part models applied to "
                f"{len(self._part_application.applied)} components."
            )
            notes.extend(self._part_application.warnings)
        try:
            text = render_system_report_html(
                self._design,
                schematic_images=schematic_images,
                notes=notes,
                parts=self._part_assignments,
            )
            target = Path(path)
            if target.suffix.lower() == ".pdf":
                write_system_report_pdf(text, target)
            else:
                target.write_text(text, encoding="utf-8")
        except (OSError, ValueError) as exc:
            self._status.setText(str(exc))
            return False
        self._status.setText(tr("Wrote {path}", path=path))
        return True

    def _export_report(self) -> None:
        if self._design is None:
            return
        path, selected = QFileDialog.getSaveFileName(
            self,
            tr("Export system report"),
            "system_report.html",
            "HTML (*.html);;PDF (*.pdf);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith((".html", ".htm", ".pdf")):
            path += ".pdf" if "PDF" in selected else ".html"
        self.export_report(path)

    def export_build_sheet(
        self,
        path: str | Path,
        *,
        series: ESeries | None = None,
        group: bool = False,
    ) -> bool:
        if self._design is None:
            return False
        report = system_report(self._design)
        branches = [(branch.label, branch.circuit) for branch in report.branches]
        notes = list(report.notes)
        guide_note = self._guide_note()
        if guide_note is not None:
            notes.append(guide_note)
        if self._snap_info is not None:
            notes.append(
                "Component values snapped to "
                f"{self._snap_info.series.value} "
                f"(max delta {self._snap_info.max_delta_pct:.2f}%)."
            )
        if self._parasitics_info is not None:
            notes.append(
                "Parasitics: " + _parasitics_text(self._parasitics_info.config) + "."
            )
        if self._part_application is not None:
            notes.append(
                "Assigned part models applied to "
                f"{len(self._part_application.applied)} components."
            )
            notes.extend(self._part_application.warnings)
        try:
            write_multiplexer_build_sheet(
                branches,
                path,
                summary=report.summary,
                title=report.title,
                notes=notes,
                series=series,
                group=group,
                parts=self._part_assignments,
            )
        except OSError as exc:
            self._status.setText(str(exc))
            return False
        self._status.setText(tr("Wrote {path}", path=path))
        return True

    def _export_build_sheet(self) -> None:
        if self._design is None:
            return
        group = BuildSheetGroupDialog.ask(self)
        if group is None:
            return
        path, selected = QFileDialog.getSaveFileName(
            self,
            tr("Export system build sheet"),
            "diplexer_bom.md",
            "Build sheet (*.md);;BOM CSV (*.csv);;HTML (*.html);;All files (*)",
        )
        if not path:
            return
        suffix = (
            ".csv" if "CSV" in selected else ".html" if "HTML" in selected else ".md"
        )
        if not path.lower().endswith(suffix):
            path += suffix
        self.export_build_sheet(path, series=None, group=group)

    def export_schematic(
        self,
        path: str | Path,
        *,
        width: int = 1600,
        height: int = 900,
    ) -> bool:
        panel = self._schematic_tabs.currentWidget()
        if not isinstance(panel, SchematicPanel):
            return False
        try:
            panel.render_image(path, width=width, height=height)
        except (OSError, ValueError) as exc:
            self._status.setText(str(exc))
            return False
        self._status.setText(tr("Wrote {path}", path=path))
        return True

    def _export_schematic(self) -> None:
        panel = self._schematic_tabs.currentWidget()
        if not isinstance(panel, SchematicPanel):
            return
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export schematic"),
            "schematic.png",
            "PNG (*.png);;SVG (*.svg);;PDF (*.pdf);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith((".png", ".svg", ".pdf")):
            path += ".png"
        self.export_schematic(path)

    def export_network(self, path: str | Path) -> bool:
        if self._design is None:
            return False
        try:
            write_sparameters(self._design.network, path)
        except OSError as exc:
            self._status.setText(str(exc))
            return False
        self._status.setText(tr("Wrote {path}", path=path))
        return True

    def export_branch(self, branch: str, path: str | Path) -> bool:
        if self._design is None:
            return False
        target = branch.strip().lower()
        analysis = next(
            (
                analysis
                for label, analysis in branch_analyses(self._design)
                if label.lower() == target
            ),
            None,
        )
        if analysis is None:
            return False
        try:
            write_sparameters(SParameters.from_analysis(analysis), path)
        except OSError as exc:
            self._status.setText(str(exc))
            return False
        self._status.setText(tr("Wrote {path}", path=path))
        return True

    def _populate(
        self,
        design: (
            DiplexerDesign | BandDiplexerDesign | DuplexerDesign | MultiplexerDesign
        ),
    ) -> None:
        design_kind = kind(design)
        if design_kind is SystemKind.MULTIPLEXER:
            self._populate_multiplexer(cast(MultiplexerDesign, design))
            return
        if design_kind is SystemKind.DUPLEXER:
            self._populate_duplexer(cast(DuplexerDesign, design))
            return
        diplexer = cast(DiplexerDesign | BandDiplexerDesign, design)
        metrics = diplexer.metrics
        rows = (
            (
                tr("Low band"),
                f"{format_engineering(metrics.low_band_hz[0], 'Hz')}–"
                f"{format_engineering(metrics.low_band_hz[1], 'Hz')}",
            ),
            (tr("Low insertion loss"), _db_text(metrics.low_insertion_loss_db)),
            (tr("Low out-of-band"), _db_text(metrics.low_out_of_band_db)),
            (tr("Low return loss"), _db_text(metrics.low_return_loss_db)),
            (
                tr("High band"),
                f"{format_engineering(metrics.high_band_hz[0], 'Hz')}–"
                f"{format_engineering(metrics.high_band_hz[1], 'Hz')}",
            ),
            (tr("High insertion loss"), _db_text(metrics.high_insertion_loss_db)),
            (tr("High out-of-band"), _db_text(metrics.high_out_of_band_db)),
            (tr("High return loss"), _db_text(metrics.high_return_loss_db)),
            (
                tr("Crossover"),
                "n/a"
                if metrics.crossover_hz is None
                else format_engineering(metrics.crossover_hz, "Hz"),
            ),
        )
        self._metrics.setUpdatesEnabled(False)
        try:
            self._metrics.setRowCount(len(rows))
            for row, (label, value) in enumerate(rows):
                self._metrics.setItem(row, 0, QTableWidgetItem(label))
                self._metrics.setItem(row, 1, QTableWidgetItem(value))
        finally:
            self._metrics.setUpdatesEnabled(True)
        self._metrics.resizeRowsToContents()
        self._branch_summary.setText(
            tr(
                "Low branch: {low} components; high branch: {high} components.",
                low=len(diplexer.low_circuit.elements),
                high=len(diplexer.high_circuit.elements),
            )
        )
        network = diplexer.network
        indices = np.linspace(
            0, network.n_points - 1, min(21, network.n_points), dtype=int
        )
        self._samples.setUpdatesEnabled(False)
        try:
            self._samples.setRowCount(indices.size)
            for row, index in enumerate(indices):
                values = (
                    format_engineering(float(network.frequency_hz[index]), "Hz"),
                    _db_text(_db(network.s[index, 1, 0])),
                    _db_text(_db(network.s[index, 2, 0])),
                    _db_text(_db(network.s[index, 0, 0])),
                )
                for column, value in enumerate(values):
                    self._samples.setItem(row, column, QTableWidgetItem(value))
        finally:
            self._samples.setUpdatesEnabled(True)
        self._samples.resizeRowsToContents()

    def _populate_duplexer(self, design: DuplexerDesign) -> None:
        metrics = design.metrics
        target = tr("met") if metrics.meets_target else tr("NOT met")
        rows = (
            (
                tr("TX band"),
                f"{format_engineering(metrics.tx_band_hz[0], 'Hz')}–"
                f"{format_engineering(metrics.tx_band_hz[1], 'Hz')}",
            ),
            (tr("TX insertion loss"), _db_text(metrics.tx_insertion_loss_db)),
            (tr("TX return loss"), _db_text(metrics.tx_return_loss_db)),
            (tr("TX-band isolation"), _db_text(metrics.tx_band_isolation_db)),
            (
                tr("RX band"),
                f"{format_engineering(metrics.rx_band_hz[0], 'Hz')}–"
                f"{format_engineering(metrics.rx_band_hz[1], 'Hz')}",
            ),
            (tr("RX insertion loss"), _db_text(metrics.rx_insertion_loss_db)),
            (tr("RX return loss"), _db_text(metrics.rx_return_loss_db)),
            (tr("RX-band isolation"), _db_text(metrics.rx_band_isolation_db)),
            (tr("Worst isolation"), _db_text(metrics.worst_isolation_db)),
            (
                tr("Target ({target} dB)").format(
                    target=f"{metrics.target_isolation_db:.1f}"
                ),
                target,
            ),
        )
        self._metrics.setUpdatesEnabled(False)
        try:
            self._metrics.setRowCount(len(rows))
            for row, (label, value) in enumerate(rows):
                self._metrics.setItem(row, 0, QTableWidgetItem(label))
                self._metrics.setItem(row, 1, QTableWidgetItem(value))
        finally:
            self._metrics.setUpdatesEnabled(True)
        self._metrics.resizeRowsToContents()
        self._branch_summary.setText(
            tr(
                "TX branch: {tx} components; RX branch: {rx} components; "
                "order {order}.",
                tx=len(design.tx_circuit.elements),
                rx=len(design.rx_circuit.elements),
                order=design.selected_order,
            )
        )
        network = design.network
        indices = np.linspace(
            0, network.n_points - 1, min(21, network.n_points), dtype=int
        )
        self._samples.setUpdatesEnabled(False)
        try:
            self._samples.setRowCount(indices.size)
            for row, index in enumerate(indices):
                values = (
                    format_engineering(float(network.frequency_hz[index]), "Hz"),
                    _db_text(_db(network.s[index, 1, 0])),
                    _db_text(_db(network.s[index, 2, 0])),
                    _db_text(_db(network.s[index, 0, 0])),
                )
                for column, value in enumerate(values):
                    self._samples.setItem(row, column, QTableWidgetItem(value))
        finally:
            self._samples.setUpdatesEnabled(True)
        self._samples.resizeRowsToContents()

    def _populate_multiplexer(self, design: MultiplexerDesign) -> None:
        metrics = design.metrics
        rows: list[tuple[str, str]] = []
        for band in metrics.bands:
            rows.extend(
                [
                    (
                        tr("{label} band").format(label=band.label.capitalize()),
                        f"{format_engineering(band.band_hz[0], 'Hz')}–"
                        f"{format_engineering(band.band_hz[1], 'Hz')}",
                    ),
                    (
                        tr("{label} insertion loss").format(
                            label=band.label.capitalize()
                        ),
                        _db_text(band.insertion_loss_db),
                    ),
                    (
                        tr("{label} out-of-band").format(label=band.label.capitalize()),
                        _db_text(band.out_of_band_db),
                    ),
                    (
                        tr("{label} return loss").format(label=band.label.capitalize()),
                        _db_text(band.return_loss_db),
                    ),
                ]
            )
        for index, crossover in enumerate(metrics.crossovers_hz):
            first = metrics.bands[index].label.capitalize()
            second = metrics.bands[index + 1].label.capitalize()
            rows.append(
                (
                    tr("{first}/{second} crossover").format(first=first, second=second),
                    "n/a" if crossover is None else format_engineering(crossover, "Hz"),
                )
            )
        self._metrics.setUpdatesEnabled(False)
        try:
            self._metrics.setRowCount(len(rows))
            for row, (label, value) in enumerate(rows):
                self._metrics.setItem(row, 0, QTableWidgetItem(label))
                self._metrics.setItem(row, 1, QTableWidgetItem(value))
        finally:
            self._metrics.setUpdatesEnabled(True)
        self._metrics.resizeRowsToContents()
        counts = ", ".join(
            f"{band.label}: {len(circuit.elements)}"
            for band, circuit in zip(design.bands, design.circuits, strict=True)
        )
        self._branch_summary.setText(tr("Branch components: {counts}.", counts=counts))
        network = design.network
        headers = [tr("Frequency")]
        headers += [
            tr("{label} out (dB)").format(label=band.label.capitalize())
            for band in design.bands
        ]
        headers.append(tr("Input S11 (dB)"))
        self._samples.setColumnCount(len(headers))
        self._samples.setHorizontalHeaderLabels(headers)
        indices = np.linspace(
            0, network.n_points - 1, min(21, network.n_points), dtype=int
        )
        self._samples.setUpdatesEnabled(False)
        try:
            self._samples.setRowCount(indices.size)
            for row, index in enumerate(indices):
                values = [
                    format_engineering(float(network.frequency_hz[index]), "Hz"),
                    *[
                        _db_text(_db(network.s[index, band_index + 1, 0]))
                        for band_index in range(len(design.bands))
                    ],
                    _db_text(_db(network.s[index, 0, 0])),
                ]
                for column, value in enumerate(values):
                    self._samples.setItem(row, column, QTableWidgetItem(value))
        finally:
            self._samples.setUpdatesEnabled(True)
        self._samples.resizeRowsToContents()

    def _ensure_output_curves(self, count: int) -> None:
        while len(self._output_curves) < count:
            color = self._output_colors[
                len(self._output_curves) % len(self._output_colors)
            ]
            self._output_curves.append(self._plot.plot(pen=pg.mkPen(color, width=2)))

    def _clear_plot(self) -> None:
        empty = np.array([], dtype=float)
        for curve in (*self._output_curves, self._curve_input, self._curve_isolation):
            curve.setData(empty, empty)
        legend = self._plot.plotItem.legend
        if legend is not None:
            legend.clear()

    def _update_plot(
        self,
        design: (
            DiplexerDesign | BandDiplexerDesign | DuplexerDesign | MultiplexerDesign
        ),
    ) -> None:
        network = design.network
        frequencies = network.frequency_hz
        branch_list = branches(design)
        outputs = [network.s[:, index + 1, 0] for index in range(len(branch_list))]
        labels = [
            tr(f"S{index + 2}1 ({label})")
            for index, (label, _circuit) in enumerate(branch_list)
        ]
        isolation = isolation_curve(design)
        if isolation is None:
            isolation = np.array([], dtype=float)
        self._ensure_output_curves(len(outputs))
        for index, curve in enumerate(self._output_curves):
            if index < len(outputs):
                curve.setData(frequencies, _db_array(outputs[index]))
            else:
                curve.setData(np.array([], dtype=float), np.array([], dtype=float))
        self._curve_input.setData(frequencies, _db_array(network.s[:, 0, 0]))
        self._curve_isolation.setData(frequencies, _db_array(isolation))
        legend = self._plot.plotItem.legend
        if legend is not None:
            legend.clear()
            for index, label in enumerate(labels):
                legend.addItem(self._output_curves[index], label)
            legend.addItem(self._curve_input, tr("S11 (input)"))
            legend.addItem(self._curve_isolation, tr("Worst isolation"))
        self._plot.autoRange()
        self._plot.setYRange(-160.0, 5.0, padding=0.0)

    def _fit_current_schematic(self, *_args: object) -> None:
        if self._results_tabs.currentWidget() is not self._schematic_page:
            return
        panel = self._schematic_tabs.currentWidget()
        if isinstance(panel, SchematicPanel):
            panel.fit_view()

    def _clear_schematic(self) -> None:
        for panel in self._schematic_panels:
            panel.set_circuit(None)
        self._schematic_tabs.clear()

    def _update_schematic(
        self,
        design: (
            DiplexerDesign | BandDiplexerDesign | DuplexerDesign | MultiplexerDesign
        ),
    ) -> None:
        branch_list = branches(design)
        circuits = [circuit for _label, circuit in branch_list]
        labels = [tr(label) for label, _circuit in branch_list]
        for panel in self._schematic_panels:
            panel.set_circuit(None)
        self._schematic_tabs.clear()
        while len(self._schematic_panels) < len(circuits):
            self._schematic_panels.append(SchematicPanel())
        for panel, circuit, label in zip(
            self._schematic_panels, circuits, labels, strict=False
        ):
            panel.set_circuit(circuit)
            self._schematic_tabs.addTab(panel, label)
        self._schematic_tabs.setCurrentIndex(0)
        self._fit_current_schematic()

    def _set_export_enabled(self, enabled: bool) -> None:
        for button in (
            self._export_network_button,
            self._export_build_button,
            self._export_report_button,
            self._export_low_button,
            self._export_mid_button,
            self._export_high_button,
            self._export_schematic_button,
            self._sensitivity_button,
            self._montecarlo_button,
            self._assign_parts_button,
            self._compare_button,
        ):
            button.setEnabled(enabled)

    def _export_network(self) -> None:
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export diplexer .s3p"),
            "diplexer.s3p",
            "Touchstone 3-port (*.s3p);;All files (*)",
        )
        if path:
            if not path.lower().endswith(".s3p"):
                path += ".s3p"
            self.export_network(path)

    def _export_mid(self) -> None:
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export mid branch .s2p"),
            "triplexer_mid.s2p",
            "Touchstone 2-port (*.s2p);;All files (*)",
        )
        if path:
            if not path.lower().endswith(".s2p"):
                path += ".s2p"
            self.export_branch("mid", path)

    def _export_branch(self, branch: str) -> None:
        suffix = "_low" if branch == "low" else "_high"
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export diplexer branch .s2p"),
            f"diplexer{suffix}.s2p",
            "Touchstone 2-port (*.s2p);;All files (*)",
        )
        if path:
            if not path.lower().endswith(".s2p"):
                path += ".s2p"
            self.export_branch(branch, path)
