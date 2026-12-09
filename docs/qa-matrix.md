# QA matrix

This is the practical QA view: what is tested, how, and what is still a known
limit. It complements the model-confidence registry and the validation matrix.

## Numerical QA

| Area | Evidence | Status / limit |
| --- | --- | --- |
| LP/HP synthesis (Butterworth, Chebyshev I/II, elliptic) | Independent SciPy analog-prototype oracle in `test_numerical_oracle.py`, LP and HP, orders 3/5 | Strong magnitude oracle |
| BP/BS synthesis | Same file: direct SciPy band-pass/band-stop oracle, orders 3/5; BS ignores the numerically singular >100 dB notch | Strong magnitude oracle |
| Synthesis component values | Golden fixtures (`test_golden_synthesis.py`, `test_golden_transformers.py`) | Several representative cases, not every order/family |
| Cavity coupling matrix | `test_cavity.py`: `k`/`Qe` formulas, complex S-params vs lumped BPF (orders 1–6), finite-Qu insertion loss; `test_cavity_gui.py` dialog/plot/export | Electrical model cross-checked |
| Coaxial cavity geometry | `test_cavity_physical.py` and `test_cavity_physical_gui.py`: TEM lengths, gap/length round-trip, conductor/dielectric Q, estimated IL | Estimated; coupling iris/loops and EM/VNA validation remain open |
| Cavity calibration | `test_cavity_calibration.py`: CSV parsing, monotonic inversion, extrapolation warnings, CLI; `test_cavity_calibration_gui.py`: load/plot/export | Quality depends on user EM/VNA data; no real curve included |
| ABCD vs scikit-rf | `test_validation_matrix.py`, `test_distributed.py`, `test_balun.py` | `rtol=1e-8` for lumped; distributed has its own tolerances |
| SPICE/MNA | Independent MNA parser, ngspice CI, transformer and distributed line tests | LTspice `.asc` opening is deferred (P2); `.net` is MNA/ngspice validated; Qucs-S is validated headlessly |
| Stress | Analytic series-resistor, BPF 100 W, finite-Q, T1, distributed, edge cases | Linear frequency-domain model; no thermal/nonlinear stress |
| Balun/TLT | Guanella multi-line, Ruthroff 1:4, mixed-mode 3-port, choke CM sweep, DCR/option persistence, Guanella + Ruthroff 1:4 SPICE/ngspice | Block-diagonal mixed-mode; no asymmetric 4-port/EM |
| 4-port asymmetry | `test_four_port.py`: imbalance, CMRR, mode conversion, differential IL/RL; `test_four_port_gui.py`: Asymmetry tab | Data diagnostic; no physical asymmetric model |
| Microstrip/stub/calculators | Unit tests and boundary cases | First-order models; no field solver |
| Distributed LP/HP | LP analytic order 1–3 + gated order 4–5; HP λ/8 series/shunt-stub fit; order-3 all-shunt numerical fit; order-5 exact optimum-distributed table; GUI background workers; ABCD/skrf/SPICE | HP series stubs are ideal TEM; exact Kuroda for HP requires an ideal transformer; step discontinuities and hardware remain |
| Monte Carlo/optimization | Unit/property tests | Model-limited by the underlying circuit |

## Test-strategy QA

| Strategy | Evidence | Status / limit |
| --- | --- | --- |
| Property-based | `test_properties.py` (core invariants), `test_properties_io.py` (Touchstone round-trip, port renumbering, ABCD reciprocity, sweep grids, project round-trip) | 12 Hypothesis properties; no GUI/thread properties |
| Mutation | `mutmut` 12-module scope; full run **2413/2567 killed (94.0 %)** (I/O 90.7 %, analysis 87.4 %) | Report-only; survivors triaged as equivalent |
| Fault injection | `test_fault_injection.py` (filesystem, Touchstone/project parsing, NanoVNA serial) plus existing worker/cancellation tests | Targeted boundaries; GUI-close-during-work stays in the GUI-stability job |

## Diagram / export QA

| Artifact | Evidence | Status / limit |
| --- | --- | --- |
| Schematic symbols | `test_visual_qa.py`: group IDs, scene bounds, pairwise non-overlap, labels, rendered non-background pixels | Semantic geometry QA; no pixel-golden screenshot |
| Distributed schematic | `test_distributed_gui.py` group IDs; included in the same scene geometry checks when present | Basic symbol/label coverage |
| Magnitude/phase/impedance plots | `test_visual_qa.py`: SVG contains axes, legend and >30 polylines; data/legend tests in `test_gui_smoke.py` | No clipping/overlap visual regression across platforms |
| Smith chart export | `test_smith_export.py`, `test_visual_qa.py` and `test_visual_regression.py` (PNG baseline + tolerant pixel diff) | Image-level baseline on Linux |
| Plot SVG export | `test_svg_export_patch.py` and `test_visual_qa.py` | Format/structure only |
| Schematic export / Qucs | String/structure tests; optional Qucs-S + QucsatorRF S21 check (`test_qucs_external.py`) | External check requires `QUCS_S`/`QUCSATOR`; no visual screenshot baseline |
| BOM/Markdown/HTML | `test_build_sheet.py` content/structure; `test_practicality.py` adds board/via/trace notes | No browser print layout snapshot; practicality is a rough estimate, not a layout/DRC |
| Packaged GUI | `--self-test` and package-acceptance jobs | Headless startup; physical Windows visual check remains manual |

The visual-render checks use a Linux offscreen baseline. They are skipped on
Windows because Qt image/font rasterization differs; Windows coverage uses the
packaged `--self-test` and package-acceptance jobs instead.

## Known QA gaps

- Image-level regression currently covers the Smith chart only; schematic/plot
  checks remain semantic/geometry-based.
- The Smith image comparison is a tolerant pixel diff, not full SSIM.
- No hardware VNA validation for baluns, distributed filters or thermal estimates.
- LTspice `.asc` external opening is deferred (P2); Qucs-S has an optional
  headless netlist/simulation check.
- Physical asymmetric 4-port/EM modeling and microstrip series-stub realization are out of scope.

## Commands

```bash
.venv/bin/ruff check src tests packaging
.venv/bin/ruff format --check src tests packaging
.venv/bin/mypy src
.venv/bin/lint-imports
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q
```

Focused QA:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m pytest -q \
  tests/unit/test_numerical_oracle.py \
  tests/unit/test_visual_qa.py \
  tests/unit/test_validation_matrix.py \
  tests/unit/test_spice_mna.py
```
