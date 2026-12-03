# ADR-053: Cavity coupling calibration from EM/VNA tables

- **Status:** Accepted
- **Date:** 2026-12-02
- **Relates to:** ADR-051, ADR-052

## Context

The cavity electrical model gives the required inter-resonator `k` and external
`Qe`; the physical worksheet gives a first-order coaxial geometry. The missing
step is the coupling hardware: iris/loop dimensions depend on the actual
structure and must come from EM simulation or measurement.

FilterDesk cannot provide a validated iris/loop model yet. Inventing one would
be a cosmetic model. A calibration-table workflow, however, can use the user's
own EM/VNA data without pretending to be an EM solver.

## Decision

- Add a monotonic calibration-table format:
  - CSV columns `dimension_mm,quantity,value`;
  - `quantity` is `k`, `qe_in` or `qe_out`;
  - duplicate dimensions are reduced by the median;
  - each curve must be strictly monotonic in value.
- Invert the table for targets from `filterdesk cavity --json` or the physical
  geometry output:
  - linear interpolation inside the measured range;
  - linear extrapolation outside it, explicitly flagged as extrapolated;
  - missing curves are reported rather than guessed.
- Expose the workflow as `filterdesk cavity-calibrate` (text/JSON) and as
  **Coupling calibration…** in the cavity dialog (CSV load, target/dimension
  table, curve plot and JSON export).
- Do not include real EM/VNA calibration data in the repository; the tool is
  only as good as the user-supplied curve.

## Validation

- Synthetic increasing and decreasing curves round-trip through interpolation
  and inversion.
- Duplicate-dimension median, comment/header handling, monotonicity checks,
  missing curves and extrapolation are covered by tests.
- No real EM/VNA data or hardware validation is claimed.

## Consequences

- Users can turn their own EM/VNA sweeps into the dimensions required for a
  target cavity design, with extrapolation clearly visible.
- The workflow does not close the phase-2B validation gap; real hardware/EM
  data and a tuning protocol are still required.
- The GUI loads the CSV and plots `dimension` vs `k`/`Qe`; it does not
  validate the supplied data.
