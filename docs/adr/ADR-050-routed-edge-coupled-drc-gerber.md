# ADR-050: Routed edge-coupled geometry, DRC and Gerber handoff

- **Status:** Accepted
- **Date:** 2026-12-01
- **Relates to:** ADR-044, ADR-045, ADR-046, ADR-047, ADR-049

## Context

The parallel-coupled half-wave-resonator electrical synthesis produces
`sections` coupled-line sections (one more than the filter order). Hairpin and
interdigital already have routed geometry, DRC and Gerber/drill export, but
edge-coupled was still drawn as disconnected per-section sketches.

A routed edge-coupled layout needs a physical topology that places the coupled
sections in a continuous manufacturing drawing without inventing electrical
behavior.

## Decision

- Use the classic staggered parallel-coupled-line topology:
  - `sections + 1` parallel half-wave lines (input + resonators + output);
  - consecutive lines overlap by one quarter-wave section;
  - the first line carries the input at its free left end and the last line
    carries the output at its free right end;
  - intermediate lines are open-ended resonators.
- Use the average synthesized trace width for all lines and the per-section
  synthesized gap between consecutive lines. This preserves the coupling gaps
  where the layout can represent them; the width average is explicit.
- Mark the mode **Edge-coupled (routed)** in the GUI; expose
  `--layout edge` in the CLI.
- Reuse the existing DRC rules and RS-274X/Excellon export. Edge-coupled has no
  vias, so its drill file contains no via holes.
- Keep the SVG/DXF sketch path for documentation and external CAD handoff.
- State that the layout is not EM-validated, has open-end and bend
  discontinuities, no finite copper thickness and no coupled-line dispersion.

## Consequences

- Edge-coupled is now a manufacturable starting geometry instead of a
  disconnected sketch.
- Users can export copper/outline Gerbers and a drill file for all three routed
  coupled-line modes.
- The electrical design still requires a field solver or VNA; the uniform-width
  approximation and open-end effects are not compensated.
- Hairpin and interdigital behavior is unchanged.
