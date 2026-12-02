# Mutation testing

FilterDesk uses [mutmut](https://github.com/boxed/mutmut) as an optional QA
tool. It is **not** a PR gate: it is slower than the normal suite and is run
manually or from the `mutation` workflow.

## Current scope

The baseline targets:

- `src/filterdesk/components_std/manufacturer_model.py`
- `src/filterdesk/services/coupled_line.py`
- `src/filterdesk/services/circulator.py`
- `src/filterdesk/analysis/multiport.py`
- `src/filterdesk/services/part_application.py`
- `src/filterdesk/domain/units.py`
- `src/filterdesk/io/touchstone/reader.py`
- `src/filterdesk/io/touchstone/writer.py`

and runs the matching unit-test files.

The configuration lives in `[tool.mutmut]` in `pyproject.toml`.

## Run

```bash
uv run mutmut run --max-children 2
uv run mutmut results
uv run mutmut export-cicd-stats
```

`mutants/mutmut-cicd-stats.json` contains the machine-readable score.

The Qt test suite normally hard-exits after pytest to avoid a PySide6 teardown
crash. `tests/unit/conftest.py` skips that hard exit when mutmut sets
`MUTMUT_DEPENDENCY_DEPTH`, so mutmut can collect stats and return normally.

## Baseline (2026-11-04)

Initial `manufacturer_model.py` run: 104/199 killed (52.3 %). After targeted
validation and exact error-message tests: **187/199 killed (94.0 %)**; the 12
remaining mutants are equivalent `_interp_log` boundary/strict-zip variants.

First expanded baseline (three modules):

- 705 mutants generated.
- 503 killed.
- 202 survived.
- Mutation score: **71.3 %**.

After targeted `coupled_line`/`circulator` validation, those three modules reached
**568/705 killed (80.6 %)**.

Full configured-scope run (2026-11-05, before the routed-layout work):

- 1573 mutants generated.
- 1516 killed.
- 57 survived.
- 0 without associated tests.
- Mutation score: **96.4 %**.

Survivor groups at that time: `multiport` 33, `manufacturer_model` 9,
`coupled_line` 8, `circulator` 4, `part_application` 3. Those mutants were
triaged as equivalent variants (explicit vs. implicit NumPy dtypes,
`zip(strict=True)` on equal-length sequences, and unreachable numeric-boundary
cases). This is a report-only baseline; no threshold is enforced.

Latest full configured-scope run (2026-12-01, after the CSV error-path tests):

- 1682 mutants generated.
- 1621 killed.
- 61 survived.
- 0 without associated tests.
- Mutation score: **96.4 %**.

The 2026-11-30 scheduled run had 1603/1682 killed (95.3 %) and 79 survivors;
the 18 additional kills came from targeted `read_curve_csv` message, header and
line-number tests. The remaining 61 survivors have been triaged as equivalent:

- NumPy `dtype=None`/omitted variants where `SParameters` casts to
  `complex128` downstream (multiport, coupled-line, circulator).
- `zip(strict=True)` variants where both sequences are equal by construction.
- Redundant CSV header tokens (`freq` is always accompanied by the `q` token).
- `_interp_log` endpoint/interior boundary variants that return the same value.
- Unreachable `# pragma: no cover` fallbacks.
- UTF-8 encoding spelling variants (`utf-8` vs `UTF-8` vs platform default).

Re-triage the survivors only if the mutation scope or these modules change.

## I/O group (2026-12-02)

The first expansion beyond the original five modules adds engineering-unit
parsing/formatting and Touchstone I/O:

- `src/filterdesk/domain/units.py`
- `src/filterdesk/io/touchstone/reader.py`
- `src/filterdesk/io/touchstone/writer.py`

It runs `test_units.py`, `test_touchstone_reader.py` and
`test_fault_injection.py`.

- 551 mutants generated.
- 500 killed.
- 51 survived.
- 0 without associated tests.
- Mutation score: **90.7 %**.

All 51 survivors were triaged as equivalent or low-risk:

- Error-message case/wrapping variants on messages already covered by tests.
- UTF-8 spelling, `encoding=None` and `zip(strict=True)` variants on
  equal-length ASCII sequences.
- `dtype=None`/omitted NumPy variants where the value is cast downstream.
- `_infer_ports` heuristic and `np.errstate` variants that return the same
  value on valid data.
- `>=`/`>` at the exact impedance-tolerance boundary.

The configured scope now contains eight modules. The next scheduled run reports
the combined score; the original five-module baseline above remains the
reference for that group.

## Weekly report-only workflow

`.github/workflows/mutation.yml` runs every Monday at 04:00 UTC and can also be
started manually. It:

- runs the configured mutation scope;
- uploads `mutants/mutmut-cicd-stats.json` as the `mutation-stats` artifact;
- writes killed/survived/no-tests/total/score to the GitHub job summary;
- does **not** enforce a score threshold yet.

## Next targets

The original five-module scope is effectively saturated: all survivors have
been triaged as equivalent mutants. The I/O group is the first expansion; the
next candidate group is the analysis helpers (`analysis/derived.py`,
`analysis/metrics.py`, `analysis/limits_eval.py`) with `test_metrics.py`,
`test_analysis.py` and the property tests.

Do not mutate GUI/Qt/plotting modules in the batch runner; their native
lifecycle is covered by the GUI-stability job.
