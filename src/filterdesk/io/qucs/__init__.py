"""Qucs ``.sch`` schematic export from a canonical :class:`Circuit` (Phase 10).

Emits a Qucs/Qucs-S XML schematic with the ladder, two ``Pac`` ports (the
circuit's actual source/load impedances), grounds and an ``.SP`` S-parameter
sweep block, so the file can be simulated directly. Pin offsets follow the
standard Qucs symbols (R/C/L ports at ±30 px; ``Pac`` top pin at -30 px;
``GND`` centred); wire endpoints touch component pins so Qucs connects them
geometrically.
"""

from __future__ import annotations

from pathlib import Path

from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.circuit import (
    Circuit,
    IdealCapacitor,
    IdealInductor,
    IdealParallelLC,
    IdealResistor,
    IdealSeriesLC,
    NonIdealCapacitor,
    NonIdealInductor,
)
from filterdesk.domain.enums import ElementRole
from filterdesk.io.spice import SpiceExportError

_RAIL_Y = 100
_X_START = 100
_LADDER_X = _X_START + 60  # keep the first shunt clear of the P1 source
_PIN = 30  # R/C/L default port offset (px)
_SHUNT_DROP = 30  # wire from rail to shunt top pin
_SHUNT_LEN = 60  # shunt symbol spans ±30
_SOURCE_DROP = 30  # Pac top pin sits 30 px above its origin
_SP_Y = 420  # simulation block, below the ladder
_DEFAULT_SWEEP = SweepConfig(1e6, 1e9, 161, SweepSpacing.LOGARITHMIC)

#: Property tails after the quoted value (Temperature/Symbol per Qucs symbols).
_TAIL: dict[str, str] = {
    "R": '"26.85" 0 "0.0" 0 "0.0" 0 "26.85" 0 "european" 0',
    "C": '"0" 0 "neutral" 0',
    "L": '"0" 0 "neutral" 0',
}


def _value(value: float) -> str:
    return f"{value:.10g}"


class _Builder:
    def __init__(self) -> None:
        self.components: list[str] = []
        self.wires: list[str] = []
        self.x = _LADDER_X
        self._wire(_X_START, _RAIL_Y, _LADDER_X, _RAIL_Y)

    def _comp(
        self, ctype: str, name: str, x: int, y: int, rotate: int, value: str
    ) -> None:
        self.components.append(
            f'<{ctype} {name} 1 {x} {y} 18 -26 0 {rotate} "{value}" 1 {_TAIL[ctype]}>'
        )

    def _wire(self, x1: int, y1: int, x2: int, y2: int) -> None:
        self.wires.append(f'<{x1} {y1} {x2} {y2} "" 0 0 0 "">')

    def advance(self, gap: int = 60) -> None:
        """Extend the rail so the next node clears the previous symbol."""
        x2 = self.x + gap
        self._wire(self.x, _RAIL_Y, x2, _RAIL_Y)
        self.x = x2

    def place_series(self, ctype: str, name: str, value: str) -> None:
        cx = self.x + _PIN
        # Left pin lands on the current node (no wire needed); right pin becomes
        # the next node.
        self._comp(ctype, name, cx, _RAIL_Y, 0, value)
        self.x = cx + _PIN

    def place_shunt_at(self, ctype: str, name: str, x: int, value: str) -> None:
        top = _RAIL_Y + _SHUNT_DROP
        bottom = top + _SHUNT_LEN
        self._wire(x, _RAIL_Y, x, top)
        self._comp(ctype, name, x, top + _SHUNT_LEN // 2, 1, value)
        self._wire(x, bottom, x, bottom + 20)
        self.components.append(f"<GND * 1 {x} {bottom + 20} 0 0 0 0>")

    def place_shunt(self, ctype: str, name: str, value: str) -> None:
        self.place_shunt_at(ctype, name, self.x, value)

    def place_shunt_series(
        self, l_name: str, l_value: str, c_name: str, c_value: str
    ) -> None:
        """Shunt branch with L and C in series to ground."""
        x = self.x
        top = _RAIL_Y + _SHUNT_DROP
        self._wire(x, _RAIL_Y, x, top)
        self._comp("L", l_name, x, top + _SHUNT_LEN // 2, 1, l_value)
        # The C symbol's top pin meets the L bottom pin (no wire needed).
        c_top = top + _SHUNT_LEN
        self._comp("C", c_name, x, c_top + _SHUNT_LEN // 2, 1, c_value)
        c_bottom = c_top + _SHUNT_LEN
        self._wire(x, c_bottom, x, c_bottom + 20)
        self.components.append(f"<GND * 1 {x} {c_bottom + 20} 0 0 0 0>")

    def place_shunt_parallel(
        self, l_name: str, l_value: str, c_name: str, c_value: str
    ) -> None:
        """Shunt tank: L and C in parallel between the rail and ground."""
        x0 = self.x
        x1 = x0 + 40
        self.place_shunt_at("L", l_name, x0, l_value)
        self._wire(x0, _RAIL_Y, x1, _RAIL_Y)
        self.place_shunt_at("C", c_name, x1, c_value)
        self.x = x1

    def place_series_parallel(
        self, l_name: str, l_value: str, c_name: str, c_value: str
    ) -> None:
        """Series tank: L on the rail and C above it, in parallel."""
        x0 = self.x
        x1 = x0 + _SHUNT_LEN
        self._comp("L", l_name, x0 + _PIN, _RAIL_Y, 0, l_value)
        y = _RAIL_Y - 60
        self._comp("C", c_name, x0 + _PIN, y, 0, c_value)
        self._wire(x0, _RAIL_Y, x0, y)
        self._wire(x1, y, x1, _RAIL_Y)
        self.x = x1

    def place_source(self, name: str, num: int, x: int, z_ohm: float) -> None:
        """Place a ``Pac`` port with its top pin on the ladder rail."""
        y = _RAIL_Y + _SOURCE_DROP
        self.components.append(
            f'<Pac {name} 1 {x} {y} 18 -26 0 1 "{num}" 1 "{_value(z_ohm)} Ohm" '
            f'1 "0 dBm" 0 "1 MHz" 0 "0" 0 "26.85" 0 "true" 0 "false" 0>'
        )
        self.components.append(f"<GND * 1 {x} {y + _SOURCE_DROP} 0 0 0 0>")

    def place_transformer(self, name: str, ratio: float) -> None:
        """Place a 4-pin Qucs ``Tr`` at the ladder output (ADR-017)."""
        cx = self.x + 30
        cy = _RAIL_Y + 30
        # Primary top: (self.x, rail); secondary top: (self.x+60, rail).
        # Bottom pins are grounded at rail+60.
        self.components.append(f'<Tr {name} 1 {cx} {cy} -33 -34 0 0 "{ratio:.10g}" 1>')
        self.components.append(f"<GND * 1 {self.x} {_RAIL_Y + 60} 0 0 0 0>")
        self.components.append(f"<GND * 1 {self.x + 60} {_RAIL_Y + 60} 0 0 0 0>")
        self.x += 60


def qucs_schematic(
    circuit: Circuit,
    *,
    title: str = "FilterDesk export",
    z0_ohm: float | None = None,
    sweep: SweepConfig | None = None,
) -> str:
    """Return a simulation-ready Qucs ``.sch`` schematic for ``circuit``.

    ``z0_ohm`` overrides both port impedances; by default the circuit's actual
    source and load impedances are used. ``sweep`` drives the ``.SP`` block
    (1 MHz–1 GHz, 161 log points when omitted).
    """
    if not circuit.elements:
        raise SpiceExportError("circuit has no elements")
    del title  # reserved for a frame/title block; API symmetry with SPICE
    z_in = circuit.port_in.impedance_ohm if z0_ohm is None else float(z0_ohm)
    z_out = circuit.port_out.impedance_ohm if z0_ohm is None else float(z0_ohm)
    if z_in <= 0.0 or z_out <= 0.0:
        raise SpiceExportError("source/load impedance must be > 0")
    sweep = sweep or _DEFAULT_SWEEP
    sweep_type = "log" if sweep.spacing == SweepSpacing.LOGARITHMIC else "lin"

    b = _Builder()
    b.place_source("P1", 1, _X_START, z_in)

    for el in circuit.elements:
        if isinstance(el, (IdealInductor, NonIdealInductor)):
            ctype, value = "L", el.value_h
        elif isinstance(el, (IdealCapacitor, NonIdealCapacitor)):
            ctype, value = "C", el.value_f
        elif isinstance(el, IdealResistor):
            ctype, value = "R", el.value_ohm
        elif isinstance(el, IdealSeriesLC):
            if el.role == ElementRole.SERIES:
                b.place_series("L", f"{el.id}L", _value(el.value_h))
                b.place_series("C", f"{el.id}C", _value(el.value_f))
            else:
                b.place_shunt_series(
                    f"{el.id}L",
                    _value(el.value_h),
                    f"{el.id}C",
                    _value(el.value_f),
                )
            continue
        elif isinstance(el, IdealParallelLC):
            if el.role == ElementRole.SERIES:
                b.place_series_parallel(
                    f"{el.id}L",
                    _value(el.value_h),
                    f"{el.id}C",
                    _value(el.value_f),
                )
            else:
                b.place_shunt_parallel(
                    f"{el.id}L",
                    _value(el.value_h),
                    f"{el.id}C",
                    _value(el.value_f),
                )
            continue
        else:
            raise SpiceExportError(
                f"Qucs .sch export does not support {type(el).__name__}"
            )
        if el.role == ElementRole.SERIES:
            b.place_series(ctype, el.id, _value(value))
        else:
            b.place_shunt(ctype, el.id, _value(value))

    if circuit.output_balun is not None:
        b.advance()
        b.place_transformer("BAL1", circuit.output_balun.turns_ratio)
    elif circuit.output_transformer_ratio != 1.0:
        b.advance()
        b.place_transformer("T1", circuit.output_transformer_ratio)
    b.advance()
    b.place_source("P2", 2, b.x, z_out)
    b.components.append(
        f'<.SP SP1 1 {_X_START} {_SP_Y} 0 65 0 0 "{sweep_type}" '
        f'1 "{_value(sweep.f_start_hz)}" 1 "{_value(sweep.f_stop_hz)}" '
        f'1 "{sweep.n_points}" 1 "no" 0 "1" 0 "2" 0 "no" 0 "no" 0>'
    )

    return (
        "\n".join(
            [
                "<Qucs Schematic 0.0.19>",
                "<Properties>",
                "  <View=0,0,800,800,1,0,0>",
                "</Properties>",
                "<Components>",
                *[f"  {c}" for c in b.components],
                "</Components>",
                "<Wires>",
                *[f"  {w}" for w in b.wires],
                "</Wires>",
            ]
        )
        + "\n"
    )


def write_qucs_schematic(
    circuit: Circuit,
    path: Path | str,
    *,
    title: str = "FilterDesk export",
    z0_ohm: float | None = None,
    sweep: SweepConfig | None = None,
) -> Path:
    out = Path(path)
    out.write_text(
        qucs_schematic(circuit, title=title, z0_ohm=z0_ohm, sweep=sweep),
        encoding="utf-8",
    )
    return out


__all__ = ["qucs_schematic", "write_qucs_schematic"]
