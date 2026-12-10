# ADR-057: Centralised SystemDesign dispatch

- **Status:** Accepted
- **Date:** 2026-12-09
- **Relates to:** ADR-028, ADR-030, ADR-031

## Context

`SystemDesign` is a union of four dataclasses (`DiplexerDesign`,
`BandDiplexerDesign`, `DuplexerDesign`, `MultiplexerDesign`). Rebuild, snap,
parasitics, Monte-Carlo, sensitivity, comparison, reports, BOM assignment and
the GUI each repeated `isinstance` dispatch. Adding a topology meant touching
nine or ten modules and risking a missed branch.

## Decision

- Add `filterdesk.services.system_ops` as the single dispatch point.
- Expose type-neutral operations: `kind`, `branches`, `specs`,
  `branch_analyses`, `port_labels`, `with_branches`, `metrics_snapshot`,
  `default_isolation_target`, `isolation_curve`,
  `rebuild_system_design` and `rebuild_system_with_circuit`.
- Keep the concrete dataclasses and project formats unchanged.
- Keep `services/system_rebuild.py` as a compatibility façade re-exporting
  `SystemDesign`, `rebuild_system_design` and `rebuild_system_with_circuit`.
- Do not introduce a class hierarchy or a `Protocol` that would require the
  dataclasses to implement methods.

## Consequences

- Consumers use branches/specs/metrics helpers instead of concrete-type checks.
- A new topology requires its dataclass plus registrations in `system_ops` and
  its report/UI presentation, not edits across every service.
- Branch labels and order remain the stable contract for BOM/report rows.
- `system_ops` is application-layer code; it may depend on analysis and the
  concrete system modules, while those modules do not depend on it.
