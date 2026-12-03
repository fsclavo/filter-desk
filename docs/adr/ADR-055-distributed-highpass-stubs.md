# ADR-055: Distributed high-pass stub synthesis (phase 1)

- **Status:** Accepted
- **Date:** 2026-12-03
- **Relates to:** ADR-018, ADR-020

## Context

The distributed synthesis path only realized low-pass stepped-impedance
filters. High-pass distributed filters need series stubs (or Kuroda
transformations/coupled lines), and the domain only supported shunt stubs.

A microstrip series stub is not directly realizable without a special
transmission-line structure (Kuroda, coplanar/slotline, or EM). A physically
validated HP layout is therefore out of scope for this phase.

## Decision

- Allow `MicrostripStubElement` to be either a series or a shunt arm.
- Add series-stub support to the ABCD and stress analyses; the SPICE `T`
  representation already supports the topology.
- Add a distributed high-pass prototype:
  - λ/8 series-open and shunt-short stubs at the cutoff frequency;
  - initial stub impedances mapped from the lumped HP L/C values;
  - bounded numerical fit of the stub Z0s against the lumped HP response;
  - explicit passband/stopband acceptance gates;
  - CLI `filterdesk distributed --response high_pass` and GUI preview.
- Mark the result **experimental**: ideal TEM, no bends/tees/dispersion/
  radiation/coupling or hardware validation. Series stubs require
  Kuroda/coplanar/slotline/EM before fabrication.

### All-shunt microstrip prototype (phase 1.5)

- Add an optional `--realization shunt` for order-3 HP designs:
  - only series lines and shunt short stubs, so the topology is
    microstrip-realizable;
  - common electrical length and all Z0s are numerically fitted to the lumped
    HP response;
  - acceptance: passband error <= 2 dB, at least 20 dB stopband attenuation at
    `0.5 f_c`, and no more than 25 dB worse than the lumped stopband.
- Expose the realization through the CLI and the distributed dialog's
  realization selector; the fit runs in a background `QThreadPool` worker so
  the UI stays responsive.
- This is a numerical fit in the Kuroda-style all-shunt topology, **not the
  symbolic Kuroda identity**. Exact Kuroda, order-5 support and EM/hardware
  validation remain future work.

## Validation

- Butterworth and Chebyshev-I HP orders 3 and 5 match the lumped HP within the
  configured passband/stopband gates.
- ABCD and scikit-rf agree on the series-stub circuit.
- SPICE export emits the series-stub `T` elements with open/short terminations.
- No EM or hardware validation is claimed.

## Consequences

- FilterDesk can synthesize and compare a distributed HP stub prototype rather
  than rejecting HP outright.
- The design is not a microstrip layout: a series-stub realization and EM
  validation remain future work.
- LP remains the stepped-impedance path; HP is a separate stub topology.
