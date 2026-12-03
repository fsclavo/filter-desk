"""Four-port mixed-mode S-parameter transform and CLI."""

from __future__ import annotations

import json

import numpy as np
import pytest

from filterdesk.__main__ import main
from filterdesk.analysis.four_port import (
    FourPortError,
    four_port_metrics,
    mixed_mode_4port,
)


def _thru_pairs() -> np.ndarray:
    s = np.zeros((1, 4, 4), dtype=complex)
    s[0, 2, 0] = 1.0
    s[0, 3, 1] = 1.0
    s[0, 0, 2] = 1.0
    s[0, 1, 3] = 1.0
    return s


def test_ideal_differential_and_common_thru() -> None:
    report = mixed_mode_4port(_thru_pairs(), [100e6])
    assert report.sdd[0, 1, 0] == pytest.approx(1.0)
    assert report.scc[0, 1, 0] == pytest.approx(1.0)
    assert np.allclose(report.sdc, 0.0)
    assert np.allclose(report.scd, 0.0)
    assert report.z0_diff_ohm == pytest.approx(100.0)
    assert report.z0_common_ohm == pytest.approx(25.0)


def test_crossed_outputs_flip_differential_sign() -> None:
    s = np.zeros((1, 4, 4), dtype=complex)
    s[0, 3, 0] = 1.0
    s[0, 2, 1] = 1.0
    s[0, 0, 3] = 1.0
    s[0, 1, 2] = 1.0
    report = mixed_mode_4port(s, [100e6])
    assert report.sdd[0, 1, 0] == pytest.approx(-1.0)
    assert report.scc[0, 1, 0] == pytest.approx(1.0)


def test_transform_matches_matrix_definition() -> None:
    rng = np.random.default_rng(7)
    s = rng.normal(size=(5, 4, 4)) + 1j * rng.normal(size=(5, 4, 4))
    report = mixed_mode_4port(s, np.geomspace(1e6, 1e9, 5))
    root = 1.0 / np.sqrt(2.0)
    m = np.array(
        [
            [root, -root, 0.0, 0.0],
            [0.0, 0.0, root, -root],
            [root, root, 0.0, 0.0],
            [0.0, 0.0, root, root],
        ]
    )
    expected = np.einsum("ij,njk,lk->nil", m, s, m)
    assert np.allclose(report.s_mm, expected)
    assert np.allclose(report.sdd, expected[:, :2, :2])
    assert np.allclose(report.sdc, expected[:, :2, 2:])
    assert np.allclose(report.scd, expected[:, 2:, :2])
    assert np.allclose(report.scc, expected[:, 2:, 2:])


@pytest.mark.parametrize(
    ("s", "freq", "z0", "message"),
    [
        (np.zeros((1, 3, 3)), [1e6], 50.0, "shape"),
        (np.zeros((1, 4, 4)), [0.0], 50.0, "frequency"),
        (np.zeros((1, 4, 4)), [1e6], 0.0, "z0"),
    ],
)
def test_validation(s, freq, z0: float, message: str) -> None:
    with pytest.raises(FourPortError, match=message):
        mixed_mode_4port(s, freq, z0_ohm=z0)


def test_metrics_ideal_and_asymmetric() -> None:
    ideal = four_port_metrics(_thru_pairs(), [100e6])
    assert ideal.differential_il_db[0] == pytest.approx(0.0, abs=1e-12)
    assert ideal.amplitude_imbalance_db[0] == pytest.approx(0.0)
    assert ideal.phase_imbalance_deg[0] == pytest.approx(0.0)
    assert ideal.cmrr_db[0] == pytest.approx(300.0)
    assert ideal.summary()
    assert ideal.to_mapping()["worst"]["worst_cmrr_db"] == pytest.approx(300.0)

    s = np.zeros((1, 4, 4), dtype=complex)
    s[0, 2, 0] = 0.9
    s[0, 3, 0] = 0.8 * np.exp(1j * np.radians(175.0))
    metrics = four_port_metrics(s, [100e6])
    assert metrics.amplitude_imbalance_db[0] == pytest.approx(1.02305, abs=1e-4)
    assert metrics.phase_imbalance_deg[0] == pytest.approx(5.0, abs=1e-9)
    assert metrics.cmrr_db[0] == pytest.approx(22.703, abs=0.01)
    assert metrics.differential_il_db[0] > 1.0


def test_cli_mixed_mode_json(tmp_path, capsys: pytest.CaptureFixture[str]) -> None:
    values = [100e6]
    for row in _thru_pairs().reshape(-1):
        values.extend((float(row.real), float(row.imag)))
    path = tmp_path / "device.s4p"
    path.write_text(
        "# HZ S RI R 50\n" + " ".join(f"{value:.12g}" for value in values) + "\n",
        encoding="utf-8",
    )
    assert main(["mixed-mode", str(path), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["n_ports"] == 4
    assert payload["z0_diff_ohm"] == pytest.approx(100.0)
    assert payload["z0_common_ohm"] == pytest.approx(25.0)
    assert payload["frequency_hz"] == pytest.approx([100e6])
    assert len(payload["sdd"]) == 1
    assert payload["metrics"]["worst"]["worst_cmrr_db"] == pytest.approx(300.0)




def test_mixed_mode_csv_and_json_export() -> None:
    from filterdesk.io.mixed_mode_export import mixed_mode_csv, mixed_mode_json

    report = mixed_mode_4port(_thru_pairs(), [100e6])
    csv_text = mixed_mode_csv(report)
    assert csv_text.splitlines()[0] == (
        "frequency_hz,sdd21_db,sdc21_db,scd21_db,scc21_db"
    )
    assert ",0.000000" in csv_text

    metrics = four_port_metrics(_thru_pairs(), [100e6])
    payload = json.loads(
        mixed_mode_json(report, source="device.s4p", metrics=metrics)
    )
    assert payload["n_ports"] == 4
    assert payload["metrics"]["worst"]["worst_cmrr_db"] == pytest.approx(300.0)
    assert payload["n_points"] == 1
    assert payload["source"] == "device.s4p"
    assert payload["z0_diff_ohm"] == pytest.approx(100.0)
    assert payload["points"][0]["frequency_hz"] == pytest.approx(100e6)
    assert payload["points"][0]["sdd21_db"] == pytest.approx(0.0)
    assert payload["points"][0]["scc21_db"] == pytest.approx(0.0)
