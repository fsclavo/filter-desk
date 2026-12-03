# ADR-054: 4-port asymmetry and mode-conversion metrics

- **Status:** Accepted
- **Date:** 2026-12-03
- **Relates to:** ADR-043, ADR-024

## Context

The existing `.s4p` transform exposes the full mixed-mode blocks
`Sdd`/`Sdc`/`Scd`/`Scc`, but users still have to interpret them manually.
A physical asymmetric 4-port/EM device model is not available, and claiming one
would be misleading.

The useful first step is a data-driven diagnostic: quantify balance, common-mode
rejection and mode conversion from the imported 4-port data.

## Decision

- Add 4-port asymmetry metrics from the single-ended S data:
  - differential insertion/return loss;
  - common-mode insertion loss;
  - CMRR (differential gain vs. common-mode conversion);
  - differential-to-common and common-to-differential conversion;
  - output amplitude and phase imbalance for a differential input;
  - output phase difference relative to the ideal 180°.
- Report worst-case values and frequencies.
- Include the metrics in `filterdesk mixed-mode` text/JSON and in the GUI as an
  **Asymmetry** tab plus a summary line.
- Include the metrics in the GUI mixed-mode JSON export.
- This is a diagnostic of imported data, not a physical asymmetric/EM model.

## Validation

- Ideal differential/common thru data gives zero amplitude/phase imbalance and
  the expected differential/common transmission.
- A synthetic asymmetric case with 0.9/0.8 output magnitudes and 175° phase
  difference gives the expected 1.02 dB amplitude and 5° phase imbalance.
- The existing mixed-mode transform tests cover the basis change.

## Consequences

- Users can screen baluns/4-port devices for balance, CMRR and mode conversion.
- The metrics do not replace a physical asymmetric model, EM simulation or VNA
  reference-plane calibration.
- A physical asymmetric 4-port/EM model remains future work.
