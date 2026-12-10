"""Shared build-sheet models and column definitions."""

from __future__ import annotations

from dataclasses import dataclass


class BuildSheetError(ValueError):
    """Raised for an unsupported output format or column."""


@dataclass(frozen=True, slots=True)
class BuildSheetRow:
    """One BOM line with optional tolerance, stress and realization details."""

    ref: str
    role: str
    kind: str
    value: float
    unit: str
    value_text: str
    qty: int = 1
    tolerance_pct: float | None = None
    parasitic: str = ""
    v_peak_v: float | None = None
    i_peak_a: float | None = None
    series: str | None = None
    nearest_value: float | None = None
    delta_pct: float | None = None
    dcr_ohm: float | None = None
    srf_hz: float | None = None
    core: str = ""
    turns: int | None = None
    wire_awg: int | None = None
    winding_option: str = ""
    substrate: str = ""
    width_mm: float = 0.0
    length_mm: float = 0.0
    angle_deg: float = 0.0
    stub_kind: str = ""
    manufacturer: str = ""
    mpn: str = ""
    package: str = ""
    part_id: str = ""


BOM_COLUMNS: tuple[str, ...] = (
    "ref",
    "qty",
    "role",
    "type",
    "value",
    "value_si",
    "unit",
    "series",
    "nearest_value",
    "delta_pct",
    "tolerance_pct",
    "parasitic",
    "dcr_ohm",
    "srf_hz",
    "core",
    "turns",
    "wire_awg",
    "winding_option",
    "substrate",
    "width_mm",
    "length_mm",
    "angle_deg",
    "stub_kind",
    "v_peak_v",
    "i_peak_a",
)

#: Columns shown in the human-readable Markdown/HTML tables (kept compact).
_SHEET_COLUMNS: tuple[str, ...] = (
    "ref",
    "role",
    "type",
    "value",
    "tolerance_pct",
    "parasitic",
    "v_peak_v",
    "i_peak_a",
    "series",
    "nearest_value",
    "delta_pct",
    "dcr_ohm",
    "srf_hz",
    "core",
    "turns",
    "wire_awg",
    "winding_option",
    "substrate",
    "width_mm",
    "length_mm",
    "angle_deg",
    "stub_kind",
    "manufacturer",
    "mpn",
    "package",
)
_SHEET_HEADERS: tuple[str, ...] = (
    "Ref",
    "Role",
    "Type",
    "Value",
    "Tol",
    "Parasitic",
    "Vpk",
    "Ipk",
    "Series",
    "Nearest",
    "d%",
    "DCR",
    "SRF",
    "Core",
    "Turns",
    "AWG",
    "Option",
    "Substrate",
    "W",
    "L",
    "Angle",
    "Stub",
    "Mfr",
    "MPN",
    "Package",
)

MULTIPLEXER_BOM_COLUMNS: tuple[str, ...] = (
    "branch",
    *BOM_COLUMNS,
    "manufacturer",
    "mpn",
    "package",
)


__all__ = [
    "BOM_COLUMNS",
    "MULTIPLEXER_BOM_COLUMNS",
    "BuildSheetError",
    "BuildSheetRow",
    "_SHEET_COLUMNS",
    "_SHEET_HEADERS",
]
