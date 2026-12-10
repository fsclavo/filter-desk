"""Reports dialogs."""

from __future__ import annotations

from dataclasses import replace

import pyqtgraph as pg
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from filterdesk.components_std import (
    STARTER_PARTS,
    ComponentLibraryError,
    ESeries,
    LibraryPart,
    model_from_curve_csv,
    read_component_library,
    read_curve_csv,
    search_parts,
    write_component_library,
)
from filterdesk.domain.circuit import (
    physical_components,
)
from filterdesk.domain.units import format_engineering
from filterdesk.gui.i18n import tr
from filterdesk.services.model_comparison import (
    ModelCurveComparison,
    compare_model_curve,
)
from filterdesk.services.part_assignment import assign_nearest_parts
from filterdesk.services.report import system_report
from filterdesk.services.system_ops import (
    SystemDesign,
)


class BuildSheetDialog(QDialog):
    """Options for a BOM / build-sheet export."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Build sheet options"))
        self._series = QComboBox()
        self._series.addItem(tr("No E-series snap"), None)
        for series in ESeries:
            self._series.addItem(series.value, series)
        self._group = QCheckBox(tr("Group identical parts (combine refs and quantity)"))
        form = QFormLayout(self)
        form.addRow(tr("E-series"), self._series)
        form.addRow(self._group)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    def selection(self) -> tuple[ESeries | None, bool]:
        data = self._series.currentData()
        series = ESeries(str(data)) if data is not None else None
        return series, self._group.isChecked()

    @classmethod
    def ask(cls, parent: QWidget | None = None) -> tuple[ESeries | None, bool] | None:
        dialog = cls(parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog.selection()
        return None


class BuildSheetGroupDialog(QDialog):
    """Grouping-only options for a system build-sheet export."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Build sheet options"))
        self._group = QCheckBox(tr("Group identical parts (combine refs and quantity)"))
        form = QFormLayout(self)
        form.addRow(self._group)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)

    @classmethod
    def ask(cls, parent: QWidget | None = None) -> bool | None:
        dialog = cls(parent)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            return dialog._group.isChecked()
        return None


class PartAssignmentDialog(QDialog):
    """Assign library parts to physical L/C components in a system design."""

    def __init__(
        self,
        design: SystemDesign,
        assignments: dict[str, LibraryPart] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Assign real parts"))
        self.setMinimumWidth(1050)
        self._design = design
        self._library: tuple[LibraryPart, ...] = STARTER_PARTS
        self._assignments = dict(assignments or {})
        self._bom_rows: list[tuple[str, str, str, str, float]] = []
        self._filtered_parts: list[LibraryPart] = []
        report = system_report(design)
        for branch in report.branches:
            for comp in physical_components(branch.circuit):
                if comp.kind not in {"inductor", "capacitor"}:
                    continue
                self._bom_rows.append(
                    (
                        f"{branch.label}:{comp.ref}",
                        branch.label,
                        comp.ref,
                        comp.kind,
                        comp.value,
                    )
                )
        self._bom = QTableWidget(0, 5)
        self._bom.setHorizontalHeaderLabels(
            [tr("Branch"), tr("Ref"), tr("Type"), tr("Value"), tr("Assigned MPN")]
        )
        self._bom.verticalHeader().setVisible(False)
        self._bom.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._bom.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._bom.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._bom.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._parts = QTableWidget(0, 5)
        self._parts.setHorizontalHeaderLabels(
            [tr("MPN"), tr("Manufacturer"), tr("Value"), tr("Package"), tr("Delta")]
        )
        self._parts.verticalHeader().setVisible(False)
        self._parts.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._parts.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._parts.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._parts.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._max_delta = QDoubleSpinBox()
        self._max_delta.setRange(0.0, 100.0)
        self._max_delta.setDecimals(1)
        self._max_delta.setValue(10.0)
        self._max_delta.setSuffix(" %")
        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._note = QLabel(
            tr(
                "Automatic assignment only selects a same-kind part within the "
                "maximum delta; otherwise the component stays unassigned. "
                "Manual assignment is always allowed."
            )
        )
        self._note.setWordWrap(True)
        left = QVBoxLayout()
        left.addWidget(QLabel(tr("Components")))
        left.addWidget(self._bom, 1)
        right = QVBoxLayout()
        right.addWidget(QLabel(tr("Library")))
        right.addWidget(self._parts, 1)
        tables = QHBoxLayout()
        tables.addLayout(left, 1)
        tables.addLayout(right, 1)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        auto_button = buttons.addButton(
            tr("Auto-assign"), QDialogButtonBox.ButtonRole.ActionRole
        )
        clear_button = buttons.addButton(
            tr("Clear"), QDialogButtonBox.ButtonRole.ActionRole
        )
        assign_button = buttons.addButton(
            tr("Assign selected"), QDialogButtonBox.ButtonRole.ActionRole
        )
        load_button = buttons.addButton(
            tr("Load library…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        auto_button.clicked.connect(self._auto_assign)
        clear_button.clicked.connect(self._clear)
        assign_button.clicked.connect(self._assign_selected)
        load_button.clicked.connect(self._load_library)
        form = QFormLayout(self)
        form.addRow(tr("Max delta"), self._max_delta)
        form.addRow(tables)
        form.addRow(self._note)
        form.addRow(self._status)
        form.addRow(buttons)
        self._bom.itemSelectionChanged.connect(self._on_bom_selection)
        self._refresh_bom()
        if self._bom_rows:
            self._bom.selectRow(0)

    def assignments(self) -> dict[str, LibraryPart]:
        return dict(self._assignments)

    def _selected_bom(self) -> tuple[str, str, str, str, float] | None:
        row = self._bom.currentRow()
        if row < 0 or row >= len(self._bom_rows):
            return None
        return self._bom_rows[row]

    def _refresh_bom(self) -> None:
        self._bom.setUpdatesEnabled(False)
        try:
            self._bom.setRowCount(len(self._bom_rows))
            for row, (key, branch, ref, kind, value) in enumerate(self._bom_rows):
                part = self._assignments.get(key)
                unit = "H" if kind == "inductor" else "F"
                cells = (
                    branch,
                    ref,
                    kind,
                    format_engineering(value, unit, digits=6),
                    "" if part is None else part.mpn,
                )
                for column, cell in enumerate(cells):
                    self._bom.setItem(row, column, QTableWidgetItem(cell))
        finally:
            self._bom.setUpdatesEnabled(True)
        self._bom.resizeRowsToContents()

    def _on_bom_selection(self) -> None:
        selected = self._selected_bom()
        if selected is None:
            self._parts.setRowCount(0)
            return
        _key, _branch, _ref, kind, value = selected
        self._filtered_parts = sorted(
            search_parts(self._library, kind=kind),
            key=lambda part: abs(part.value_si - value),
        )
        self._parts.setUpdatesEnabled(False)
        try:
            self._parts.setRowCount(len(self._filtered_parts))
            for row, part in enumerate(self._filtered_parts):
                delta = 100.0 * abs(part.value_si - value) / value
                cells = (
                    part.mpn,
                    part.manufacturer,
                    part.value_text,
                    part.package,
                    f"{delta:.1f}%",
                )
                for column, cell in enumerate(cells):
                    self._parts.setItem(row, column, QTableWidgetItem(cell))
        finally:
            self._parts.setUpdatesEnabled(True)
        self._parts.resizeRowsToContents()
        if self._filtered_parts:
            self._parts.selectRow(0)

    def _auto_assign(self) -> None:
        report = system_report(self._design)
        result = assign_nearest_parts(
            [(branch.label, branch.circuit) for branch in report.branches],
            self._library,
            max_delta_pct=self._max_delta.value(),
        )
        self._assignments = dict(result.assignments)
        self._refresh_bom()
        self._status.setText(
            tr(
                "Assigned {assigned} parts; {unassigned} unassigned.",
                assigned=len(result.assignments),
                unassigned=len(result.unassigned),
            )
        )

    def _assign_selected(self) -> None:
        selected = self._selected_bom()
        row = self._parts.currentRow()
        if selected is None or row < 0 or row >= len(self._filtered_parts):
            self._status.setText(tr("Select a component and a library part."))
            return
        self._assignments[selected[0]] = self._filtered_parts[row]
        self._refresh_bom()
        self._status.setText(tr("Assigned {mpn}.", mpn=self._filtered_parts[row].mpn))

    def _clear(self) -> None:
        self._assignments.clear()
        self._refresh_bom()
        self._status.setText(tr("Assignments cleared."))

    def _load_library(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(
            self,
            tr("Load component library"),
            "",
            "Component library (*.json);;All files (*)",
        )
        if not path:
            return
        try:
            self._library = read_component_library(path)
        except (ComponentLibraryError, OSError, ValueError) as exc:
            QMessageBox.critical(self, tr("Component library"), str(exc))
            return
        self._on_bom_selection()
        self._status.setText(tr("Loaded {path}", path=path))


class ComponentLibraryDialog(QDialog):
    """Browse the curated component catalog or an imported library."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Component library"))
        self.setMinimumWidth(860)
        self._parts = STARTER_PARTS
        self._kind = QComboBox()
        self._kind.addItem(tr("All"), None)
        self._kind.addItem(tr("Capacitor"), "capacitor")
        self._kind.addItem(tr("Inductor"), "inductor")
        self._search = QLineEdit()
        self._search.setPlaceholderText(tr("MPN, value, package…"))
        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            [
                tr("MPN"),
                tr("Manufacturer"),
                tr("Kind"),
                tr("Value"),
                tr("Tol"),
                tr("Package"),
            ]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        self._details = QLabel("")
        self._details.setWordWrap(True)
        self._details.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._status = QLabel("")
        self._status.setWordWrap(True)
        self._note = QLabel(
            tr(
                "Catalog-level data only; verify the current manufacturer "
                "datasheet before ordering. No vendor SPICE/model data is "
                "redistributed."
            )
        )
        self._note.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(QLabel(tr("Kind")))
        top.addWidget(self._kind)
        top.addWidget(QLabel(tr("Search")))
        top.addWidget(self._search, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        load_button = buttons.addButton(
            tr("Load library…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        export_button = buttons.addButton(
            tr("Export library…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        curve_button = buttons.addButton(
            tr("Import Q/ESR curve…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        compare_button = buttons.addButton(
            tr("Model vs measurement…"), QDialogButtonBox.ButtonRole.ActionRole
        )
        copy_button = buttons.addButton(
            tr("Copy MPN"), QDialogButtonBox.ButtonRole.ActionRole
        )
        load_button.clicked.connect(self._load_library)
        export_button.clicked.connect(self._export_library)
        curve_button.clicked.connect(self._import_curve)
        compare_button.clicked.connect(self._compare_model)
        copy_button.clicked.connect(self._copy_mpn)
        form = QFormLayout(self)
        form.addRow(top)
        form.addRow(self._table)
        form.addRow(self._details)
        form.addRow(self._note)
        form.addRow(self._status)
        form.addRow(buttons)
        self._kind.currentIndexChanged.connect(self._refresh)
        self._search.textChanged.connect(self._refresh)
        self._table.itemSelectionChanged.connect(self._on_selection)
        self._refresh()

    def current_part(self) -> LibraryPart | None:
        row = self._table.currentRow()
        if row < 0 or row >= len(self._filtered):
            return None
        return self._filtered[row]

    def _refresh(self) -> None:
        kind_data = self._kind.currentData()
        self._filtered = search_parts(
            self._parts,
            kind=None if kind_data is None else str(kind_data),
            query=self._search.text(),
        )
        self._table.setUpdatesEnabled(False)
        try:
            self._table.setRowCount(len(self._filtered))
            for row, part in enumerate(self._filtered):
                cells = (
                    part.mpn,
                    part.manufacturer,
                    part.kind,
                    part.value_text,
                    "" if part.tolerance_pct is None else f"±{part.tolerance_pct:g}%",
                    part.package,
                )
                for column, value in enumerate(cells):
                    self._table.setItem(row, column, QTableWidgetItem(value))
        finally:
            self._table.setUpdatesEnabled(True)
        self._table.resizeRowsToContents()
        if self._filtered:
            self._table.selectRow(0)
        else:
            self._details.setText(tr("No parts match the filter."))

    def _on_selection(self) -> None:
        part = self.current_part()
        if part is None:
            return
        lines = [
            f"{part.manufacturer} {part.mpn}",
            f"{tr('Kind')}: {part.kind}",
            f"{tr('Value')}: {part.value_text}",
            f"{tr('Package')}: {part.package}",
        ]
        if part.tolerance_pct is not None:
            lines.append(f"{tr('Tolerance')}: ±{part.tolerance_pct:g}%")
        if part.voltage_v is not None:
            lines.append(f"{tr('Voltage')}: {part.voltage_v:g} V")
        if part.current_a is not None:
            lines.append(f"{tr('Current')}: {part.current_a:g} A")
        if part.dcr_ohm is not None:
            lines.append(f"{tr('DCR')}: {part.dcr_ohm:g} Ω")
        if part.srf_hz is not None:
            lines.append(f"{tr('SRF')}: {format_engineering(part.srf_hz, 'Hz')}")
        if part.q_min is not None:
            lines.append(f"{tr('Q min')}: {part.q_min:g}")
        if part.esr_ohm is not None:
            lines.append(f"{tr('ESR')}: {part.esr_ohm:g} Ω")
        if part.esl_h is not None:
            lines.append(f"{tr('ESL')}: {format_engineering(part.esl_h, 'H')}")
        if part.model is not None:
            lines.append(
                f"{tr('Model')}: {part.model.model_id or tr('unnamed')} "
                f"({part.model.confidence})"
            )
            if part.model.q_points:
                lines.append(f"{tr('Q curve points')}: {len(part.model.q_points)}")
            if part.model.esr_points:
                lines.append(f"{tr('ESR curve points')}: {len(part.model.esr_points)}")
            if part.model.source:
                lines.append(f"{tr('Model source')}: {part.model.source}")
            if part.model.notes:
                lines.append(f"{tr('Model notes')}: {part.model.notes}")
        if part.source:
            lines.append(f"{tr('Source')}: {part.source}")
        if part.notes:
            lines.append(f"{tr('Notes')}: {part.notes}")
        self._details.setText("\n".join(lines))

    def _load_library(self) -> None:
        path, _selected = QFileDialog.getOpenFileName(
            self,
            tr("Load component library"),
            "",
            "Component library (*.json);;All files (*)",
        )
        if not path:
            return
        try:
            self._parts = read_component_library(path)
        except (ComponentLibraryError, OSError, ValueError) as exc:
            QMessageBox.critical(self, tr("Component library"), str(exc))
            return
        self._refresh()
        self._status.setText(tr("Loaded {path}", path=path))

    def _export_library(self) -> None:
        path, _selected = QFileDialog.getSaveFileName(
            self,
            tr("Export component library"),
            "components.json",
            "Component library (*.json);;All files (*)",
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            write_component_library(self._parts, path)
        except OSError as exc:
            QMessageBox.critical(self, tr("Component library"), str(exc))
            return
        self._status.setText(tr("Wrote {path}", path=path))

    def _import_curve(self) -> None:
        part = self.current_part()
        if part is None:
            QMessageBox.information(
                self,
                tr("Component library"),
                tr("Select a part first."),
            )
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Import Q/ESR curve"),
            "",
            "CSV (*.csv);;All files (*)",
        )
        if not path:
            return
        confidence, accepted = QInputDialog.getItem(
            self,
            tr("Import Q/ESR curve"),
            tr("Model confidence"),
            ["datasheet", "measured", "vendor", "estimated"],
            1,
            False,
        )
        if not accepted:
            return
        curve = "q" if part.kind == "inductor" else "esr"
        try:
            model = model_from_curve_csv(
                path,
                model_id=f"{part.mpn}-{curve}",
                curve=curve,
                confidence=confidence,
            )
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, tr("Component library"), str(exc))
            return
        updated = replace(part, model=model)
        self._parts = tuple(
            updated if item.id == part.id else item for item in self._parts
        )
        self._refresh()
        for row, item in enumerate(self._filtered):
            if item.id == part.id:
                self._table.selectRow(row)
                break
        points = model.q_points if curve == "q" else model.esr_points
        self._status.setText(
            tr(
                "Imported {count} curve points into {mpn}",
                count=len(points),
                mpn=part.mpn,
            )
        )

    def _compare_model(self) -> None:
        part = self.current_part()
        if part is None:
            QMessageBox.information(
                self,
                tr("Component library"),
                tr("Select a part first."),
            )
            return
        if part.model is None:
            QMessageBox.information(
                self,
                tr("Model vs measurement"),
                tr("Part has no model curve."),
            )
            return
        curve = "q" if part.kind == "inductor" else "esr"
        model_points = part.model.q_points if curve == "q" else part.model.esr_points
        if not model_points:
            QMessageBox.information(
                self,
                tr("Model vs measurement"),
                tr("The model has no {curve} curve.", curve=curve.upper()),
            )
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("Model vs measurement"),
            "",
            "CSV (*.csv);;All files (*)",
        )
        if not path:
            return
        try:
            measured = read_curve_csv(path)
            comparison = compare_model_curve(
                part.model,
                measured,
                curve=curve,
                part_mpn=part.mpn,
            )
        except (OSError, ValueError) as exc:
            QMessageBox.critical(self, tr("Model vs measurement"), str(exc))
            return
        self._status.setText(comparison.summary())
        ModelComparisonDialog(comparison, self).exec()

    def _copy_mpn(self) -> None:
        part = self.current_part()
        if part is None:
            return
        QApplication.clipboard().setText(part.mpn)
        self._status.setText(tr("Copied {mpn}", mpn=part.mpn))


class ModelComparisonDialog(QDialog):
    """Table and plot for a manufacturer model vs measured curve."""

    def __init__(
        self,
        comparison: ModelCurveComparison,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Model vs measurement"))
        self.setMinimumSize(780, 560)
        self._comparison = comparison
        summary = QLabel(comparison.summary())
        summary.setWordWrap(True)
        model_range = QLabel(
            tr(
                "Model range: {min} – {max}",
                min=format_engineering(comparison.model_min_hz, "Hz"),
                max=format_engineering(comparison.model_max_hz, "Hz"),
            )
        )
        model_range.setWordWrap(True)

        self._table = QTableWidget(len(comparison.points), 6)
        self._table.setHorizontalHeaderLabels(
            [
                tr("Frequency"),
                tr("Measured"),
                tr("Model"),
                tr("Error"),
                tr("Rel. error"),
                tr("Range"),
            ]
        )
        self._table.verticalHeader().setVisible(False)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        for row, point in enumerate(comparison.points):
            relative = (
                "—"
                if point.relative_error_pct is None
                else f"{point.relative_error_pct:.3g} %"
            )
            cells = (
                format_engineering(point.frequency_hz, "Hz"),
                f"{point.measured:.6g}",
                f"{point.predicted:.6g}",
                f"{point.error:+.6g}",
                relative,
                tr("outside") if point.extrapolated else tr("inside"),
            )
            for column, value in enumerate(cells):
                self._table.setItem(row, column, QTableWidgetItem(value))

        self._plot = pg.PlotWidget(title=tr("Model vs measurement"))
        self._plot.setLogMode(x=True, y=False)
        self._plot.showGrid(x=True, y=True, alpha=0.3)
        self._plot.setLabel("bottom", tr("Frequency"), units="Hz")
        self._plot.setLabel("left", "Q" if comparison.curve == "q" else "ESR (Ω)")
        self._plot.addLegend()
        frequencies = [point.frequency_hz for point in comparison.points]
        self._plot.plot(
            frequencies,
            [point.measured for point in comparison.points],
            pen=None,
            symbol="o",
            symbolSize=7,
            name=tr("Measured"),
        )
        self._plot.plot(
            frequencies,
            [point.predicted for point in comparison.points],
            pen=pg.mkPen("#1f77b4", width=2),
            symbol="x",
            symbolSize=7,
            name=tr("Model"),
        )

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(summary)
        layout.addWidget(model_range)
        layout.addWidget(self._table, 1)
        layout.addWidget(self._plot, 2)
        layout.addWidget(buttons)
