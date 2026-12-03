# ADR-052: First-order coaxial cavity geometry and unloaded-Q estimate

- **Status:** Accepted
- **Date:** 2026-12-02
- **Relates to:** ADR-051

## Context

Phase 1 delivered the electrical cavity coupling matrix: coupling coefficients,
external Q, finite-Qu response and the GUI/CLI design workflow. A mechanical
worksheet still needs conductor dimensions, resonator length, a tuning gap and
an unloaded-Q estimate.

A full cavity model also needs coupling iris/loop dimensions, EM simulation and
VNA validation. Those pieces are not available in FilterDesk, and inventing
them would produce a cosmetic model.

## Decision

- Add a first-order TEM coaxial cavity geometry model:
  - quarter-wave (shorted, capacitively tuned top) or half-wave (ideal);
  - outer conductor inner diameter and optional inner conductor diameter, or
    derive the inner diameter from a target characteristic impedance;
  - inner-conductor length from the quarter/half-wave condition;
  - optional capacitive tuning gap (parallel-plate estimate) or custom length;
  - conductor Q from the coaxial surface resistance/attenuation and dielectric
    Q from the loss tangent;
  - estimated insertion loss by re-evaluating the coupling matrix with the
    estimated unloaded Q.
- Report the coupling **targets** (`k`, coupling bandwidth, `Qe`) but do not
  synthesize iris/loop dimensions.
- Expose the model through `filterdesk cavity --physical` (JSON/text and
  `--physical-output`) and the cavity dialog's **Physical dimensions…** view.
- Mark the physical model `estimated`, with explicit warnings about the missing
  EM/VNA and coupling-hardware work.

## Validation

- Quarter/half-wave lengths are checked against the closed-form TEM values.
- Gap/length round-trips use the same tuning-capacitance model and agree.
- The conductor-Q formula reduces to the standard coaxial
  `Q = β/(2α)` expression; the dielectric Q is `1/tanδ`.
- The single-resonator finite-Q insertion loss is cross-checked elsewhere by
  the electrical cavity model.
- No EM or VNA validation is claimed.

## Consequences

- Users get a first-pass mechanical worksheet and a realistic Qu/insertion-loss
  estimate before committing to an EM model or hardware.
- Coupling iris/loop dimensions and hardware validation remain phase 2B; the
  tool deliberately does not invent them.
- Surface roughness, connectors, radiation, thermal drift and manufacturing
  tolerances are not modeled.
