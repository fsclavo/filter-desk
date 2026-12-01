# CLI architecture

`filterdesk` keeps a GUI-first launcher, but the command-line layer is split into
small modules so new commands do not grow a single entry-point file.

## Layout

| Path | Responsibility |
| --- | --- |
| `src/filterdesk/__main__.py` | Thin entry point: parse, self-test, GUI fallback, registry dispatch |
| `src/filterdesk/cli/parser.py` | `build_parser()` and shared argument groups |
| `src/filterdesk/cli/options.py` | Specification, sweep, tolerance and substrate helpers |
| `src/filterdesk/cli/output.py` | Human, JSON and CSV formatting helpers |
| `src/filterdesk/cli/system.py` | Shared helpers for diplexer/duplexer/multiplexer commands |
| `src/filterdesk/cli/commands/core.py` | synthesize, analyze, distributed, snap, gui, bands, estimate-order, to-csv, compare |
| `src/filterdesk/cli/commands/analysis.py` | montecarlo, optimize, sensitivity, sweep |
| `src/filterdesk/cli/commands/calculators.py` | toroid, air-coil, transformer, coax-stub, microstrip/qwt/stub, attenuator, match |
| `src/filterdesk/cli/commands/systems.py` | diplexer, band-diplexer, duplexer, triplexer, multiplexer |
| `src/filterdesk/cli/commands/networks.py` | network, coupled-line, circulator/isolator, components, curves, Touchstone, mixed-mode, tune-vna |

`filterdesk.__main__` still re-exports `build_parser` and `main`, so existing
imports and the console-script entry point remain stable.

## Adding a command

1. Add the subparser in `cli/parser.py` (use the shared `_add_spec_args`,
   `_add_montecarlo_args` or `_add_microstrip_substrate` groups).
2. Add a `run_<command>(args: argparse.Namespace) -> int` handler in the
   matching `cli/commands/*.py` module.
3. Register it in `cli/commands/__init__.py`.
4. Add the command to the manual synopsis and the help/coverage tests.
5. Run `pytest`, `ruff check`, `mypy` and `lint-imports`.

Command handlers are intentionally free of argument parsing. They receive a
parsed `argparse.Namespace` and return the process exit code, so the same
behavior is easy to test through `main([...])`.

## Quality gates

- `tests/unit/test_cli_help.py` checks every command answers `--help`.
- `tests/unit/test_cli_dispatch.py` checks that every parser command has a
  handler, grouped aliases share handlers, and the no-argument GUI fallback is
  preserved.
- `tests/unit/test_docs_consistency.py` keeps the manual CLI synopsis aligned
  with the parser.
- `import-linter` forbids lower layers (domain, analysis, synthesis, engines,
  GUI) from importing `filterdesk.cli`; the CLI depends on them, not the other
  way around.
