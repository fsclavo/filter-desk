# ADR-058: Headless analysis pipeline

- **Status:** Accepted
- **Date:** 2026-12-10
- **Relates to:** ADR-008, ADR-015

## Context

The CLI `analyze` command reimplemented the synthesis → non-ideal → sweep →
analysis → stress/harmonics/compliance sequence. The GUI had its own stateful
path through `DesignSession` and QUndo commands. Both called the same engine
functions, but their option mapping and defaults could drift independently.

## Decision

- Add `filterdesk.services.analysis_pipeline` with:
  - `AnalysisOptions` (frontend-neutral request);
  - `AnalysisBundle` (synthesis, sweep, analysis, stress, harmonics,
    compliance and applied non-ideal options);
  - `prepare_synthesis`, `build_sweep`, `analyze_prepared` and
    `run_analysis_pipeline`.
- The CLI maps argparse options through `analysis_options_from_args` and calls
  `run_analysis_pipeline`; its JSON/text formatting and file exports remain in
  the CLI layer.
- The GUI analysis worker uses `analyze_prepared`; GUI synthesis remains
  undo-command-driven through `DesignSession`.
- The pipeline does not import Qt or argparse, does not require a
  `DesignSession` instance and never mutates GUI state. The CLI is not forced
  through mutable GUI state.
- Add a CLI JSON ↔ pipeline parity test comparing spec, samples, derived
  metrics, non-ideal options, stress, harmonics and compliance.

## Consequences

- The analysis sequence and its defaults have one implementation.
- A future web/API frontend can call the pipeline directly.
- Exports and presentation remain frontend-specific; only the analytical
  orchestration is shared.
