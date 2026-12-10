"""Small helpers shared by feature controllers."""

from __future__ import annotations

from pathlib import Path


def exc_text(exc: BaseException) -> str:
    """Format exceptions for dialogs (AssertionError often has empty str())."""
    text = str(exc).strip()
    if text:
        return f"{type(exc).__name__}: {text}"
    return f"{type(exc).__name__} (no message)"


def project_stem(path: str) -> str:
    """Human-readable project name from a project file path."""
    name = Path(path).name
    for suffix in (".filterdesk.json", ".fdsk.json", ".json"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return name


__all__ = ["exc_text", "project_stem"]
