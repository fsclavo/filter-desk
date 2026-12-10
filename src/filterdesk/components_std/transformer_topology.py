"""Shared transformer winding topology selection."""

from __future__ import annotations

from enum import StrEnum


class TransformerTopology(StrEnum):
    AUTOTRANSFORMER = "autotransformer"
    ISOLATED = "isolated"


__all__ = ["TransformerTopology"]
