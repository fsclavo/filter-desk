"""Conceptual coupled-line layout sketches."""

from __future__ import annotations

import pytest

from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import ApproximationFamily
from filterdesk.services.coupled_layout import (
    CoupledLayoutError,
    LayoutMode,
    build_coupled_layout,
    render_coupled_layout_dxf,
    render_coupled_layout_svg,
)
from filterdesk.services.coupled_line import (
    CoupledLineBpfConfig,
    design_coupled_line_bpf,
)


def _design(with_substrate: bool = True):
    config = CoupledLineBpfConfig(
        center_hz=100e6,
        bandwidth_hz=10e6,
        order=3,
        family=ApproximationFamily.CHEBYSHEV_TYPE_I,
        ripple_db=0.1,
    )
    sweep = SweepConfig(
        f_start_hz=80e6,
        f_stop_hz=120e6,
        n_points=201,
        spacing=SweepSpacing.LINEAR,
    )
    return design_coupled_line_bpf(
        config, sweep, substrate="FR4" if with_substrate else None
    )


def test_layout_modes_have_traces_and_lengths() -> None:
    design = _design()
    for mode in LayoutMode:
        layout = build_coupled_layout(design, mode)
        assert layout.traces
        assert len(layout.section_lengths_mm) == 4
        assert all(length > 0 for length in layout.section_lengths_mm)
        assert layout.width_mm > 0
        assert layout.height_mm > 0
        assert mode.value in layout.summary()


def test_edge_layout_is_routed_staggered() -> None:
    design = _design()
    layout = build_coupled_layout(design, LayoutMode.EDGE)
    assert layout.routed
    assert not layout.vias
    assert len(layout.traces) == len(design.sections) + 1
    assert [trace.label for trace in layout.traces] == [
        "IN",
        "R1",
        "R2",
        "R3",
        "OUT",
    ]
    overlap = float(layout.meta["overlap_mm"])
    average_width = float(layout.meta["average_width_mm"])
    assert overlap > 0.0
    assert layout.traces[0].x0_mm == pytest.approx(0.0)
    assert layout.traces[-1].x1_mm == pytest.approx(layout.width_mm)
    for index, trace in enumerate(layout.traces):
        assert trace.x0_mm == pytest.approx(index * overlap)
        assert trace.x1_mm - trace.x0_mm == pytest.approx(2.0 * overlap)
        assert trace.width_mm == pytest.approx(average_width)
    for first, second, section in zip(
        layout.traces[:-1], layout.traces[1:], design.sections, strict=True
    ):
        gap = abs(second.y0_mm - first.y0_mm) - first.width_mm
        assert gap == pytest.approx(section.gap_mm or 0.0)


def test_layout_svg_contains_traces() -> None:
    layout = build_coupled_layout(_design(), LayoutMode.HAIRPIN)
    svg = render_coupled_layout_svg(layout)
    assert svg.startswith("<?xml")
    assert "<svg" in svg
    assert svg.count("<line") == len(layout.traces)
    assert "not EM-validated" in svg


def test_layout_requires_geometry() -> None:
    with pytest.raises(CoupledLayoutError):
        build_coupled_layout(_design(with_substrate=False))


def test_layout_dxf_contains_copper_and_outline() -> None:
    layout = build_coupled_layout(_design(), LayoutMode.EDGE)
    dxf = render_coupled_layout_dxf(layout)
    assert "AC1009" in dxf
    assert "TOP_COPPER" in dxf
    assert "BOARD_OUTLINE" in dxf
    assert dxf.count("SOLID") == len(layout.traces)
    assert dxf.rstrip().endswith("EOF")
