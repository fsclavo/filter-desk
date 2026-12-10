"""CLI argument parser composition."""

from __future__ import annotations

import argparse

from filterdesk import __version__
from filterdesk.cli.parser_analysis import register_analysis
from filterdesk.cli.parser_calculators import register_calculators
from filterdesk.cli.parser_core import register_core
from filterdesk.cli.parser_networks import register_networks
from filterdesk.cli.parser_systems import register_systems


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="filterdesk",
        description=(
            "FilterDesk: passive lumped-element RF filter synthesis and analysis."
        ),
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"filterdesk {__version__}",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help=argparse.SUPPRESS,
    )
    sub = parser.add_subparsers(dest="command")
    register_core(sub)
    register_calculators(sub)
    register_analysis(sub)
    register_networks(sub)
    register_systems(sub)
    return parser


__all__ = ["build_parser"]
