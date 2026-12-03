"""Experimental microstrip stepped-impedance low-pass synthesis.

Orders 1–3 use the classical stepped-impedance approximation. Orders 4–5 use a
bounded numerical refinement against the lumped prototype and are accepted only
if the resulting response passes a fit gate. The model remains an ideal TEM
approximation: no dispersion, discontinuities, radiation or coupling.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

import numpy as np

from filterdesk.analysis.practicality import assess_practicality
from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.components_std.microstrip import (
    Substrate,
    design_microstrip,
    find_substrate,
)
from filterdesk.domain.circuit import (
    Circuit,
    Element,
    IdealCapacitor,
    IdealInductor,
    MicrostripLineElement,
    MicrostripStubElement,
    Port,
    series_node_path,
)
from filterdesk.domain.enums import (
    ApproximationFamily,
    ElementRole,
    FilterResponse,
    MicrostripStubKind,
)
from filterdesk.domain.specs import FilterSpec, validate_spec
from filterdesk.synthesis.api import synthesize

_C0 = 299_792_458.0
SUPPORTED_FAMILIES = frozenset(
    {ApproximationFamily.BUTTERWORTH, ApproximationFamily.CHEBYSHEV_TYPE_I}
)
MAX_ORDER = 5
OPTIMIZE_MIN_ORDER = 4
_MAX_PASSBAND_ERROR_DB = 1.5
_MAX_STOPBAND_PENALTY_DB = 6.0
_HP_STUB_ANGLE_DEG = 45.0
_MAX_HP_PASSBAND_ERROR_DB = 1.0
_MAX_HP_STOPBAND_PENALTY_DB = 6.0

# Hong & Lancaster optimum-distributed high-pass table (0.1 dB ripple).
# Each entry is (normalized stub admittances, normalized unit-element
# admittances) for five shunt short stubs.  The commensurate response is
# order 2*N-1 = 9.  The table is interpolated linearly in theta_c.
_OPTIMUM_HP_STUB_COUNT = 5
_OPTIMUM_HP_THETA_DEG = 35.0
_OPTIMUM_HP_TABLE: dict[float, tuple[tuple[float, ...], tuple[float, ...]]] = {
    25.0: (
        (0.24068, 0.27110, 0.29659, 0.27110, 0.24068),
        (1.10540, 1.09317, 1.09317, 1.10540),
    ),
    30.0: (
        (0.34252, 0.43985, 0.48284, 0.43985, 0.34252),
        (1.07119, 1.05095, 1.05095, 1.07119),
    ),
    35.0: (
        (0.46895, 0.66089, 0.72424, 0.66089, 0.46895),
        (1.02790, 0.99884, 0.99884, 1.02790),
    ),
}
_MAX_OPTIMUM_HP_PASSBAND_ERROR_DB = 2.0
_MIN_OPTIMUM_HP_STOPBAND_DB = 20.0
_MAX_OPTIMUM_HP_RIPPLE_DB = 1.0
_MIN_OPTIMUM_HP_RETURN_LOSS_DB = 10.0


class DistributedSynthesisError(ValueError):
    """The requested filter cannot be realized by the distributed method."""


def _practicality_meta(
    circuit: Circuit,
) -> tuple[dict[str, object] | None, tuple[str, ...]]:
    assessment = assess_practicality(circuit)
    if assessment is None:
        return None, ()
    return assessment.as_dict(), assessment.warnings


@dataclass(frozen=True, slots=True)
class DistributedDesign:
    """A microstrip stepped-impedance realization plus provenance/warnings."""

    spec: FilterSpec
    circuit: Circuit
    substrate: Substrate
    electrical_length_deg: float
    warnings: tuple[str, ...] = ()
    meta: dict[str, object] = field(default_factory=dict)
    optimized: bool = False


def _validate_request(
    spec: FilterSpec,
    substrate: Substrate,
    electrical_length_deg: float,
    z0_min_ohm: float,
    z0_max_ohm: float,
) -> None:
    validate_spec(spec)
    if spec.response != FilterResponse.LOW_PASS:
        raise DistributedSynthesisError("distributed synthesis supports low-pass only")
    if spec.family not in SUPPORTED_FAMILIES:
        raise DistributedSynthesisError(
            "distributed synthesis supports Butterworth and Chebyshev-I low-pass"
        )
    if spec.order > MAX_ORDER:
        raise DistributedSynthesisError(
            f"distributed synthesis supports order <= {MAX_ORDER}; "
            "use a lumped design or reduce the order"
        )
    if not 5.0 <= electrical_length_deg <= 80.0:
        raise DistributedSynthesisError(
            "electrical_length_deg must be between 5 and 80 degrees"
        )
    if z0_min_ohm <= 0.0 or z0_max_ohm <= z0_min_ohm:
        raise DistributedSynthesisError("require 0 < z0_min_ohm < z0_max_ohm")
    if substrate.er < 1.0 or substrate.h_mm <= 0.0:
        raise DistributedSynthesisError("invalid substrate")


def _impedances_for(base: Circuit, cutoff_hz: float, angle_deg: float) -> list[float]:
    sin_theta = math.sin(math.radians(angle_deg))
    if sin_theta <= 1e-12:  # pragma: no cover - callers validate the angle
        raise DistributedSynthesisError("electrical length has zero sine")
    omega0 = 2.0 * math.pi * cutoff_hz
    out: list[float] = []
    for element in base.elements:
        if isinstance(element, IdealInductor) and element.role == ElementRole.SERIES:
            out.append(omega0 * element.value_h / sin_theta)
        elif isinstance(element, IdealCapacitor) and element.role == ElementRole.SHUNT:
            out.append(sin_theta / (omega0 * element.value_f))
        else:
            raise DistributedSynthesisError(
                "distributed synthesis needs a series-L / shunt-C low-pass ladder"
            )
    return out


def _line_value(
    z0_ohm: float,
    angle_deg: float,
    substrate: Substrate,
    cutoff_hz: float,
) -> tuple[float, float, float, float]:
    """Return (Z0, length_m, eeff, loss_db_per_m) for one microstrip section."""
    line = design_microstrip(z0_ohm, substrate, cutoff_hz)
    length_m = angle_deg / 360.0 * _C0 / (cutoff_hz * math.sqrt(line.eeff))
    return line.z0_ohm, length_m, line.eeff, line.loss_db_per_m


def _make_circuit(
    base: Circuit,
    substrate: Substrate,
    cutoff_hz: float,
    z0s: list[float],
    angles_deg: list[float],
) -> Circuit:
    lines: list[MicrostripLineElement] = []
    for index, (z0, angle) in enumerate(zip(z0s, angles_deg, strict=True), start=1):
        z0_actual, length_m, eeff, loss = _line_value(z0, angle, substrate, cutoff_hz)
        lines.append(
            MicrostripLineElement(
                id=f"TL{index}",
                z0_ohm=z0_actual,
                length_m=length_m,
                eeff=eeff,
                node_a="",
                node_b="",
                loss_db_per_m=loss,
                substrate=substrate.name,
                width_mm=design_microstrip(z0, substrate, cutoff_hz).width_mm,
                angle_deg=angle,
            )
        )
    nodes = series_node_path(len(lines))
    lines = [
        replace(line, node_a=nodes[index], node_b=nodes[index + 1])
        for index, line in enumerate(lines)
    ]
    return Circuit(
        elements=list(lines),
        port_in=base.port_in,
        port_out=base.port_out,
        ground=base.ground,
        topology_id=base.topology_id,
        meta={
            **base.meta,
            "realization": "microstrip_stepped_impedance",
            "substrate": substrate.name,
        },
        output_transformer_ratio=base.output_transformer_ratio,
        output_balun=None,
    )


def _refine_high_order(
    base: Circuit,
    spec: FilterSpec,
    substrate: Substrate,
    requested_angle: float,
    z0_min_ohm: float,
    z0_max_ohm: float,
) -> tuple[list[float], list[float], tuple[str, ...]]:
    from scipy.optimize import least_squares

    initial_z0 = _impedances_for(base, spec.cutoff_hz, requested_angle)
    initial_z0 = [min(max(value, z0_min_ohm), z0_max_ohm) for value in initial_z0]
    x0 = np.asarray(
        [
            value
            for pair in zip(
                initial_z0, [requested_angle] * len(initial_z0), strict=True
            )
            for value in pair
        ],
        dtype=float,
    )
    lower = np.asarray(
        [value for _ in initial_z0 for value in (z0_min_ohm, 5.0)],
        dtype=float,
    )
    upper = np.asarray(
        [value for _ in initial_z0 for value in (z0_max_ohm, 80.0)],
        dtype=float,
    )

    sweep = SweepConfig(
        f_start_hz=spec.cutoff_hz / 20.0,
        f_stop_hz=spec.cutoff_hz * 5.0,
        n_points=400,
        spacing=SweepSpacing.LOGARITHMIC,
    )
    f = sweep.frequencies_hz()
    target_db = np.asarray(
        np.maximum(np.abs(analyze_circuit(base, sweep, backend="abcd").s21), 1e-15),
        dtype=float,
    )
    target_db = 20.0 * np.log10(target_db)
    weights = np.where(f <= spec.cutoff_hz, 10.0, 1.0)

    def residual(x: np.ndarray) -> np.ndarray:
        z0s = np.asarray(x[0::2], dtype=float).tolist()
        angles = np.asarray(x[1::2], dtype=float).tolist()
        trial = _make_circuit(base, substrate, spec.cutoff_hz, z0s, angles)
        db = np.asarray(
            20.0
            * np.log10(
                np.maximum(
                    np.abs(analyze_circuit(trial, sweep, backend="abcd").s21),
                    1e-15,
                )
            ),
            dtype=float,
        )
        return np.asarray((db - target_db) * weights, dtype=float)

    solution = least_squares(
        residual,
        x0,
        bounds=(lower, upper),
        max_nfev=500,
        xtol=1e-8,
        ftol=1e-8,
        gtol=1e-8,
    )
    z0s = np.asarray(solution.x[0::2], dtype=float).tolist()
    angles = np.asarray(solution.x[1::2], dtype=float).tolist()
    trial = _make_circuit(base, substrate, spec.cutoff_hz, z0s, angles)
    dist_db = 20.0 * np.log10(
        np.maximum(np.abs(analyze_circuit(trial, sweep, backend="abcd").s21), 1e-15)
    )
    passband = (f >= spec.cutoff_hz / 10.0) & (f <= spec.cutoff_hz)
    passband_error = float(np.max(np.abs(dist_db[passband] - target_db[passband])))
    at_2fc = int(np.argmin(np.abs(f - 2.0 * spec.cutoff_hz)))
    stopband_penalty = float(dist_db[at_2fc] - target_db[at_2fc])
    if (
        passband_error > _MAX_PASSBAND_ERROR_DB
        or stopband_penalty > _MAX_STOPBAND_PENALTY_DB
    ):
        raise DistributedSynthesisError(
            "numerical distributed fit rejected: "
            f"passband error {passband_error:.2f} dB "
            f"(max {_MAX_PASSBAND_ERROR_DB:g}), "
            f"stopband penalty {stopband_penalty:.2f} dB "
            f"(max {_MAX_STOPBAND_PENALTY_DB:g}); "
            "widen the Z0 range, reduce the order or use a lumped design"
        )
    warnings = (
        "orders 4–5 use a bounded numerical fit; verify the board with Touchstone/VNA",
    )
    return z0s, angles, warnings


def _highpass_impedances(base: Circuit, cutoff_hz: float) -> list[float]:
    omega = 2.0 * math.pi * cutoff_hz
    values: list[float] = []
    for element in base.elements:
        if isinstance(element, IdealCapacitor) and element.role == ElementRole.SERIES:
            values.append(1.0 / (omega * element.value_f))
        elif isinstance(element, IdealInductor) and element.role == ElementRole.SHUNT:
            values.append(omega * element.value_h)
        else:
            raise DistributedSynthesisError(
                "distributed high-pass needs a series-C / shunt-L ladder"
            )
    if not values:
        raise DistributedSynthesisError("high-pass prototype has no elements")
    return values


def _highpass_nodes(base: Circuit) -> list[str]:
    series_count = sum(
        1 for element in base.elements if element.role == ElementRole.SERIES
    )
    nodes = [base.port_in.node]
    for index in range(1, series_count):
        nodes.append(f"n{index}")
    nodes.append(base.port_out.node)
    return nodes


def _highpass_circuit(
    base: Circuit,
    spec: FilterSpec,
    substrate: Substrate,
    z0s: list[float],
) -> Circuit:
    if len(z0s) != len(base.elements):
        raise DistributedSynthesisError("high-pass impedance count mismatch")
    nodes = _highpass_nodes(base)
    series_index = 0
    stubs: list[MicrostripStubElement] = []
    for index, (element, z0) in enumerate(
        zip(base.elements, z0s, strict=True), start=1
    ):
        line = design_microstrip(z0, substrate, spec.cutoff_hz)
        length_m = (
            _HP_STUB_ANGLE_DEG
            / 360.0
            * _C0
            / (spec.cutoff_hz * math.sqrt(line.eeff))
        )
        if element.role == ElementRole.SERIES:
            node_a = nodes[series_index]
            node_b = nodes[series_index + 1]
            series_index += 1
            stub_kind = MicrostripStubKind.OPEN
        else:
            node_a = nodes[series_index]
            node_b = base.ground
            stub_kind = MicrostripStubKind.SHORT
        stubs.append(
            MicrostripStubElement(
                id=f"ST{index}",
                z0_ohm=line.z0_ohm,
                length_m=length_m,
                eeff=line.eeff,
                stub_kind=stub_kind,
                node_a=node_a,
                node_b=node_b,
                role=element.role,
                loss_db_per_m=line.loss_db_per_m,
                substrate=substrate.name,
                width_mm=line.width_mm,
                angle_deg=_HP_STUB_ANGLE_DEG,
                er=substrate.er,
                height_mm=substrate.h_mm,
            )
        )
    return Circuit(
        elements=list(stubs),
        port_in=base.port_in,
        port_out=base.port_out,
        ground=base.ground,
        topology_id=base.topology_id,
        meta={
            **base.meta,
            "realization": "microstrip_series_shunt_stub_prototype",
            "substrate": substrate.name,
        },
        output_transformer_ratio=base.output_transformer_ratio,
        output_balun=None,
    )


def design_distributed_highpass(
    spec: FilterSpec,
    substrate: Substrate | str = "FR4",
    *,
    z0_min_ohm: float = 10.0,
    z0_max_ohm: float = 250.0,
) -> DistributedDesign:
    """Fit an ideal TEM series/shunt-stub high-pass filter to a lumped HP.

    The prototype uses λ/8 series-open and shunt-short stubs at the cutoff.
    Stub impedances are numerically fitted to the lumped high-pass response.
    Series stubs are not directly realizable in microstrip; use Kuroda,
    coplanar/slotline or EM before fabrication.
    """
    from scipy.optimize import least_squares

    sub = find_substrate(substrate) if isinstance(substrate, str) else substrate
    validate_spec(spec)
    if spec.response != FilterResponse.HIGH_PASS:
        raise DistributedSynthesisError(
            "distributed high-pass synthesis requires a high-pass spec"
        )
    if spec.family not in SUPPORTED_FAMILIES:
        raise DistributedSynthesisError(
            "distributed high-pass supports Butterworth and Chebyshev-I"
        )
    if spec.order > MAX_ORDER:
        raise DistributedSynthesisError(
            f"distributed high-pass supports order <= {MAX_ORDER}"
        )
    if sub.er < 1.0 or sub.h_mm <= 0.0:
        raise DistributedSynthesisError("invalid substrate")
    if z0_min_ohm <= 0.0 or z0_max_ohm <= z0_min_ohm:
        raise DistributedSynthesisError("require 0 < z0_min_ohm < z0_max_ohm")

    base = synthesize(spec).circuit
    initial = [
        min(max(value, z0_min_ohm), z0_max_ohm)
        for value in _highpass_impedances(base, spec.cutoff_hz)
    ]
    sweep = SweepConfig(
        f_start_hz=spec.cutoff_hz / 20.0,
        f_stop_hz=2.5 * spec.cutoff_hz,
        n_points=400,
        spacing=SweepSpacing.LOGARITHMIC,
    )
    frequencies = sweep.frequencies_hz()
    target_db = 20.0 * np.log10(
        np.maximum(
            np.abs(analyze_circuit(base, sweep, backend="abcd").s21),
            1e-15,
        )
    )
    weights = np.where(frequencies >= spec.cutoff_hz, 5.0, 1.0)

    def residual(values: np.ndarray) -> np.ndarray:
        trial = _highpass_circuit(
            base, spec, sub, np.asarray(values, dtype=float).tolist()
        )
        response = 20.0 * np.log10(
            np.maximum(
                np.abs(analyze_circuit(trial, sweep, backend="abcd").s21),
                1e-15,
            )
        )
        return np.asarray((response - target_db) * weights, dtype=float)

    solution = least_squares(
        residual,
        np.asarray(initial, dtype=float),
        bounds=(z0_min_ohm, z0_max_ohm),
        max_nfev=1200,
        xtol=1e-8,
        ftol=1e-8,
        gtol=1e-8,
    )
    if not solution.success:
        raise DistributedSynthesisError(
            f"distributed high-pass fit failed: {solution.message}"
        )
    z0s = np.asarray(solution.x, dtype=float).tolist()
    circuit = _highpass_circuit(base, spec, sub, z0s)
    response_db = 20.0 * np.log10(
        np.maximum(
            np.abs(analyze_circuit(circuit, sweep, backend="abcd").s21),
            1e-15,
        )
    )
    passband = (frequencies >= spec.cutoff_hz) & (
        frequencies <= 2.0 * spec.cutoff_hz
    )
    stopband = frequencies <= 0.9 * spec.cutoff_hz
    passband_error = float(
        np.max(np.abs(response_db[passband] - target_db[passband]))
    )
    stopband_penalty = float(
        np.max(response_db[stopband] - target_db[stopband])
    )
    if (
        passband_error > _MAX_HP_PASSBAND_ERROR_DB
        or stopband_penalty > _MAX_HP_STOPBAND_PENALTY_DB
    ):
        raise DistributedSynthesisError(
            "distributed high-pass fit rejected: "
            f"passband error {passband_error:.2f} dB "
            f"(max {_MAX_HP_PASSBAND_ERROR_DB:g}), "
            f"stopband penalty {stopband_penalty:.2f} dB "
            f"(max {_MAX_HP_STOPBAND_PENALTY_DB:g}); "
            "widen the Z0 range, reduce the order or use a lumped design"
        )

    warnings = [
        "Ideal TEM series/shunt stub prototype: series stubs are not directly "
        "realizable in microstrip. Use Kuroda/coplanar/slotline and EM "
        "validation before fabrication.",
        "No bends, tees, dispersion, radiation, coupling or hardware "
        "validation.",
        "Stub Z0 values are numerically fitted to the lumped high-pass "
        "prototype; the fit is accepted only inside the pass/stop gates.",
    ]
    for index, element in enumerate(circuit.elements, start=1):
        if not isinstance(element, MicrostripStubElement):
            continue
        if element.width_mm < 0.15:
            warnings.append(
                f"ST{index}: narrow trace ({element.width_mm:.3f} mm); "
                "verify fabrication tolerance"
            )
        elif element.width_mm > 20.0:
            warnings.append(
                f"ST{index}: very wide trace ({element.width_mm:.2f} mm); "
                "check the substrate/connector transition"
            )
    practicality, practicality_warnings = _practicality_meta(circuit)
    warnings.extend(practicality_warnings)
    circuit.meta["electrical_length_deg"] = _HP_STUB_ANGLE_DEG
    circuit.meta["z0_ohm"] = z0s
    circuit.meta["optimized"] = True
    return DistributedDesign(
        spec=spec,
        circuit=circuit,
        substrate=sub,
        electrical_length_deg=_HP_STUB_ANGLE_DEG,
        warnings=tuple(warnings),
        meta={
            "z0_ohm": z0s,
            "angles_deg": [_HP_STUB_ANGLE_DEG] * len(z0s),
            "approximation": "numerically fitted series/shunt stub high-pass TEM",
            "confidence": "experimental",
            "optimized": True,
            "passband_error_db": passband_error,
            "stopband_penalty_db": stopband_penalty,
            "practicality": practicality,
        },
        optimized=True,
    )


def _optimum_hp_admittances(theta_c_deg: float) -> tuple[list[float], list[float]]:
    """Return normalized stub/unit-element admittances for the exact table."""
    if not 25.0 <= theta_c_deg <= 35.0:
        raise DistributedSynthesisError(
            "optimum-distributed HP needs theta_c between 25 and 35 degrees"
        )
    keys = sorted(_OPTIMUM_HP_TABLE)
    for lower, upper in zip(keys, keys[1:], strict=True):
        if lower <= theta_c_deg <= upper:
            fraction = (theta_c_deg - lower) / (upper - lower)
            lower_stubs, lower_lines = _OPTIMUM_HP_TABLE[lower]
            upper_stubs, upper_lines = _OPTIMUM_HP_TABLE[upper]
            stubs = [
                low + (high - low) * fraction
                for low, high in zip(lower_stubs, upper_stubs, strict=True)
            ]
            lines = [
                low + (high - low) * fraction
                for low, high in zip(lower_lines, upper_lines, strict=True)
            ]
            return stubs, lines
    raise DistributedSynthesisError(  # pragma: no cover - range checked above
        "optimum-distributed HP table has no entry for this theta_c"
    )


def _optimum_highpass_circuit(
    spec: FilterSpec,
    substrate: Substrate,
    theta_c_deg: float,
    y_stubs: list[float],
    y_lines: list[float],
) -> Circuit:
    """Build the all-shunt optimum-distributed HP network from admittances."""
    stub_count = len(y_stubs)
    if stub_count != _OPTIMUM_HP_STUB_COUNT:
        raise DistributedSynthesisError("optimum-distributed HP needs five stubs")
    if len(y_lines) != stub_count - 1:
        raise DistributedSynthesisError(
            "optimum-distributed HP line count mismatch"
        )
    if not math.isclose(
        spec.z_source_ohm, spec.z_load_ohm, rel_tol=0.0, abs_tol=1e-9
    ):
        raise DistributedSynthesisError(
            "optimum-distributed HP requires equal source and load impedances"
        )
    z_ref = spec.z_source_ohm
    nodes = ["in", *[f"n{index}" for index in range(1, stub_count - 1)], "out"]
    elements: list[Element] = []
    for index in range(stub_count):
        stub = design_microstrip(
            z_ref / y_stubs[index], substrate, spec.cutoff_hz
        )
        stub_length_m = (
            theta_c_deg
            / 360.0
            * _C0
            / (spec.cutoff_hz * math.sqrt(stub.eeff))
        )
        elements.append(
            MicrostripStubElement(
                id=f"ST{index + 1}",
                z0_ohm=stub.z0_ohm,
                length_m=stub_length_m,
                eeff=stub.eeff,
                stub_kind=MicrostripStubKind.SHORT,
                node_a=nodes[index],
                node_b="gnd",
                role=ElementRole.SHUNT,
                loss_db_per_m=stub.loss_db_per_m,
                substrate=substrate.name,
                width_mm=stub.width_mm,
                angle_deg=theta_c_deg,
                er=substrate.er,
                height_mm=substrate.h_mm,
            )
        )
        if index < stub_count - 1:
            line = design_microstrip(
                z_ref / y_lines[index], substrate, spec.cutoff_hz
            )
            line_length_m = (
                2.0
                * theta_c_deg
                / 360.0
                * _C0
                / (spec.cutoff_hz * math.sqrt(line.eeff))
            )
            elements.append(
                MicrostripLineElement(
                    id=f"TL{index + 1}",
                    z0_ohm=line.z0_ohm,
                    length_m=line_length_m,
                    eeff=line.eeff,
                    node_a=nodes[index],
                    node_b=nodes[index + 1],
                    loss_db_per_m=line.loss_db_per_m,
                    substrate=substrate.name,
                    width_mm=line.width_mm,
                    angle_deg=2.0 * theta_c_deg,
                    er=substrate.er,
                    height_mm=substrate.h_mm,
                )
            )
    return Circuit(
        elements=elements,
        port_in=Port("in", "in", spec.z_source_ohm),
        port_out=Port("out", "out", spec.z_load_ohm),
        ground="gnd",
        topology_id=spec.topology_id,
        meta={
            "realization": "optimum_distributed_highpass",
            "substrate": substrate.name,
        },
    )


def design_distributed_highpass_optimum(
    spec: FilterSpec,
    substrate: Substrate | str = "FR4",
    *,
    theta_c_deg: float = _OPTIMUM_HP_THETA_DEG,
    z0_min_ohm: float = 5.0,
    z0_max_ohm: float = 300.0,
) -> DistributedDesign:
    """Synthesize the exact optimum-distributed all-shunt high-pass filter.

    This is the transformer-free microstrip HP route.  A series-capacitor
    Kuroda transform would require an ideal transformer, so it cannot produce
    an all-shunt microstrip network.  Instead the Hong & Lancaster
    optimum-distributed prototype uses five shunt short stubs (electrical
    length ``theta_c``) separated by four unit elements (length ``2 theta_c``)
    and gives a commensurate response of order nine.  The normalized
    admittances come from the published 0.1 dB table and are interpolated in
    ``theta_c``.
    """
    sub = find_substrate(substrate) if isinstance(substrate, str) else substrate
    validate_spec(spec)
    if spec.response != FilterResponse.HIGH_PASS:
        raise DistributedSynthesisError(
            "optimum-distributed HP requires a high-pass spec"
        )
    if spec.family != ApproximationFamily.CHEBYSHEV_TYPE_I:
        raise DistributedSynthesisError(
            "optimum-distributed HP supports Chebyshev-I only"
        )
    if spec.order != _OPTIMUM_HP_STUB_COUNT:
        raise DistributedSynthesisError(
            "optimum-distributed HP currently supports order 5 only"
        )
    ripple = spec.passband_ripple_db
    if ripple is None or not math.isclose(
        float(ripple), 0.1, rel_tol=0.0, abs_tol=1e-9
    ):
        raise DistributedSynthesisError(
            "optimum-distributed HP requires 0.1 dB passband ripple"
        )
    if sub.er < 1.0 or sub.h_mm <= 0.0:
        raise DistributedSynthesisError("invalid substrate")
    if z0_min_ohm <= 0.0 or z0_max_ohm <= z0_min_ohm:
        raise DistributedSynthesisError("require 0 < z0_min_ohm < z0_max_ohm")

    y_stubs, y_lines = _optimum_hp_admittances(theta_c_deg)
    circuit = _optimum_highpass_circuit(
        spec, sub, theta_c_deg, y_stubs, y_lines
    )
    sweep = SweepConfig(
        f_start_hz=spec.cutoff_hz / 20.0,
        f_stop_hz=2.5 * spec.cutoff_hz,
        n_points=400,
        spacing=SweepSpacing.LOGARITHMIC,
    )
    frequencies = sweep.frequencies_hz()
    target_db = 20.0 * np.log10(
        np.maximum(
            np.abs(
                analyze_circuit(
                    synthesize(spec).circuit, sweep, backend="abcd"
                ).s21
            ),
            1e-15,
        )
    )
    response = analyze_circuit(circuit, sweep, backend="abcd")
    response_db = 20.0 * np.log10(
        np.maximum(np.abs(response.s21), 1e-15)
    )
    s11_db = 20.0 * np.log10(np.maximum(np.abs(response.s11), 1e-15))
    passband = (frequencies >= spec.cutoff_hz) & (
        frequencies <= 2.0 * spec.cutoff_hz
    )
    stopband = frequencies <= 0.5 * spec.cutoff_hz
    passband_error = float(
        np.max(np.abs(response_db[passband] - target_db[passband]))
    )
    min_stopband_db = float(-np.max(response_db[stopband]))
    passband_ripple_db = float(np.ptp(response_db[passband]))
    min_return_loss_db = float(-np.max(s11_db[passband]))
    if (
        passband_error > _MAX_OPTIMUM_HP_PASSBAND_ERROR_DB
        or min_stopband_db < _MIN_OPTIMUM_HP_STOPBAND_DB
        or passband_ripple_db > _MAX_OPTIMUM_HP_RIPPLE_DB
        or min_return_loss_db < _MIN_OPTIMUM_HP_RETURN_LOSS_DB
    ):
        raise DistributedSynthesisError(
            "optimum-distributed HP rejected: "
            f"passband error {passband_error:.2f} dB "
            f"(max {_MAX_OPTIMUM_HP_PASSBAND_ERROR_DB:g}), "
            f"min stopband {min_stopband_db:.1f} dB "
            f"(min {_MIN_OPTIMUM_HP_STOPBAND_DB:g}), "
            f"ripple {passband_ripple_db:.2f} dB "
            f"(max {_MAX_OPTIMUM_HP_RIPPLE_DB:g}), "
            f"return loss {min_return_loss_db:.1f} dB "
            f"(min {_MIN_OPTIMUM_HP_RETURN_LOSS_DB:g})"
        )

    warnings = [
        "Optimum-distributed all-shunt prototype: five shunt short stubs and "
        "four series lines; no series stubs.",
        "Exact commensurate-line table synthesis (Hong & Lancaster, 0.1 dB); "
        "not a numerical Kuroda fit.",
        "The specification order selects five stubs; the commensurate "
        "response is order 9 (2N-1).",
        "Ideal TEM; no bends, tees, dispersion, radiation, coupling or "
        "hardware validation. Verify with EM/VNA.",
    ]
    for element in circuit.elements:
        if not isinstance(element, (MicrostripLineElement, MicrostripStubElement)):
            continue
        if element.width_mm < 0.15:
            warnings.append(
                f"{element.id}: narrow trace ({element.width_mm:.3f} mm); "
                "verify fabrication tolerance"
            )
        elif element.width_mm > 20.0:
            warnings.append(
                f"{element.id}: very wide trace ({element.width_mm:.2f} mm); "
                "check the substrate/connector transition"
            )
        if element.z0_ohm < z0_min_ohm or element.z0_ohm > z0_max_ohm:
            warnings.append(
                f"{element.id}: exact Z0 {element.z0_ohm:.3g} ohm is outside "
                f"the requested [{z0_min_ohm:g}, {z0_max_ohm:g}] range; "
                "using the table value"
            )
    practicality, practicality_warnings = _practicality_meta(circuit)
    warnings.extend(practicality_warnings)
    circuit.meta["electrical_length_deg"] = theta_c_deg
    circuit.meta["line_electrical_length_deg"] = 2.0 * theta_c_deg
    circuit.meta["z0_ohm"] = [
        element.z0_ohm
        for element in circuit.elements
        if isinstance(element, (MicrostripLineElement, MicrostripStubElement))
    ]
    circuit.meta["optimized"] = False
    return DistributedDesign(
        spec=spec,
        circuit=circuit,
        substrate=sub,
        electrical_length_deg=theta_c_deg,
        warnings=tuple(warnings),
        meta={
            "z0_ohm": circuit.meta["z0_ohm"],
            "angles_deg": [
                element.angle_deg
                for element in circuit.elements
                if isinstance(
                    element, (MicrostripLineElement, MicrostripStubElement)
                )
            ],
            "approximation": "optimum-distributed Chebyshev-I 0.1 dB (2N-1)",
            "confidence": "experimental",
            "optimized": False,
            "exact": True,
            "stub_count": _OPTIMUM_HP_STUB_COUNT,
            "response_order": 2 * _OPTIMUM_HP_STUB_COUNT - 1,
            "electrical_length_deg": theta_c_deg,
            "line_electrical_length_deg": 2.0 * theta_c_deg,
            "passband_error_db": passband_error,
            "min_stopband_db": min_stopband_db,
            "passband_ripple_db": passband_ripple_db,
            "min_return_loss_db": min_return_loss_db,
            "stopband_penalty_db": None,
            "realization": "optimum_distributed_highpass",
            "practicality": practicality,
        },
    )


def _shunt_highpass_circuit(
    spec: FilterSpec,
    substrate: Substrate,
    z0s: list[float],
    theta_deg: float,
) -> Circuit:
    order = spec.order
    stub_count = order + 1
    if len(z0s) != 2 * stub_count + 1:
        raise DistributedSynthesisError("shunt high-pass impedance count mismatch")
    nodes = [
        "in",
        *[f"n{index}" for index in range(1, stub_count)],
        "out",
    ]
    elements: list[Element] = []
    for index in range(stub_count):
        line = design_microstrip(z0s[index], substrate, spec.cutoff_hz)
        length_m = (
            theta_deg
            / 360.0
            * _C0
            / (spec.cutoff_hz * math.sqrt(line.eeff))
        )
        elements.append(
            MicrostripLineElement(
                id=f"TL{index + 1}",
                z0_ohm=line.z0_ohm,
                length_m=length_m,
                eeff=line.eeff,
                node_a=nodes[index],
                node_b=nodes[index + 1],
                loss_db_per_m=line.loss_db_per_m,
                substrate=substrate.name,
                width_mm=line.width_mm,
                angle_deg=theta_deg,
                er=substrate.er,
                height_mm=substrate.h_mm,
            )
        )
        stub = design_microstrip(
            z0s[stub_count + index], substrate, spec.cutoff_hz
        )
        stub_length_m = (
            theta_deg
            / 360.0
            * _C0
            / (spec.cutoff_hz * math.sqrt(stub.eeff))
        )
        elements.append(
            MicrostripStubElement(
                id=f"ST{index + 1}",
                z0_ohm=stub.z0_ohm,
                length_m=stub_length_m,
                eeff=stub.eeff,
                stub_kind=MicrostripStubKind.SHORT,
                node_a=nodes[index + 1],
                node_b="gnd",
                role=ElementRole.SHUNT,
                loss_db_per_m=stub.loss_db_per_m,
                substrate=substrate.name,
                width_mm=stub.width_mm,
                angle_deg=theta_deg,
                er=substrate.er,
                height_mm=substrate.h_mm,
            )
        )
    return Circuit(
        elements=elements,
        port_in=Port("in", "in", spec.z_source_ohm),
        port_out=Port("out", "out", spec.z_load_ohm),
        ground="gnd",
        topology_id=spec.topology_id,
        meta={
            "realization": "microstrip_all_shunt_highpass",
            "substrate": substrate.name,
        },
    )


def design_distributed_highpass_shunt(
    spec: FilterSpec,
    substrate: Substrate | str = "FR4",
    *,
    z0_min_ohm: float = 5.0,
    z0_max_ohm: float = 300.0,
) -> DistributedDesign:
    """Realize a microstrip HP with only series lines and shunt short stubs.

    Order 3 uses the bounded numerical Kuroda-style fit.  Order 5 uses the
    exact optimum-distributed Hong & Lancaster table (Chebyshev-I, 0.1 dB),
    which is transformer-free and therefore microstrip-realizable.  A symbolic
    Kuroda transform for a series capacitor would require an ideal transformer
    and is not used here.
    """
    from scipy.optimize import least_squares

    sub = find_substrate(substrate) if isinstance(substrate, str) else substrate
    validate_spec(spec)
    if spec.response != FilterResponse.HIGH_PASS:
        raise DistributedSynthesisError("shunt high-pass requires a high-pass spec")
    if spec.family not in SUPPORTED_FAMILIES:
        raise DistributedSynthesisError(
            "shunt high-pass supports Butterworth and Chebyshev-I"
        )
    if spec.order == 5:
        if spec.family != ApproximationFamily.CHEBYSHEV_TYPE_I:
            raise DistributedSynthesisError(
                "order-5 all-shunt HP uses the exact optimum-distributed "
                "table and requires Chebyshev-I"
            )
        ripple = spec.passband_ripple_db
        if ripple is None or not math.isclose(
            float(ripple), 0.1, rel_tol=0.0, abs_tol=1e-9
        ):
            raise DistributedSynthesisError(
                "order-5 all-shunt HP uses the exact optimum-distributed "
                "table and requires 0.1 dB passband ripple"
            )
        return design_distributed_highpass_optimum(
            spec,
            sub,
            z0_min_ohm=z0_min_ohm,
            z0_max_ohm=z0_max_ohm,
        )
    if spec.order != 3:
        raise DistributedSynthesisError(
            "all-shunt microstrip HP supports order 3 (numerical fit) or "
            "order 5 (exact optimum-distributed, Chebyshev-I 0.1 dB)"
        )
    if sub.er < 1.0 or sub.h_mm <= 0.0:
        raise DistributedSynthesisError("invalid substrate")
    if z0_min_ohm <= 0.0 or z0_max_ohm <= z0_min_ohm:
        raise DistributedSynthesisError("require 0 < z0_min_ohm < z0_max_ohm")

    base = synthesize(spec).circuit
    stub_count = spec.order + 1
    sweep = SweepConfig(
        f_start_hz=spec.cutoff_hz / 20.0,
        f_stop_hz=2.5 * spec.cutoff_hz,
        n_points=200,
        spacing=SweepSpacing.LOGARITHMIC,
    )
    frequencies = sweep.frequencies_hz()
    target_db = 20.0 * np.log10(
        np.maximum(
            np.abs(analyze_circuit(base, sweep, backend="abcd").s21),
            1e-15,
        )
    )
    weights = np.where(frequencies >= spec.cutoff_hz, 5.0, 1.0)

    def trial(values: np.ndarray) -> Circuit:
        z0s = np.asarray(values[: 2 * stub_count + 1], dtype=float).tolist()
        theta = float(values[-1])
        return _shunt_highpass_circuit(spec, sub, z0s, theta)

    def residual(values: np.ndarray) -> np.ndarray:
        response = 20.0 * np.log10(
            np.maximum(
                np.abs(
                    analyze_circuit(
                        trial(values), sweep, backend="abcd"
                    ).s21
                ),
                1e-15,
            )
        )
        return np.asarray((response - target_db) * weights, dtype=float)

    initial = np.r_[
        np.full(2 * stub_count + 1, 50.0),
        _HP_STUB_ANGLE_DEG,
    ]
    lower = np.r_[
        np.full(2 * stub_count + 1, z0_min_ohm),
        5.0,
    ]
    upper = np.r_[
        np.full(2 * stub_count + 1, z0_max_ohm),
        85.0,
    ]
    best = None
    for seed in (45.0, 60.0):
        trial_initial = initial.copy()
        trial_initial[-1] = seed
        candidate = least_squares(
            residual,
            trial_initial,
            bounds=(lower, upper),
            max_nfev=1000,
            xtol=1e-8,
            ftol=1e-8,
            gtol=1e-8,
        )
        if candidate.success and (best is None or candidate.cost < best.cost):
            best = candidate
    if best is None:
        raise DistributedSynthesisError("all-shunt high-pass fit failed")
    solution = best
    theta = float(solution.x[-1])
    z0s = np.asarray(solution.x[: 2 * stub_count + 1], dtype=float).tolist()
    circuit = trial(solution.x)
    response_db = 20.0 * np.log10(
        np.maximum(
            np.abs(analyze_circuit(circuit, sweep, backend="abcd").s21),
            1e-15,
        )
    )
    passband = (frequencies >= spec.cutoff_hz) & (
        frequencies <= 2.0 * spec.cutoff_hz
    )
    stopband = frequencies <= 0.5 * spec.cutoff_hz
    passband_error = float(
        np.max(np.abs(response_db[passband] - target_db[passband]))
    )
    min_stop_db = float(-np.max(response_db[stopband]))
    stop_penalty = float(
        np.max(response_db[stopband] - target_db[stopband])
    )
    if passband_error > 2.0 or min_stop_db < 20.0 or stop_penalty > 25.0:
        raise DistributedSynthesisError(
            "all-shunt high-pass fit rejected: "
            f"passband error {passband_error:.2f} dB (max 2.0), "
            f"min stopband attenuation {min_stop_db:.1f} dB (min 20), "
            f"stopband penalty {stop_penalty:.1f} dB (max 25)"
        )

    warnings = [
        "All-shunt microstrip prototype: only series lines and shunt short "
        "stubs; no series stubs.",
        "Numerically fitted in the Kuroda-style all-shunt topology; not the "
        "symbolic Kuroda identity.",
        "Ideal TEM; no bends, tees, dispersion, radiation, coupling or "
        "hardware validation. Verify with EM/VNA.",
    ]
    for element in circuit.elements:
        if not isinstance(element, (MicrostripLineElement, MicrostripStubElement)):
            continue
        if element.width_mm < 0.15:
            warnings.append(
                f"{element.id}: narrow trace ({element.width_mm:.3f} mm); "
                "verify fabrication tolerance"
            )
        elif element.width_mm > 20.0:
            warnings.append(
                f"{element.id}: very wide trace ({element.width_mm:.2f} mm); "
                "check the substrate/connector transition"
            )
    practicality, practicality_warnings = _practicality_meta(circuit)
    warnings.extend(practicality_warnings)
    circuit.meta["electrical_length_deg"] = theta
    circuit.meta["z0_ohm"] = z0s
    circuit.meta["optimized"] = True
    return DistributedDesign(
        spec=spec,
        circuit=circuit,
        substrate=sub,
        electrical_length_deg=theta,
        warnings=tuple(warnings),
        meta={
            "z0_ohm": z0s,
            "angles_deg": [theta] * len(z0s),
            "approximation": "numerically fitted all-shunt microstrip HP",
            "confidence": "experimental",
            "optimized": True,
            "passband_error_db": passband_error,
            "min_stopband_db": min_stop_db,
            "stopband_penalty_db": stop_penalty,
            "realization": "shunt_stub_microstrip",
            "practicality": practicality,
        },
        optimized=True,
    )


def design_distributed_lowpass(
    spec: FilterSpec,
    substrate: Substrate | str = "FR4",
    *,
    electrical_length_deg: float = 30.0,
    z0_min_ohm: float = 10.0,
    z0_max_ohm: float = 250.0,
) -> DistributedDesign:
    """Convert an LP prototype into alternating microstrip line sections.

    Orders 1–3 use the classical stepped-impedance formulas. Orders 4–5 use a
    bounded numerical fit and are accepted only when the response gate passes.
    """
    sub = find_substrate(substrate) if isinstance(substrate, str) else substrate
    _validate_request(spec, sub, electrical_length_deg, z0_min_ohm, z0_max_ohm)
    base = synthesize(spec).circuit
    requested_angle = electrical_length_deg
    optimised = spec.order >= OPTIMIZE_MIN_ORDER
    if optimised:
        z0s, angles, warnings = _refine_high_order(
            base, spec, sub, requested_angle, z0_min_ohm, z0_max_ohm
        )
        actual_angle = requested_angle
    else:
        actual_angle = requested_angle
        z0s = _impedances_for(base, spec.cutoff_hz, actual_angle)
        while actual_angle < 80.0 and any(
            z < z0_min_ohm or z > z0_max_ohm for z in z0s
        ):
            actual_angle = min(80.0, actual_angle + 1.0)
            z0s = _impedances_for(base, spec.cutoff_hz, actual_angle)
        if any(z < z0_min_ohm or z > z0_max_ohm for z in z0s):
            raise DistributedSynthesisError(
                "cannot fit the required line impedances inside "
                f"[{z0_min_ohm:g}, {z0_max_ohm:g}] by adjusting the electrical "
                "length; reduce the order, change the substrate or widen the range"
            )
        angles = [actual_angle] * len(z0s)
        warnings = ()
        if abs(actual_angle - requested_angle) > 1e-9:
            warnings = (
                f"electrical length adjusted from {requested_angle:g}° to "
                f"{actual_angle:g}° to keep Z0 in range",
            )

    circuit = _make_circuit(base, sub, spec.cutoff_hz, z0s, angles)
    extra_warnings: list[str] = []
    for index, line in enumerate(circuit.elements, start=1):
        if not isinstance(line, MicrostripLineElement):
            continue
        if line.width_mm < 0.15:
            extra_warnings.append(
                f"TL{index}: narrow trace ({line.width_mm:.3f} mm); "
                "verify fabrication tolerance"
            )
        elif line.width_mm > 20.0:
            extra_warnings.append(
                f"TL{index}: very wide trace ({line.width_mm:.2f} mm); "
                "check the substrate/connector transition"
            )
    practicality, practicality_warnings = _practicality_meta(circuit)
    extra_warnings.extend(practicality_warnings)
    circuit.meta["electrical_length_deg"] = actual_angle
    circuit.meta["angles_deg"] = list(angles)
    circuit.meta["optimized"] = optimised
    actual_impedances = [
        element.z0_ohm
        for element in circuit.elements
        if isinstance(element, MicrostripLineElement)
    ]
    return DistributedDesign(
        spec=spec,
        circuit=circuit,
        substrate=sub,
        electrical_length_deg=actual_angle,
        warnings=tuple(warnings) + tuple(extra_warnings),
        meta={
            "z0_ohm": actual_impedances,
            "angles_deg": list(angles),
            "approximation": (
                "numerically fitted stepped-impedance TEM"
                if optimised
                else "first-order stepped-impedance TEM"
            ),
            "confidence": "experimental",
            "optimized": optimised,
            "practicality": practicality,
        },
        optimized=optimised,
    )


__all__ = [
    "DistributedDesign",
    "DistributedSynthesisError",
    "MAX_ORDER",
    "OPTIMIZE_MIN_ORDER",
    "SUPPORTED_FAMILIES",
    "design_distributed_highpass",
    "design_distributed_highpass_optimum",
    "design_distributed_highpass_shunt",
    "design_distributed_lowpass",
]
