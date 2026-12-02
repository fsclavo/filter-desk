"""Optional end-to-end Qucs export validation against Qucs-S/QucsatorRF.

Set ``QUCS_S`` to the Qucs-S executable (or ``AppRun``) and ``QUCSATOR`` to
``qucsator_rf`` to run it. When the tools are absent the test is skipped, like
the optional ngspice checks.
"""

from __future__ import annotations

import cmath
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from filterdesk.analysis.service import analyze_circuit
from filterdesk.analysis.types import SweepConfig, SweepSpacing
from filterdesk.domain.enums import (
    ApproximationFamily,
    CutoffDefinition,
    FilterResponse,
    TopologyId,
)
from filterdesk.domain.specs import FilterSpec
from filterdesk.io.qucs import write_qucs_schematic
from filterdesk.synthesis import synthesize

_DEP = re.compile(r"<dep S\[2,1\] frequency>\n(.*?)\n</dep>", re.S)
_VALUE = re.compile(r"([+-][0-9.eE+-]+)([+-]j[0-9.eE+-]+)")
_SWEEP = SweepConfig(1e6, 1e9, 161, SweepSpacing.LOGARITHMIC)

_CASES: tuple[tuple[str, FilterSpec], ...] = (
    (
        "lp3",
        FilterSpec(
            family=ApproximationFamily.BUTTERWORTH,
            response=FilterResponse.LOW_PASS,
            order=3,
            cutoff_hz=100e6,
            cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
        ),
    ),
    (
        "hp4",
        FilterSpec(
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            response=FilterResponse.HIGH_PASS,
            order=4,
            cutoff_hz=100e6,
            cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_HP_SERIES_C_INPUT,
            passband_ripple_db=0.1,
        ),
    ),
    (
        "bp4",
        FilterSpec(
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            response=FilterResponse.BAND_PASS,
            order=4,
            f_center_hz=100e6,
            bandwidth_hz=20e6,
            cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_BP_SERIES_RES_INPUT,
            passband_ripple_db=0.1,
        ),
    ),
    (
        "bs4",
        FilterSpec(
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            response=FilterResponse.BAND_STOP,
            order=4,
            f_center_hz=100e6,
            bandwidth_hz=20e6,
            cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_BS_SERIES_TANK_INPUT,
            passband_ripple_db=0.1,
        ),
    ),
    (
        "lp3_shunt",
        FilterSpec(
            family=ApproximationFamily.BUTTERWORTH,
            response=FilterResponse.LOW_PASS,
            order=3,
            cutoff_hz=100e6,
            cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_LP_SHUNT_C_INPUT,
        ),
    ),
    (
        "hp4_shunt",
        FilterSpec(
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            response=FilterResponse.HIGH_PASS,
            order=4,
            cutoff_hz=100e6,
            cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_HP_SHUNT_L_INPUT,
            passband_ripple_db=0.1,
        ),
    ),
    (
        "bp4_shunt",
        FilterSpec(
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            response=FilterResponse.BAND_PASS,
            order=4,
            f_center_hz=100e6,
            bandwidth_hz=20e6,
            cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_BP_SHUNT_RES_INPUT,
            passband_ripple_db=0.1,
        ),
    ),
    (
        "bs4_shunt",
        FilterSpec(
            family=ApproximationFamily.CHEBYSHEV_TYPE_I,
            response=FilterResponse.BAND_STOP,
            order=4,
            f_center_hz=100e6,
            bandwidth_hz=20e6,
            cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_BS_SHUNT_TANK_INPUT,
            passband_ripple_db=0.1,
        ),
    ),
    (
        "ellip5",
        FilterSpec(
            family=ApproximationFamily.ELLIPTIC,
            response=FilterResponse.LOW_PASS,
            order=5,
            cutoff_hz=100e6,
            cutoff_definition=CutoffDefinition.RIPPLE_EDGE,
            z_source_ohm=50.0,
            z_load_ohm=50.0,
            topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
            passband_ripple_db=0.1,
            stopband_attenuation_db=40.0,
        ),
    ),
    (
        "lp3_asym",
        FilterSpec(
            family=ApproximationFamily.BUTTERWORTH,
            response=FilterResponse.LOW_PASS,
            order=3,
            cutoff_hz=100e6,
            cutoff_definition=CutoffDefinition.HALF_POWER_3DB,
            z_source_ohm=50.0,
            z_load_ohm=75.0,
            topology_id=TopologyId.LADDER_LP_SERIES_L_INPUT,
        ),
    ),
)


def _tool(env_name: str, fallback: str) -> str:
    return os.environ.get(env_name) or shutil.which(fallback) or ""


def _run(cmd: list[str]) -> None:
    env = dict(os.environ)
    # The unit-test conftest forces Qt offscreen; let the platform pick the
    # native Qucs-S plugin (xcb under Xvfb on Linux, windows on Windows).
    env.pop("QT_QPA_PLATFORM", None)
    if shutil.which("xvfb-run") is not None:
        cmd = ["xvfb-run", "-a", *cmd]
    subprocess.run(cmd, check=True, capture_output=True, text=True, env=env)


def _qucs_s21(path: Path) -> list[complex]:
    match = _DEP.search(path.read_text(encoding="utf-8"))
    assert match is not None
    values: list[complex] = []
    for line in match.group(1).splitlines():
        item = _VALUE.match(line.strip().replace(" ", ""))
        assert item is not None
        values.append(
            complex(float(item.group(1)), float(item.group(2).replace("j", "")))
        )
    return values


def test_qucs_simulation_matches_abcd(tmp_path: Path) -> None:
    qucs = _tool("QUCS_S", "qucs-s")
    qucsator = _tool("QUCSATOR", "qucsator_rf")
    if not qucs or not qucsator:
        pytest.skip("Qucs-S/QucsatorRF not available")
    if (
        sys.platform.startswith("linux")
        and not os.environ.get("DISPLAY")
        and shutil.which("xvfb-run") is None
    ):
        pytest.skip("no X display or xvfb-run")

    for name, spec in _CASES:
        circuit = synthesize(spec).circuit
        sch = tmp_path / f"{name}.sch"
        net = tmp_path / f"{name}.net"
        dat = tmp_path / f"{name}.dat"
        write_qucs_schematic(circuit, sch, sweep=_SWEEP)

        _run([qucs, "-n", "-i", str(sch), "-o", str(net)])
        _run([qucsator, "-i", str(net), "-o", str(dat)])

        expected = analyze_circuit(circuit, _SWEEP).s21
        actual = _qucs_s21(dat)
        assert len(actual) == len(expected), name
        worst = max(
            abs(
                (20 * cmath.log10(abs(a)) if abs(a) > 1e-15 else -300.0)
                - (20 * cmath.log10(abs(b)) if abs(b) > 1e-15 else -300.0)
            )
            for a, b in zip(actual, expected, strict=True)
        )
        assert worst < 1e-6, f"{name}: {worst:.3e} dB"
