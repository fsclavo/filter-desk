"""Build-sheet row construction, grouping and summary helpers."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import replace

from filterdesk.analysis.stress import StressReport
from filterdesk.components_std import ESeries, LibraryPart, nearest_e_series
from filterdesk.confidence import assumptions_for_circuit
from filterdesk.domain.circuit import (
    Circuit,
    PhysicalComponent,
    physical_components,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.domain.units import format_engineering
from filterdesk.io.build_sheet.models import (
    _SHEET_COLUMNS,
    BuildSheetError,
    BuildSheetRow,
)


def _balun_value_text(comp: PhysicalComponent) -> str:
    winding = comp.winding
    if winding is None or winding.turns is None:
        return f"{comp.value:.4g}:1"
    secondary = winding.turns_secondary
    if secondary is None:
        return f"{winding.turns}T"
    if secondary >= winding.turns:
        turns = f"1:{secondary / winding.turns:.3g}"
    else:
        turns = f"{winding.turns / secondary:.3g}:1"
    impedance = (
        f"{winding.impedance_ratio:.4g}" if winding.impedance_ratio is not None else "?"
    )
    return f"{turns} turns / {impedance} Z"


def _balun_parasitic_text(comp: PhysicalComponent) -> str:
    assert comp.winding is not None
    text = f"balun {comp.winding.material} {comp.winding.topology}"
    if comp.winding_option:
        text += f"; option {comp.winding_option}"
    if comp.dcr_primary_ohm is not None or comp.dcr_secondary_ohm is not None:
        low = "?" if comp.dcr_primary_ohm is None else f"{comp.dcr_primary_ohm:.3g}"
        high = (
            "?" if comp.dcr_secondary_ohm is None else f"{comp.dcr_secondary_ohm:.3g}"
        )
        text += f"; DCR low/high {low}/{high} Ohm"
    if comp.leakage_h:
        text += f"; Lk {format_engineering(comp.leakage_h, 'H', digits=3)}"
    return text


def _parasitic_text(comp: PhysicalComponent) -> str:
    parts: list[str] = []
    if comp.series_resistance_ohm:
        parts.append(f"R={format_engineering(comp.series_resistance_ohm, 'Ohm')}")
    if comp.parallel_capacitance_f:
        parts.append(f"Cp={format_engineering(comp.parallel_capacitance_f, 'F')}")
    if comp.esr_ohm:
        parts.append(f"ESR={format_engineering(comp.esr_ohm, 'Ohm')}")
    if comp.esl_h:
        parts.append(f"ESL={format_engineering(comp.esl_h, 'H')}")
    return "  ".join(parts)


def _component_srf_hz(comp: PhysicalComponent) -> float | None:
    if comp.kind == "inductor" and comp.parallel_capacitance_f > 0.0:
        return 1.0 / (
            2.0 * math.pi * math.sqrt(comp.value * comp.parallel_capacitance_f)
        )
    if comp.kind == "capacitor" and comp.esl_h > 0.0:
        return 1.0 / (2.0 * math.pi * math.sqrt(comp.esl_h * comp.value))
    return None


def _nearest(value: float, series: ESeries) -> tuple[float, float]:
    snapped = nearest_e_series(value, series)
    delta_pct = 100.0 * (snapped - value) / value
    return snapped, delta_pct


def _group_key(row: BuildSheetRow) -> tuple[object, ...]:
    if row.series is not None and row.nearest_value is not None:
        part = (row.kind, row.series, round(row.nearest_value, 15))
    else:
        part = (row.kind, row.value_text, round(row.value, 15))
    return (
        part,
        row.tolerance_pct,
        row.core,
        row.turns,
        row.wire_awg,
        row.winding_option,
        row.substrate,
        row.width_mm,
        row.length_mm,
        row.angle_deg,
        row.stub_kind,
        row.manufacturer,
        row.mpn,
        row.package,
        row.part_id,
    )


def _max_optional(a: float | None, b: float | None) -> float | None:
    values = [value for value in (a, b) if value is not None]
    return max(values) if values else None


def _group_rows(rows: list[BuildSheetRow]) -> list[BuildSheetRow]:
    grouped: dict[tuple[object, ...], BuildSheetRow] = {}
    order: list[tuple[object, ...]] = []
    for row in rows:
        key = _group_key(row)
        if key not in grouped:
            grouped[key] = row
            order.append(key)
            continue
        existing = grouped[key]
        grouped[key] = replace(
            existing,
            ref=f"{existing.ref}, {row.ref}",
            qty=existing.qty + row.qty,
            v_peak_v=_max_optional(existing.v_peak_v, row.v_peak_v),
            i_peak_a=_max_optional(existing.i_peak_a, row.i_peak_a),
        )
    return [grouped[key] for key in order]


def build_sheet_rows(
    circuit: Circuit,
    *,
    tolerances: Mapping[str, float] | None = None,
    stress: StressReport | None = None,
    series: ESeries | None = None,
    group: bool = False,
    parts: Mapping[str, LibraryPart] | None = None,
) -> list[BuildSheetRow]:
    """Expand ``circuit`` into BOM rows (optionally snapped and grouped)."""
    tol = tolerances or {}
    part_map = parts or {}
    by_ref = {e.ref: e for e in stress.entries} if stress is not None else {}
    rows: list[BuildSheetRow] = []
    for comp in physical_components(circuit):
        library_part = part_map.get(comp.ref)
        entry = by_ref.get(comp.ref)
        series_tag: str | None = None
        nearest: float | None = None
        delta: float | None = None
        if (
            series is not None
            and comp.kind in {"inductor", "capacitor"}
            and comp.value > 0.0
        ):
            series_tag = series.value
            nearest, delta = _nearest(comp.value, series)
        rows.append(
            BuildSheetRow(
                ref=comp.ref,
                role=comp.role,
                kind=comp.kind,
                value=comp.value,
                unit=comp.unit,
                value_text=(
                    (
                        _balun_value_text(comp)
                        if comp.kind == "balun"
                        else f"{comp.value:.4g}:1"
                    )
                    if comp.kind in {"transformer", "balun"}
                    else format_engineering(comp.value, comp.unit, digits=6)
                ),
                tolerance_pct=tol.get(comp.ref),
                parasitic=(
                    "ideal"
                    if comp.kind == "transformer"
                    else (
                        _balun_parasitic_text(comp)
                        if comp.kind == "balun" and comp.winding is not None
                        else (
                            "TEM line"
                            if comp.kind == "microstrip_line"
                            else (
                                f"TEM {comp.stub_kind} stub"
                                if comp.kind == "microstrip_stub"
                                else _parasitic_text(comp)
                            )
                        )
                    )
                ),
                v_peak_v=entry.v_peak_v if entry is not None else None,
                i_peak_a=entry.i_peak_a if entry is not None else None,
                series=series_tag,
                nearest_value=nearest,
                delta_pct=delta,
                dcr_ohm=(
                    comp.series_resistance_ohm
                    if comp.kind == "inductor" and comp.series_resistance_ohm > 0.0
                    else (
                        (comp.dcr_primary_ohm or 0.0) + (comp.dcr_secondary_ohm or 0.0)
                        if comp.kind == "balun"
                        and (
                            comp.dcr_primary_ohm is not None
                            or comp.dcr_secondary_ohm is not None
                        )
                        else None
                    )
                ),
                srf_hz=(
                    comp.srf_hz if comp.srf_hz is not None else _component_srf_hz(comp)
                ),
                core=comp.winding.core if comp.winding is not None else "",
                turns=comp.winding.turns if comp.winding is not None else None,
                wire_awg=(comp.winding.wire_awg if comp.winding is not None else None),
                winding_option=comp.winding_option,
                substrate=comp.substrate,
                width_mm=comp.width_mm,
                length_mm=comp.length_mm,
                angle_deg=comp.angle_deg,
                stub_kind=comp.stub_kind,
                manufacturer=(
                    library_part.manufacturer if library_part is not None else ""
                ),
                mpn=library_part.mpn if library_part is not None else "",
                package=library_part.package if library_part is not None else "",
                part_id=library_part.id if library_part is not None else "",
            )
        )
    return _group_rows(rows) if group else rows


def _column_value(row: BuildSheetRow, column: str, *, human: bool = False) -> str:
    if column == "ref":
        return row.ref
    if column == "qty":
        return str(row.qty)
    if column == "role":
        return row.role
    if column == "type":
        return row.kind
    if column == "value":
        return row.value_text
    if column == "value_si":
        return f"{row.value:.6g}"
    if column == "unit":
        return row.unit
    if column == "series":
        return row.series or ""
    if column == "nearest_value":
        if row.nearest_value is None:
            return ""
        return (
            format_engineering(row.nearest_value, row.unit, digits=6)
            if human
            else f"{row.nearest_value:.6g}"
        )
    if column == "delta_pct":
        return "" if row.delta_pct is None else f"{row.delta_pct:+.2f}"
    if column == "tolerance_pct":
        return "" if row.tolerance_pct is None else f"{row.tolerance_pct:g}"
    if column == "parasitic":
        return row.parasitic
    if column == "dcr_ohm":
        return "" if row.dcr_ohm is None else f"{row.dcr_ohm:.4g}"
    if column == "srf_hz":
        if row.srf_hz is None:
            return ""
        return (
            format_engineering(row.srf_hz, "Hz", digits=6)
            if human
            else f"{row.srf_hz:.6g}"
        )
    if column == "core":
        return row.core
    if column == "turns":
        return "" if row.turns is None else str(row.turns)
    if column == "wire_awg":
        return "" if row.wire_awg is None else str(row.wire_awg)
    if column == "winding_option":
        return row.winding_option
    if column == "substrate":
        return row.substrate
    if column == "width_mm":
        return "" if row.width_mm <= 0.0 else f"{row.width_mm:.4g}"
    if column == "length_mm":
        return "" if row.length_mm <= 0.0 else f"{row.length_mm:.4g}"
    if column == "angle_deg":
        return "" if row.angle_deg <= 0.0 else f"{row.angle_deg:.4g}"
    if column == "stub_kind":
        return row.stub_kind
    if column == "manufacturer":
        return row.manufacturer
    if column == "mpn":
        return row.mpn
    if column == "package":
        return row.package
    if column == "part_id":
        return row.part_id
    if column == "v_peak_v":
        return "" if row.v_peak_v is None else f"{row.v_peak_v:.4g}"
    if column == "i_peak_a":
        return "" if row.i_peak_a is None else f"{row.i_peak_a:.4g}"
    raise BuildSheetError(f"unknown column: {column!r}")


def summary_pairs(
    spec: FilterSpec | None,
    *,
    power_w: float = 0.0,
) -> list[tuple[str, str]]:
    """Specification rows for the build-sheet header (empty without a spec)."""
    if spec is None:
        return []
    pairs: list[tuple[str, str]] = [
        ("Family", spec.family.value),
        ("Response", spec.response.value),
        ("Order", str(spec.order)),
    ]
    if spec.cutoff_hz > 0.0:
        pairs.append(("Cutoff", format_engineering(spec.cutoff_hz, "Hz", digits=6)))
    if spec.f_center_hz is not None:
        pairs.append(("Center", format_engineering(spec.f_center_hz, "Hz", digits=6)))
    if spec.bandwidth_hz is not None:
        pairs.append(
            ("Bandwidth", format_engineering(spec.bandwidth_hz, "Hz", digits=6))
        )
    pairs.append(("Source Z", format_engineering(spec.z_source_ohm, "Ohm")))
    pairs.append(("Load Z", format_engineering(spec.z_load_ohm, "Ohm")))
    if spec.passband_ripple_db is not None:
        pairs.append(("Passband ripple", f"{spec.passband_ripple_db:g} dB"))
    if spec.stopband_attenuation_db is not None:
        pairs.append(("Stopband attenuation", f"{spec.stopband_attenuation_db:g} dB"))
    if spec.m_parameter is not None:
        pairs.append(("m parameter", f"{spec.m_parameter:g}"))
    if power_w > 0.0:
        pairs.append(("Forward power", f"{power_w:g} W"))
    return pairs


def _table_cells(row: BuildSheetRow) -> list[str]:
    return [_column_value(row, column, human=True) for column in _SHEET_COLUMNS]


def multiplexer_build_rows(
    branches: Sequence[tuple[str, Circuit]],
    *,
    tolerances: Mapping[str, Mapping[str, float]] | None = None,
    series: ESeries | None = None,
    group: bool = False,
    parts: Mapping[str, LibraryPart] | None = None,
) -> list[tuple[str, BuildSheetRow]]:
    """Expand each labelled branch into combined BOM rows."""
    tol = tolerances or {}
    part_map = parts or {}
    rows: list[tuple[str, BuildSheetRow]] = []
    for label, circuit in branches:
        branch_parts = {
            key.split(":", 1)[1]: value
            for key, value in part_map.items()
            if key.startswith(f"{label}:")
        }
        for row in build_sheet_rows(
            circuit,
            tolerances=tol.get(label, {}),
            series=series,
            group=group,
            parts=branch_parts,
        ):
            rows.append((label, row))
    return rows


def _multiplexer_assumptions(
    branches: Sequence[tuple[str, Circuit]],
) -> list[str]:
    items: list[str] = []
    for _label, circuit in branches:
        for item in assumptions_for_circuit(circuit):
            if item not in items:
                items.append(item)
    return items


__all__ = [
    "build_sheet_rows",
    "multiplexer_build_rows",
    "summary_pairs",
]
