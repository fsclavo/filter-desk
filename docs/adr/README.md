# ADR index (Phase 0)

| ADR | Title | Status |
| --- | --- | --- |
| [001](ADR-001-domain-not-skrf.md) | Domain model independent of scikit-rf | Accepted |
| [002](ADR-002-license-apache-pyside-lgpl.md) | Apache-2.0 + PySide6 LGPL | Accepted |
| [003](ADR-003-dual-analyzers-abcd-skrf.md) | ABCD + scikit-rf analyzers | Accepted |
| [004](ADR-004-native-json-project.md) | Versioned JSON native project | Accepted |
| [005](ADR-005-plotting-pyqtgraph.md) | PyQtGraph primary plotting | Accepted |
| [006](ADR-006-cutoff-ripple-conventions.md) | Cutoff / ripple conventions | Accepted |
| [007](ADR-007-deferred-distributed-elements.md) | Defer TL/transformers | Superseded by 018 for microstrip v1 |
| [008](ADR-008-dataclasses-not-pydantic.md) | dataclasses, not Pydantic | Accepted |
| [009](ADR-009-milestone-topology-series-c-hp.md) | Milestone HP topology | Accepted |
| [010](ADR-010-bp-bs-frequency-definition.md) | BP/BS \(f_0\), BW | Accepted |
| [011](ADR-011-asymmetric-z-geometric-mean.md) | Asymmetric Z via geometric mean | Accepted |
| [012](ADR-012-phase5-families.md) | Phase 5 families (Bessel/Gaussian/Legendre; 5b zeros) | Accepted |
| [013](ADR-013-phase5b-finite-zeros.md) | Phase 5b Cheby II / elliptic / K-m | Accepted |
| [014](ADR-014-p1-debt-closure.md) | P1 debt closure (skrf unequal Z, order estimate, PlotBackend) | Accepted |
| [015](ADR-015-cross-cutting-decisions.md) | Cross-cutting decisions (layers, file extension, pytest-qt) | Accepted |
| [016](ADR-016-inductor-model.md) | Real inductor model (Q(f), SRF, DC bias, winding) | Accepted |

- [ADR-017](ADR-017-exact-unequal-terminations.md) — exact unequal terminations via output transformer
- [ADR-018](ADR-018-distributed-microstrip-v1.md) — distributed microstrip elements and v1 LP synthesis
- [ADR-019](ADR-019-distributed-spice-export.md) — SPICE netlist export for distributed lines/stubs
- [ADR-020](ADR-020-distributed-lp-numerical-fit.md) — gated numerical fit for distributed LP orders 4–5
- [ADR-021](ADR-021-guanella-multiline.md) — explicit multi-line Guanella and 1:4 Ruthroff models
- [ADR-022](ADR-022-choke-common-mode-sweep.md) — choke common-mode frequency sweep
- [ADR-023](ADR-023-winding-dcr-and-option.md) — winding DCR estimate and persisted option
- [ADR-024](ADR-024-mixed-mode-tlt.md) — mixed-mode 3-port model and Guanella SPICE export
- [ADR-025](ADR-025-microstrip-dispersion.md) — Kirschning-Jansen microstrip dispersion
- [ADR-026](ADR-026-open-end-discontinuity.md) — open-end/stub fringing correction
- [ADR-027](ADR-027-multiport-core.md) — N-port core and parallel branch combination
- [ADR-028](ADR-028-diplexer-v1.md) — LPF+HPF diplexer on the N-port core
- [ADR-029](ADR-029-bpf-bpf-diplexer.md) — BPF+BPF diplexer extension
- [ADR-030](ADR-030-lc-duplexer-tx-rx.md) — LC TX/RX duplexer with isolation target
- [ADR-031](ADR-031-multiband-multiplexer.md) — multi-band BPF multiplexer/triplexer
- [ADR-032](ADR-032-system-snap-reanalysis.md) — E-series snap with system reanalysis
- [ADR-033](ADR-033-system-parasitics.md) — system finite-Q / parasitic reanalysis
- [ADR-034](ADR-034-system-project-json.md) — versioned system project `.fdsys.json`
- [ADR-035](ADR-035-component-library-v1.md) — curated component catalog v1
- [ADR-036](ADR-036-system-sensitivity.md) — deterministic system sensitivity
- [ADR-037](ADR-037-system-montecarlo.md) — system Monte-Carlo tolerance/yield
- [ADR-038](ADR-038-bom-part-assignment.md) — real-part assignment to the BOM
- [ADR-039](ADR-039-apply-assigned-parts.md) — apply assigned parts to the analysis
- [ADR-040](ADR-040-system-measurement-compare.md) — system comparison with a 2-port VNA
- [ADR-041](ADR-041-composite-nonideal-lc.md) — non-ideal series/parallel LC sub-parts
- [ADR-042](ADR-042-nanovna-direct-import.md) — direct NanoVNA serial sweep import
- [ADR-043](ADR-043-general-multiport-and-circulators.md) — general N-port connection and circulator/isolator models
- [ADR-044](ADR-044-coupled-line-bpf.md) — coupled-line bandpass electrical synthesis
- [ADR-045](ADR-045-coupled-microstrip-geometry.md) — coupled-microstrip width/gap synthesis
- [ADR-046](ADR-046-coupled-layout-sketches.md) — conceptual sketches superseded by routed ADR-049/ADR-050; sketch path retained
- [ADR-047](ADR-047-dxf-layout-export.md) — DXF geometry handoff for external EM
- [ADR-048](ADR-048-manufacturer-frequency-models.md) — manufacturer Q(f)/ESR(f) catalog models
- [ADR-049](ADR-049-routed-hairpin-drc-gerber.md) — routed hairpin/interdigital geometry, DRC and Gerber/drill handoff
- [ADR-050](ADR-050-routed-edge-coupled-drc-gerber.md) — routed edge-coupled geometry, DRC and Gerber/drill handoff
- [ADR-051](ADR-051-cavity-coupling-matrix.md) — all-pole cavity coupling-matrix electrical model and external-Q table
- [ADR-052](ADR-052-coaxial-cavity-geometry.md) — first-order coaxial cavity geometry, tuning gap and unloaded-Q estimate
- [ADR-053](ADR-053-cavity-calibration-tables.md) — coupling calibration from user-supplied EM/VNA tables
- [ADR-054](ADR-054-four-port-asymmetry-metrics.md) — 4-port asymmetry, CMRR and mode-conversion metrics
- [ADR-055](ADR-055-distributed-highpass-stubs.md) — distributed high-pass series/shunt-stub prototype
- [ADR-056](ADR-056-gui-dependency-boundary.md) — GUI as the desktop composition root; headless services/engine boundaries
- [ADR-057](ADR-057-system-design-dispatch.md) — centralised `SystemDesign` dispatch for all system services and GUI
- [ADR-058](ADR-058-headless-analysis-pipeline.md) — shared headless analysis pipeline and CLI parity
