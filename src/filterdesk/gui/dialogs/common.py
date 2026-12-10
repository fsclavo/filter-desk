"""Shared dialog widgets and formatting helpers."""

from __future__ import annotations

import math

import numpy as np
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from filterdesk.confidence import ITEMS, ConfidenceItem, confidence_for
from filterdesk.domain.units import format_engineering
from filterdesk.gui.i18n import tr
from filterdesk.services.system_parasitics import (
    SystemParasiticsConfig,
)


class EngineeringLineEdit(QLineEdit):
    """Line edit for values like ``140M``, ``4.7p``."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(tr("e.g. 140M, 50, 10n"))


_CONFIDENCE_COLORS: dict[str, str] = {
    "ideal": "#546e7a",
    "validated": "#1b5e20",
    "cross-checked": "#0d47a1",
    "estimated": "#8a4b00",
    "experimental": "#8e1b1b",
    "not evaluated": "#555555",
}


class ConfidenceBadge(QLabel):
    """Small, consistent model-confidence label with an explanatory tooltip."""

    def __init__(
        self, key: str, parent: QWidget | None = None, *, prefix: str = ""
    ) -> None:
        super().__init__(parent)
        self._item: ConfidenceItem | None = None
        self._prefix = prefix
        self.set_key(key)

    @property
    def item(self) -> ConfidenceItem | None:
        return self._item

    def set_key(self, key: str, *, prefix: str | None = None) -> None:
        if prefix is not None:
            self._prefix = prefix
        self.set_item(confidence_for(key))

    def set_item(self, item: ConfidenceItem, *, prefix: str | None = None) -> None:
        if prefix is not None:
            self._prefix = prefix
        self._item = item
        color = _CONFIDENCE_COLORS[item.level.value]
        label = f"{self._prefix}: " if self._prefix else "Model: "
        self.setText(f"{label}{item.level.value}")
        self.setStyleSheet(
            f"QLabel {{ color: white; background: {color}; padding: 2px 7px; "
            "border-radius: 4px; }"
        )
        self.setToolTip(
            f"{item.area}\nEvidence: {item.evidence}\nLimits: {item.limits}"
        )


class ConfidenceStrip(QWidget):
    """Compact, contextual filter-result status strip."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 2, 4, 2)
        self._layout.addWidget(QLabel("Model status:"))
        self._layout.addStretch(1)
        self._items: tuple[ConfidenceItem, ...] = ()

    @property
    def items(self) -> tuple[ConfidenceItem, ...]:
        return self._items

    def set_items(self, items: tuple[ConfidenceItem, ...]) -> None:
        self._items = items
        while self._layout.count() > 2:
            layout_item = self._layout.takeAt(2)
            if layout_item is not None:
                widget = layout_item.widget()
                if widget is not None:
                    widget.deleteLater()
        for confidence_item in items:
            badge = ConfidenceBadge(confidence_item.key, prefix=confidence_item.area)
            badge.set_item(confidence_item)
            self._layout.addWidget(badge)


class ConfidenceDialog(QDialog):
    """Read-only inventory of what is validated, estimated or experimental."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Model confidence")
        self.resize(820, 460)
        table = QTableWidget(len(ITEMS), 4)
        table.setHorizontalHeaderLabels(["Area", "Status", "Evidence", "Limits"])
        table.verticalHeader().setVisible(False)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setWordWrap(True)
        table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for row, item in enumerate(ITEMS):
            table.setItem(row, 0, QTableWidgetItem(item.area))
            table.setItem(row, 1, QTableWidgetItem(item.level.value))
            table.setItem(row, 2, QTableWidgetItem(item.evidence))
            table.setItem(row, 3, QTableWidgetItem(item.limits))
        table.resizeRowsToContents()
        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Model status is explicit: validated / cross-checked / estimated / "
                "experimental / not evaluated. Estimates are not guarantees."
            )
        )
        layout.addWidget(table)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


def _mc_value(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f} dB"


def _mc_pair(first: float | None, second: float | None) -> str:
    if first is None or second is None:
        return "n/a"
    return f"{first:.2f} / {second:.2f} dB"


def _mc_triplet(first: float | None, second: float | None, third: float | None) -> str:
    if first is None or second is None or third is None:
        return "n/a"
    return f"{first:.2f} / {second:.2f} / {third:.2f} dB"


def _delta_text(value: float | None) -> str:
    return "—" if value is None else f"{value:+.3f}"


def _parasitics_text(config: SystemParasiticsConfig) -> str:
    parts: list[str] = []
    if config.inductor_q is not None:
        parts.append(f"Q={config.inductor_q:g}")
    if config.inductor_dcr_ohm > 0.0:
        parts.append(f"DCR={format_engineering(config.inductor_dcr_ohm, 'Ohm')}")
    if config.inductor_parallel_capacitance_f > 0.0:
        parts.append(
            f"Cp={format_engineering(config.inductor_parallel_capacitance_f, 'F')}"
        )
    if config.inductor_srf_hz is not None:
        parts.append(f"SRF={format_engineering(config.inductor_srf_hz, 'Hz')}")
    if config.capacitor_esr_ohm > 0.0:
        parts.append(f"ESR={format_engineering(config.capacitor_esr_ohm, 'Ohm')}")
    if config.capacitor_esl_h > 0.0:
        parts.append(f"ESL={format_engineering(config.capacitor_esl_h, 'H')}")
    return ", ".join(parts) if parts else "off"


def _form_pair(
    label_a: str, widget_a: QWidget, label_b: str, widget_b: QWidget
) -> QWidget:
    container = QWidget()
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(QLabel(label_a))
    layout.addWidget(widget_a, 1)
    layout.addSpacing(12)
    layout.addWidget(QLabel(label_b))
    layout.addWidget(widget_b, 1)
    return container


def _db_array(values: np.ndarray) -> np.ndarray:
    return np.asarray(
        20.0 * np.log10(np.maximum(np.abs(values), 1e-15)),
        dtype=np.float64,
    )


def _optional_float(text: str) -> float | None:
    value = text.strip()
    return None if not value else float(value)


def _db(value: complex) -> float:
    return 20.0 * math.log10(max(abs(value), 1e-15))


def _db_text(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.2f} dB"
