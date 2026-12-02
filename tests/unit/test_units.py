"""Tests for SI unit parsing."""

from __future__ import annotations

import pytest

from filterdesk.domain.units import format_engineering, parse_si


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("140M", 140e6),
        ("140 MHz", 140e6),
        ("10.7M", 10.7e6),
        ("50", 50.0),
        ("50 Ohm", 50.0),
        ("10n", 10e-9),
        ("10 nH", 10e-9),
        ("4.7pF", 4.7e-12),
        ("33e-9", 33e-9),
        ("1m", 1e-3),  # milli (lowercase m)
    ],
)
def test_parse_si(text: str, expected: float) -> None:
    assert abs(parse_si(text) - expected) / expected < 1e-12


def test_parse_si_rejects_empty_and_unparseable_values() -> None:
    with pytest.raises(ValueError, match="empty numeric string"):
        parse_si("  ")
    with pytest.raises(ValueError, match="cannot parse engineering value"):
        parse_si("abc")


def test_format_engineering_uses_eight_digits_by_default() -> None:
    assert format_engineering(1234.56789, "H") == "1.2345679 kH"


@pytest.mark.parametrize(
    ("value", "unit", "digits", "expected"),
    [
        (0.0, "H", 8, "0 H"),
        (1.0, "H", 8, "1 H"),
        (1e3, "H", 8, "1 kH"),
        (1e6, "H", 8, "1 MH"),
        (1e9, "H", 8, "1 GH"),
        (1e12, "H", 8, "1 TH"),
        (1e-3, "F", 8, "1 mF"),
        (1e-6, "F", 8, "1 uF"),
        (1e-9, "F", 8, "1 nF"),
        (1e-12, "F", 8, "1 pF"),
        (1e-15, "H", 8, "1 fH"),
        (-2.2e3, "Ohm", 3, "-2.2 kOhm"),
        (1e-18, "H", 8, "1e-18 H"),
        (999.9, "H", 8, "999.9 H"),
    ],
)
def test_format_engineering_prefixes(
    value: float, unit: str, digits: int, expected: str
) -> None:
    assert format_engineering(value, unit, digits) == expected
