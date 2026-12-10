# FilterDesk — Master Backlog

**Purpose:** single actionable list of outstanding work, current status and
decisions. It is the first document to update when a feature, menu path, test
count or release changes.  
**Status:** living document.  
**Last verified:** 2026-12-10 · **App version:** 0.90.3 · **Released:**
[v0.90.3](https://github.com/fsclavo/filter-desk/releases/tag/v0.90.3) ·
**Previous:**
[v0.90.2](https://github.com/fsclavo/filter-desk/releases/tag/v0.90.2) ·
**Next:** TBD (backlog-driven).

**Verification:** local suite **1605 passed**, 5 skipped (ngspice/Qucs-S
unavailable). CI matrix: Linux/Windows 3.12 + Linux 3.13.
**Last hardening batch:** ARCH-01…10 released in v0.90.3 on 2026-12-10.
Main CI: https://github.com/fsclavo/filter-desk/actions/workflows/test.yml
Release workflow: https://github.com/fsclavo/filter-desk/actions/runs/48567755422

Legend: **P0** blocks release/correctness · **P1** completes a shipped feature ·
**P2** future/optional. Effort: **S** ≤ ½ day · **M** 1–3 days · **L** > 3 days.

---

## 1. Current GUI map

- **Design** — filter-only workflow: Synthesize + Analyze, Band filter wizard,
  **Guided build**, Snap to E-series, Apply parasitics/Q, Monte-Carlo, Scale response,
  Optimize to limits,
  Component sensitivity, Parameter sweep, Check spec compliance, Tune to VNA,
  **Distributed microstrip realization (LP/HP)**, **Coupled-line BPF**,
  **Cavity filter**, Component submenu.
- **Tools** — independent calculators: Matching network, Attenuator pad, Coil
  calculator, **Transformer / balun / unun**, Microstrip line, **Circulator /
  isolator**, **4-port mixed-mode + asymmetry**.
- **File** — project/Touchstone/NanoVNA import and exports: BOM, SPICE,
  LTspice, Qucs, CSV and Smith chart; **Open example** and **Recent projects**
  for the last ten files.
- **Help** — Guided tutorials/build guides (F1), model confidence inventory and user manual.
- The transformer/balun/unun designer has only **Design** and **Model** tabs;
  winding diagrams were removed.

---

## 2. Completed after v0.11.0

- [x] Flags table: stretched/wrapped column, full tooltip and visible legend for
      `LF`, `SAT`, `FIT`, `HF`, `THERMAL`.
- [x] Removed the Winding diagram tab/SVG/build-sheet sidecar; only Design and
      Model remain.
- [x] Contextual filter **Model status** strip (synthesis, analysis, components,
      T1/BAL1).
- [x] Central confidence registry, Help → Model confidence, confidence badges in
      transformer/microstrip/VNA dialogs.
- [x] Build-sheet **Assumptions** section.
- [x] Cross-backend validation matrix (10 synthesis paths), ngspice CI job and
      `docs/validation-matrix.md`.
- [x] VNA measurement metadata sidecar, CLI holdout evaluation, fit-quality notes
      and `docs/vna-measurement-protocol.md`. Real captures remain P1 hardware
      validation.
- [x] Manual **Update spec from circuit** action: derives cutoff/center/bandwidth
      from the response while preserving family/order/topology; circuit untouched,
      undoable, with explicit preview.
- [x] Unified band filter wizard: Quick LP/HP/BP/BS presets plus a Guided
      requirements → candidate-order table workflow for every amateur and AM/FM
      broadcast preset; optional E24 snap; equal-port BPF/BSF use odd orders.
- [x] VHF/UHF presets: 2 m (144–148 MHz), 1.25 m (222–225 MHz, Region 2) and
      70 cm (420–450 MHz) added to the wizard and CLI.
- [x] Plot-state hardening: full preset-matrix regression verifies current
      harmonics, hidden cursors and data range at auto-fit time.
- [x] 4-port S-parameter foundation: `.s4p` mixed-mode transform with
      differential, common and cross-mode blocks (`filterdesk mixed-mode`).
- [x] 4-port GUI: **Tools → 4-port mixed-mode…** imports `.s4p`, shows the
      mixed-mode table and handles large files with a sampled view.
- [x] 4-port GUI plot: Sdd21/Sdc21/Scd21/Scc21 versus frequency.
- [x] 4-port export: full mixed-mode CSV and JSON from the GUI.
- [x] Contextual help: tooltips/status tips for Specification fields, plot
      tabs and main menu actions.
- [x] Debian build hygiene: `.deb` under `dist/` and automatic staging cleanup.
- [x] Coaxial stub notch: λ/4 open / λ/2 shorted cable calculator and CLI.
- [x] Coax cable presets and estimated notch depth/bandwidth/Q.
- [x] Coax notch response plot and CSV export.
- [x] Coax plot uses the shared SI/log-frequency axis with plain tick numbers.
- [x] Measurement history: persistent captures, metadata, active overlay and
      history controls.
- [x] Measurement details: provenance and comparison per stored capture.
- [x] Editable measurement metadata with validation and project persistence.
- [x] Tune directly from a stored measurement in the history dock.
- [x] Include TX harmonic rejection in Markdown/HTML build sheets.
- [x] Worst-case power stress across the analysis sweep (25 samples).
- [x] Unsaved-changes close guard with Save / Discard / Cancel.
- [x] Measured-overlay legends are hidden until a Touchstone file is loaded;
      Smith chart and response plots no longer advertise empty `meas` traces.
- [x] Distributed microstrip v1: line/stub domain elements, ABCD/skrf, project
      v2, BOM geometry, schematic, experimental LP synthesis (order 1–3 at v1;
      4–5 added later) and CLI.
- [x] **File → Recent projects** (up to ten files, persisted, missing-entry
      cleanup and clear action).
- [x] **Band Preset → Band Pass** uses order 5 so 50 Ω ports stay equal and no
      ideal output transformer T1 is inserted.
- [x] **Power stress** now uses a nodal solve with source/load, T1/BAL1 and
      distributed line/stub elements; Vpk/Ipk are no longer a constant-arm
      rule of thumb.
- [x] **Ruthroff 1:4 SPICE:** bootstrap TEM test netlist with floating balanced
      load, ngspice low-frequency validation and CLI/GUI export.
- [x] **Core AL audit:** FT37/FT50/FT82 sizes added for 31/52/61; all ferrite AL
      entries checked against Fair-Rite μi and nominal dimensions.
- [x] **Thermal guard:** suppression mixes 31/43/52 no longer extrapolate
      low-flux μ'' to a thermal rise; mix 61 remains estimated.
- [x] Measured-vs-simulated cursor readout with complex interpolation and
      `ΔS21`/`ΔS11`/`ΔVSWR`/`Δ∠S21`, hidden unless the measured overlay is shown.
- [x] Context-sensitive single-line cursor readout with a stable plot height,
      compact Smith details and copy actions.
- [x] Two-row Measurements controls, allowing the dock to shrink to ~360 px.

---

## 3. v0.86.0 release

- [x] Route edge-coupled layout with staggered half-wave lines and λ/4 overlaps.
- [x] Preserve per-section coupling gaps and document the uniform-width model.
- [x] DRC, copper/outline Gerber and Excellon drill export for edge-coupled.
- [x] GUI **Edge-coupled (routed)** label and CLI `--layout edge`.
- [x] Split the CLI into parser/helpers/command groups with dispatch coverage.
- [x] Add Python 3.13 CI and close the mutation/coverage QA gaps.
- [x] ADR-050, manual, README, CHANGELOG and tests updated.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.86.0.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 4. v0.85.0 release

- [x] Route interdigital layout with alternating shorting vias.
- [x] Add via annular-ring, via-to-trace and via-to-via DRC.
- [x] Flash via pads on copper Gerber and write via holes to the drill file.
- [x] GUI **Interdigital (vias)** label and Gerber export.
- [x] CLI `--layout interdigital --gerber-dir`.
- [x] ADR-049, manual, README, CHANGELOG and tests updated.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.85.0.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 5. v0.84.0 release

- [x] Routed hairpin coupled-line layout with connected resonator geometry.
- [x] DRC for width, gap, board margin, zero-length/width and non-routed modes.
- [x] RS-274X copper/outline Gerber and Excellon drill export.
- [x] GUI **Export Gerber…** and CLI `--gerber-dir`.
- [x] Fix hairpin resonator pitch to leave a real gap between adjacent arms.
- [x] ADR-049, manual, README, CHANGELOG and tests updated.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.84.0.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 6. v0.83.0 release

- [x] Move Theme, Font size and Language under **Edit → Preferences**.
- [x] Apply font-size changes immediately without restarting.
- [x] Rescale schematic labels and pyqtgraph titles, axes, ticks and legends.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.83.0.
- [x] CHANGELOG/manual/README/backlog/AppStream updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 7. v0.82.0 release

- [x] Add configurable GUI font-size presets (Small/Default/Large/Extra large)
      with QSettings persistence and schematic-label scaling.
- [x] Align menu bar, menus and toolbar with the selected font size; use the
      Qt-drawn menu bar on Windows.
- [x] Require Python 3.12+ and run CI on 3.12.
- [x] Keep freshly opened windows clean after startup synthesis.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.82.0.
- [x] CHANGELOG/manual/README/backlog/AppStream updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 8. v0.81.1 release

- [x] Add AppStream metadata for AppImage and `.deb`.
- [x] Rename the Linux desktop entry to the reverse-DNS component ID.
- [x] Install desktop/icon/metainfo in standard `usr/share` paths.
- [x] Validate metadata in the release workflow with `appstreamcli` and
      `desktop-file-validate`.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.81.1.
- [x] CHANGELOG/packaging/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 9. v0.81.0 release

- [x] Add component-level **Model vs measurement…** comparison with measured
      Q/ESR CSV curves.
- [x] Show measured/model/error values, RMS, max error, mean relative error and
      outside-model-range flags in the GUI.
- [x] Add `filterdesk component-compare` with JSON output.
- [x] Add service, GUI and CLI regression tests; update docs.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.81.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 10. v0.80.1 release

- [x] Expand the Coilcraft 0603CS starter catalog to 18 values with datasheet
      Q(f) points.
- [x] Ship Q(f) models directly in `STARTER_PARTS` and regenerate the example
      library (23 parts).
- [x] Add datasheet-value regression tests and update docs.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.80.1.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 11. v0.80.0 release

- [x] Export stored measurements as `.s2p` plus a `.s2p.vna.json` sidecar.
- [x] Import Q/ESR curves from CSV in the component library and via
      `filterdesk component-curve`.
- [x] Add CSV parser validation, example template and documentation.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.80.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 12. v0.79.1 release

- [x] Merge Dependabot bumps for ruff, mypy, pytest, setup-uv and upload-artifact.
- [x] Revert hypothesis 6.170.13 after a native Python abort in property tests.
- [x] Harden the package self-test to construct Qt without showing a window.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.79.1.
- [x] CHANGELOG/packaging/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 13. v0.79.0 release

- [x] Add `examples/component_library_models.json` with all ten starter parts.
- [x] Add Coilcraft 0603CS Q(f) points from public Document 195.
- [x] Keep Murata C0G catalog-only; no invented ESR curves.
- [x] Add import/apply README and example-library tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.79.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 14. v0.78.0 release

- [x] Add optional manufacturer `Q(f)`/`ESR(f)` curves to catalog JSON.
- [x] Add log-log interpolation and provenance/confidence display.
- [x] Persist curves in native project JSON and `NonIdeal*` elements.
- [x] Apply curves in ABCD analysis and simple L/C part application.
- [x] Add composite-resonator warning and ADR-048 no-vendor-SPICE policy.
- [x] Add model, persistence, analysis and part-application tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.78.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 15. v0.77.0 release

- [x] Add minimal ASCII DXF export with `TOP_COPPER`/`BOARD_OUTLINE`.
- [x] Support SVG/DXF suffix selection in GUI and CLI.
- [x] Add ADR-047 as an explicit external-EM handoff, not fabrication.
- [x] Add DXF service, CLI and GUI tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.77.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 16. v0.76.0 release

- [x] Add conceptual edge-coupled, hairpin and interdigital layout sketches.
- [x] Compute to-scale traces from section width/gap and quarter-wave length.
- [x] Add SVG preview/export in the GUI and `--layout` CLI.
- [x] Add ADR-046 with explicit non-routed/non-EM limits.
- [x] Add layout service, SVG and GUI tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.76.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 17. v0.75.0 release

- [x] Add Hammerstad-Jensen coupled-microstrip forward model.
- [x] Add bounded multi-start width/gap synthesis and substrate selection.
- [x] Expose width/gap/eeff/residual in GUI and CLI JSON.
- [x] Add ADR-045 and document quasi-static/EM limits.
- [x] Add forward/inverse and geometry round-trip tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.75.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 18. v0.74.0 release

- [x] Add ideal coupled-line BPF synthesis (Butterworth / odd Chebyshev-I).
- [x] Compute J-inverter, `Z0e`, `Z0o` and coupling tables.
- [x] Add **Design → Coupled-line BPF…** and `filterdesk coupled-line`.
- [x] Add `.s2p` export and ADR-044 electrical-only scope.
- [x] Add service, CLI and GUI tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.74.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 19. v0.73.0 release

- [x] Add general N-port `connect`/`cascade` with wave-domain elimination.
- [x] Add `network cascade` and `network connect` CLI commands.
- [x] Add ideal circulator/isolator service, GUI and CLI export.
- [x] Add ADR-043 and document cavity/ferrite limitations.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.73.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 20. v0.72.0 release

- [x] Add independent NanoVNA serial client (`version`, `help`, `sweep`,
      `frequencies`, `data`, `scan` fallback).
- [x] Add **File → Import → NanoVNA sweep…** with port/baud/start/stop/points.
- [x] Store S11/S21 with model, firmware, port, method and calibration notes.
- [x] Add synthetic serial tests and ADR-042; document GPL-3.0 boundary.
- [x] Add `pyserial` dependency and PyInstaller hidden imports.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.72.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 21. v0.71.0 release

- [x] Add **File → Open example** with the three bundled tutorial projects.
- [x] Use bilingual example titles and status tips.
- [x] Add menu coverage for the example actions.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.71.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 22. v0.70.0 release

- [x] Add ready-to-open example projects for the three guided tutorials.
- [x] Add **Open example** to **Help → Tutorials…**.
- [x] Bundle examples under `src/filterdesk/assets/examples/`.
- [x] Add filter/system example loading tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.70.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 23. v0.69.0 release

- [x] Add bilingual **Help → Tutorials…** dialog with 40 m RX, 80 m TX LPF and
      2 m diplexer/VNA walkthroughs.
- [x] Add copyable CLI commands per tutorial.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.69.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 24. v0.68.0 release

- [x] Add structural validation for LTspice `.asc`, Qucs `.sch` and SPICE.
- [x] Add LP/HP/BP/BS validation matrix and negative cases.
- [x] Document that LTspice/Qucs execution remained an external blocker at
      that time (Qucs validated 2026-12-02; LTspice reclassified to P2).
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.68.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 25. v0.67.0 release

- [x] Add sub-part DCR/SRF/ESR/ESL fields to series/parallel LC resonators.
- [x] Extend ABCD, global parasitics and assigned-part application.
- [x] Persist/preserve composite sub-part models in projects and edits.
- [x] Keep Brune arms value-only with warnings.
- [x] Record the extension in ADR-041.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.67.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 26. v0.66.0 release

- [x] Add system path comparison service for 2-port VNA captures.
- [x] Compare common→output and adjacent output↔output paths.
- [x] Add **Compare measurements…** dialog with per-path S21/S11 errors.
- [x] Record the terminated-port assumption in ADR-040.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.66.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 27. v0.65.0 release

- [x] Add `apply_assigned_parts` for simple L/C values and available parasitics.
- [x] Rebuild/reanalyze the system after applying parts.
- [x] Add **Apply assigned parts** to the designer.
- [x] Report composite BPF limitations as warnings.
- [x] Record the scope in ADR-039.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.65.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 28. v0.64.0 release

- [x] Add nearest-part assignment service with conservative delta threshold.
- [x] Add **Assign parts…** dialog with auto/manual assignment and library loading.
- [x] Add manufacturer/MPN/package columns to BOM, build sheets and report.
- [x] Record the BOM-metadata-only boundary in ADR-038.
- [x] Bump `pyproject.toml`/`filterdesk.__version__`/`uv.lock` to 0.64.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 29. v0.63.0 release

- [x] Add `--montecarlo` and `--mc-*` options to system CLI commands.
- [x] Emit Monte Carlo yield/statistics in JSON and text.
- [x] Sync `uv.lock` project version.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.63.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 30. v0.62.0 release

- [x] Add direct PDF rendering of the system report.
- [x] Reuse embedded HTML/images via `QTextDocument` and `QPdfWriter`.
- [x] Offer HTML and PDF in **Export report…**.
- [x] Fix schematic PNG byte encoding.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.62.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 31. v0.61.0 release

- [x] Add magnitude PNG and standalone HTML system report.
- [x] Embed system metrics, magnitude plot, per-branch schematics, BOM and notes.
- [x] Add schematic PNG byte rendering.
- [x] Add **Export report…** to the system designer.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.61.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 32. v0.60.0 release

- [x] Add `SystemMonteCarloConfig` and `analyze_system_montecarlo`.
- [x] Support uniform/normal L/C/R tolerances, seed and yield criteria.
- [x] Report yield, pass/fail counts and isolation/IL/OOB statistics.
- [x] Add **Monte Carlo…** to the system designer.
- [x] Record the tolerance-model scope in ADR-037.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.60.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 33. v0.59.0 release

- [x] Add deterministic ±delta system sensitivity service.
- [x] Rank components by isolation/insertion/out-of-band impact.
- [x] Add **Sensitivity…** table to the system designer.
- [x] Add `--sensitivity PCT` to system CLI commands with JSON output.
- [x] Record the non-Monte-Carlo scope in ADR-036.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.59.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 34. v0.58.0 release

- [x] Add versioned `filterdesk.components` JSON catalog.
- [x] Ship 10 real Murata/Coilcraft starter parts with source links.
- [x] Add **Tools → Component library…** with kind/search filters and copy MPN.
- [x] Add `filterdesk components` CLI and JSON import/export.
- [x] Record catalog-only scope/provenance in ADR-035.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.58.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 35. v0.57.0 release

- [x] Add `SchematicPanel.render_image` for PNG/SVG/PDF.
- [x] Render printable light style independent of the application theme.
- [x] Add **Export schematic…** to the Schematic tab.
- [x] Export the currently selected branch.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.57.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 36. v0.56.0 release

- [x] Add versioned `.fdsys.json` system project schema.
- [x] Persist kind, bands, filter settings, sweep, E-series and parasitics.
- [x] Add **Open system…** / **Save system…** to the designer.
- [x] Rebuild circuits, metrics and plots on open.
- [x] Validate format/version and kind-specific required fields.
- [x] Record the persistence boundary in ADR-034.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.56.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 37. v0.55.0 release

- [x] Add general `multiplexer --band LABEL:CENTER:BANDWIDTH` CLI.
- [x] Support arbitrary `.sNp` output and repeatable branch outputs.
- [x] Add **Multiplexer (N bands)** GUI table with add/remove controls.
- [x] Make sample table, magnitude curves and schematics dynamic for N bands.
- [x] Reuse E-series snap, parasitics, BOM and combined metrics.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.55.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 38. v0.54.0 release

- [x] Add `SystemParasiticsConfig` and `apply_system_parasitics`.
- [x] Convert every branch with finite Q/DCR/Cp/SRF/ESR/ESL and reanalyze.
- [x] Add **Parasitics…** dialog to the system designer.
- [x] Keep curves, metrics, schematic and BOM on the non-ideal circuits.
- [x] Add BOM notes for the applied parasitic assumptions.
- [x] Record the decision and limits in ADR-033.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.54.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 39. v0.53.0 release

- [x] Add `snap_system_design` with per-branch snap reports.
- [x] Reanalyze the combined network on the original sweep and recompute metrics.
- [x] Add **E-series snap** selector to the designer.
- [x] Make system CLI `--bom-series` snap and reanalyze consistently.
- [x] Keep BOM values, schematics and metrics on the same snapped circuits.
- [x] Record the decision and degradation warning in ADR-032.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.53.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 40. v0.52.0 release

- [x] Add combined system BOM/build sheet with branch column.
- [x] Include system metrics, component rows, assumptions and notes.
- [x] Add Markdown/CSV/HTML writers and system report metadata.
- [x] Add **Export build sheet…** to the designer.
- [x] Add `--export-build-sheet`, `--bom-series`, `--bom-group` to system CLI commands.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.52.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 41. v0.51.0 release

- [x] Add **Schematic** tab to the diplexer / multiplexer designer.
- [x] Reuse `SchematicPanel` with branch sub-tabs (Low/High, TX/RX, Low/Mid/High).
- [x] Fit schematics on tab visibility and hide scrollbars.
- [x] Fix mode-specific port summaries and generic combined-network note.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.51.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 42. v0.50.0 release

- [x] Replace stacked band pages with mode-specific row visibility.
- [x] Pair common input fields to reduce dialog height.
- [x] Fix initial mode state and hide **Export mid** outside triplexer.
- [x] Add **Magnitude** tab with log-frequency dB curves and worst isolation.
- [x] Add table minimum heights and a −160 dB plot floor.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.50.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 43. v0.49.0 release

- [x] Add general labelled-band multiplexer service.
- [x] Report per-band insertion loss, worst out-of-band and return loss.
- [x] Report adjacent-band crossovers and validate overlap/sweep coverage.
- [x] Add `filterdesk triplexer` with `.s4p` and branch `.s2p` outputs.
- [x] Add **Triplexer (3 bands)** GUI mode.
- [x] Record the model in ADR-031.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.49.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 44. v0.48.0 release

- [x] Add `DuplexerConfig`/`design_duplexer` with fixed antenna/TX/RX ports.
- [x] Report TX/RX insertion loss, return loss and `|S32|` isolation.
- [x] Search order for the isolation target; flag missed targets.
- [x] Add `filterdesk duplexer` with `.s3p` and branch `.s2p` outputs.
- [x] Add **Duplexer TX/RX** mode to the GUI designer.
- [x] Record the model and limits in ADR-030.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.48.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 45. v0.47.0 release

- [x] Add `BandDiplexerConfig`/`design_band_diplexer` with independent BPF bands.
- [x] Reject overlapping passbands and sweeps that miss either band.
- [x] Add `filterdesk band-diplexer` with `.s3p` and optional branch `.s2p` outputs.
- [x] Add **BPF + BPF** mode to **Tools → Diplexer designer…**.
- [x] Record the extension in ADR-029.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.47.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 46. v0.46.0 release

- [x] Add **Tools → Diplexer LPF+HPF…** dialog.
- [x] Show combined metrics and a 21-point response sample table.
- [x] Export combined `.s3p` and optional low/high branch `.s2p`.
- [x] Add English/Spanish strings and GUI smoke tests.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.46.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 47. v0.45.0 release

- [x] Add `DiplexerConfig`/`design_diplexer` LPF+HPF service.
- [x] Combine both branches into a 3-port with port 1 common, 2 low, 3 high.
- [x] Report insertion loss, out-of-band transmission, return loss and crossover.
- [x] Add `filterdesk diplexer` with `.s3p` and optional branch `.s2p` outputs.
- [x] Record the model and limits in ADR-028.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.45.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 48. v0.44.0 release

- [x] Add `SParameters` N-port container with validation.
- [x] Add port renumbering, terminal-load reduction and parallel branch combination.
- [x] Add generic Touchstone `.sNp` read/write conversion.
- [x] Add `network info|renumber|terminate|combine` CLI commands.
- [x] Record the supported interconnection model and limits in ADR-027.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.44.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 49. v0.43.0 release

- [x] Report worst-case Vpk/Ipk over up to 25 sweep points.
- [x] Track voltage and current maxima independently with their frequencies.
- [x] Show the swept range in the status-bar tooltip; note worst-case values in build sheets.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.43.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 50. v0.42.0 release

- [x] Add TX harmonic-rejection table to Markdown/HTML build sheets.
- [x] Pass harmonics from GUI and `analyze --harmonics --export-build-sheet`.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.42.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 51. v0.41.0 release

- [x] Add **Tune…** to the Measurements dock.
- [x] Reuse the existing VNA tuning workflow after activating the capture.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.41.0.
- [x] CHANGELOG/manual/README/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 52. v0.40.0 release

- [x] Make measurement metadata editable with validation.
- [x] Persist edited metadata in the project.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.40.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 53. v0.39.0 release

- [x] Add measurement details/provenance view.
- [x] Add per-capture comparison against the current analysis.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.39.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 54. v0.38.0 release

- [x] Add persistent measurement history per project.
- [x] Store VNA/calibration/reference metadata and active overlay.
- [x] Add Measurements dock with import/use/delete/clear controls.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.38.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 55. v0.37.1 release

- [x] Reuse the main S21/S11 SI/log-frequency axis in the coax notch plot.
- [x] Show plain tick numbers without exponent notation.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.37.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 56. v0.37.0 release

- [x] Plot estimated S21/S11 in the coax notch dialog.
- [x] Export full notch response to CSV with design metadata.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.37.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 57. v0.36.0 release

- [x] Add typical coax cable presets with frequency-dependent loss.
- [x] Add estimated notch response, depth, −3 dB bandwidth and loaded Q.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.36.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 58. v0.35.0 release

- [x] Add coax stub notch calculator and CLI (`open λ/4`, `short λ/2`).
- [x] Add Tools dialog with velocity factor, cable loss and physical length.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.35.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 59. v0.34.1 release

- [x] Write `.deb` output under `dist/`.
- [x] Remove the staging tree after each build; keep it only with `KEEP_DEB_STAGE=1`.
- [x] Clean the accumulated local `build/deb` artifacts.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.34.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 60. v0.34.0 release

- [x] Add Specification field and plot-tab tooltips.
- [x] Add status tips for main menu actions.
- [x] Translate all new help text to Spanish.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.34.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 61. v0.33.0 release

- [x] Add CSV/JSON export for 4-port mixed-mode results.
- [x] Export full frequency set with dB metrics and JSON references.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.33.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 62. v0.32.0 release

- [x] Add mixed-mode plot tab to the 4-port dialog.
- [x] Keep the table and sampled-view behavior.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.32.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 63. v0.31.1 release

- [x] Ask Save / Discard / Cancel when closing with unsaved changes.
- [x] Cancel a failed/cancelled save and keep the application open.
- [x] Keep headless package self-test from blocking on the prompt.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.31.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 64. v0.31.0 release

- [x] Add **Tools → 4-port mixed-mode…** with `.s4p` import and table.
- [x] Show Sdd21/Sdc21/Scd21/Scc21 and mixed-mode reference impedances.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.31.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 65. v0.30.0 release

- [x] Add 4-port `.s4p` mixed-mode transform and `filterdesk mixed-mode`.
- [x] Expose Sdd/Sdc/Scd/Scc with differential/common reference impedances.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.30.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 66. v0.29.4 release

- [x] Add all-preset plot-state regression matrix.
- [x] Verify current harmonics, hidden cursors and data range at auto-fit.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.29.4.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 67. v0.29.3 release

- [x] Hide stale cursor lines before the auto plot fit.
- [x] Add regression coverage for a cursor outside the new sweep.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.29.3.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 68. v0.29.2 release

- [x] Refresh harmonic markers before running the auto plot fit.
- [x] Add regression coverage for sequential presets with stale harmonics.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.29.2.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 69. v0.29.1 release

- [x] Refit the plot when the data frequency span changes and Auto is on.
- [x] Keep zoom when reanalysing the same sweep; skip fitting hidden panels.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.29.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 70. v0.29.0 release

- [x] Add Auto sweep mode with suggested ranges per filter response.
- [x] Preserve custom ranges and band-wizard sweeps; infer Auto on project load.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.29.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 71. v0.28.2 release

- [x] Refit plots after deliberate synthesis, wizard apply, scale or project load.
- [x] Keep manual zoom for tuning until the next deliberate synthesis.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.28.2.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 72. v0.28.1 release

- [x] Use resonance-preserving snap in the wizard with E24/E48/E96 choice.
- [x] Default to E96 above 100 MHz and warn when the snapped response misses target.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.28.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 73. v0.28.0 release

- [x] Add 2 m, 1.25 m (Region 2) and 70 cm band presets.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.28.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 74. v0.27.1 release

- [x] Apply the wizard band sweep to the visible range controls and undo.
- [x] Restrict AM/FM broadcast presets to Band-stop in the GUI.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.27.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 75. v0.27.0 release

- [x] Add unified Band filter wizard (Quick and Guided LP/HP/BP/BS).
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.27.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 76. v0.26.0 release

- [x] Add self-contained Debian/Ubuntu amd64 package and clean-container check.
- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.26.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage/`.deb` assets.
- [x] Release URL recorded above.

---

## 77. v0.25.1 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.25.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 78. v0.25.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.25.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 79. v0.24.1 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.24.1.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 80. v0.24.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.24.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 81. v0.23.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.23.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 82. v0.22.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.22.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 83. v0.21.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.21.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 84. v0.20.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.20.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 85. v0.19.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.19.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 86. v0.18.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.18.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 87. v0.17.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.17.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 88. v0.16.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.16.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 89. v0.15.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.15.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 90. v0.14.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.14.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 91. v0.13.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.13.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 92. v0.12.0 release

- [x] Bump `pyproject.toml`/`filterdesk.__version__` to 0.12.0.
- [x] CHANGELOG/manual/backlog updated.
- [x] Tag, publish and verify Windows/Linux/AppImage assets.
- [x] Release URL recorded above.

---

## 93. Open backlog

### P0 — release quality

- [x] **Mutation-testing baseline:** the initial five-module baseline
      (2026-12-01) killed **1621/1682 (96.4 %)** with 61 survivors, all
      triaged as equivalent. The configured scope later expanded to twelve
      modules: **94.0 %** (2026-12-02), see P1 QA depth. Weekly report-only
      workflow uploads stats; no gate by design. (M)

- [x] **Clean-machine package acceptance:** AppImage and Windows installer run a
      headless `--self-test` on clean CI runners (GUI construction, synthesize,
      Touchstone import/export, BOM, project round-trip). Physical-desktop
      visual check remains the only manual residue. (S)

No software P0 items remain open for v0.90.3. Hardware-only validation is
tracked under P1 so it does not block a software release.

### QA / debt snapshot (2026-12-10)

- **QA green:** 1605 passed / 5 skipped; coverage 84.18 %; mypy clean;
  ruff check/format clean; import-linter 7/7; `uv build` produces sdist/wheel;
  AppStream and desktop-file validation pass.
- **Current structure:** `main_window.py` 2,584 lines; `widgets.py` is a
  ~90-line re-export shim; system dispatch lives in `services/system_ops.py`;
  analysis orchestration lives in `services/analysis_pipeline.py`.
- **Resolved in this QA pass (2026-12-10):** M2 (`ABCD→S`, dB and `C0`
  centralisation), M3 (CLI parser split), M5 (`build_sheet` split), the unused
  `DesignSession` editing/retune wrappers and the NFR-3 benchmark.
- **Remaining known debt (parked, not release blockers):** A4 (`services`
  subdivision).
- **No software P0 items.** The highest-value remaining work is hardware/EM
  validation, not another architectural refactor.

### P1 — Architecture hardening (2026-12-09 review)

**Source:** `docs/ARCHITECTURE_REVIEW_2026-12-09.md`.
**Scope of this batch:** only the review's “Primero: arreglos baratos” and
“Después: refactors acotados” items. The review's larger reorganisations
(`services` split, parser split, build-sheet split, dB/C0 sweep) are explicitly
parked at the end of this section.
**Rule:** quick wins first; bounded refactors only after the quick wins are
merged. Every task must keep `ruff`, `mypy`, `lint-imports` and the full pytest
suite green, and must follow the §96 maintenance rule.
**Release outcome:** all ARCH-01…10 items shipped in **v0.90.3** on
2026-12-10 (hardening patch). The earlier split into v0.90.3/v0.91.0 was not
needed once the batch landed together.
**Batch A status:** complete on 2026-12-09 (ARCH-01…05).
**Batch B status:** ARCH-06…10 complete.
**Definition of done for the batch:** no project save can truncate the only
copy; unsupported element edits fail loudly; the dead transformer path is gone;
the SPICE import cycle is gone; the GUI dependency rule matches reality; a new
system type touches one dispatch module instead of 9–10; export/project/
measurement changes do not reopen `MainWindow`; dialogs are split by domain;
stale analysis results cannot overwrite newer ones; GUI/CLI parity is covered
where both frontends expose the same analysis bundle.

**Baseline measured for this plan (2026-12-09, this machine):** CLI import
~1.46 s; GUI import ~1.82 s; CLI+GUI ~1.79 s. Lazy CLI imports therefore do not
produce a meaningful startup win because the GUI already imports the same heavy
scientific stack. Analysis of a 5-pole ladder × 2048 points: ~2–3 ms (ABCD) and
~5–7 ms (scikit-rf), well inside NFR-3. These measurements are the reason M9 and
L2 are not in the execution batch below.

**Execution order**

| Order | ID | Task | Priority | Effort | Depends on |
|---:|---|---|---|---|---|
| 1 | ARCH-01 | Atomic project save + backup | P1 | S | — |
| 2 | ARCH-02 | Explicit element update (no resistor fallback) | P1 | S | — |
| 3 | ARCH-03 | Remove the dead transformer engine | P1 | S–M | — |
| 4 | ARCH-04 | Break the `io.spice` import cycle | P1 | S | — |
| 5 | ARCH-05 | Align the GUI dependency rule with reality | P1 | S | — |
| 6 | ARCH-06 | `SystemDesign` dispatch registry | P1 | M–L | quick wins |
| 7 | ARCH-07 | Extract `MainWindow` export/project/measurement controllers | P1 | M–L | quick wins |
| 8 | ARCH-08 | Split `widgets.py` by dialog domain | P1 | M | ARCH-07 preferably |
| 9 | ARCH-09 | Generation token for analysis; stop using `QThread.terminate()` | P1 | S–M | ARCH-07 |
| 10 | ARCH-10 | Shared GUI/CLI analysis pipeline + parity tests | P2 | M–L | ARCH-06, ARCH-07 |

ARCH-06 and ARCH-07 may run in parallel once the quick wins are merged.
ARCH-08 should be coordinated with ARCH-07 because both touch GUI imports.
ARCH-09 and ARCH-10 should wait for ARCH-07 to avoid rebasing the same
`MainWindow` methods.

#### Quick wins (batch A)

- [x] **ARCH-01 — Atomic project save + backup** · P1 · S · order 1
      **Why:** `save_project()` and `write_system_project()` currently call
      `Path.write_text()` directly. A crash, power loss or full disk during the
      only save can leave a truncated `.filterdesk.json`/`.fdsys.json` with no
      recoverable copy.
      **Scope:** `src/filterdesk/io/native/project_io.py`,
      `src/filterdesk/services/system_project.py`, new
      `src/filterdesk/io/atomic.py` (or `io/native/atomic.py`).
      **Implementation:** add one helper that writes a UTF-8 temp file in the
      destination directory, flushes and `os.fsync`s it, copies the existing
      file to `<name>.bak` when present, then `os.replace`s the temp over the
      target. On POSIX, best-effort `fsync` the directory after the replace;
      skip that step on Windows. Clean up the temp file on any exception; never
      truncate the original. Keep the current indentation/trailing-newline
      format. Do not add autosave in this task; atomic save is the critical path.
      **Tests:** extend `tests/unit/test_project_session.py` and
      `tests/unit/test_system_project.py` with round-trip, `.bak` content and
      “no `.tmp` left behind” checks; add `tests/unit/test_atomic_io.py` with
      `monkeypatch`/fault injection for write and `os.replace` failures,
      asserting the original file is unchanged. Keep
      `tests/unit/test_properties_io.py` green on Linux and Windows.
      **Acceptance:** both writers use the helper; a failed save leaves the
      previous file readable; a successful second save leaves the previous
      content in `.bak`; no partial JSON is observable; full suite green.
      **Risk/rollback:** low. `.bak` files add disk usage and may appear in file
      pickers; document the single-backup policy. The helper is isolated, so a
      revert is one commit.
      **Docs:** `CHANGELOG.md`; `docs/user-manual.md` save/backup note.
      - 2026-12-09: implemented `io/atomic.py` with temp + fsync + `.bak` +
        `os.replace`; both project writers use it. Added `test_atomic_io.py`
        (replace/fsync failure, backup, no temp leftovers) and integration
        tests in `test_project_session.py`/`test_system_project.py`.

- [x] **ARCH-02 — Explicit element update (no resistor fallback)** · P1 · S ·
      order 2
      **Why:** `DesignSession.update_element_value()` rebuilds dataclasses by
      hand and its final `else` silently turns any unsupported element into an
      `IdealResistor`. A future element type edited through this API can lose
      fields or change topology without an error.
      **Scope:** `src/filterdesk/services/session.py` only; tests in
      `tests/unit/test_session_branches.py`, `tests/unit/test_project_session.py`
      and the undo/redo coverage in `tests/unit/test_gui_smoke.py`.
      **Implementation:** use `dataclasses.replace` for every supported type;
      for series/parallel LC and Brune arms, replace only the field selected by
      the `.L`/`.C`/`.Ls`/`.Cs`/`.Lp`/`.Cp` suffix. In the final `else`, raise a
      clear `ValueError` naming `type(el).__name__`; leave the circuit untouched.
      Preserve the existing `KeyError` for an unknown element id, the
      `value_si > 0` check, `analysis = None` and `dirty = True`.
      **Tests:** add NonIdeal capacitor/inductor cases that assert ESR/ESL,
      parallel capacitance and series resistance survive; add microstrip line,
      stub and balun cases that assert a raised error and no mutation; keep the
      existing R/L/C/LC/Brune/undo tests.
      **Acceptance:** no `IdealResistor(...)` fallback remains in
      `update_element_value`; every supported dataclass is updated with
      `replace`; unsupported types fail loudly; field-preservation tests pass.
      **Risk/rollback:** low. Grep production call sites (`gui/commands.py`,
      `session.nudge_element`) and make any unsupported caller explicit before
      changing the fallback.
      - 2026-12-09: replaced the manual reconstruction with
        `dataclasses.replace`; unsupported types now raise and leave the
        circuit untouched. Invalid LC suffixes now raise instead of silently
        no-oping. Added NonIdeal field-preservation and microstrip rejection
        tests in `test_session_branches.py`.

- [x] **ARCH-03 — Remove the dead transformer engine** · P1 · S–M · order 3
      **Why:** `components_std/transformer.py` exposes `design_transformer`/
      `design_transformer_options` and a duplicate turns/flux/saturation/wire
      model, but production uses `design_balun` from `components_std/balun.py`.
      Tests currently validate a path the user never executes. The review says
      “520 lines”; the actual module is 271 lines and `design_transformer` is
      ~139 lines, so the removal is smaller than advertised but still removes a
      second physics source of truth.
      **Scope:** `src/filterdesk/components_std/transformer.py`, new
      `src/filterdesk/components_std/transformer_topology.py`,
      `components_std/__init__.py`, `components_std/balun.py`,
      `tests/unit/test_transformer_design.py`; docs/changelog.
      **Implementation:** move `TransformerTopology` to the new module and
      import it from `balun.py`; keep it re-exported from
      `filterdesk.components_std` for compatibility. Delete `TransformerError`,
      `TransformerKind`, `TransformerDesign`, `design_transformer` and
      `design_transformer_options`, then remove `transformer.py` and the now
      dead `__init__` exports. Do **not** delete `tests/unit/test_transformer.py`
      or `tests/unit/test_golden_transformers.py`: they cover the synthesis
      output transformer, not this calculator.
      **Tests:** retarget any still-useful assertions from
      `test_transformer_design.py` to `test_balun.py` (topology, turns, flux,
      saturation, wire fit, options) before deleting the old file; keep
      `test_balun.py` and the CLI `filterdesk transformer` tests green; add an
      import test for `TransformerTopology` from the package and the new module.
      **Acceptance:** `rg "design_transformer|TransformerKind|TransformerDesign|TransformerError"`
      has no hits in `src/` or `tests/`; `TransformerTopology` remains public;
      GUI/CLI transformer output is unchanged; one physics path remains.
      **Risk/rollback:** low–medium. Move the enum first and run the balun/CLI
      tests before deleting the module. If an external API guarantee is wanted,
      add a one-release deprecation wrapper instead of deleting outright; the
      default plan is removal because the GUI, CLI and docs do not use it.
      - 2026-12-09: moved `TransformerTopology` to
        `components_std/transformer_topology.py`; deleted the old module and
        its direct calculator tests; kept the CLI/dialog coverage in
        `test_transformer_cli_gui.py` and the output-transformer tests
        (`test_transformer.py`, `test_golden_transformers.py`). Zero references
        to the removed API remain in `src/` and `tests/`.

- [x] **ARCH-04 — Break the `io.spice` import cycle** · P1 · S · order 4
      **Why:** `io/spice/__init__.py` imports `ltspice_asc` at the bottom and
      `ltspice_asc.py` imports `SpiceExportError` back from the package, leaving
      a fragile import order and a permanent `noqa: E402`.
      **Scope:** `src/filterdesk/io/spice/__init__.py`,
      `src/filterdesk/io/spice/ltspice_asc.py`, new
      `src/filterdesk/io/spice/errors.py` (or `common.py`).
      **Implementation:** move `SpiceExportError` to the new module; import it
      from both sides; keep `SpiceExportError` re-exported from
      `filterdesk.io.spice`. Remove the late import and the `noqa`.
      **Tests:** keep `tests/unit/test_spice_export.py`,
      `test_spice_coverage.py` and `test_spice_mna.py`; add a subprocess-based
      test that imports `filterdesk.io.spice.ltspice_asc` first successfully, so
      the old order cannot regress.
      **Acceptance:** no `noqa: E402` in `io/spice`; both import orders work;
      the public exception import is unchanged; tests green.
      **Risk/rollback:** very low.
      - 2026-12-09: moved `SpiceExportError` to `io/spice/errors.py`, removed
        the late import/`noqa: E402`, and added a subprocess import-order
        regression test.

- [x] **ARCH-05 — Align the GUI dependency rule with reality** · P1 · S ·
      order 5
      **Why:** the blueprint says “GUI → services/plotting only”, but
      `main_window.py` and `widgets.py` import `analysis`, `io`, `montecarlo`,
      `optimization` and `synthesis` directly (26 import lines between the two,
      40+ across `gui/`). The rule is documented but neither true nor enforced,
      so it cannot guide future work.
      **Scope:** `docs/DEVELOPMENT_BLUEPRINT.md` dependency rules;
      `pyproject.toml` `[tool.importlinter]`; new
      `docs/adr/ADR-056-gui-dependency-boundary.md` (next free ADR number).
      **Implementation:** record the real desktop boundary: GUI is the
      composition root and may import `domain`, `analysis`, `synthesis`, `io`,
      `montecarlo`, `optimization`, `services` and `plotting`; it must not
      import `cli`. Core layers must not import GUI/services/CLI, as already
      enforced. Keep the existing core contracts; add or adjust a contract only
      where it expresses a real rule. Add a short ADR explaining why a facade/
      use-case layer is deliberately not introduced until a web/API consumer
      exists.
      **Tests:** `uv run lint-imports`; run
      `pytest tests/unit/test_docs_consistency.py`; link/anchor checks.
      **Acceptance:** no documented dependency rule is contradicted by the
      code; the allowed GUI edges are explicit; the ADR is indexed; CI green.
      **Risk/rollback:** low; documentation/contracts only. If a future web/API
      frontend appears, revisit and introduce the facade then.
      - 2026-12-09: updated blueprint §12, added ADR-056 and the
        `services`-not-GUI/CLI import-linter contract; `lint-imports` passes
        with 7 kept contracts.

#### Bounded refactors (batch B)

- [x] **ARCH-06 — `SystemDesign` dispatch registry** · P1 · M–L · order 6
      **Why:** `SystemDesign` is a union of four dataclasses and dispatch is
      repeated as `isinstance` in 10 modules (41 call sites). Triplexer,
      duplexer and multiplexer were added recently, so the next topology will
      require touching rebuild, snap, parasitics, Monte-Carlo, sensitivity,
      compare, report, BOM/part application and GUI again.
      **Scope:** `src/filterdesk/services/system_rebuild.py`, new
      `services/system_ops.py`; then `system_snap.py`, `system_parasitics.py`,
      `system_montecarlo.py`, `system_sensitivity.py`, `system_compare.py`,
      `system_report.py`, `report.py`, `part_application.py`,
      `gui/widgets.py`.
      **Implementation:** use `functools.singledispatch` (or an explicit
      type→operations registry), not a bare `typing.Protocol`: a Protocol does
      not remove `isinstance` dispatch. Centralise `branches(design)`,
      `replace_branches(design, circuits)`, `design_kind(design)` and, where
      useful, `specs(design)`/`labels(design)`. Preserve branch labels and order
      because BOM/report rows depend on them. Migrate in two phases:
      (a) `system_rebuild`, `system_snap`, `system_parasitics`;
      (b) MC, sensitivity, compare, report, part application and GUI.
      Do not change dataclasses, project JSON or public function signatures.
      **Tests:** new `tests/unit/test_system_ops.py` with a parameterised matrix
      over `DiplexerDesign`, `BandDiplexerDesign`, `DuplexerDesign` and
      `MultiplexerDesign`: branch count/order/labels, replace round-trip,
      unsupported type error. Keep `test_system_snap.py`,
      `test_system_parasitics.py`, `test_system_montecarlo.py`,
      `test_system_sensitivity.py`, `test_system_compare.py`,
      `test_system_report*.py` and the system GUI smoke tests green. Add a
      meta-test asserting every member of the `SystemDesign` union is
      registered, so a new type fails fast.
      **Acceptance:** migrated modules no longer branch on concrete system
      types outside the dispatch module; a new system type only needs a new
      dataclass plus its registrations in `system_ops.py`; branch labels/
      metrics/BOM output are unchanged; full suite green.
      **Risk/rollback:** medium. `BandDiplexerDesign` is a separate dataclass,
      not a `DiplexerDesign` subclass, so registration order must be explicit.
      Snapshot the current system report/BOM output before migrating and compare
      after. Roll back phase by phase if a consumer still needs local dispatch.
      **Docs:** `CHANGELOG.md`; short `ADR-057-system-design-dispatch.md`
      documenting the registry and the “no OO hierarchy” decision.
      - 2026-12-09: implemented `services/system_ops.py` with `kind`,
        `branches`, `specs`, `branch_analyses`, `port_labels`,
        `with_branches`, `metrics_snapshot`, `default_isolation_target`,
        `isolation_curve` and both rebuild helpers. `system_rebuild.py` is now
        a compatibility façade. Migrated snap, parasitics, Monte-Carlo,
        sensitivity, compare, report, BOM/part application and the system
        dialogs. Added `test_system_ops.py` (21 matrix/edge cases); all system
        tests remain green.

- [x] **ARCH-07 — Extract `MainWindow` export/project/measurement
      controllers** · P1 · M–L · order 7
      **Why:** `MainWindow` is 2,985 lines/137 methods and changed 105 times in
      the last 12 months. Export, project and measurement actions are
      self-contained blocks that reopen the same file for unrelated changes;
      extracting them reduces the per-feature blast radius without rewriting
      the analysis/undo core.
      **Scope:** `src/filterdesk/gui/main_window.py`; new
      `src/filterdesk/gui/controllers/export_controller.py`,
      `project_controller.py`, `measurement_controller.py` (or an `actions/`
      package).
      **Implementation:** phase 1, export: move `_export_title`,
      `_export_smith_chart`, `_export_csv`, `_export_touchstone`,
      `_export_spice`, `_export_asc`, `_export_qucs` and `_export_build_sheet`
      into `ExportController(session, parent, …)`; `MainWindow` keeps the menu
      actions as thin delegates. Phase 2, project: `_open_project*`, recent
      projects, new/rename, save/save-as/write. Phase 3, measurements:
      `_import_*`, `_store_measurement`, `_use_measurement`, details, export,
      tune, delete, clear. Controllers receive explicit callbacks for UI
      refresh, undo reset, status text and re-analysis; they must never import
      `MainWindow` or reach back into its widgets. Do **not** move
      `_run_analyze`, `_run_synthesize*`, undo/redo, plot panels or spec/sweep
      UI in this task.
      **Tests:** existing `tests/unit/test_gui_smoke.py`,
      `test_gui_qtbot.py`, `test_project_session.py` and import/export tests;
      add focused controller tests with a stub session/window and `tmp_path`:
      export calls the right IO function, project save/load round-trips,
      measurement add/use/delete updates the session, and menu `QAction`
      triggers still reach the controller. Mock dialogs and file pickers.
      **Acceptance:** `MainWindow` no longer owns the moved method bodies
      (delegates only); at least ~500 lines leave `main_window.py` across the
      three phases; no behavior change in menus, undo stack or session state;
      all GUI tests green on offscreen Qt.
      **Risk/rollback:** medium. Qt signal/slot ownership and dialog parent
      lifetimes are the main hazards; migrate one phase per PR and keep thin
      wrappers until tests pass. Do not extract analysis/undo at the same time.
      - 2026-12-10: implemented `ExportController`, `ProjectController` and
        `MeasurementController`; `MainWindow` keeps thin delegates for the
        existing API. Export title/build-sheet helpers moved with the export
        controller. `main_window.py` 2,985 → 2,517 lines at extraction
        (2,584 after the later analysis fixes); GUI smoke, project, export,
        build-sheet and NanoVNA tests remain green.

- [x] **ARCH-08 — Split `widgets.py` by dialog domain** · P1 · M · order 8
      **Why:** `gui/widgets.py` is 6,021 lines and holds 30 `QDialog` classes,
      with 89 changes in the last 12 months. It is a navigation and merge hotspot.
      **Scope:** `src/filterdesk/gui/widgets.py` and new
      `gui/dialogs/{systems_design,systems_analysis,magnetics,measurements,calculators,reports}.py`
      (exact grouping may be adjusted; keep shared helpers in
      `gui/dialogs/common.py`).
      **Implementation:** move dialog classes by domain, keeping behavior and
      imports unchanged. Leave `widgets.py` as a re-export shim for at least one
      release so every existing `from filterdesk.gui.widgets import …` keeps
      working; update `main_window.py` imports gradually. Avoid moving
      `QDialog` base/helper code into a module that imports the dialogs
      (no cycles).
      **Tests:** `tests/unit/test_gui_smoke.py`, `test_gui_qtbot.py`,
      `test_gui_selectors.py`, dialog-specific tests (cavity, four-port,
      distributed, coupled-line, VNA); add an import-compatibility test that
      every previously public dialog is still importable from
      `filterdesk.gui.widgets`.
      **Acceptance:** no behavioral diff; each new dialog module stays below
      ~2,000 lines; the shim works; no new import cycles; offscreen GUI tests
      pass.
      **Risk/rollback:** low–medium (mechanical but import-heavy). Do it after
      or in coordination with ARCH-07 to avoid rebasing the same imports.
      - 2026-12-10: split into `gui/dialogs/{common,calculators,magnetics,
        measurements,reports,systems_analysis,systems_design}.py`; `widgets.py`
        is a ~90-line re-export shim. All dialog modules stay below ~2,000
        lines. Two tests that monkeypatched `widgets.QFileDialog`/`QInputDialog`
        now patch the reports module directly. Full GUI suite green.

- [x] **ARCH-09 — Generation token for analysis; stop using
      `QThread.terminate()`** · P1 · S–M · order 9
      **Why:** `_stop_thread()` calls `terminate()` after 500 ms for the
      analysis thread. `terminate()` can leave Python/Qt locks or state
      inconsistent; a late result can also overwrite a newer analysis.
      **Scope:** `src/filterdesk/gui/main_window.py`,
      `src/filterdesk/gui/workers.py`; tests in
      `tests/unit/test_worker_lifecycle.py` and GUI smoke tests.
      **Implementation:** increment an `_analysis_generation` counter whenever
      a new analysis starts, a project loads or the window closes; carry the
      generation through the worker/finished callback and ignore stale
      results/errors. On a new analysis, request interruption and let the old
      worker finish instead of terminating it; split `_stop_thread` or add an
      `allow_terminate=False` parameter for the analysis path so the generic
      helper does not terminate other workers by accident. Ensure the `QThread`
      reference and `deleteLater()` cleanup remain correct. Keep Monte-Carlo/
      optimizer cooperative cancellation as-is (they already check interruption).
      **Tests:** a slow fake worker followed by a second request; assert the
      first result is ignored and only the latest updates the session/plots.
      Monkeypatch `QThread.terminate` and assert it is not called on the
      analysis path. Keep `test_worker_lifecycle.py` coverage for close/cleanup
      and exceptions.
      **Acceptance:** no `terminate()` when superseding an analysis; stale
      results never mutate session/plots; no orphaned `QThread`; a last-resort
      terminate may remain only in the final application-exit path; GUI tests
      green.
      **Risk/rollback:** medium. Ensure the window keeps a reference until
      `finished` and that closing does not destroy a running thread. If a
      platform-specific hang appears, keep `terminate()` only in the final
      application-exit path, never when starting a new analysis.
      - 2026-12-10: added `_analysis_generation` and an active-thread set.
        Starting a new analysis requests interruption but never terminates the
        old worker; late results/errors are discarded. Close still uses the
        last-resort terminate for outstanding analysis threads. Added the
        stale-result regression test.
      - 2026-12-10: fixed the auto-run startup hang caused by lambda callbacks
        running in the worker thread. `_AnalyzeCallback` is a `QObject` with
        slots parented to the window, so results marshal back to the GUI
        thread. Added an auto-run completion regression test.

- [x] **ARCH-10 — Shared GUI/CLI analysis pipeline + parity tests** · P2 ·
      M–L · order 10
      **Why:** the CLI reimplements the synthesis → non-ideal → sweep →
      analysis → stress/harmonics/compliance/export sequence instead of using
      `DesignSession` (which is GUI state). Both frontends call the same engine
      functions, so the duplication is orchestration/option mapping, not
      physics; the risk is silent option drift, not a second numerical model.
      **Scope:** new `src/filterdesk/services/analysis_pipeline.py` (or
      `application/analysis.py`); `src/filterdesk/cli/commands/core.py`;
      `src/filterdesk/gui/main_window.py` after ARCH-07.
      **Implementation:** extract pure, Qt-free/argparse-free functions:
      `prepare_analysis(spec, options)` and `run_analysis_pipeline(...)`
      returning the circuit, sweep, `AnalysisResult`, stress, harmonics,
      compliance and the data needed by exporters. CLI maps argparse → options
      and formats; GUI calls the same pipeline in its worker and stores the
      result in `DesignSession`. Do not force the CLI through `DesignSession`
      and do not introduce `AnalyzeDesign`/`ExportDesign` classes solely for
      ceremony. Start with the `analyze` path; leave export formatting for a
      follow-up.
      **Tests:** new `tests/unit/test_analysis_pipeline.py` for spec/options,
      non-ideal, stress, harmonics and compliance; a parity test that runs the
      same spec/options through the pipeline and `main(["analyze", …,
      "--json"])` and compares S-parameters/metrics within tolerance. Keep
      `test_cli_coverage.py`, `test_analysis.py`, `test_compliance.py`,
      `test_stress.py` and `test_harmonics.py` green.
      **Acceptance:** the migrated analysis path has one orchestration function
      used by GUI and CLI; a parity test fails if either frontend changes a
      default; no stateful session is imposed on the CLI.
      **Risk/rollback:** medium–high because it touches both frontends. Do it
      last, behind the parity test, and keep the old CLI path until the new one
      is green. If parity is not a product requirement, close this item as
      “not planned” rather than building a speculative use-case layer.
      **Docs:** `CHANGELOG.md`; `docs/DEVELOPMENT_BLUEPRINT.md` if the new
      pipeline becomes the documented entry point.
      - 2026-12-10: implemented `services/analysis_pipeline.py` with
        `AnalysisOptions`, `AnalysisBundle`, `prepare_synthesis`,
        `build_sweep`, `analyze_prepared`, `run_analysis_pipeline` and the
        stress-frequency helpers. The CLI maps args through
        `analysis_options_from_args` and uses the pipeline; the GUI worker
        uses `analyze_prepared`. Added ADR-058 and a CLI JSON ↔ pipeline parity
        test covering samples, derived metrics, non-ideal options, stress,
        harmonics and compliance.

#### Not in this batch (parked from the review)

These are real findings but are deliberately not scheduled now; do them
opportunistically when touching the area, not as a dedicated refactor.

- **M2 — dB/C0/`ABCD→S` centralisation (P2, S/M):** use the canonical
  `abcd_to_s` when the coupled-line path is touched; move `C0` to one constants
  module; add explicit `amplitude_db`/`attenuation_db` helpers. Do not blindly
  replace every `20*log10`: some sites are attenuation and have different sign
  semantics.
- **M3 — `cli/parser.py` split (resolved 2026-12-10):** the 1,371-line
  `build_parser` is now a 41-line composer over `parser_common` plus
  `parser_{core,calculators,analysis,networks,systems}`.
- **M5 — `build_sheet` split (resolved 2026-12-10):** the 1,069-line module is
  now `models`, `rows`, `csv`, `markdown`, `html`, `html_shell` and `writers`;
  the HTML shell is shared with the system report.
- **A4 — `services` subdivision (P2, L):** low cohesion, but no GUI imports,
  no cycles and no runtime risk. Prefer creating boundaries for new code and
  moving old modules opportunistically; a mass move is churn without user value.
- **L2 — NFR-3 benchmark (P2, S):** the 2026-12-09 spot check measured 2–3 ms
  (ABCD) / 5–7 ms (scikit-rf) for 5 poles × 2048 points. Added
  `benchmarks/analysis_benchmark.py` on 2026-12-10; current median is ~1.2 ms
  (ABCD) / ~3.3 ms (scikit-rf). Regression guard only, not a gate.
- **M9 — lazy CLI imports (not scheduled):** measured no meaningful GUI startup
  gain (GUI already imports the same scientific stack). Keep the import graph
  clean if touching `__main__.py`, but do not treat it as a performance task.
- **i18n migration, autosave and `.lct`:** unchanged; not part of this batch.

### P1 — hardware validation (not a software-release gate)

- [ ] **VNA holdout (hardware):** run the two real captures through the new
      protocol and record calibration/reference-plane metadata. The tooling and
      synthetic holdout tests are ready. (M)
- [ ] **NanoVNA direct-import hardware validation:** test a NanoVNA-H/H4 on
      Linux/Windows, classic 101-point `sweep`, scan-mask fallback, disconnect
      handling and calibration provenance. Synthetic serial tests only so far.
      (M)

### P1 — QA depth (property-based, mutation, fault injection)

- [x] **Expand property-based tests:** extend the Hypothesis suite beyond
      `tests/unit/test_properties.py` to cover I/O and network invariants:
      Touchstone `.sNp` write/read round-trip, `SParameters` port renumbering,
      ABCD→S reciprocity, sweep-grid ordering/endpoints and project save/load
      round-trip. Keep example counts modest so the normal CI suite stays fast.
      (M)
      - Acceptance: each property has a clear invariant; a deliberate regression
        in the covered module makes at least one property fail; the suite stays
        within the current CI time budget.
      - 2026-12-02: added `tests/unit/test_properties_io.py` (5 properties,
        100 examples each; project round-trip at 30). Full suite 1579 passed,
        5 skipped.

- [x] **Expand mutation-testing scope:** add I/O/parsing and numerical modules
      to `[tool.mutmut]` one group at a time (`domain/units.py`,
      `io/touchstone/reader.py`, `io/touchstone/writer.py`,
      `io/native/project_io.py`, `analysis/derived.py`, `analysis/metrics.py`,
      `analysis/limits_eval.py`) with matching test selections. Keep the weekly
      workflow report-only; triage equivalent survivors as in the current
      baseline. (M/L)
      - Acceptance: the configured run still finishes inside the 45-minute
        workflow; `docs/mutation-testing.md` records the new score and survivor
        triage.
      - 2026-12-02: first group landed (`units`, Touchstone reader/writer) with
        `test_units.py`, `test_touchstone_reader.py` and
        `test_fault_injection.py`: **500/551 killed (90.7 %)**, 0 without tests;
        all 51 survivors triaged as equivalent/low-risk.
      - 2026-12-02: second group landed (`project_io`, `derived`, `metrics`,
        `limits_eval`) with `test_project_session.py`, `test_derived.py`,
        `test_metrics.py`, `test_limits_eval.py`, `test_phase3_ux.py` and
        `test_design_sweep.py`: **292/334 killed (87.4 %)**, 0 without tests;
        all 42 survivors triaged as equivalent/low-risk. Combined new groups:
        **792/885 killed (89.5 %)**.
      - 2026-12-02: full twelve-module run **2413/2567 killed (94.0 %)**, 154
        survivors (61 original + 51 I/O + 42 analysis), 0 without tests; local
        run ~4.5 min with two children, inside the 45-minute workflow.

- [x] **Add targeted fault-injection tests:** inject faults at real boundaries
      (filesystem, Touchstone/project parsing, NanoVNA serial, worker threads
      and cancellation) and assert a clean user-facing error or cancellation
      instead of a crash/hang. Prefer pytest fakes and `monkeypatch` over a new
      fault-injection framework. (M)
      - Acceptance: unreadable/truncated files, serial open/write/timeout
        failures, worker exceptions and cancellation are deterministic and run
        in CI; no partial state or orphaned thread remains after a fault.
      - 2026-12-02: added `tests/unit/test_fault_injection.py` for unreadable,
        truncated and malformed Touchstone/project files plus NanoVNA sync,
        command-read and close faults. Worker-exception and cancellation cases
        were already covered by `test_worker_lifecycle.py`/Monte-Carlo/VNA
        cancellation tests. GUI-close-during-work remains in the GUI-stability
        job.

### P1 — validation / model depth

- [ ] **High-flux thermal validation:** replace low-flux μ'' estimates with vendor
      high-flux curves or measurements; validate FT140/FT240 temperature rise. (M/L)
      - 2026-10-28 audit: Fair-Rite's public power-loss-vs-flux curves cover
        power mixes (61/77/78/80/85); 31/43/52 are suppression mixes without
        public high-flux curves. Do not invent coefficients; wait for measured
        data or vendor curves.
      - 2026-10-28 guard: 31/43/52 now report thermal as not evaluated; only 61
        keeps the estimated low-flux thermal model.
- [x] **Guanella multi-line:** integer 1:N² Guanella ratios now use an explicit
      N-line parallel/series network.
- [x] **1:4 Ruthroff depth:** equal-delay bootstrap ABCD; other ratios remain
      first-order.
- [x] **Choke common-mode estimate:** series-choke `Zcm` and attenuation at
      `f_min` are reported separately from the differential 2-port.
- [x] **Choke common-mode sweep:** five-point `Zcm`/attenuation table and CLI
      JSON, separate from the differential 2-port.
- [x] **Mixed-mode 3-port + Guanella SPICE:** block-diagonal `Sdd/Scc`, GUI/CLI
      reporting and ngspice-validated Guanella differential export.
- [x] **N-port core:** S-matrix container, port renumbering, termination,
      parallel branch combination, generic `.sNp` I/O and CLI (ADR-027).
- [x] **Diplexer v1:** LPF+HPF synthesis, 3-port combination, metrics and
      `.s3p` export (ADR-028).
- [x] **Diplexer GUI:** Tools dialog with metrics, sample table and exports.
- [x] **BPF+BPF diplexer:** independent passbands, overlap validation, CLI and
      GUI mode (ADR-029).
- [x] **LC TX/RX duplexer:** common antenna port, TX/RX isolation metrics,
      target search, CLI and GUI mode (ADR-030).
- [x] **Multi-band multiplexer:** labelled BPF branches, triplexer GUI/CLI,
      per-band metrics and `.s4p` export (ADR-031).
- [x] **Designer layout/plot:** mode-specific row visibility, compact common
      fields, fixed mid-button visibility and a Magnitude tab.
- [x] **Designer schematics:** branch Schematic tabs reusing the main ladder view.
- [x] **System BOM/build sheet:** branch-column BOM, system metrics and
      Markdown/CSV/HTML export in the designer and CLI.
- [x] **System E-series snap:** reanalyze branches after snap so metrics,
      schematic and BOM stay consistent (ADR-032).
- [x] **System parasitics:** finite Q/DCR/Cp/SRF/ESR/ESL with combined
      reanalysis and BOM consistency (ADR-033).
- [x] **N-band multiplexer:** dynamic GUI band table, dynamic plot/schematics
      and general `multiplexer --band` CLI.
- [x] **System project persistence:** versioned `.fdsys.json` save/open with
      configuration-only storage (ADR-034).
- [x] **Schematic image export:** current branch to PNG/SVG/PDF with a
      printable light style.
- [x] **Component catalog v1:** real MPN starter set, GUI/CLI search, JSON
      import/export and source/provenance notes (ADR-035).
- [x] **Manufacturer Q/ESR models:** optional frequency curves, persistence,
      ABCD application to simple L/C and composite warning (ADR-048).
- [x] **Example model library:** Coilcraft 0603CS Q curves from the public
      datasheet; Murata catalog-only; import instructions.
- [x] **System sensitivity:** deterministic ±delta ranking of isolation/IL/OOB
      impact in GUI and CLI (ADR-036).
- [x] **System Monte Carlo:** tolerance/yield with uniform/normal draws and
      isolation/IL/OOB criteria (ADR-037).
- [x] **System report:** standalone HTML with metrics, magnitude plot,
      schematics, BOM and notes.
- [x] **Direct PDF report:** Qt PDF rendering of the same standalone report.
- [x] **Monte Carlo CLI:** `--montecarlo`/`--mc-*` flags on system commands.
- [x] **BOM part assignment:** automatic/manual real-part mapping with MPN and
      package in BOM/report (ADR-038).
- [x] **Apply assigned parts:** simple L/C values + available parasitics
      reanalyzed; composite limitations reported (ADR-039).
- [x] **System measurement compare:** 2-port VNA path captures with
      terminated unused ports (ADR-040).
- [x] **Composite non-ideal LC:** series/parallel resonator DCR/SRF/ESR/ESL
      with project persistence (ADR-041).
- [x] **NanoVNA direct import:** independent serial client, S11/S21 sweep,
      scan fallback and measurement provenance (ADR-042). Hardware validation
      remains a P1 hardware-validation item.
- [x] **General N-port connection:** arbitrary port-pair connection and 2-port
      cascade with a wave-domain solver (ADR-043).
- [x] **Circulator/isolator models:** first-order ideal 3-port/2-port blocks
      with GUI/CLI export (ADR-043).
- [x] **Cavity coupling matrix (phase 1):** all-pole Butterworth/Chebyshev-I
      BPF, `k`/`Qe` table, finite-Qu response, `filterdesk cavity` `.s2p`
      export and **Design → Cavity filter…** dialog/plot (ADR-051). Electrical
      only; physical model remains phase 2.
- [x] **Cavity physical geometry (phase 2A):** first-order coaxial λ/4/λ/2
      dimensions, tuning gap, conductor/dielectric Q and estimated insertion
      loss, with `--physical`/JSON and **Physical dimensions…** (ADR-052).
- [x] **Cavity coupling calibration (phase 2B.1):** monotonic
      `dimension_mm,quantity,value` tables, k/Qe inversion,
      `filterdesk cavity-calibrate` and **Coupling calibration…** GUI (ADR-053).
      Uses user EM/VNA data; real validation remains open.
- [x] **Cavity coupling calibration GUI:** load the CSV, show target/dimension
      table and curve plot, export JSON.
      - 2026-12-02 implemented with the estimated-confidence badge.
- [ ] **Cavity EM/VNA validation (phase 2B.2):** real iris/loop data, EM
      coupling, hardware validation and tuning protocol. Do not invent
      dimensions or claim validation. (L)
- [x] **Ruthroff 1:4 SPICE:** single bootstrap TEM line, floating load and
      ngspice low-frequency check.
- [x] **4-port asymmetry metrics (phase 1):** amplitude/phase imbalance,
      CMRR, mode conversion and differential IL/RL from `.s4p` data, with a
      CLI summary and GUI Asymmetry tab (ADR-054).
- [ ] **Asymmetric 4-port physical/EM model (phase 2):** physical device model
      and EM/VNA validation remain future work. (L)
      - 2026-10-29 v0.30.0: added the `.s4p` mixed-mode transform and CLI
        (`Sdd/Sdc/Scd/Scc`); v0.31.0 adds the GUI import/table.
      - 2026-12-03: asymmetry/mode-conversion metrics landed; no physical
        asymmetric model yet.
- [x] **Distributed netlist v1:** line/stub elements are integrated into the
      domain, ABCD/skrf, project v2, BOM and an experimental order-1–3 LP
      synthesis. Full response coverage, higher orders, stub-only LP/Kuroda
      topologies and EM remain future work. (L)
- [x] **Installed-package regression:** CI now exercises Linux bundle/AppImage
      and the installed Windows app headlessly; see `docs/packaging.md`. (M)

### P1 — distribution / UX completeness

- [x] **Debian/Ubuntu `.deb` package (amd64):** build a self-contained package
      (Python, Qt and the scientific stack bundled, like the AppImage) targeting
      Ubuntu 22.04+/Debian 12+ (glibc 2.35 baseline), built in CI and attached
      automatically to the tag-triggered GitHub release as
      `FilterDesk-<ver>-amd64.deb`. Install to `/opt/filterdesk` with a
      `/usr/bin/filterdesk` symlink, a `.desktop` entry and the app icon;
      package name `filterdesk`, license Apache-2.0, maintainer
      "FilterDesk contributors" with the GitHub repository URL (no email).
      Add a clean-container install/uninstall check to the release workflow.
      Out of scope for now: `arm64`; macOS packaging is deferred (needs
      signing/notarization decisions). (M)
      - 2026-10-28 released in v0.26.0: `packaging/debian/build_deb.sh` and
        `verify_deb.sh`; release/acceptance workflows build the `.deb` and run
        install/self-test/removal in `ubuntu:22.04`.

- [x] **Unify Band Preset and HF band wizard:** replace the
      `Design → Band preset…` dialog with a single band-filter wizard (e.g.
      `Design → Band filter wizard…`) covering every preset kind
      (LPF/HPF/BPF/BSF) and the AM/FM broadcast rejection bands, with two modes:
      **Quick** (today's fixed Chebyshev-I order-5 preset) and **Guided**
      (requirements → candidate-order table → apply), keeping the optional E24
      snap. Chebyshev-I only for now. Requirements per kind: LPF/HPF use
      pass/stop edges + max IL/ripple + min attenuation; BPF uses the allocation
      as passband + guard + max IL/min attenuation; BSF/notch (including AM/FM)
      uses the allocation as stopband + guard + max IL/min attenuation. TX LPF
      candidates also report harmonic rejection at 2f/3f. Keep the order search
      2…12 and odd orders for equal ports (avoid the ideal T1). Update the
      Design menu, i18n, manual and tests; remove the old Band Preset dialog and
      menu action. (M/L)
      - Acceptance: every band×kind combination produces a valid spec/candidate
        table; Quick matches today's preset; Guided selects the lowest valid
        order; AM/FM notches included; the existing HF receive-BPF workflow is
        preserved as Guided BPF.
      - 2026-10-28 implemented in v0.27.0; the service supports all 52
        band×kind defaults, with LPF/HPF harmonic readout and odd-order BPF/BSF.
      - 2026-10-28 v0.27.1: the GUI restricts AM/FM broadcast presets to
        Band-stop (notch); the wizard now applies its band sweep to the visible
        range controls and restores them on undo.
      - 2026-10-28 v0.28.0: added 2 m, 1.25 m (Region 2) and 70 cm presets.
      - 2026-10-28 v0.28.1: wizard snap uses preserve-resonance strategy,
        offers E24/E48/E96 (E96 default above 100 MHz) and warns on degradation.
      - 2026-10-28 v0.28.2: one-shot plot auto-fit after deliberate synthesis,
        wizard apply, scale or project load; manual zoom is kept for tuning.

- [x] **Automatic sweep fit:** suggest a plotting range per filter kind
      (e.g. HPF 140 MHz ≈ 50 M–1 G), including harmonic coverage for TX LPF,
      and apply it only when the user has not customized the range (explicit
      **Auto** mode or equivalent). Preserve custom ranges used for VNA,
      limits and saved projects; update UI/session together and cover
      redo/undo. Keep the wizard's band-specific range. (M)
      - 2026-10-28 v0.29.0: Auto checkbox, suggested ranges per response,
        wizard band sweep preserved, custom ranges kept when Auto is off.
      - 2026-10-29 v0.29.1: Auto view also refits when a new result has a
        different frequency span; same-span reanalysis keeps the zoom.

- [x] **Menu/toolbar font consistency:** menu bar, menus and toolbar follow the
      selected font size, with the Qt-drawn menu bar on Windows to avoid the
      native-font mismatch. Covered at all four presets. (S)
      - 2026-11-06 implemented with explicit chrome-font sync and regression
        test.
- [x] **Live font-size application and plot scaling:** applying **Edit →
      Preferences → Font size** refreshes schematic labels and pyqtgraph
      titles, axes, ticks and legends without restart. (M)
      - 2026-11-06 implemented with live application and plot-font refresh.

- [x] **Cavity filter GUI:** **Design → Cavity filter…** dialog with the
      coupling matrix/`k`/`Qe` table, response plot and `.s2p` export; reuses
      `services/cavity.py`. (M)
      - 2026-12-02 implemented with auto sweep, optional Qu, S11/S21 plot and
        Touchstone export.

### P2 — export validation

- [ ] **LTspice external validation (Qucs complete):** open representative
      `.asc` files in LTspice and confirm syntax, transformer ratio orientation
      and node mapping. (M)
      - 2026-10-30: added structural validation for `.asc`/`.sch` and a
        LP/HP/BP/BS matrix.
      - 2026-12-02: Qucs half validated with Qucs-S 26.2.0 (AppImage) and
        QucsatorRF. Series- and shunt-first LP/HP/BP/BS, elliptic and 50→75 Ω
        schematics convert and simulate within **4e-8 dB** of ABCD; `Tr`
        `T = Np/Ns` confirmed. Optional `test_qucs_external.py` reproduces it
        with `QUCS_S`/`QUCSATOR` set.
      - 2026-12-02: reclassified P0 → P2. The portable `.net`/SPICE path is
        already validated with MNA and ngspice; `.asc` is a graphical
        convenience and LTspice is not installed here.

### P2 — data / ergonomics

- [x] **Distributed SPICE export:** microstrip lines and stubs now export as
      lossless SPICE `T` elements, with open/short stub terminations; LTspice
      `.asc`/Qucs remain unsupported.
- [x] **Distributed LP orders 4–5:** bounded numerical fit with strict
      passband/stopband gates (released in v0.88.0).
- [x] **Guanella multi-line model:** integer 1:N² ratios use an explicit N-line
      parallel/series network (post-v0.13.0).
- [x] **1:4 Ruthroff and choke common-mode estimate:** equal-delay bootstrap
      network plus separate `Zcm`/attenuation (post-v0.14.0).
- [x] **ABCD edge cases:** exact open/short/resonant arms are clamped to finite
      stand-ins; stress handles an open shunt without warnings.
- [x] **Winding realism:** DCR low/high, leakage and the selected option are
      persisted and shown in GUI/CLI/BOM.
- [x] **QA hardening:** SciPy independent LP/HP/BP/BS oracle, semantic
      diagram/SVG checks, Smith image baseline, `docs/qa-matrix.md`, local
      Markdown link/anchor, ADR-index and release-version consistency checks,
      plus `spec_update` (94 %), `system_compare` (100 %), `nanovna` (100 %) and
      manufacturer CSV error/header/line-message coverage.
- [x] **CLI package split:** parser, options/output helpers, system helpers and
      five command groups under `filterdesk/cli/`; `__main__.py` is a thin
      registry dispatcher, with dispatch/alias tests and import-layer contracts.
- [x] **Microstrip dispersion:** Kirschning-Jansen `eeff(f)`/`Z0(f)` for line and
      stub analysis.
- [x] **Open-end fringing:** Hammerstad open-stub length correction.
- [x] **Coupled-line BPF electrical synthesis:** narrowband J-inverter BPF with
      even/odd impedance table, GUI/CLI and `.s2p` export (ADR-044).
- [x] **Coupled-microstrip geometry:** quasi-static width/gap fit, substrate
      selection and warnings (ADR-045).
- [x] **Conceptual layout sketches:** edge-coupled, hairpin and interdigital
      SVG preview/export (ADR-046).
- [x] **DXF geometry handoff:** `TOP_COPPER`/`BOARD_OUTLINE` layers for external
      EM/CAD (ADR-047).
- [x] **Routed hairpin + DRC/Gerber:** connected hairpin resonators, width/gap/
      board-margin DRC, RS-274X copper/outline Gerbers and Excellon drill
      export (ADR-049).
- [x] **Interdigital via routing:** alternating shorting vias, via annular/
      clearance DRC, copper flashes and drill holes. EM validation remains
      pending.
- [x] **Routed edge-coupled layout:** staggered parallel half-wave lines with
      per-section gaps, DRC/Gerber/drill export, GUI/CLI and ADR-050.
- [x] **Distributed high-pass stub synthesis (phase 1):** λ/8 series-open /
      shunt-short stub prototype fitted to the lumped HP, with ABCD/skrf/SPICE
      checks and CLI/GUI support (ADR-055).
- [x] **All-shunt HP microstrip prototype (order 3):** series lines + shunt
      short stubs, numerically fitted in the Kuroda-style topology and exposed
      through `--realization shunt` and the distributed-dialog realization
      selector (background worker).
- [x] **Formatting baseline:** applied `ruff format` across `src/`, `tests/`
      and `packaging/` and enforced `ruff format --check` in CI. (S)
- [x] **All-shunt HP order 5 (exact optimum-distributed):** five shunt short
      stubs `theta_c = 35°`, four lines `2 theta_c`, Hong & Lancaster 0.1 dB
      table with linear interpolation; passband error <= 2 dB, >= 20 dB at
      `0.5 f_c`, ripple <= 1 dB and RL >= 10 dB with microstrip loss. GUI/CLI
      selector and background worker; order-3 numerical fit retained.
      - 2026-12-03 implemented. A symbolic Kuroda transform for a high-pass
        series capacitor requires an ideal transformer, so the exact
        transformer-free route is optimum-distributed, not Kuroda.
- [ ] **Distributed HP EM/hardware validation:** validate the order-3 and
      order-5 all-shunt boards with EM/VNA, including via/tee discontinuities,
      substrate tolerances and harmonic passbands. Do not claim hardware
      validation from the ideal TEM model. (L)
- [x] **Taskbar/menu icon association:** set the Qt desktop-file app ID, add
      `StartupWMClass`/`StartupNotify`, install app-ID icons at 64/256/512 px
      plus SVG, and refresh icon/desktop caches from the `.deb`. This fixes the
      generic gear icon on Ubuntu 24.04/GNOME Wayland. (S)
- [x] **Ham-oriented practicality estimate:** estimate board length/width,
      grounded via count and narrowest trace for microstrip circuits; return
      `ok`/`caution`/`impractical` with construction warnings and alternatives.
      Show it in the distributed dialog, CLI JSON/text and build-sheet notes.
      The order-5 all-shunt HP at 100 MHz is flagged impractical (~1.3 m);
      at 1 GHz it is practical. Guidance only, not layout/DRC/EM. (S)
      - 2026-12-03 implemented with HF/lumped/coax suggestions and tests.
- [ ] **Distributed synthesis depth (phase 2):** all-response distributed
      design, step discontinuities, hairpin/interdigital layout and hardware
      validation. (L)
      - 2026-10-28 spike: shunt-only unit-element/stub topologies reproduce a
        low-order BP passband numerically but not the stopband; HP/BS fail
        because they require series stubs (Kuroda) or coupled lines. Do not ship
        HP/BP/BS until series-stub/Kuroda support and a stopband gate exist.
      - 2026-10-28: deferred. The analytic lambda/4 shunt-stub BP also failed the
        stopband gate (lower selectivity than the lumped BP); IL limits do not
        fix it. Revisit only with coupled-line or lambda/2 resonator synthesis.
      - 2026-12-03: series-stub support, order-3 numerical all-shunt and
        order-5 exact optimum-distributed all-shunt landed; EM/hardware
        validation remains.

- [x] Confirm the estimated FT114/FT140-31 AL values and add more 31/52/61 core
      sizes with vendor-consistent material data. (M)
- [x] Persist the selected winding option in project/BOM notes.
- [x] Add DCR/leakage estimates per winding option (DCR at 20 °C; leakage from
      the coupling model).

### Parked by design

- Even-order elliptic synthesis (needs general unequal-R Darlington/Cauer).
- `.lct` import (no reliable oracle).
- Mid-ladder transformers/baluns (boundary insertion only).
- Full EM/3-D or coupled-inductor modeling.
- Physical winding drawings (removed; not considered reliable).

---

## 94. Guided tutorials and examples

- [x] Bilingual **Help → Tutorials…** dialog with 40 m RX, 80 m TX LPF and
      2 m diplexer/VNA walkthroughs.
- [x] **Design → Guided build…** section with construction guides: 80/40/20/10/
      6 m/2 m/70 cm TX LPF, 80/40/20/10/6 m RX BPF, 1:1 choke/1:4 balun,
      2 m/70 cm coax stub and 2 m LPF+HPF diplexer. Guides can load a
      specification, open an example or open the matching tool, and export the
      build sheet when available.
- [x] Build sheets link back to the matching guide (filter specs and the 2 m
      diplexer) with a **Build guide** note.
- [x] Copyable CLI commands per tutorial.
- [x] Ready-to-open example projects with **Open example**.
- [x] **File → Open example** submenu with bilingual titles.

## 95. Ham-radio onboarding and discoverability

- [x] README/manual onboarding sections for radio amateurs: first-five-minute
      path, common tasks, glossary, Spanish introduction and natural search
      terms.
- [x] Package metadata description/keywords include amateur radio, homebrew,
      toroid, balun and VNA.

## 96. Maintenance rule

Every change must update, in the same commit:

1. `docs/BACKLOG.md` — status/checkboxes, test count, GUI/CLI paths.
2. `docs/user-manual.md` — user-facing workflow and limits.
3. `CHANGELOG.md` — user-visible changes, especially release entries.
4. `README.md` — feature bullets when the visible feature set changes.
5. Tests, i18n and `docs/validation-matrix.md` when models/validation change.
