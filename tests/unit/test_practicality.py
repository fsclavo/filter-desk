"""Ham-oriented practicality estimates and build-sheet notes."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from filterdesk.analysis.practicality import assess_practicality
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.io.build_sheet import write_build_sheet
from filterdesk.synthesis import synthesize
from filterdesk.synthesis.distributed import design_distributed_highpass_shunt


def _highpass_spec(order: int = 5) -> FilterSpec:
    return FilterSpec(
        family=ApproximationFamily.CHEBYSHEV_TYPE_I,
        response=FilterResponse.HIGH_PASS,
        order=order,
        cutoff_hz=100e6,
        cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_HP_SERIES_C_INPUT,
        passband_ripple_db=0.1,
    )


def test_all_shunt_order5_is_flagged_impractical_at_hf() -> None:
    design = design_distributed_highpass_shunt(
        _highpass_spec(), "FR4", z0_min_ohm=10.0, z0_max_ohm=250.0
    )
    assessment = assess_practicality(design.circuit)
    assert assessment is not None
    assert assessment.level == "impractical"
    assert assessment.board_length_mm > 1000.0
    assert assessment.via_count == 5
    assert assessment.min_width_mm > 0.0
    assert any("too large" in warning for warning in assessment.warnings)
    assert any("HF" in suggestion for suggestion in assessment.suggestions)
    assert design.meta["practicality"]["level"] == "impractical"


def test_all_shunt_order5_becomes_practical_at_1ghz() -> None:
    design = design_distributed_highpass_shunt(
        replace(_highpass_spec(), cutoff_hz=1e9),
        "FR4",
        z0_min_ohm=10.0,
        z0_max_ohm=250.0,
    )
    assessment = assess_practicality(design.circuit)
    assert assessment is not None
    assert assessment.level == "ok"
    assert assessment.board_length_mm < 200.0
    assert assessment.via_count == 5


def test_lumped_circuit_has_no_microstrip_practicality() -> None:
    spec = FilterSpec(
        family=ApproximationFamily.BUTTERWORTH,
        response=FilterResponse.LOW_PASS,
        order=3,
        cutoff_hz=10e6,
        cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
    )
    assert assess_practicality(synthesize(spec).circuit) is None


def test_build_sheet_includes_practicality_notes(tmp_path: Path) -> None:
    spec = _highpass_spec()
    design = design_distributed_highpass_shunt(
        spec, "FR4", z0_min_ohm=10.0, z0_max_ohm=250.0
    )
    target = tmp_path / "order5.md"
    write_build_sheet(
        design.circuit,
        target,
        spec=spec,
        title="Order-5 all-shunt HP",
    )
    text = target.read_text(encoding="utf-8")
    assert "## Notes" in text
    assert "Practicality:" in text
    assert "Estimated board" in text
    assert "coaxial stub" in text
