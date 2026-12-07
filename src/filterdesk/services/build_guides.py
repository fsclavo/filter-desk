"""Links from a synthesized design to the in-app build guides.

The guide content lives in the GUI; this small service only maps a filter
specification to a guide title so the build sheet can point the builder to the
right walkthrough without importing GUI code.
"""

from __future__ import annotations

from dataclasses import dataclass

from filterdesk.domain.enums import FilterResponse
from filterdesk.domain.specs import FilterSpec


@dataclass(frozen=True, slots=True)
class BuildGuideLink:
    title: str
    title_es: str

    def note(self) -> str:
        return (
            f"Build guide: Design → Guided build… → {self.title}. "
            "Open the guide for construction and VNA checks."
        )


GUIDE_80M_LPF = BuildGuideLink(
    "80 m transmitter low-pass",
    "Paso-bajo de transmisión 80 m",
)
GUIDE_40M_LPF = BuildGuideLink(
    "40 m transmitter low-pass",
    "Paso-bajo de transmisión 40 m",
)
GUIDE_20M_LPF = BuildGuideLink(
    "20 m transmitter low-pass",
    "Paso-bajo de transmisión 20 m",
)
GUIDE_10M_LPF = BuildGuideLink(
    "10 m transmitter low-pass",
    "Paso-bajo de transmisión 10 m",
)
GUIDE_6M_LPF = BuildGuideLink(
    "6 m transmitter low-pass",
    "Paso-bajo de transmisión 6 m",
)
GUIDE_2M_LPF = BuildGuideLink(
    "2 m transmitter low-pass",
    "Paso-bajo de transmisión 2 m",
)
GUIDE_70CM_LPF = BuildGuideLink(
    "70 cm transmitter low-pass",
    "Paso-bajo de transmisión 70 cm",
)
GUIDE_80M_BPF = BuildGuideLink(
    "80 m receiver preselector",
    "Preselector de recepción 80 m",
)
GUIDE_40M_BPF = BuildGuideLink(
    "40 m receiver preselector",
    "Preselector de recepción 40 m",
)
GUIDE_20M_BPF = BuildGuideLink(
    "20 m receiver preselector",
    "Preselector de recepción 20 m",
)
GUIDE_10M_BPF = BuildGuideLink(
    "10 m receiver preselector",
    "Preselector de recepción 10 m",
)
GUIDE_6M_BPF = BuildGuideLink(
    "6 m receiver preselector",
    "Preselector de recepción 6 m",
)
GUIDE_2M_DIPLEXER = BuildGuideLink(
    "2 m LPF + HPF diplexer",
    "Diplexer LPF + HPF de 2 m",
)


def guide_for_spec(spec: FilterSpec) -> BuildGuideLink | None:
    """Return the build guide that matches a filter specification."""
    if spec.response is FilterResponse.LOW_PASS:
        cutoff = spec.cutoff_hz or 0.0
        if 3.5e6 <= cutoff <= 4.5e6:
            return GUIDE_80M_LPF
        if 7.0e6 <= cutoff <= 8.5e6:
            return GUIDE_40M_LPF
        if 14.0e6 <= cutoff <= 16.5e6:
            return GUIDE_20M_LPF
        if 27.0e6 <= cutoff <= 34.0e6:
            return GUIDE_10M_LPF
        if 50.0e6 <= cutoff <= 65.0e6:
            return GUIDE_6M_LPF
        if 150.0e6 <= cutoff <= 175.0e6:
            return GUIDE_2M_LPF
        if 450.0e6 <= cutoff <= 520.0e6:
            return GUIDE_70CM_LPF
        return None
    if spec.response is FilterResponse.BAND_PASS:
        center = spec.f_center_hz or 0.0
        if 3.5e6 <= center <= 4.0e6:
            return GUIDE_80M_BPF
        if 7.0e6 <= center <= 7.3e6:
            return GUIDE_40M_BPF
        if 14.0e6 <= center <= 14.35e6:
            return GUIDE_20M_BPF
        if 27.5e6 <= center <= 30.5e6:
            return GUIDE_10M_BPF
        if 49.0e6 <= center <= 55.0e6:
            return GUIDE_6M_BPF
    return None


def build_guide_note(spec: FilterSpec | None) -> str | None:
    """Return the build-sheet note for ``spec``, or ``None``."""
    if spec is None:
        return None
    guide = guide_for_spec(spec)
    return None if guide is None else guide.note()


def diplexer_guide_note(low_hz: float, high_hz: float) -> str | None:
    """Return the 2 m diplexer guide note when the cutoffs match that band."""
    if 130e6 <= low_hz <= 160e6 and 130e6 <= high_hz <= 160e6:
        return GUIDE_2M_DIPLEXER.note()
    return None


__all__ = [
    "BuildGuideLink",
    "GUIDE_10M_BPF",
    "GUIDE_10M_LPF",
    "GUIDE_20M_BPF",
    "GUIDE_20M_LPF",
    "GUIDE_2M_DIPLEXER",
    "GUIDE_2M_LPF",
    "GUIDE_40M_BPF",
    "GUIDE_40M_LPF",
    "GUIDE_6M_BPF",
    "GUIDE_6M_LPF",
    "GUIDE_70CM_LPF",
    "GUIDE_80M_BPF",
    "GUIDE_80M_LPF",
    "build_guide_note",
    "diplexer_guide_note",
    "guide_for_spec",
]
