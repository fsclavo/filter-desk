"""B4.1 — Touchstone reader."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from filterdesk.analysis.multiport import SParameters
from filterdesk.analysis.types import AnalysisResult
from filterdesk.io.touchstone import (
    TouchstoneData,
    TouchstoneError,
    parse_touchstone,
    ports_from_filename,
    read_touchstone,
    write_sparameters,
    write_touchstone_s1p,
    write_touchstone_s2p,
)
from filterdesk.io.touchstone.writer import sample_s21_db_at
from filterdesk.services.session import DesignSession


def _analyzed_session() -> DesignSession:
    session = DesignSession()
    session.synthesize_and_analyze()
    assert session.analysis is not None
    return session


def test_s2p_roundtrip(tmp_path: Path) -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    path = tmp_path / "design.s2p"
    write_touchstone_s2p(result, path)
    data = read_touchstone(path)

    assert data.n_ports == 2
    assert data.n_points == result.frequency_hz.shape[0]
    assert data.z0_ohm == pytest.approx(result.z0_source_ohm)
    assert data.source == str(path)
    np.testing.assert_allclose(data.frequency_hz, result.frequency_hz, rtol=1e-9)
    for (i, j), expected in (
        ((1, 1), result.s11),
        ((2, 1), result.s21),
        ((1, 2), result.s12),
        ((2, 2), result.s22),
    ):
        np.testing.assert_allclose(
            data.s_param(i, j), expected, rtol=1e-9, atol=1e-12
        )


def test_s1p_roundtrip(tmp_path: Path) -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    result.s11 = result.s11 + 0.05j
    result.z0_source_ohm = 50.0
    result.z0_load_ohm = 75.0
    path = tmp_path / "reflect.s1p"
    write_touchstone_s1p(result, path)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "! FilterDesk Touchstone 1-port export"
    assert lines[1].startswith("# HZ S RI R ")
    data = read_touchstone(path)
    assert data.n_ports == 1
    assert data.z0_ohm == pytest.approx(50.0)
    np.testing.assert_allclose(data.s_param(1, 1), result.s11, rtol=1e-9)
    with pytest.raises(TouchstoneError, match="only 2-port data"):
        data.to_analysis_result()


def test_s1p_writer_can_use_s22(tmp_path: Path) -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    result.s11 = result.s11 + 0.05j
    result.z0_source_ohm = 75.0
    result.z0_load_ohm = 50.0
    path = tmp_path / "output.s1p"
    write_touchstone_s1p(result, path, use_s11=False)
    data = read_touchstone(path)
    assert data.z0_ohm == pytest.approx(50.0)
    np.testing.assert_allclose(data.s_param(1, 1), result.s22, rtol=1e-9)


def test_s2p_writer_header_comment_and_fields(tmp_path: Path) -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    path = tmp_path / "headered.s2p"
    write_touchstone_s2p(result, path, comment="roundtrip")
    lines = path.read_text(encoding="utf-8").splitlines()

    assert lines[0] == "! FilterDesk Touchstone export"
    assert lines[1] == "! roundtrip"
    assert lines[2] == f"! backend={result.backend}"
    assert lines[3] == "# HZ S RI R 50"
    data_lines = lines[4:]
    assert len(data_lines) == result.frequency_hz.size
    assert all(len(line.split()) == 9 for line in data_lines)


def test_snp_roundtrip_three_port(tmp_path: Path) -> None:
    frequency = np.array([1e6, 2e6, 3e6], dtype=float)
    values = np.arange(27, dtype=float).reshape(3, 3, 3)
    s = values * (0.01 + 0.02j)
    network = SParameters(
        frequency_hz=frequency, s=s, z0_ohm=75.0, source="unit-test"
    )
    path = tmp_path / "three.s3p"
    write_sparameters(network, path, comment="three-port")
    lines = path.read_text(encoding="utf-8").splitlines()

    assert lines[0] == "! FilterDesk Touchstone N-port export"
    assert lines[1] == "! three-port"
    assert lines[2] == "! source=unit-test"
    assert lines[3] == "# HZ S RI R 75"
    assert len(lines) == 4 + frequency.size
    assert all(len(line.split()) == 1 + 2 * 3 * 3 for line in lines[4:])

    data = read_touchstone(path)
    assert data.n_ports == 3
    assert data.z0_ohm == pytest.approx(75.0)
    np.testing.assert_allclose(data.frequency_hz, frequency, rtol=1e-12)
    np.testing.assert_allclose(data.s, s, rtol=1e-12, atol=1e-15)


def test_s2p_writer_rejects_unequal_impedances(tmp_path: Path) -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    result.z0_load_ohm = result.z0_source_ohm * 1.5
    with pytest.raises(ValueError) as exc:
        write_touchstone_s2p(result, tmp_path / "unequal.s2p")
    assert str(exc.value) == (
        "Touchstone writer requires equal real port impedances"
    )


def test_s2p_writer_accepts_small_impedance_difference(tmp_path: Path) -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    result.z0_load_ohm = result.z0_source_ohm + 1e-9
    write_touchstone_s2p(result, tmp_path / "close.s2p")


def test_sample_s21_db_at_uses_nearest_point() -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    index = 3
    expected = float(20.0 * np.log10(abs(result.s21[index])))
    got = sample_s21_db_at(result, float(result.frequency_hz[index]))
    assert got == pytest.approx(expected)


def test_sample_s21_db_at_floors_zero_magnitude() -> None:
    zero = np.zeros(1, dtype=np.complex128)
    result = AnalysisResult(
        frequency_hz=np.array([1e6]),
        s11=zero,
        s21=zero,
        s12=zero,
        s22=zero,
        zin_ohm=zero,
        zout_ohm=zero,
        z0_source_ohm=50.0,
        z0_load_ohm=50.0,
        backend="test",
    )
    assert sample_s21_db_at(result, 1e6) == pytest.approx(-600.0)


def test_ma_format() -> None:
    text = "# HZ S MA R 50\n1e6 0.5 90 0.1 0 0 0 0.5 -90\n"
    data = parse_touchstone(text)
    assert data.data_format == "MA"
    assert data.z0_ohm == 50.0
    np.testing.assert_allclose(data.s[0, 0, 0], 0.5j, atol=1e-12)
    np.testing.assert_allclose(data.s[0, 1, 0], 0.1 + 0j, atol=1e-12)
    np.testing.assert_allclose(data.s[0, 0, 1], 0.0 + 0j, atol=1e-12)
    np.testing.assert_allclose(data.s[0, 1, 1], -0.5j, atol=1e-12)


def test_db_format() -> None:
    text = "# HZ S DB R 50\n1e6 0 0 20 90 0 0 0 0\n"
    data = parse_touchstone(text)
    assert data.data_format == "DB"
    # 0 dB → |S| = 1; 20 dB at +90° → S = 10j.
    np.testing.assert_allclose(data.s[0, 0, 0], 1.0 + 0j, rtol=1e-12)
    np.testing.assert_allclose(data.s[0, 1, 0], 10.0j, rtol=1e-12)


def test_wrapped_records_and_comments() -> None:
    text = (
        "! a comment\n"
        "# HZ S RI R 75\n"
        "1e6 0.1 0.2 0.3 0.4\n"
        "0.5 0.6 0.7 0.8\n"
    )
    data = parse_touchstone(text)
    assert data.n_points == 1
    assert data.z0_ohm == 75.0
    assert data.comments == ["a comment"]
    # Column order S11 S21 S12 S22.
    np.testing.assert_allclose(data.s_param(1, 1), [0.1 + 0.2j])
    np.testing.assert_allclose(data.s_param(2, 1), [0.3 + 0.4j])
    np.testing.assert_allclose(data.s_param(1, 2), [0.5 + 0.6j])
    np.testing.assert_allclose(data.s_param(2, 2), [0.7 + 0.8j])


def test_frequency_unit_scaling() -> None:
    text = "# MHZ S RI R 50\n10 1 0 0 0 0 0 0 0\n"
    data = parse_touchstone(text)
    assert data.frequency_hz[0] == pytest.approx(10e6)


def test_ports_from_filename() -> None:
    assert ports_from_filename("amp.S2P") == 2
    assert ports_from_filename("one.s1p") == 1
    assert ports_from_filename("plain.txt") is None


def test_infer_ports_from_width() -> None:
    text = "# HZ S RI R 50\n1e6 1 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n"
    data = parse_touchstone(text)  # no filename hint → infer 3 ports
    assert data.n_ports == 3


def test_to_analysis_result() -> None:
    text = "# HZ S RI R 50\n1e6 0.5 0 0.2 0 0.3 0 0.25 0\n"
    data = parse_touchstone(text)
    result = data.to_analysis_result()
    assert result.backend == "touchstone"
    assert result.z0_source_ohm == 50.0
    assert result.z0_load_ohm == 50.0
    np.testing.assert_allclose(result.frequency_hz, [1e6])
    np.testing.assert_allclose(result.s11, [0.5 + 0j], atol=1e-12)
    np.testing.assert_allclose(result.s21, [0.2 + 0j], atol=1e-12)
    np.testing.assert_allclose(result.s12, [0.3 + 0j], atol=1e-12)
    np.testing.assert_allclose(result.s22, [0.25 + 0j], atol=1e-12)
    zin_expected = 50.0 * (1.0 + 0.5) / (1.0 - 0.5)
    zout_expected = 50.0 * (1.0 + 0.25) / (1.0 - 0.25)
    np.testing.assert_allclose(result.zin_ohm, [zin_expected], rtol=1e-12)
    np.testing.assert_allclose(result.zout_ohm, [zout_expected], rtol=1e-12)


def test_summary_reports_shape_format_and_range() -> None:
    text = (
        "# HZ S RI R 75\n"
        "1e6 0.1 0 0.2 0 0.3 0 0.4 0\n"
        "2e6 0.5 0 0.6 0 0.7 0 0.8 0\n"
    )
    data = parse_touchstone(text)
    summary = data.summary()
    assert "2-port" in summary
    assert "2 points" in summary
    assert "1e+06–2e+06 Hz" in summary
    assert "format=RI" in summary
    assert "Z0=75" in summary


def test_default_option_line_and_inline_comment() -> None:
    text = (
        "! header\n"
        "1 0.5 90 0.1 0 0.5 90 0.2 -90 ! inline\n"
    )
    data = parse_touchstone(text)
    assert data.freq_unit == "GHZ"
    assert data.data_format == "MA"
    assert data.z0_ohm == 50.0
    assert data.comments == ["header"]
    assert data.frequency_hz[0] == pytest.approx(1e9)
    np.testing.assert_allclose(data.s[0, 0, 0], 0.5j, atol=1e-12)


@pytest.mark.parametrize(
    ("option", "match"),
    [
        ("# XX S RI R 50", "unsupported frequency unit"),
        ("# HZ S XX R 50", "unsupported data format"),
        ("# HZ S RI R nope", "invalid reference impedance"),
    ],
)
def test_invalid_option_lines(option: str, match: str) -> None:
    text = f"{option}\n1e6 0 0 0 0 0 0 0 0\n"
    with pytest.raises(TouchstoneError, match=match):
        parse_touchstone(text)


def test_errors() -> None:
    with pytest.raises(TouchstoneError, match="unsupported parameter type"):
        parse_touchstone("# HZ Y RI R 50\n1e6 0 0 0 0 0 0 0 0\n")
    with pytest.raises(TouchstoneError) as exc:
        parse_touchstone("# HZ S RI R 50\n")
    assert str(exc.value) == "no data found in Touchstone file"
    with pytest.raises(TouchstoneError, match="data length"):
        parse_touchstone("# HZ S RI R 50\n1e6 0 0 0 0 0 0 0\n", n_ports=2)
    with pytest.raises(TouchstoneError, match="invalid numeric token"):
        parse_touchstone("# HZ S RI R 50\n1e6 0 oops 0 0 0 0 0 0\n")
    with pytest.raises(TouchstoneError, match="invalid port count"):
        parse_touchstone(
            "# HZ S RI R 50\n1e6 0 0 0 0 0 0 0 0\n", n_ports=0
        )
    with pytest.raises(TouchstoneError) as exc:
        parse_touchstone("# HZ S RI R 50\n1e6 0 0 0 0 0 0 0 0 0\n")
    assert str(exc.value) == (
        "cannot infer port count; use a .sNp filename extension"
    )


def test_summary_handles_empty_data() -> None:
    data = TouchstoneData(
        frequency_hz=np.array([]),
        s=np.zeros((0, 1, 1), dtype=np.complex128),
    )
    summary = data.summary()
    assert "0 points" in summary
    assert "0–0 Hz" in summary


def test_blank_lines_tight_comments_and_multiple_inline_comments() -> None:
    text = (
        "!tight\n"
        "\n"
        "#HZ S RI R 50\n"
        "1e6 0.5 0 0.2 0 0.3 0 0.25 0 ! first ! second\n"
    )
    data = parse_touchstone(text)
    assert data.comments == ["tight"]
    assert data.freq_unit == "HZ"
    assert data.n_ports == 2
    np.testing.assert_allclose(data.s[0, 0, 0], 0.5 + 0j)


def test_infer_one_port_from_wrapped_record() -> None:
    text = "1\n0.5 0\n"
    data = parse_touchstone(text)
    assert data.n_ports == 1
    assert data.frequency_hz[0] == pytest.approx(1e9)
    np.testing.assert_allclose(data.s[0, 0, 0], 0.5 + 0j)


def test_infer_three_port_from_wrapped_record() -> None:
    values = " ".join(["0"] * 18)
    text = f"# HZ S RI R 50\n1e6\n{values}\n"
    data = parse_touchstone(text)
    assert data.n_ports == 3


def test_infer_two_port_from_wrapped_record() -> None:
    values = " ".join(["0"] * 26)
    text = f"# HZ S RI R 50\n1e6\n{values}\n"
    data = parse_touchstone(text)
    assert data.n_ports == 2


def test_filename_port_hint_overrides_width(tmp_path: Path) -> None:
    path = tmp_path / "wrong.s2p"
    path.write_text(
        "# HZ S RI R 50\n1e6 0.5 0\n", encoding="utf-8"
    )
    with pytest.raises(TouchstoneError, match="data length"):
        read_touchstone(path)


def test_invalid_utf8_is_replaced_and_reported(tmp_path: Path) -> None:
    path = tmp_path / "bad.s2p"
    path.write_bytes(b"# HZ S RI R 50\n1e6 0 0 0 0 0 0 0 \xff\n")
    with pytest.raises(TouchstoneError, match="invalid numeric token"):
        read_touchstone(path)


def test_short_option_lines_use_defaults() -> None:
    data = parse_touchstone("# HZ\n1e6 0 0 0 0 0 0 0 0\n")
    assert data.freq_unit == "HZ"
    assert data.data_format == "MA"
    assert data.z0_ohm == 50.0

    data = parse_touchstone("# HZ S\n1e6 0 0 0 0 0 0 0 0\n")
    assert data.param_type == "S"
    assert data.data_format == "MA"


def test_missing_reference_impedance_value_defaults() -> None:
    data = parse_touchstone("# HZ S RI R\n1e6 0 0 0 0 0 0 0 0\n")
    assert data.z0_ohm == 50.0


def test_session_set_measured(tmp_path: Path) -> None:
    session = _analyzed_session()
    result = session.analysis
    assert result is not None
    path = tmp_path / "m.s2p"
    write_touchstone_s2p(result, path)
    data = read_touchstone(path)
    session.set_measured(data.to_analysis_result(), "m.s2p")
    assert session.measured is not None
    assert session.measured_name == "m.s2p"
    session.set_measured(None)
    assert session.measured is None
    assert session.measured_name is None
