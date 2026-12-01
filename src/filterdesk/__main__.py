"""CLI entry point."""

from __future__ import annotations

import sys

from filterdesk.cli.commands import HANDLERS
from filterdesk.cli.parser import build_parser


def main(argv: list[str] | None = None) -> int:
    explicit = argv is not None
    arg_list = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(arg_list)

    if args.self_test:
        from filterdesk.package_self_test import run_package_self_test

        return run_package_self_test()

    if not explicit and not arg_list:
        # Launched with no arguments (e.g. double-clicked): open the GUI.
        from filterdesk.gui import run_gui

        return run_gui()

    if args.command is None:
        parser.print_help()
        return 0
    handler = HANDLERS.get(args.command)
    if handler is None:  # pragma: no cover - argparse rejects unknown commands
        parser.print_help()
        return 0
    return handler(args)


__all__ = ["build_parser", "main"]


if __name__ == "__main__":
    raise SystemExit(main())
