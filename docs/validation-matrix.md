# Validation matrix

This document records the evidence behind the **Model confidence** statuses. It
is not a claim that every model is validated on hardware.

## Automated cases

`tests/unit/test_validation_matrix.py` covers these synthesis paths:

| Case | Family / response | Order | Terminations |
| --- | --- | ---: | --- |
| `butter_lp_asymmetric` | Butterworth LP | 3 | 50 → 75 Ω |
| `butter_hp` | Butterworth HP | 4 | 50 → 50 Ω |
| `cheby1_lp_even` | Chebyshev I LP | 4 | 50 → 50 Ω |
| `cheby1_bp` | Chebyshev I BP | 4 | 50 → 50 Ω |
| `cheby1_bs` | Chebyshev I BS | 4 | 50 → 50 Ω |
| `cheby2_lp` | Chebyshev II LP | 5 | 50 → 50 Ω |
| `elliptic_lp` | Elliptic LP | 5 | 50 → 50 Ω |
| `bessel_lp` | Bessel LP | 5 | 50 → 50 Ω |
| `gaussian_lp` | Gaussian LP | 5 | 50 → 50 Ω |
| `legendre_lp` | Legendre LP | 5 | 50 → 50 Ω |

Checks per case:

- ABCD and scikit-rf run on the same 161-point logarithmic sweep.
- `S11` and `S21` agree with `rtol=1e-8`, `atol=1e-8`.
- All results are finite.
- Passivity: `|S11|² + |S21|² <= 1 + 1e-6`.
- Asymmetric ports produce an output transformer.

## Distributed microstrip v1

`tests/unit/test_distributed.py` covers:

- matched quarter-wave line ABCD against the analytic response;
- open/short stub input impedance at 45°;
- ABCD vs scikit-rf for a synthesized distributed circuit (`rtol=1e-7`);
- project v2 round-trip and BOM geometry columns;
- Butterworth order 3 vs the lumped response: passband `|ΔS21| <= 1 dB` and
  stopband no more than 6 dB worse at `2 f_c`;
- CLI JSON/Touchstone/BOM export.

The synthesis is limited to low-pass Butterworth/Chebyshev-I, order ≤ 5.
Orders 1–3 use the analytical stepped-impedance formulas; orders 4–5 use a
bounded numerical fit and are accepted only with passband error ≤ 1.5 dB and
stopband penalty ≤ 6 dB at `2 f_c`. It is marked **experimental**; ideal TEM, no
dispersion/discontinuities/radiation, and no hardware validation yet.

## Distributed high-pass stubs

`tests/unit/test_distributed_highpass.py` covers:

- λ/8 series-open / shunt-short stub synthesis for Butterworth and
  Chebyshev-I HP orders 3–5;
- passband/stopband gates against the lumped HP response;
- ABCD vs scikit-rf agreement on the series-stub circuit;
- SPICE `T`-element export with open/short terminations;
- CLI JSON/Touchstone and invalid-request handling;
- an order-3 all-shunt microstrip realization (`--realization shunt`) with
  only series lines and shunt short stubs, passband error <= 2 dB, >= 20 dB
  stopband attenuation at `0.5 f_c`, and a <= 25 dB stopband penalty;
- an order-5 **optimum-distributed** all-shunt realization (five shunt short
  stubs, four lines of `2 theta_c`, exact Hong & Lancaster 0.1 dB table):
  passband error <= 2 dB against the lumped order-5 HP, >= 20 dB at
  `0.5 f_c`, passband ripple <= 1 dB and return loss >= 10 dB with microstrip
  loss included;
- the dialog realization selector, order-3/order-5 background worker paths and
  the order-5 unsupported-ripple error (`test_distributed_gui.py`).

The series-stub HP design is an **ideal TEM stub prototype**. The order-3
all-shunt variant is a numerical fit in the Kuroda-style topology. The order-5
variant is an exact commensurate-line **optimum-distributed** synthesis, not a
numerical fit. A symbolic Kuroda transform for a series capacitor requires an
ideal transformer and is not used for the all-shunt microstrip path; EM and
hardware validation remain future work (ADR-055).

## 4-port asymmetry metrics

`tests/unit/test_four_port.py` and `test_four_port_gui.py` cover:

- ideal differential/common thru: zero amplitude/phase imbalance, 300 dB CMRR
  floor;
- synthetic asymmetric outputs: 1.02 dB amplitude and 5° phase imbalance;
- differential IL/RL, common-mode IL, CMRR and mode-conversion arrays;
- CLI JSON metrics and GUI Asymmetry tab.

These are data diagnostics, not a physical asymmetric/EM model (ADR-054).

## Balun / TLT

`tests/unit/test_balun.py` covers:

- integer 1:N² Guanella line counts and zero-length reduction to the ideal
  transformer;
- the explicit parallel-input/series-output ABCD against the line formula;
- 1:4 Ruthroff zero-length reduction and bootstrap reciprocity;
- ABCD/scikit-rf agreement and ladder/project round-trips;
- choke common-mode impedance/attenuation and a five-point frequency sweep;
- exact open/short/resonant arm edge cases without NaN or divide warnings;
- winding option/DCR persistence and BOM propagation;
- non-1:4 limitations;
- mixed-mode 3-port blocks, Guanella and Ruthroff 1:4 SPICE exports against ngspice.

Guanella multi-line is still experimental; the mixed-mode model is
block-diagonal, and Ruthroff/common-mode are not full asymmetric 4-port/EM
models. Ruthroff SPICE covers the 1:4 step-up bootstrap orientation only.

## Independent numerical oracle

`tests/unit/test_numerical_oracle.py` compares LP, HP, BP and BS ABCD responses
against SciPy analog prototypes (`butter`, `cheby1`, `cheby2`, `ellip`) for
orders 3 and 5. The maximum magnitude error is below **1e-4 dB** (the BS notch
is compared above -100 dB because the ideal zero is numerically singular). This
is independent of the project's g-value synthesis and backend.

## Cavity coupling matrix

`tests/unit/test_cavity.py` covers:

- Butterworth/Chebyshev-I coupling coefficients and external Q against the
  low-pass prototype formulas;
- complex S11/S12/S21/S22 against the existing ideal lumped BPF for orders
  1–6, including even-order Chebyshev with its output transformer
  (maximum error below `2e-14`);
- passivity, reciprocity and the finite-Qu single-resonator insertion-loss
  check;
- CLI JSON/text and `.s2p` round-trip;
- GUI dialog design/plot/export smoke test (`test_cavity_gui.py`).

The model is electrical only: physical cavity dimensions, tuning, EM coupling
and VNA/EM validation remain future work (ADR-051).

## Coaxial cavity geometry

`tests/unit/test_cavity_physical.py` covers:

- quarter- and half-wave inner-conductor length formulas;
- length ↔ tuning-gap round-trip through the shared capacitance model;
- conductor/dielectric Q and the estimated insertion loss;
- inner-diameter/Z0 warnings and invalid geometry;
- `--physical` CLI JSON/text and `--physical-output`.

`tests/unit/test_cavity_physical_gui.py` covers the physical-dimensions dialog,
the estimated-Qu apply action and JSON export.

This is a first-order TEM estimate. Coupling iris/loop dimensions, connectors,
surface roughness, radiation and thermal effects are not modeled, and no
EM/VNA validation is claimed (ADR-052).

## Cavity coupling calibration

`tests/unit/test_cavity_calibration.py` covers:

- CSV comments/header handling and duplicate-dimension median;
- strictly increasing and decreasing curve inversion;
- in-range interpolation and flagged extrapolation;
- missing curves and invalid/non-monotonic tables;
- `cavity-calibrate` JSON/text/error paths;
- calibration GUI load/plot/export and invalid-CSV handling
  (`test_cavity_calibration_gui.py`).

The calibration data is user-supplied; no real EM/VNA curve or hardware
validation is included (ADR-053).

## Diagram QA

`tests/unit/test_visual_qa.py` checks:

- schematic group IDs, scene bounds, pairwise non-overlap, labels and a
  non-blank rendered image;
- magnitude SVG axis/legend content and polyline count;
- Smith SVG title, S11/S22 labels, axes and path count.

`tests/unit/test_visual_regression.py` also compares a fixed Smith PNG export
against `tests/golden/visual/smith_basic.png` with a tolerant pixel diff. This
is a Linux offscreen baseline; Windows uses packaged smoke/self-test.

## Power stress

`tests/unit/test_stress.py` validates the nodal stress solve:

- series-resistor reference against the analytic source/load solution;
- 40 m BPF at center: 100 W gives ~100 Vpk and ~2 A peak, including near-short
  series resonators and near-open shunt tanks;
- finite-Q circuits, distributed line/stub circuits and a boundary T1;
- CLI/GUI wiring and error cases.

`TX Power` is the source **available** power. The analysis is linear and
frequency-domain; it does not model thermal drift or nonlinear saturation.

## SPICE validation

- **Independent MNA test:** parses the exported SPICE E/F transformer netlist and
  compares S21 with ABCD within `1e-8`.
- **CI with ngspice:** the `spice-validation` job installs ngspice and runs the
  MNA/export tests, including a distributed quarter-wave line exported as a
  lossless `T` element.
- **Qucs-S external validation:** Qucs-S 26.2.0 (AppImage) converts the
  series- and shunt-first LP/HP/BP/BS, elliptic and 50→75 Ω schematics to
  netlists, and QucsatorRF reproduces S21 within **4e-8 dB** of the ABCD
  analysis (161 points, 1 MHz–1 GHz). The `Tr` transformer uses `T = Np/Ns`,
  matching `Circuit.output_transformer_ratio`; this was confirmed in the Qucs
  source and by the asymmetric simulation. `tests/unit/test_qucs_external.py` repeats the
  check when `QUCS_S`/`QUCSATOR` point at the tools.
- **LTspice:** the portable `.net` path is covered by the MNA/ngspice tests.
  Opening the graphical `.asc` remains a manual check and is deferred to P2
  (LTspice is not installed in the build environment).

## Golden cases

Existing golden fixtures cover component values, response checkpoints and BOM
rows for equal and unequal terminations, even-order Chebyshev-I and transformer
outputs. Tolerances are recorded in each `expected_*.json`.

## Installed packages

Release builds run the version and headless `synthesize` smoke tests in CI.
The `package-acceptance-*` jobs now run the packaged `--self-test` (GUI
construction, synthesis, Touchstone round-trip, BOM and project round-trip) for
the Linux bundle/AppImage and the installed Windows app. A final visual check of
the installer shortcut and main window on a physical Windows desktop remains a
manual release step.

## VNA holdout

Real VNA captures are kept as holdout data, not used to fit the algorithm. The
protocol must record calibration, reference plane, cables/connectors,
terminations and fixture metadata. Magnitude-only data may not uniquely identify
all components; phase/delay and calibration remain part of the fit.

## Gaps

- High-flux ferrite loss and temperature rise need vendor/measurement data.
- Distributed synthesis is limited to low-order LP and has no hardware
  validation; stubs are manual elements, not a synthesized topology.
- Guanella/Ruthroff TLT models remain behavioral.
- LTspice `.asc` external opening is deferred to P2; the portable `.net` path
  is validated. Qucs-S is covered by the optional external test.
