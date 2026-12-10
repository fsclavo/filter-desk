"""Shared SPICE export errors."""

from __future__ import annotations


class SpiceExportError(ValueError):
    """Raised when a circuit cannot be represented as a SPICE netlist."""


__all__ = ["SpiceExportError"]
