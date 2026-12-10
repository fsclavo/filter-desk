# ADR-056: GUI dependency boundary

- **Status:** Accepted
- **Date:** 2026-12-09
- **Relates to:** ADR-015, `docs/DEVELOPMENT_BLUEPRINT.md` §12

## Context

The blueprint declared that `gui` could depend only on `services` and
`plotting`. The desktop implementation does not follow that rule: `MainWindow`
and the dialogs compose `analysis`, `io`, `synthesis`, `montecarlo` and
`optimization` directly. The rule was neither true nor enforced, so it could
not guide new code.

The core boundaries remain sound: `domain`, `analysis` and `synthesis` do not
import Qt, and only the scikit-rf adapter imports scikit-rf. The discrepancy is
at the presentation/application boundary, not in the numerical core.

## Decision

- `gui` is the **desktop composition root**. It may import `services`,
  `plotting`, `analysis`, `synthesis`, `io`, `montecarlo`, `optimization`,
  `components_std` and `domain`.
- `gui` must not import `cli`.
- `services` must not import `gui` or `cli`.
- Core/engine packages must not import `gui`, `services` or `cli`, as already
  enforced by import-linter.
- `io` may use small service helpers (for example build-guide notes) but must
  not import `gui` or `cli`.
- No facade or full use-case layer is introduced now. The application is a
  single desktop deployable; a web/API frontend would be the trigger to revisit
  this boundary.

## Consequences

- The documented dependency graph matches the code and can be enforced.
- New GUI features may compose engine APIs directly without pretending to go
  through an application facade that does not exist.
- The headless application layer remains reusable and testable.
- If a web/API client is added, extraction of application use cases becomes a
  separate, explicit decision rather than an implicit architectural promise.
