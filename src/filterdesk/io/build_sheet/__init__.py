"""BOM / build-sheet export (public compatibility facade).

The implementation is split across models, rows, csv, markdown, html and
writers modules.
"""

from __future__ import annotations

from filterdesk.io.build_sheet.csv import render_bom_csv, render_multiplexer_bom_csv
from filterdesk.io.build_sheet.html import (
    render_build_sheet_html,
    render_multiplexer_bom_table_html,
    render_multiplexer_build_sheet_html,
)
from filterdesk.io.build_sheet.markdown import (
    render_build_sheet_markdown,
    render_multiplexer_build_sheet_markdown,
)
from filterdesk.io.build_sheet.models import (
    BOM_COLUMNS,
    MULTIPLEXER_BOM_COLUMNS,
    BuildSheetError,
    BuildSheetRow,
)
from filterdesk.io.build_sheet.rows import (
    build_sheet_rows,
    multiplexer_build_rows,
    summary_pairs,
)
from filterdesk.io.build_sheet.writers import (
    write_build_sheet,
    write_multiplexer_build_sheet,
)

__all__ = [
    "BOM_COLUMNS",
    "MULTIPLEXER_BOM_COLUMNS",
    "BuildSheetError",
    "BuildSheetRow",
    "build_sheet_rows",
    "multiplexer_build_rows",
    "render_bom_csv",
    "render_build_sheet_html",
    "render_build_sheet_markdown",
    "render_multiplexer_bom_csv",
    "render_multiplexer_bom_table_html",
    "render_multiplexer_build_sheet_html",
    "render_multiplexer_build_sheet_markdown",
    "summary_pairs",
    "write_build_sheet",
    "write_multiplexer_build_sheet",
]
