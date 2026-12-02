"""Property-based tests for I/O and network invariants (hypothesis)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from filterdesk.analysis.adapters.abcd_ladder import abcd_to_s
from filterdesk.analysis.multiport import SParameters
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.project import (
    Project,
    ProjectMetadata,
    project_to_mapping,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.io.native import load_project, save_project
from filterdesk.io.touchstone import read_sparameters, write_sparameters
from filterdesk.synthesis import synthesize

_SETTINGS = settings(
    max_examples=100,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
_PROJECT_SETTINGS = settings(
    max_examples=30,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


@pytest.fixture(scope="module")
def io_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One directory reused across examples; each test writes before reading."""
    return tmp_path_factory.mktemp("properties-io")


@st.composite
def _frequency_grids(draw: st.DrawFn) -> np.ndarray:
    points = draw(st.integers(min_value=1, max_value=5))
    start = draw(
        st.floats(
            min_value=1e3,
            max_value=1e9,
            allow_nan=False,
            allow_infinity=False,
        )
    )
    step = draw(
        st.floats(
            min_value=1.0,
            max_value=1e6,
            allow_nan=False,
            allow_infinity=False,
        )
    )
    return start + np.arange(points, dtype=float) * step


@st.composite
def _networks(draw: st.DrawFn) -> SParameters:
    frequency = draw(_frequency_grids())
    ports = draw(st.integers(min_value=1, max_value=4))
    count = frequency.size * ports * ports
    values = draw(
        st.lists(
            st.complex_numbers(
                max_magnitude=2.0,
                allow_nan=False,
                allow_infinity=False,
            ),
            min_size=count,
            max_size=count,
        )
    )
    s = np.asarray(values, dtype=np.complex128).reshape(
        frequency.size, ports, ports
    )
    z0 = draw(
        st.floats(
            min_value=1.0,
            max_value=1000.0,
            allow_nan=False,
            allow_infinity=False,
        )
    )
    return SParameters(frequency_hz=frequency, s=s, z0_ohm=z0)


@_SETTINGS
@given(network=_networks())
def test_touchstone_snp_roundtrip(network: SParameters, io_dir: Path) -> None:
    path = io_dir / f"network.s{network.n_ports}p"
    write_sparameters(network, path)
    loaded = read_sparameters(path)

    assert loaded.n_ports == network.n_ports
    assert loaded.n_points == network.n_points
    np.testing.assert_allclose(
        loaded.frequency_hz, network.frequency_hz, rtol=1e-13, atol=0.0
    )
    np.testing.assert_allclose(
        loaded.s, network.s, rtol=1e-12, atol=1e-15
    )
    assert loaded.z0_ohm == pytest.approx(network.z0_ohm, rel=1e-11)


@_SETTINGS
@given(network=_networks(), data=st.data())
def test_port_renumber_matches_permutation(
    network: SParameters, data: st.DataObject
) -> None:
    order = list(data.draw(st.permutations(range(1, network.n_ports + 1))))
    renumbered = network.port_renumber(order)

    indices = [port - 1 for port in order]
    expected = network.s[:, indices, :][:, :, indices]
    np.testing.assert_allclose(renumbered.s, expected, rtol=0.0, atol=0.0)

    inverse = [order.index(port) + 1 for port in range(1, network.n_ports + 1)]
    restored = renumbered.port_renumber(inverse)
    np.testing.assert_allclose(restored.s, network.s, rtol=0.0, atol=0.0)


@_SETTINGS
@given(
    series_z=st.complex_numbers(
        max_magnitude=100.0, allow_nan=False, allow_infinity=False
    ),
    shunt_y=st.complex_numbers(
        max_magnitude=0.1, allow_nan=False, allow_infinity=False
    ),
    z_source=st.floats(
        min_value=1.0, max_value=1000.0, allow_nan=False, allow_infinity=False
    ),
    z_load=st.floats(
        min_value=1.0, max_value=1000.0, allow_nan=False, allow_infinity=False
    ),
)
def test_abcd_to_s_is_reciprocal(
    series_z: complex,
    shunt_y: complex,
    z_source: float,
    z_load: float,
) -> None:
    # Series impedance followed by a shunt admittance has det(ABCD) = 1.
    abcd = np.array(
        [[[1.0, series_z], [shunt_y, 1.0 + series_z * shunt_y]]],
        dtype=np.complex128,
    )
    denominator = (
        abcd[0, 0, 0] * z_load
        + abcd[0, 0, 1]
        + abcd[0, 1, 0] * z_source * z_load
        + abcd[0, 1, 1] * z_source
    )
    assume(abs(denominator) > 1e-9)

    _s11, s21, s12, _s22 = abcd_to_s(abcd, z_source, z_load)
    np.testing.assert_allclose(s12, s21, rtol=1e-12, atol=1e-12)


@_SETTINGS
@given(
    f_start=st.floats(
        min_value=1e3, max_value=1e9, allow_nan=False, allow_infinity=False
    ),
    f_stop=st.floats(
        min_value=1e3, max_value=1e9, allow_nan=False, allow_infinity=False
    ),
    n_points=st.integers(min_value=2, max_value=64),
    spacing=st.sampled_from(list(SweepSpacing)),
)
def test_sweep_grid_is_ordered_and_spans_endpoints(
    f_start: float,
    f_stop: float,
    n_points: int,
    spacing: SweepSpacing,
) -> None:
    assume(f_stop > f_start * (1.0 + 1e-9))
    sweep = SweepConfig(f_start, f_stop, n_points, spacing)
    frequency = sweep.frequencies_hz()

    assert frequency.shape == (n_points,)
    assert frequency[0] == pytest.approx(f_start)
    assert frequency[-1] == pytest.approx(f_stop)
    assert np.all(frequency > 0.0)
    assert np.all(np.diff(frequency) > 0.0)


@_PROJECT_SETTINGS
@given(
    order=st.integers(min_value=1, max_value=9),
    ripple=st.floats(
        min_value=0.001,
        max_value=2.0,
        allow_nan=False,
        allow_infinity=False,
    ),
)
def test_project_roundtrip_preserves_document(
    order: int, ripple: float, io_dir: Path
) -> None:
    spec = FilterSpec(
        family=ApproximationFamily.CHEBYSHEV_TYPE_I,
        response=FilterResponse.LOW_PASS,
        order=order,
        cutoff_hz=100e6,
        cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
        passband_ripple_db=ripple,
        z_source_ohm=50.0,
        z_load_ohm=50.0,
        topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
    )
    project = Project(
        specification=spec,
        circuit=synthesize(spec).circuit,
        sweep=SweepConfig(1e6, 1e9, 64, SweepSpacing.LOGARITHMIC),
        metadata=ProjectMetadata(title=f"n{order}", notes="property"),
        extensions={"property": {"order": order}},
    )

    path = io_dir / "property.filterdesk.json"
    save_project(project, path)
    loaded = load_project(path)

    assert project_to_mapping(loaded) == project_to_mapping(project)
