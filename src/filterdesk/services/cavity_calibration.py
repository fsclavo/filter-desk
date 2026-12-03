"""Cavity coupling calibration from EM/VNA tables.

The tool does not invent iris/loop dimensions. It consumes a monotonic table
measured or simulated for a specific coupling structure and inverts it to the
dimension needed for the required ``k`` or external ``Qe`` targets.
"""

from __future__ import annotations

import csv
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median

from filterdesk.services.cavity import CavityFilterDesign

_QUANTITIES = {
    "k": "k",
    "coupling": "k",
    "qe": "qe_in",
    "qe_in": "qe_in",
    "qein": "qe_in",
    "qe_out": "qe_out",
    "qeout": "qe_out",
}


class CalibrationError(ValueError):
    """Raised for an invalid calibration table or target."""


@dataclass(frozen=True, slots=True)
class CalibrationPoint:
    dimension_mm: float
    value: float


@dataclass(frozen=True, slots=True)
class CalibrationInversion:
    dimension_mm: float | None
    extrapolated: bool
    note: str | None = None


@dataclass(frozen=True, slots=True)
class CalibrationCurve:
    quantity: str
    points: tuple[CalibrationPoint, ...]
    increasing: bool

    def value_at(self, dimension_mm: float) -> float:
        """Linearly interpolate/extrapolate the table at ``dimension_mm``."""
        points = self.points
        if dimension_mm <= points[0].dimension_mm:
            first, second = points[0], points[1]
        elif dimension_mm >= points[-1].dimension_mm:
            first, second = points[-2], points[-1]
        else:
            for left, right in zip(points[:-1], points[1:], strict=True):
                if left.dimension_mm <= dimension_mm <= right.dimension_mm:
                    first, second = left, right
                    break
            else:  # pragma: no cover - guarded by the branches above
                raise CalibrationError("dimension is outside the calibration table")
        span = second.dimension_mm - first.dimension_mm
        if span <= 0.0:
            raise CalibrationError("calibration dimensions must increase")
        fraction = (dimension_mm - first.dimension_mm) / span
        return first.value + fraction * (second.value - first.value)

    def invert(self, target: float) -> CalibrationInversion:
        """Return the dimension that produces ``target``."""
        if target <= 0.0:
            raise CalibrationError("target values must be > 0")
        points = self.points
        values = [point.value for point in points]
        if self.increasing:
            inside = values[0] <= target <= values[-1]
        else:
            inside = values[0] >= target >= values[-1]

        if inside:
            for left, right in zip(points[:-1], points[1:], strict=True):
                if self.increasing:
                    if left.value <= target <= right.value:
                        return CalibrationInversion(
                            _linear_dimension(left, right, target),
                            extrapolated=False,
                        )
                elif left.value >= target >= right.value:
                    return CalibrationInversion(
                        _linear_dimension(left, right, target),
                        extrapolated=False,
                    )
            # Endpoints are handled by the loop; this is a numerical fallback.
            if target == values[0]:
                return CalibrationInversion(points[0].dimension_mm, False)
            if target == values[-1]:
                return CalibrationInversion(points[-1].dimension_mm, False)
            raise CalibrationError("target is inside the range but not bracketed")

        if self.increasing and target < values[0]:
            left, right = points[0], points[1]
        elif self.increasing:
            left, right = points[-2], points[-1]
        elif target > values[0]:
            left, right = points[0], points[1]
        else:
            left, right = points[-2], points[-1]
        dimension = _linear_dimension(left, right, target)
        if dimension is None or dimension <= 0.0:
            return CalibrationInversion(
                None,
                extrapolated=True,
                note="extrapolated dimension is not positive",
            )
        return CalibrationInversion(
            dimension,
            extrapolated=True,
            note="target outside the calibration range; linear extrapolation",
        )


@dataclass(frozen=True, slots=True)
class CalibrationRequest:
    quantity: str
    label: str
    target: float


@dataclass(frozen=True, slots=True)
class CalibrationTarget:
    quantity: str
    label: str
    target: float
    dimension_mm: float | None
    extrapolated: bool
    note: str | None = None


@dataclass(frozen=True, slots=True)
class CavityCalibration:
    curves: tuple[CalibrationCurve, ...]
    targets: tuple[CalibrationTarget, ...]
    warnings: tuple[str, ...] = ()
    meta: dict[str, object] = field(default_factory=dict)

    def summary(self) -> str:
        return (
            f"Cavity calibration: {len(self.curves)} curve(s), "
            f"{len(self.targets)} target(s)"
        )

    def to_mapping(self) -> dict[str, object]:
        return {
            "kind": "cavity-calibration",
            "curves": [
                {
                    "quantity": curve.quantity,
                    "increasing": curve.increasing,
                    "points": [
                        {
                            "dimension_mm": point.dimension_mm,
                            "value": point.value,
                        }
                        for point in curve.points
                    ],
                }
                for curve in self.curves
            ],
            "targets": [
                {
                    "quantity": target.quantity,
                    "label": target.label,
                    "target": target.target,
                    "dimension_mm": target.dimension_mm,
                    "extrapolated": target.extrapolated,
                    "note": target.note,
                }
                for target in self.targets
            ],
            "warnings": list(self.warnings),
            "meta": dict(self.meta),
        }


def _positive_number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise CalibrationError(f"{field} must be a number")
    result = float(value)
    if not math.isfinite(result) or result <= 0.0:
        raise CalibrationError(f"{field} must be finite and > 0")
    return result


def _linear_dimension(
    left: CalibrationPoint, right: CalibrationPoint, target: float
) -> float | None:
    span = right.value - left.value
    if abs(span) < 1e-15:
        return None
    fraction = (target - left.value) / span
    return left.dimension_mm + fraction * (
        right.dimension_mm - left.dimension_mm
    )


def _make_curve(
    quantity: str, points: Sequence[CalibrationPoint]
) -> CalibrationCurve:
    ordered = tuple(sorted(points, key=lambda point: point.dimension_mm))
    if len(ordered) < 2:
        raise CalibrationError(
            f"curve {quantity!r} needs at least two distinct dimensions"
        )
    values = [point.value for point in ordered]
    increasing = all(
        right > left for left, right in zip(values[:-1], values[1:], strict=True)
    )
    decreasing = all(
        right < left for left, right in zip(values[:-1], values[1:], strict=True)
    )
    if not increasing and not decreasing:
        raise CalibrationError(
            f"curve {quantity!r} must be strictly monotonic in value"
        )
    return CalibrationCurve(
        quantity=quantity, points=ordered, increasing=increasing
    )


def read_calibration_csv(path: Path | str) -> tuple[CalibrationCurve, ...]:
    """Read ``dimension_mm,quantity,value`` rows from a calibration CSV."""
    lines = [
        line
        for line in Path(path).read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    if not lines:
        raise CalibrationError("calibration CSV is empty")
    reader = csv.DictReader(lines)
    if reader.fieldnames is None:
        raise CalibrationError("calibration CSV has no header")
    missing = {"dimension_mm", "quantity", "value"} - set(reader.fieldnames)
    if missing:
        raise CalibrationError(
            "calibration CSV is missing columns: " + ", ".join(sorted(missing))
        )

    grouped: dict[str, dict[float, list[float]]] = {}
    for line_number, row in enumerate(reader, start=2):
        if not any(value for value in row.values() if value):
            continue
        raw_quantity = str(row.get("quantity") or "").strip().lower()
        quantity = _QUANTITIES.get(raw_quantity)
        if quantity is None:
            raise CalibrationError(
                f"row {line_number}: unknown quantity {raw_quantity!r}; "
                "use k, qe_in or qe_out"
            )
        try:
            dimension = float(str(row.get("dimension_mm") or ""))
            value = float(str(row.get("value") or ""))
        except ValueError as exc:
            raise CalibrationError(
                f"row {line_number}: dimension_mm and value must be numbers"
            ) from exc
        if not (
            math.isfinite(dimension)
            and math.isfinite(value)
            and dimension > 0.0
            and value > 0.0
        ):
            raise CalibrationError(
                f"row {line_number}: dimensions and values must be finite and > 0"
            )
        grouped.setdefault(quantity, {}).setdefault(dimension, []).append(value)

    if not grouped:
        raise CalibrationError("calibration CSV has no data rows")
    curves: list[CalibrationCurve] = []
    for quantity, by_dimension in sorted(grouped.items()):
        points = tuple(
            CalibrationPoint(dimension, median(values))
            for dimension, values in sorted(by_dimension.items())
        )
        curves.append(_make_curve(quantity, points))
    return tuple(curves)


def requests_for_design(
    design: CavityFilterDesign,
) -> tuple[CalibrationRequest, ...]:
    """Build calibration requests from an electrical cavity design."""
    requests = [
        CalibrationRequest(
            quantity="k",
            label=f"k{coupling.index}{coupling.index + 1}",
            target=coupling.k,
        )
        for coupling in design.couplings
    ]
    requests.append(
        CalibrationRequest("qe_in", "Qe in", design.qe_in)
    )
    requests.append(
        CalibrationRequest("qe_out", "Qe out", design.qe_out)
    )
    return tuple(requests)


def requests_from_mapping(
    data: Mapping[str, object],
) -> tuple[CalibrationRequest, ...]:
    """Build requests from ``filterdesk cavity --json`` or physical JSON."""
    nested = data.get("physical")
    source: Mapping[str, object] = (
        nested if isinstance(nested, Mapping) else data
    )
    couplings = source.get("couplings", data.get("couplings"))
    if couplings is None:
        couplings = source.get("coupling_targets")
    if not isinstance(couplings, list) or not couplings:
        raise CalibrationError("target JSON has no couplings")
    requests: list[CalibrationRequest] = []
    for item in couplings:
        if not isinstance(item, Mapping):
            raise CalibrationError("target JSON coupling entries must be objects")
        try:
            index = int(item.get("index", len(requests) + 1))
            target = _positive_number(item["k"], "coupling k")
        except (KeyError, TypeError, ValueError) as exc:
            raise CalibrationError(
                "target JSON coupling entries need an index and k"
            ) from exc
        requests.append(
            CalibrationRequest("k", f"k{index}{index + 1}", target)
        )
    qe_in = source.get("qe_in", data.get("qe_in"))
    qe_out = source.get("qe_out", data.get("qe_out"))
    if qe_in is not None:
        requests.append(
            CalibrationRequest(
                "qe_in", "Qe in", _positive_number(qe_in, "qe_in")
            )
        )
    if qe_out is not None:
        requests.append(
            CalibrationRequest(
                "qe_out", "Qe out", _positive_number(qe_out, "qe_out")
            )
        )
    return tuple(requests)


def calibrate(
    curves: Sequence[CalibrationCurve],
    requests: Sequence[CalibrationRequest],
) -> CavityCalibration:
    """Resolve each request against its quantity curve."""
    by_quantity = {curve.quantity: curve for curve in curves}
    targets: list[CalibrationTarget] = []
    warnings: list[str] = []
    for request in requests:
        curve = by_quantity.get(request.quantity)
        if curve is None:
            targets.append(
                CalibrationTarget(
                    request.quantity,
                    request.label,
                    request.target,
                    None,
                    False,
                    note="no calibration curve for this quantity",
                )
            )
            warnings.append(
                f"{request.label}: no calibration curve for {request.quantity}"
            )
            continue
        inversion = curve.invert(request.target)
        targets.append(
            CalibrationTarget(
                request.quantity,
                request.label,
                request.target,
                inversion.dimension_mm,
                inversion.extrapolated,
                note=inversion.note,
            )
        )
        if inversion.note:
            warnings.append(f"{request.label}: {inversion.note}")
    return CavityCalibration(
        curves=tuple(curves),
        targets=tuple(targets),
        warnings=tuple(warnings),
        meta={
            "curve_count": len(curves),
            "target_count": len(requests),
            "model": "monotonic calibration table",
            "confidence": "user-supplied EM/VNA data; not fabricated",
        },
    )


__all__ = [
    "CalibrationCurve",
    "CalibrationError",
    "CalibrationInversion",
    "CalibrationPoint",
    "CalibrationRequest",
    "CalibrationTarget",
    "CavityCalibration",
    "calibrate",
    "read_calibration_csv",
    "requests_for_design",
    "requests_from_mapping",
]
