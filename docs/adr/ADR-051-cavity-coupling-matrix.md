# ADR-051: Cavity-filter coupling-matrix electrical model

- **Status:** Accepted
- **Date:** 2026-12-02
- **Relates to:** ADR-010, ADR-044, ADR-050

## Context

Cavity filters and duplexers are common in VHF/UHF repeater and amateur
installations. The existing lumped BPF synthesis gives L/C values, not the
inter-resonator coupling coefficients and external Q that a cavity designer
needs. A physical cavity model requires dimensions, tuning screws, EM coupling
and VNA/EM validation; those pieces are not available in FilterDesk yet.

Shipping invented cavity dimensions would be a cosmetic model. The electrical
coupling matrix, however, is a standard and verifiable design layer that can be
added without pretending to be a field solver.

## Decision

- Add an all-pole synchronous bandpass cavity model:
  - Butterworth and Chebyshev-I, order 1–12, equal 50 Ω ports by default;
  - low-pass prototype `g` values → normalized coupling matrix
    `m(i,i+1) = 1/sqrt(g_i*g_i+1)`;
  - physical coupling coefficients `k = FBW*m` and external Q
    `Qe_in = g0*g1/FBW`, `Qe_out = gN*gN+1/FBW`;
  - S-parameters from the normalized matrix
    `A = jΩI − jm + diag(1/qe_in, 0, …, 1/qe_out)`, with
    `Ω = (f/f0 − f0/f)/FBW` and scaled `qe = g0*g1`, `gN*gN+1`;
  - optional uniform unloaded Q through the real diagonal term
    `1/(Qu*FBW)`, giving an estimated insertion loss;
  - a port-2 reference phase so the complex S-parameters follow the same
    convention as the lumped ladder analysis.
- Expose the design through `filterdesk cavity` (text/JSON) and
  **Design → Cavity filter…** (coupling table, response plot and `.s2p`
  export).
- Mark the model `cross-checked` and document the boundary: **electrical
  coupling matrix only**. The first-order coaxial geometry/Q worksheet is
  ADR-052; coupling irises/loops, EM coupling, thermal drift and hardware
  validation remain out of scope.

## Validation

- The complex S11/S12/S21/S22 of the coupling matrix match the existing ideal
  lumped BPF analysis to below `2e-14` for Butterworth and Chebyshev-I orders
  1–6, including even-order Chebyshev with its ideal output transformer.
- The finite-Qu single-resonator insertion loss matches the analytic
  `−20 log10(1/(1 + 1/(2 Qu FBW)))` value.
- Passivity (`|S11|²+|S21|² <= 1`) and reciprocity (`S12 = S21`) are checked.

## Consequences

- Users can size coupling coefficients and external Q for a cavity BPF, compare
  the ideal response with a VNA/EM simulation and export a `.s2p` reference.
- The design is not fabrication-ready: ADR-052 adds a first-order coaxial
  geometry/Q worksheet, but coupling irises/loops, connectors, roughness,
  thermal behaviour and EM/VNA validation remain future work.
- Elliptic/finite-zero cavity responses, cross-couplings and asymmetric
  topologies are out of scope.
- Wide fractional bandwidths (>10 %) are flagged because the narrowband
  coupling-matrix mapping loses accuracy.
