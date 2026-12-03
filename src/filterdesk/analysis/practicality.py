"""Ham-oriented practicality estimate for microstrip circuits.

The estimate is deliberately simple: it bounds the board from the sum of the
series path and the longest shunt branch.  It is not an EM model, a layout or a
DRC engine; it only tells the builder whether a design is likely to fit on a
home-made board and whether the narrowest trace/via count is reasonable.
"""

from __future__ import annotations

from dataclasses import dataclass

from filterdesk.domain.circuit import (
    Circuit,
    MicrostripLineElement,
    MicrostripStubElement,
)
from filterdesk.domain.enums import ElementRole, MicrostripStubKind

_LEVEL_OK = "ok"
_LEVEL_CAUTION = "caution"
_LEVEL_IMPRACTICAL = "impractical"


@dataclass(frozen=True, slots=True)
class PracticalityAssessment:
    """Simple construction estimate for a microstrip circuit."""

    level: str
    summary: str
    board_length_mm: float
    board_width_mm: float
    main_path_mm: float
    max_branch_mm: float
    min_width_mm: float
    max_width_mm: float
    via_count: int
    element_count: int
    warnings: tuple[str, ...] = ()
    suggestions: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "level": self.level,
            "summary": self.summary,
            "board_length_mm": self.board_length_mm,
            "board_width_mm": self.board_width_mm,
            "main_path_mm": self.main_path_mm,
            "max_branch_mm": self.max_branch_mm,
            "min_width_mm": self.min_width_mm,
            "max_width_mm": self.max_width_mm,
            "via_count": self.via_count,
            "element_count": self.element_count,
            "warnings": list(self.warnings),
            "suggestions": list(self.suggestions),
        }


def assess_practicality(
    circuit: Circuit,
    *,
    margin_mm: float = 10.0,
) -> PracticalityAssessment | None:
    """Estimate whether a microstrip circuit is practical to hand-build.

    Returns ``None`` when the circuit has no microstrip lines or stubs.
    """
    microstrip = [
        element
        for element in circuit.elements
        if isinstance(element, (MicrostripLineElement, MicrostripStubElement))
    ]
    if not microstrip:
        return None

    lines = [
        element
        for element in microstrip
        if isinstance(element, MicrostripLineElement)
    ]
    shunt_stubs = [
        element
        for element in microstrip
        if isinstance(element, MicrostripStubElement)
        and element.role is ElementRole.SHUNT
    ]
    series_stubs = [
        element
        for element in microstrip
        if isinstance(element, MicrostripStubElement)
        and element.role is ElementRole.SERIES
    ]
    widths = [element.width_mm for element in microstrip if element.width_mm > 0.0]
    if not widths:
        return None
    min_width = min(widths)
    max_width = max(widths)
    main_path_mm = sum(element.length_m * 1e3 for element in lines) + sum(
        element.length_m * 1e3 for element in series_stubs
    )
    max_branch_mm = max(
        (element.length_m * 1e3 for element in shunt_stubs), default=0.0
    )
    margin = max(0.0, margin_mm)
    board_length_mm = main_path_mm + 2.0 * margin
    board_width_mm = max_branch_mm + max_width + 2.0 * margin
    via_count = sum(
        1
        for element in shunt_stubs
        if element.stub_kind is MicrostripStubKind.SHORT
    )

    level = _LEVEL_OK
    warnings: list[str] = []
    suggestions: list[str] = []

    def raise_level(target: str) -> None:
        nonlocal level
        order = {_LEVEL_OK: 0, _LEVEL_CAUTION: 1, _LEVEL_IMPRACTICAL: 2}
        if order[target] > order[level]:
            level = target

    if board_length_mm > 300.0 or board_width_mm > 150.0:
        raise_level(_LEVEL_IMPRACTICAL)
        warnings.append(
            f"Estimated board {board_length_mm:.0f} x {board_width_mm:.0f} mm "
            "is too large for a typical home-built enclosure."
        )
        suggestions.append(
            "For HF, prefer a lumped LC filter or a coaxial stub; distributed "
            "microstrip is practical at VHF/UHF."
        )
    elif board_length_mm > 150.0 or board_width_mm > 80.0:
        raise_level(_LEVEL_CAUTION)
        warnings.append(
            f"Estimated board {board_length_mm:.0f} x {board_width_mm:.0f} mm "
            "needs a large enclosure; check the mechanical fit."
        )

    if min_width < 0.15:
        raise_level(_LEVEL_IMPRACTICAL)
        warnings.append(
            f"Narrowest trace is {min_width:.3f} mm; home etching may fail."
        )
        suggestions.append(
            "Use a thinner substrate or a lower Z0, or order the board from a "
            "PCB fabrication service."
        )
    elif min_width < 0.25:
        raise_level(_LEVEL_CAUTION)
        warnings.append(
            f"Narrowest trace is {min_width:.3f} mm; verify the etch process."
        )

    if via_count:
        warnings.append(
            f"{via_count} grounded via(s) are required for the shunt short stubs."
        )
        if via_count > 10:
            raise_level(_LEVEL_CAUTION)
            suggestions.append(
                "Many grounded vias increase assembly risk; consider fewer "
                "stubs or a different topology."
            )

    if level == _LEVEL_OK:
        summary = (
            f"Estimated board {board_length_mm:.0f} x {board_width_mm:.0f} mm, "
            f"{via_count} via(s), min trace {min_width:.2f} mm."
        )
    elif level == _LEVEL_CAUTION:
        summary = (
            f"Buildable with care: estimated board {board_length_mm:.0f} x "
            f"{board_width_mm:.0f} mm, {via_count} via(s), min trace "
            f"{min_width:.2f} mm."
        )
    else:
        summary = (
            f"Not practical for home fabrication: estimated board "
            f"{board_length_mm:.0f} x {board_width_mm:.0f} mm, {via_count} "
            f"via(s), min trace {min_width:.2f} mm."
        )
    return PracticalityAssessment(
        level=level,
        summary=summary,
        board_length_mm=board_length_mm,
        board_width_mm=board_width_mm,
        main_path_mm=main_path_mm,
        max_branch_mm=max_branch_mm,
        min_width_mm=min_width,
        max_width_mm=max_width,
        via_count=via_count,
        element_count=len(microstrip),
        warnings=tuple(warnings),
        suggestions=tuple(suggestions),
    )


__all__ = ["PracticalityAssessment", "assess_practicality"]
