"""Shared self-contained HTML shell for build sheets and system reports."""

from __future__ import annotations

import html
from collections.abc import Sequence

_BASE_STYLE: tuple[str, ...] = (
    "body{font-family:sans-serif;margin:2rem;color:#111}",
    "table{border-collapse:collapse;margin-top:.5rem}",
    "th,td{border:1px solid #999;padding:.3rem .5rem;text-align:left}",
    "th{background:#eee}",
    "h1{margin-bottom:.2rem}",
)


def html_document(
    title: str,
    body: Sequence[str],
    *,
    extra_style: Sequence[str] = (),
) -> str:
    """Wrap body fragments in a printable, asset-free HTML document."""
    heading = html.escape(title.strip() or "FilterDesk report")
    parts = [
        "<!DOCTYPE html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        f"<title>{heading}</title>",
        "<style>",
        *_BASE_STYLE,
        *extra_style,
        "</style>",
        "</head>",
        "<body>",
        f"<h1>{heading}</h1>",
        *body,
        "</body>",
        "</html>",
        "",
    ]
    return "\n".join(parts)


__all__ = ["html_document"]
