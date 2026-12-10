# FilterDesk User Manual

FilterDesk is an open-source desktop application for the synthesis and analysis
of **passive lumped-element LC filters**. This manual is written for people who
want to *design filters*, not for people reading the source code.

**Contents**

1. [Introduction](#1-introduction)
2. [Installing and launching](#2-installing-and-launching)
3. [Core concepts](#3-core-concepts)
4. [Quick start: your first filter](#4-quick-start-your-first-filter)
5. [The graphical interface](#5-the-graphical-interface)
6. [Design workflows (GUI)](#6-design-workflows-gui)
7. [Markers and limits](#7-markers-and-limits)
8. [Measured data and comparison](#8-measured-data-and-comparison)
9. [Saving, opening, and exporting](#9-saving-opening-and-exporting)
10. [Command-line reference](#10-command-line-reference)
11. [File formats](#11-file-formats)
12. [Approximation families reference](#12-approximation-families-reference)
13. [Units and notation](#13-units-and-notation)
14. [Troubleshooting and FAQ](#14-troubleshooting-and-faq)
15. [Model confidence and limitations](#15-model-confidence-and-limitations)
16. [Known limitations](#16-known-limitations)
17. [License](#17-license)

---

## 1. Introduction

FilterDesk turns a short list of requirements — response type, cutoff frequency,
impedances, ripple/attenuation targets — into a **ladder of inductors and
capacitors**, then shows you how that ladder actually behaves across frequency.

### Project author

FilterDesk is designed and maintained by **LU2EFI**, an amateur radio operator,
for the ham radio and RF homebrew community.

Typical uses:

- Design an LC filter to a classic approximation (Butterworth, Chebyshev,
  elliptic, Bessel, …).
- See the magnitude, VSWR, group delay, and Smith-chart response.
- Replace ideal values with **standard E-series** parts.
- Study how component **tolerances** and real-world **parasitics** affect the
  response (Monte-Carlo and non-ideal models).
- **Optimize** component values to satisfy a passband/stopband mask.
- Export to **Touchstone**, **CSV**, a **SPICE netlist**, or an image, and compare
  simulation against measured data.

Everything is available both in the **GUI** and from the **command line**, so you
can script designs and regression-test them.

### Who this manual is for

This manual assumes you want to design, build or measure a real filter. It does
not assume a mathematics background. Each workflow starts from a practical
requirement (band, rejection, impedance, power) and explains the result,
including its model confidence and limitations.

### If you are a radio amateur

FilterDesk is aimed at **ham radio homebrew, repair, antenna and station
projects**. A good first path is:

| What you want | Where to start |
| --- | --- |
| Receive band-pass for 160 m–70 cm | **Design → Band filter wizard…** → Guided → Band-pass |
| Transmit low-pass for an HF/VHF/UHF rig | **Design → Band filter wizard…** → Quick → Transmit LPF |
| Reject AM or FM broadcast | **Design → Band filter wizard…** → Band-stop |
| 1:1 choke, 1:4 balun, 1:49 unun | **Tools → Transformer / balun / unun…** |
| Analyze a measured 4-port balun | **Tools → 4-port mixed-mode…** |
| Combine low/high bands into one antenna port | **Tools → Diplexer / multiplexer designer…** |
| Share an antenna between TX and RX | **Tools → Diplexer / multiplexer designer…** → Duplexer TX/RX |
| Look up a real capacitor/inductor MPN | **Tools → Component library…** |
| Combine three bands into one port | **Tools → Diplexer / multiplexer designer…** → Triplexer (3 bands) |
| Toroid or air-core coil | **Tools → Coil calculator…** |
| PCB microstrip/stub/quarter-wave | **Tools → Microstrip line…** |
| Coax stub notch for VHF/UHF | **Tools → Coaxial stub notch…** |
| LP/HP distributed filter | **Design → Distributed microstrip realization…** |
| Coupled-line bandpass filter | **Design → Coupled-line BPF…** |
| Compare a built filter with a VNA | **File → Import → Touchstone…**, then **Design → Tune to VNA measurement…** |
| Read a NanoVNA directly | **File → Import → NanoVNA sweep…** |
| Produce a BOM/build sheet | **File → Export → build sheet / BOM…** |

You do not need to know the synthesis theory to begin: choose the band, use the
wizard or preset, press **Synthesize + Analyze**, then inspect the response and
the model status. The **Help → Model confidence** window explains what is
validated, estimated or experimental.

---

## 2. Installing and launching

### Prebuilt bundles

Download the file for your platform from the
[Releases page](https://github.com/fsclavo/filter-desk/releases):

| Platform | File | Notes |
| --- | --- | --- |
| Windows | `FilterDesk-<ver>-windows-x86_64-setup.exe` | installer (Start Menu/Desktop shortcuts) |
| Windows | `FilterDesk-windows-x86_64.zip` | portable bundle |
| Linux | `FilterDesk-x86_64.AppImage` | single-file app, **glibc ≥ 2.35** (Ubuntu 22.04+) |
| Linux | `FilterDesk-linux-x86_64.tar.gz` | portable bundle |
| Debian/Ubuntu | `FilterDesk-<ver>-amd64.deb` | system package; `sudo apt install ./FilterDesk-<ver>-amd64.deb` |

The launcher is **GUI-first**: double-click it, or run it with no arguments, to
open the desktop application. Passing command-line arguments (for example
`FilterDesk --version`) runs the CLI.

### From source

Requires Python **3.12+** and either [`uv`](https://docs.astral.sh/uv/)
(recommended) or `pip`.

```bash
git clone https://github.com/fsclavo/filter-desk.git
cd filter-desk
uv sync
uv run filterdesk --version
```

With `pip`:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install .
```

### Launching

```bash
uv run filterdesk gui      # desktop application
uv run filterdesk --help   # list of CLI commands
```

On a headless machine (no display), the GUI tests and batch use require an
offscreen Qt backend: set `QT_QPA_PLATFORM=offscreen` in the environment.

---

## 3. Core concepts

**Specification.** A filter is described by a *specification*: the approximation
family, the response (low/high/band-pass/band-stop), the order, the cutoff or
band, the source/load impedances, and family-specific parameters (ripple,
stopband attenuation, m-derived parameter). See
[File formats](#11-file-formats) for the exact fields.

**Synthesis vs. analysis.** *Synthesis* computes the component values (the
circuit) from the specification. *Analysis* computes the frequency response of a
circuit. In the GUI you normally do both at once with **Synthesize + Analyze**.

**Order.** The filter order is the number of reactive elements (L/C) in the
ladder. Higher order gives a steeper transition but more components and loss.

**Cutoff convention.** The meaning of "cutoff" differs by family, and FilterDesk
labels it explicitly:

| Family | Cutoff definition |
| --- | --- |
| Chebyshev Type I, elliptic | **ripple-edge**: the edge of the passband ripple |
| Chebyshev Type II | **stopband-edge**: the edge of the stopband |
| Butterworth, Bessel, Gaussian, Legendre, constant-*k*, m-derived | **half-power (−3 dB)** |

**Band-pass/band-stop frequencies.** BP/BS filters are defined by a **center
frequency** and a **bandwidth**; internally the geometric center is used, so the
low/high edges satisfy `f_low · f_high = f_center²`.

**Impedances.** Source and load impedances may differ. The ladder is designed
for `Zs` and an **ideal output transformer** `T1` (`n = √(Zs/Zl)`) matches the
load, so the response is the exact equal-termination prototype response. See
[Known limitations](#16-known-limitations) for exports and even-order elliptic.

**Non-ideal parts.** Ideal inductors/capacitors can be converted to *non-ideal*
models that carry DCR/Q, parasitic parallel capacitance, ESR, and ESL.

**Tolerances.** Each component can have a per-part tolerance (±%) used by the
Monte-Carlo engine.

**Snapping.** Ideal values are rarely manufacturable; *snapping* rounds them to a
preferred number series (E6…E96).

---

## 4. Quick start: your first filter

1. **Launch** the app (`uv run filterdesk gui`). It opens with a working example:
   a 7th-order Chebyshev Type I high-pass at 140 MHz, 50 Ω / 50 Ω.
2. **Edit the specification** in the left **Specification** dock. For example,
   set *Response* to `Low-pass`, *Family* to `Butterworth`, and *Passband f /
   cutoff* to `10M`.
3. Press **Synthesize + Analyze** (`Ctrl+Return`) or the toolbar **Synthesize**.
4. Inspect the result:
   - the **Schematic** dock shows the ladder,
   - the **Components** dock lists the computed values,
   - the central **Magnitude / S12 / S22 / Phase / VSWR / Group delay /
     Impedance / Smith** tabs show the response.
5. Turn ideal values into real parts: **Design → Snap to E-series…**, choose
   `E24` and `Independent`.
6. Study tolerance spread: **Design → Monte-Carlo tolerances…**, run 1000 trials
   at ±2 %.
7. **Save** your project (**File → Save**, `Ctrl+S`) as a `.filterdesk.json`
   file, and **export** with **File → Export → CSV…** or the Touchstone CLI.

Need a starting order? Press **Estimate N** in the Specification panel (works for
supported low/high-pass families) to compute the minimum order from your
passband/stopband targets.

---

## 5. The graphical interface

### Window layout

The main window has a **central plot area** and five dockable panels. Show or
hide any dock from the **View** menu; drag docks to rearrange them.

| Panel | Default position | Purpose |
| --- | --- | --- |
| **Specification** | left | edit the filter requirements |
| **Schematic** | top | read-only ladder drawing |
| **Components** | right | component values, parasitics, tolerances |
| **Markers** | right | measurement cursors |
| **Measurements** | right | stored Touchstone captures, active overlay and provenance |
| **Limits** | right | pass/fail mask regions |
| **Harmonics** | right | `|S21|`/suppression at 2f, 3f, … of a fundamental |

The central area is a tabbed **plot panel**: **Magnitude**, **S12 / S22**,
**Phase**, **VSWR**, **Group delay**, **Impedance**, and **Smith**. After a new
synthesis or wizard apply, the plots fit the new data automatically, even if
you had zoomed or panned before. Manual zoom is kept until the next deliberate
synthesis.

Hover the Specification fields and plot tabs for short definitions; main menu
actions show their hints in the status bar.

The **toolbar** holds **Synthesize**, **Analyze**, **Tune +** (`Ctrl+]`),
**Tune −** (`Ctrl+[`), and inline sweep controls (**Auto**, **Start Frequency**,
**Stop Frequency**, **N**). **Auto** is enabled by default and chooses a range
from the filter type: LPFs include 2f/3f, HPFs show the lower skirt and passband,
and BPF/BSF use both band edges. Uncheck **Auto** to type a custom range; a
custom range stays in place across analyses and project loads. With Auto on, a
new analysis with a different frequency span also refits the plot, while
reanalysing the same sweep keeps your zoom. The band wizard keeps its own band
sweep. The **status bar** at the bottom reports progress, results, and errors.

The window title shows `FilterDesk — <name>`, where `*` marks unsaved changes.
The name is the project title (see **File → Rename project…**) or, until you
name it, the saved file name or `Untitled`.

### Language

**Edit → Preferences → Language** switches the GUI between **English** and **Español**. The
choice is saved with the other preferences and **applies on the next start**
(FilterDesk asks you to restart). The command-line interface and exported files
(netlists, CSV, Touchstone) stay in English so scripts and EDA tools keep
working. Domain/technical error text may also remain in English.

**Edit → Preferences → Theme** switches between **System**, **Light** and **Dark**. The choice
is remembered across sessions, and the window size and dock layout are restored
on the next launch. The theme and language are stored in the platform's user settings
(QSettings), not inside the project file, so opening a project does not change
your appearance.

**Edit → Preferences → Font size** offers **Small**, **Default**, **Large** and
**Extra large** presets. The choice is saved with the other preferences and
applies immediately: it scales the standard widgets, menus/toolbar, schematic
labels and plot axes/ticks/legends. Exported PDF reports keep their fixed print
font.

### Guided tutorials

**Help → Tutorials…** (or **F1**) opens short, bilingual walkthroughs:

- **Receiver preselector (40 m)** — band-filter wizard, passband checks, BOM
  and VNA comparison.
- **100 W transmitter low-pass (80 m)** — TX LPF, harmonic readout, Vpk/Ipk and
  build-sheet export.
- **2 m diplexer and VNA comparison** — LPF+HPF design, E-series/parasitics,
  `.s3p`/BOM/report export and 2-port measurement comparison.

Each tutorial includes step-by-step instructions, a **Copy commands** button
for the equivalent CLI workflow and an **Open example** button.

**Design → Guided build…** opens the same dialog on the **Build guides**
section. These are construction-oriented:

- **80 m / 40 m / 20 m / 10 m / 6 m / 2 m / 70 cm transmitter low-pass** —
  loads the Chebyshev-I LPF spec for that band, then guides through power,
  harmonics, Vpk/Ipk and the build sheet. The 80 m guide can also open the
  bundled 100 W example.
- **80 m / 40 m / 20 m / 10 m / 6 m receiver preselector** — loads the BPF
  spec for that band or opens the bundled 40 m project, with
  loss/rejection/VNA checks.
- **1:1 choke / 1:4 balun** — opens the transformer tool and summarizes core,
  winding and common-mode checks.
- **2 m / 70 cm coax stub notch** — opens the coaxial-stub calculator and the
  trimming/measurement workflow.
- **2 m LPF + HPF diplexer** — opens the diplexer designer or the bundled
  144/148 MHz project, with isolation/crossover checks.

A guide can **Load specification**, **Open example**, **Open tool** and
**Build sheet…** when applicable. The buttons are contextual: for example,
the coax-stub guide only opens the tool, while the 40 m LPF guide loads a
specification and can export the BOM.

#### Built-in example projects

- **40 m receiver preselector** — 7.0–7.3 MHz band-pass, ideal LC ladder.
- **80 m 100 W transmitter low-pass** — harmonic stress example with TX power
  set to 100 W.
- **2 m LPF + HPF diplexer** — 144/148 MHz split with a 100–200 MHz sweep.

The example files live in `src/filterdesk/assets/examples/` in a source
checkout and are bundled with packaged builds. **File → Open example** and the
**Open example** tutorial button load a filter example into the main window or
open the diplexer in the system designer; use **Save as** to keep an edited
copy.

### Specification panel

| Field | Meaning |
| --- | --- |
| **Family** | approximation family (see [§12](#12-approximation-families-reference)) |
| **Response** | `Low-pass`, `High-pass`, `Band-pass`, `Band-stop` |
| **Order** | filter order (1–21); **Estimate N** button next to it |
| **Passband f / cutoff** | cutoff for LP/HP |
| **Stopband f (est.)** | stopband edge used only by order estimation (LP/HP) |
| **Center** / **Bandwidth** | BP/BS defining frequencies |
| **Ripple / Ap (dB)** | passband ripple (Chebyshev I, elliptic) |
| **Stopband As (dB)** | stopband attenuation (Chebyshev II, elliptic) |
| **m parameter** | m-derived parameter (M-derived only) |
| **Zsource** / **Zload** | port impedances (default 50 Ω) |
| **Topology** | ladder topology; the choices follow the response |

The panel is context-sensitive: fields that do not apply to the selected family
are disabled, and the available **Topology** entries change with the response.
Editing any field only marks the session dirty — it does **not** re-synthesize.
Press **Synthesize + Analyze** to apply changes.

**Estimate N** computes the minimum order from your pass/stop edges and Ap/As and
writes it into the Order field.

### Components panel

A table with columns **Ref**, **Role**, **Type**, **Value**, **Parasitic**,
**Tol**, **Vpk**, **Ipk**. Only the **Value** column is editable (double-click).
Composite elements (series/parallel resonators, Brune arms) are expanded into
sub-rows such as `X1.L`, `X1.C`. Selecting rows highlights the matching element in
the schematic, and vice versa.

**Vpk/Ipk** show the peak voltage/current per part from the **nodal
power-stress analysis**: set the **TX Power** field in the toolbar (0 = off). The
circuit is solved at the passband landmark (cutoff for LP/HP, center for BP/BS)
and at up to 25 points across the current analysis sweep, with the actual
source/load impedances and the boundary T1/BAL1, so resonances and mismatch are
included. The reported Vpk and Ipk are independent worst cases and may occur at
different frequencies; the status-bar tooltip shows the swept range.
`TX Power` is the source **available** power; a matched 50 Ω load receives that
power, while a mismatched load receives less. Use it to pick voltage/current
ratings (e.g. capacitor voltage) for transmit filters. This is a linear
frequency-domain result, not a thermal or nonlinear stress simulation.

### Schematic panel

A read-only ladder diagram. Series arms are drawn on the signal line, shunt arms
go to ground; resonators, Brune arms, and non-ideal parts are labelled with their
values. **Left-click** an element to select it; **right-click** it to open the
element context menu (the same actions as **Design → Component**).

### Plot panel

Seven tabs: six frequency-response plots with a logarithmic frequency axis,
plus the Smith chart:

- **Magnitude** — |S21| and |S11| in dB (solid = simulated; dashed = measured;
  grey band = Monte-Carlo envelope).
- **S12 / S22** — reverse transmission |S12| (isolation) and output match |S22|.
- **Phase** — ∠S21 and ∠S11 in degrees.
- **VSWR** — input VSWR.
- **Group delay** — in seconds.
- **Impedance** — input impedance (|Zin|, Re(Zin), Im(Zin)) and |Zout| in ohms.
- **Smith** — S11 (red) and S22 (blue) loci. Measured loci and the
  `S11 meas` / `S22 meas` legend entries appear only after a Touchstone file is
  loaded.

A single-line **cursor readout** below the tabs reports the values relevant to
the active tab at the nearest sweep point: `f` plus `S21`/`S11`/`VSWR` on
**Magnitude**, `S12`/`S22` on **S12 / S22**, both phases on **Phase**, `VSWR`,
group delay or the impedance components on their tabs, and the Smith parameters
on **Smith**. Hovering the readout shows the full set of values, Monte-Carlo
range and marker details in a tooltip; right-click it to copy the displayed
values or the complete details. When a measured Touchstone overlay is visible,
the Magnitude, Phase and VSWR tabs also show the measured deltas (`sim − meas`);
frequencies outside the measured band show `—`. Long lines are elided with `…`
instead of wrapping, so the plot area keeps a stable height.

---

## 6. Design workflows (GUI)

All design-changing actions are **undoable** (`Ctrl+Z` / `Ctrl+Shift+Z`).
Circuit-level edits trigger an automatic re-analysis after a short delay;
specification edits require an explicit **Synthesize**.

| Workflow | How to trigger | Notes |
| --- | --- | --- |
| **Synthesize + Analyze** | `Ctrl+Return`, toolbar **Synthesize**, Design menu | builds circuit from spec + sweep, then analyzes |
| **Band filter wizard** | **Design → Band filter wizard…** | Quick LP/HP/BP/BS preset for 160 m–70 cm and AM/FM notches, or Guided band + requirements → order search → apply, optional E24 snap |
| **Update spec from circuit** | **Design → Update spec from circuit…** | derive cutoff/center and bandwidth from the current analyzed response; family, order and topology are kept, and the circuit is not changed |
| **Harmonic readout** | **Harmonics** dock | table of `|S21|` and suppression at 2f, 3f, … of the fundamental |
| **Attenuator pad** | **Tools → Attenuator pad…** | designs a symmetric T/Pi pad and inserts it at the input |
| **Matching network** | **Tools → Matching network…** | L/Pi/T match from Z0 to a complex load; optionally models the load |
| **Coil calculator** | **Tools → Coil calculator…** | tabs: **Toroid** (turns, wire gauge, flux/saturation) and **Air-core** solenoid (turns, length, R_DC, enamelled wire by default) |
| **Transformer / balun / unun** | **Tools → Transformer / balun / unun…** | topology and winding options, core/turns/wire, leakage/core loss, TLT models, output-boundary insertion and BOM |
| **Microstrip line** | **Tools → Microstrip line…** | Hammerstad-Jensen synthesis: width, effective er, guided wavelength, quarter-wave length and first-order conductor/dielectric loss |
| **Coupled-line BPF** | **Design → Coupled-line BPF…** | narrowband J-inverter BPF; Butterworth or odd-order Chebyshev-I, even/odd impedance and width/gap table, routed edge-coupled/hairpin/interdigital with DRC + Gerber/drill, `.s2p` export |
| **Cavity filter** | **Design → Cavity filter…** | all-pole Butterworth/Chebyshev-I coupling matrix, `k`/`Qe` table, optional `Qu`, S11/S21 plot and `.s2p` export; **Physical dimensions…** adds a first-order coaxial λ/4/λ/2 geometry, tuning gap and Qu estimate; no coupling iris/loop or EM validation |
| **Coaxial stub notch** | **Tools → Coaxial stub notch…** | cable presets, λ/4/λ/2 stub, response plot and CSV export, notch depth/bandwidth/Q |
| **4-port mixed-mode** | **Tools → 4-port mixed-mode…** | imports an `.s4p`, shows Sdd/Sdc/Scd/Scc in a table and plot, adds an **Asymmetry** tab with amplitude/phase imbalance, CMRR and mode conversion, and exports CSV/JSON; ports paired as (1,2)/(3,4) |
| **Diplexer / multiplexer designer** | **Tools → Diplexer / multiplexer designer…** | LPF+HPF, BPF+BPF, TX/RX duplexer or N-band multiplexer; combined metrics, plots, schematics, BOM and `.sNp` exports |
| **Component library** | **Tools → Component library…** | curated real MPNs, filter/search, import/export JSON and copy MPN; catalog-only, no vendor models |
| **Circulator / isolator** | **Tools → Circulator / isolator…** | first-order ideal 3-port circulator or 2-port isolator; IL/isolation/RL fields and `.s3p`/`.s2p` export |
| **Tune to VNA** | **Design → Tune to VNA measurement…** | least-squares trim of L/C/R values to an imported measured S11/S21 magnitude response |
| **Analyze** | toolbar **Analyze** | re-analyzes; synthesizes first if needed |
| **Estimate order** | **Estimate N** in the Specification panel | LP/HP classical families |
| **Snap to E-series** | **Design → Snap to E-series…** | picks series (E6–E96) and strategy |
| **Apply parasitics / finite Q** | **Design → Apply parasitics / Q…** | whole-circuit non-ideal conversion |
| **Monte-Carlo tolerances** | **Design → Monte-Carlo tolerances…** | runs in the background; overlays the S21 envelope |
| **Optimize to limits** | **Design → Optimize to limits…** | requires at least one enabled limit |
| **Component sensitivity** | **Design → Component sensitivity…** | ranks parts by their effect on the response; suggests a tune direction when limits are set |
| **Parameter sweep** | **Design → Parameter sweep…** | synthesizes a series of variants (order, family, frequency, ripple…) and compares metrics; a row can be loaded into the design |
| **Scale response** | **Design → Scale response…** | scales cutoff (LP/HP) or center+bandwidth (BP/BS) |
| **Tune a part** | **Tune +/−** (`Ctrl+]` / `Ctrl+[`), or the element menu | nudges by the part's relative step (default 2 %) |
| **Set tolerance** | element menu → **Set tolerance…** | per-part ±% for Monte-Carlo |
| **Retune by marker** | bind a marker to a landmark, then drag it | re-synthesizes on release |
| **Edit the circuit** | element menu (Design → Component, or right-click) | edit value, parasitics, convert, insert, delete |

### The element (Component) menu

Opens from **Design → Component** or by right-clicking an element in the
schematic. Depending on the selected element it offers:

- **Edit value…**
- **Tune +N% / Tune −N%**, **Set tune step…**, **Set tolerance…** (L/C/R parts)
- **Edit parasitics…** (L/C parts)
- **Convert to Inductor / Convert to Capacitor**
- **Insert before** / **Insert after** → series/shunt inductor, capacitor, or
  resistor
- **Delete element** (disabled when only one element remains)

### Dialogs

- **Snap to E-series** — *Series* (E6, E12, E24, E48, E96; default E24) and
  *Strategy* (Independent, L only, C only, Preserve LC resonances). Narrow VHF
  resonators usually need E96 and **Preserve LC resonances**; the band wizard
  applies that combination automatically above 100 MHz.
- **Apply parasitics / finite Q** — inductor **Q** (needs a Q reference
  frequency), **DCR**, **Cpar**; capacitor **ESR**, **ESL**. Blank fields leave
  that aspect ideal.
- **Inductor/Capacitor parasitics** (single arm) — Series R (DCR), Parallel C,
  Q, Q reference frequency / ESR and ESL. If Q is given, DCR is derived at the
  reference frequency.
- **Monte-Carlo tolerances** — *Trials* (default 1000), *Tolerance ±%* (default
  1), *Distribution* (`uniform` or `normal`), optional integer *Seed*.
- **Optimize to limits** — *Method* (Least squares, Nelder–Mead, Differential
  evolution, Dual annealing), *Bound ±fraction* (default 0.2), *Max iterations*
  (default 200), optional *Seed*.

---

## 7. Markers and limits

### Markers

The **Markers** dock manages measurement cursors (up to **8**). Columns:
**Id** (auto, read-only), **Frequency** (editable), **Label** (editable), and
**Binds** (a combo of `—`, `cutoff`, `f_center`, `bandwidth`).

- Add with **Ctrl+M**, **Edit → Add marker at cursor**, or the dock's **Add at
  cursor** button (the mouse must be over a plot).
- On the frequency plots a marker is a draggable vertical line; on the Smith chart
  it is a draggable spot on the S11 locus.
- A marker **bound** to a landmark *retunes the specification* when dragged: bind
  to `cutoff` to slide an LP/HP cutoff, or to `f_center`/`bandwidth` for BP/BS.

### Limits

The **Limits** dock defines pass/fail mask regions (up to **10**): columns
**Id**, **Metric**, **f_low**, **f_high**, **y_min**, **y_max**, **On**.

- **Metric** is one of `s21_db`, `s11_db`, `vswr`, `s11_mag`, `s22_mag`.
- **Add limit** offers presets: *Passband |S21| min*, *Stopband |S21| max*,
  *Return loss |S11| max*, *VSWR max*, *Smith |S11| max*, *Smith |S22| max*.
- Enabled limits are drawn as bands on the plots (dashed/dotted circles on the
  Smith chart) and show a **PASS/FAIL** indicator. They also drive **Optimize to
  limits…**.

---

## 8. Measured data and comparison

**File → Import → Touchstone…** loads a measured `.s1p`/`.s2p`/`.sNp` file and
overlays the measured traces (dashed) on the plots; for 2-port files it also
reports a simulation-vs-measurement comparison over the overlapping band. Toggle
the overlay with **View → Show measured overlay**. The measured legend entries
are hidden until a file is loaded and while the overlay is disabled.

### Direct NanoVNA sweep

**File → Import → NanoVNA sweep…** reads S11/S21 directly over USB serial.
Select the port (use **Refresh** after connecting), baud rate, start/stop and
point count, then **Read sweep**. The result is added to the measurement history
with model/firmware/port/method metadata, so it can be compared, inspected or
used for VNA-guided tuning like a Touchstone capture.

Important limits:

- The device's **active calibration** is used. FilterDesk does not calibrate the
  NanoVNA or write calibration slots.
- A NanoVNA 2-port sweep measures **S11/S21 only**; S12/S22 are stored as zero.
- Classic firmware uses 101 points and the `sweep` command; firmware advertising
  `scan` can fall back to scan-mask reads for larger sweeps.
- NanoVNA V2/LiteVNA variants and true N-port measurements are not validated.
  Check the result against a known standard before trusting a measurement.

---

## 9. Saving, opening, and exporting

| Action | Menu | Shortcut | Format |
| --- | --- | --- | --- |
| New project | File → New | `Ctrl+N` | — |
| Open project | File → Open… | `Ctrl+O` | `.filterdesk.json` |
| Recent projects | File → Recent projects | — | `.filterdesk.json` |
| Save / Save As | File → Save / Save As… | `Ctrl+S` | `.filterdesk.json` |
| Rename project | File → Rename project… | — | — |
| Import measured | File → Import → Touchstone… | — | `.s1p`/`.s2p`/`.sNp` |
| Import NanoVNA | File → Import → NanoVNA sweep… | — | measurement history |
| Export Smith chart | File → Export → Smith chart… | — | `.png`/`.svg`/`.pdf` |
| Export CSV | File → Export → CSV… | — | `.csv` |
| Export Touchstone | File → Export → Touchstone (.s2p)… | — | `.s2p` |
| Export SPICE netlist | File → Export → SPICE netlist… | — | `.net`/`.cir` (LTspice) |
| Export LTspice schematic | File → Export → LTspice (.asc)… | — | `.asc` |
| Export Qucs schematic | File → Export → Qucs (.sch)… | — | `.sch` (S-parameter test bench included) |
| Export build sheet / BOM | File → Export → build sheet / BOM… | — | `.md`, `.csv`, `.html` |

The native project file stores the specification, circuit, sweep settings,
markers, limits, stored measurements, per-component tolerances and tune steps,
the TX Power setting, the harmonic-readout fundamental, and metadata; it is
reloadable and editable. Each imported Touchstone capture is added to the
**Measurements** dock with its VNA/calibration/reference metadata when the
`.vna.json` sidecar is present; select one to make it the active overlay.
**Details…** shows and edits the complete provenance and compares that capture
with the current analyzed design. **Export…** writes the selected capture as a
`.s2p` file plus a `.s2p.vna.json` metadata sidecar, so the measurement and its
calibration/reference-plane provenance can be archived or shared. **Tune…**
activates the capture and opens the existing VNA tuning workflow for the
current circuit.
Closing with unsaved changes asks **Save / Discard / Cancel**; cancelling the
save dialog leaves the application open. Saves are atomic: FilterDesk writes a
temporary file, fsyncs it and replaces the project, so a crash or full disk
during a save cannot truncate the previous file. A single backup with the
previous content is kept next to the project as `<name>.bak`.

**File → Recent projects** lists the last ten projects opened or saved, most
recent first. Missing files are removed automatically; **Clear recent projects**
empties the list. The list is stored in the application settings, not in the
project file.

The first **Save** suggests a name derived from the design
(`<family>_<type>_n<order>_<freq>.filterdesk.json`, e.g.
`cheby1_LPF_n7_140MHz.filterdesk.json`); you can change it. The **Help** menu
offers **About FilterDesk** (version/license), **About Qt**, and links to the
GitHub repository and this manual.

---

## 10. Command-line reference

Run `filterdesk --help` for help, or `filterdesk <command> --help` for a
command's options. Running `filterdesk` with no arguments opens the GUI.

```
filterdesk {synthesize,analyze,gui,bands,attenuator,match,toroid,air-coil,
            transformer,microstrip,qwt,stub,coax-stub,distributed,snap,
            montecarlo,optimize,sensitivity,sweep,to-csv,estimate-order,
            components,component-curve,component-compare,touchstone-info,
            network,circulator,isolator,coupled-line,cavity,cavity-calibrate,
            diplexer,band-diplexer,duplexer,triplexer,multiplexer,mixed-mode,
            compare,tune-vna} ...
```

Global options: `-h/--help`, `--version`.

`--band NAME` (e.g. `40m`, `am`, `fm`) builds a spec from a preset and
`--band-kind {lpf,hpf,bpf,bsf}` selects the kind; `filterdesk bands` lists them.

### Shared specification options

`synthesize`, `analyze`, `snap`, `montecarlo`, and `optimize` accept either a
`--spec` JSON file **or** inline parameters:

| Option | Meaning |
| --- | --- |
| `--spec PATH` | specification JSON (see [§11](#11-file-formats)) |
| `--family` | approximation family |
| `--response` | `low_pass`, `high_pass`, `band_pass`, `band_stop` |
| `--order INT` | filter order |
| `--cutoff` | cutoff for LP/HP, e.g. `140M` |
| `--f-center`, `--bandwidth` | center/bandwidth for BP/BS |
| `--ripple` | ripple Ap in dB (Chebyshev I / elliptic) |
| `--stopband-att` | stopband attenuation As in dB (Chebyshev II / elliptic) |
| `--m` | m-derived parameter |
| `--zs`, `--zl` | source/load impedance (default `50`) |
| `--topology` | ladder topology id |

Most commands accept `--json` for machine-readable output.

### Commands

- **`gui`** — launch the desktop application.
- **`synthesize`** — synthesize and print the components (or JSON). `--check`
  analyzes the result and reports compliance with the requested specification.
  ```bash
  filterdesk synthesize --family chebyshev_type_i --response high_pass \
    --order 7 --cutoff 140M --ripple 0.01
  ```
- **`analyze`** — synthesize (unless already specified) and analyze; export
  results. Options include `--f-start`, `--f-stop`, `--points`, `--spacing`,
  `--backend {abcd,skrf}`, non-ideal flags (`--inductor-q`, `--q-frequency`,
  `--inductor-dcr`, `--inductor-cpar`, `--inductor-srf`,
  `--inductor-loss-model {constant,dc_skin}`, `--inductor-dc-current`,
  `--inductor-i-sat`, `--capacitor-esr`, `--capacitor-esl`),
  `--check` for spec compliance, power stress (`--power W`), the harmonic
  readout (`--harmonics`, `--harmonics-f0 F`), and exporters `--export-s2p`,
  `--export-smith`, `--export-csv`, `--export-spice`, `--export-asc`,
  `--export-qucs`, `--export-build-sheet`. Build-sheet options:
  `--bom-series {E6,E12,E24,E48,E96}`, `--bom-group`, and `--bom-columns`
  (comma-separated CSV columns).
  ```bash
  filterdesk analyze --spec my.spec.json --backend skrf \
    --export-s2p out.s2p --export-csv out.csv
  ```
- **`snap`** — synthesize and round values to an E-series. `--series`
  (E6…E96, default E24), `--strategy` (independent, l_only, c_only,
  preserve_lc_resonances).
- **`montecarlo`** — tolerance sweep. `--trials` (default 1000), `--tol` (default
  1), `--distribution {uniform,normal}`, `--seed`, `--element-tol REF=PCT`
  (repeatable), `--limits FILE` for yield, plus sweep options.
- **`optimize`** — tune values to satisfy limits and/or objectives. Provide
  `--limits FILE` and/or one or more `--objective`:
  - `passband:LO:HI` — minimise passband ripple (`|S21|` variation).
  - `stopband:LO:HI:ATT_DB` — push minimum stopband attenuation up to `ATT_DB`.
  - `returnloss:LO:HI:RL_DB` — push minimum in-band return loss up to `RL_DB`.

  Options: `--method {least_squares,nelder_mead,differential_evolution,dual_annealing}`,
  `--bound` (default 0.2), `--max-iter` (default 200), `--seed` (global methods),
  plus sweep options. Example:
  ```bash
  filterdesk optimize --spec spec.json --objective passband:1M:100M \
      --objective stopband:150M:1G:60 --method nelder_mead --bound 0.3
  ```
- **`sweep`** — synthesize a series of variants along one axis and compare them.
  `--axis {order,family,cutoff,center,bandwidth,ripple,stopband_att,m_factor}`,
  `--values` (comma-separated; SI units for frequency axes), optional
  `--pass-band`/`--stop-band` for the metrics, `--points`, `--csv FILE` and
  `--json`. Invalid combinations (e.g. even-order elliptic) are reported per
  row without aborting the sweep. Example:
  ```bash
  filterdesk sweep --axis order --values 3,5,7,9 \
      --family chebyshev_type_i --response low_pass --order 5 \
      --cutoff 100M --ripple 0.1
  ```
- **`sensitivity`** — rank tunable components by their effect on the response.
  `--relative-step` (default 1 %), optional `--band-range LOW HIGH`, and
  `--limits FILE` / `--objective …` to obtain a tuning direction. Sweep and
  `--backend` options mirror `analyze`. Example:
  ```bash
  filterdesk sensitivity --spec spec.json --limits limits.json \
      --band-range 130M 150M
  ```
- **`to-csv`** — convert a Touchstone file to CSV.
  ```bash
  filterdesk to-csv measured.s2p traces.csv
  ```
  `--columns` selects a comma-separated subset of
  `frequency_hz,s21_db,s11_db,s22_db,s21_mag,s11_mag,vswr,group_delay_s,il_db,rl_db`.
- **`estimate-order`** — minimum order from Ap/As and edges. Requires `--family`
  and `--response`; use `--f-pass/--f-stop` (LP/HP) or `--pass-band/--stop-band`
  (BP/BS), plus `--ap` and `--as`.
  ```bash
  filterdesk estimate-order --family butterworth --response low_pass \
    --f-pass 1M --f-stop 2M --ap 0.1 --as 40
  ```
- **`diplexer`** — synthesize an LPF+HPF diplexer and write a 3-port network.
  Ports are **1 = common**, **2 = low-pass**, **3 = high-pass**. Required:
  `--low-cutoff`, `--high-cutoff`, `--output`. Options: `--order` (default 5),
  `--family`, `--ripple`, `--stopband-att`, `--z0` (default 50), `--f-start`,
  `--f-stop`, `--points`, `--spacing`, `--backend`, `--low-output`,
  `--high-output`, `--json`.
  ```bash
  filterdesk diplexer --low-cutoff 30M --high-cutoff 40M --order 5 \
      --ripple 0.1 --f-start 1M --f-stop 200M --output diplexer.s3p
  ```
  The report gives worst insertion loss, out-of-band transmission and input
  return loss in each passband, plus the crossover. These are metrics of the
  combined network, not of each branch in isolation. The model is an ideal
  common-node LC diplexer: no antenna, cavity, isolation network, thermal or
  high-power validation.
- **`band-diplexer`** — synthesize a BPF+BPF diplexer with independent centers
  and bandwidths. Required: `--low-center`, `--low-bw`, `--high-center`,
  `--high-bw`, `--output`; the other options mirror `diplexer`. Ports are
  **1 = common**, **2 = low band**, **3 = high band**. Passbands must not
  overlap and the sweep must cover both.
  ```bash
  filterdesk band-diplexer --low-center 14M --low-bw 300k \
      --high-center 21M --high-bw 500k --order 5 --ripple 0.1 \
      --f-start 5M --f-stop 40M --output band_diplexer.s3p
  ```
- **`duplexer`** — design an LC TX/RX duplexer. Required: `--tx-center`,
  `--tx-bw`, `--rx-center`, `--rx-bw`, `--output`. Ports are **1 = antenna**,
  **2 = TX**, **3 = RX**. `--min-isolation` (default 60 dB) and `--max-il`
  (default 3 dB) define the target; without `--order`, orders
  `--min-order…--max-order` (default 3…9) are searched. `--json` reports the
  selected/attempted orders and whether the target was met. The output is a
  `.s3p`; `--tx-output`/`--rx-output` add branch `.s2p` files.
  ```bash
  filterdesk duplexer --tx-center 145M --tx-bw 1M \
      --rx-center 147M --rx-bw 1M --min-isolation 60 \
      --f-start 140M --f-stop 152M --output duplexer.s3p
  ```
- **`triplexer`** — design a three-band BPF triplexer. Required:
  `--low-center`, `--low-bw`, `--mid-center`, `--mid-bw`, `--high-center`,
  `--high-bw`, `--output`. Ports are **1 = common**, **2 = low**, **3 = mid**,
  **4 = high**. Adjacent passbands must not overlap and the sweep must cover
  all three. The output is a `.s4p`; `--low-output`/`--mid-output`/
  `--high-output` add branch `.s2p` files.
  ```bash
  filterdesk triplexer --low-center 14M --low-bw 300k \
      --mid-center 21M --mid-bw 500k --high-center 28M --high-bw 500k \
      --order 5 --ripple 0.1 --f-start 5M --f-stop 40M \
      --output triplexer.s4p
  ```
- **`multiplexer`** — general N-band BPF multiplexer. Repeat
  `--band LABEL:CENTER:BANDWIDTH` at least twice; `--output` receives the
  `.sNp` file. Ports are **1 = common**, then bands in frequency order.
  `--branch-output LABEL=PATH` is repeatable. The other options mirror
  `triplexer`, including `--export-build-sheet`, `--bom-series` and
  `--bom-group`.
  ```bash
  filterdesk multiplexer --band low:14M:300k --band mid:21M:500k \
      --band high:28M:500k --band top:35M:500k --order 5 --ripple 0.1 \
      --f-start 5M --f-stop 50M --output quad.s5p
  ```

  `diplexer`, `band-diplexer`, `duplexer`, `triplexer` and `multiplexer`
  also accept
  `--export-build-sheet PATH`, `--bom-series {E6,E12,E24,E48,E96}`,
  `--bom-group`, `--sensitivity PCT` and `--montecarlo`. In these system
  commands `--bom-series` snaps the branches and reanalyzes the combined
  network, so the exported `.sNp`, metrics and BOM stay consistent.
  `--sensitivity` prints or emits the deterministic component sensitivity
  table. `--montecarlo` adds `--mc-trials`, `--mc-tol`, `--mc-distribution`,
  `--mc-seed`, `--mc-max-il` and `--mc-max-oob` and emits the yield summary in
  JSON or text.
- **`components`** — list/search the curated component catalog. Options:
  `--kind {capacitor,inductor}`, `--search TEXT`, `--library FILE`,
  `--export FILE`, `--json`.
  ```bash
  filterdesk components --kind capacitor --search 100pF
  filterdesk components --export my_components.json --json
  ```
- **`touchstone-info`** — summarize a Touchstone file.
- **`network`** — operate on any `.s1p`/`.s2p`/`.sNp` network:
  - `network info FILE [--json]` — ports, points, range, reference impedance
    and maximum `|S|`.
  - `network renumber FILE --order OLD1,OLD2,… --output OUT` — permute ports;
    new port 1 is the old port named first.
  - `network terminate FILE --port N --load Z --output OUT` — connect a load
    (`50`, SI suffix such as `1k`, `open` or `short`) and write the reduced
    network.
  - `network combine A.s2p B.s2p … --output OUT.s3p` — parallel-combine two or
    more grounded 2-port branches at a common input. Port 1 is common, followed
    by each branch output in argument order.
  - `network cascade A.s2p B.s2p … --output OUT.s2p` — cascade 2-port networks
    (A port 2 to B port 1, and so on).
  - `network connect LEFT RIGHT --left-port N --right-port M --output OUT.sNp`
    — connect one port pair and remove the two connected ports. Remaining ports
    keep their original order.

  Connections use ideal zero-length nodes: connected port voltages are equal
  and their currents add. They do not insert an isolation network, and all
  files must share one frequency grid and one real reference impedance. The
  wave-domain implementation also handles ideal through networks.
  ```bash
  filterdesk network combine lpf.s2p hpf.s2p --output diplexer.s3p
  filterdesk network terminate diplexer.s3p --port 3 --load open       --output diplexer_2port.s2p
  filterdesk network cascade lpf.s2p attenuator.s2p --output tx_chain.s2p
  ```
- **`circulator` / `isolator`** — first-order ideal non-reciprocal models.
  Options: `--insertion-loss` (dB), `--isolation` (dB), `--return-loss` (dB),
  `--z0`, sweep options, `--output` and optional `--json`. The circulator is a
  3-port `.s3p`; the isolator terminates port 3 and writes a 2-port `.s2p`.
  ```bash
  filterdesk circulator --insertion-loss 0.4 --isolation 25 \
    --f-start 100M --f-stop 200M --output circulator.s3p
  filterdesk isolator --isolation 25 --output isolator.s2p
  ```
- **`mixed-mode`** — transform a 4-port `.s4p` into differential, common-mode
  and cross-mode S-parameters, and report amplitude/phase imbalance, CMRR,
  mode conversion and differential IL/RL. Ports are paired as (1,2) and (3,4);
  mixed-mode references are `Zd = 2·Z0` and `Zc = Z0/2`. `--json` emits the
  full matrices and asymmetry metrics.
  ```bash
  filterdesk mixed-mode balun.s4p --json
  ```
- **`compare`** — compare two Touchstone results (simulated vs measured).
  ```bash
  filterdesk compare out.s2p measured.s2p
  ```
- **`bands`** — list the amateur/broadcast band presets.
- **`attenuator`** — symmetric T/Pi pad (`--db`, `--z0`, `--kind`, `--json`).
- **`match`** — L/Pi/T match to a complex load (`--z0`, `--rl`, `--xl`, `--f`,
  `--topology`, `--q`, `--json`).
- **`toroid`** — toroid turns/wire/saturation. Use `--core NAME` (or `--al AL`
  plus optional `--od/--id/--height/--bsat`) with either `--inductance` or
  `--turns`; add `--current A` for flux density, `--list` to show the cores, and
  `--json` for machine output.
  ```bash
  filterdesk toroid --core T50-2 --inductance 1u --current 1
  filterdesk toroid --core FT50-43 --turns 5 --current 0.5 --json
  ```
- **`transformer`** — unified transformer / unun / balun designer on a built-in
  toroid core: `filterdesk transformer --kind guanella --z-low 50 --z-high 200
  --core FT240-43 --frequency 3.5M --f-max 30M --power 100`. It reports
  topology/options, turns, Lm/Lk/Rp, V/I, flux versus Bsat, wire gauges and
  single-layer fit; use `--show-options` for 2:14/3:21/4:28-style alternatives.
- **`microstrip` / `qwt` / `stub`** — microstrip line, quarter-wave transformer,
  and open/short stub on a built-in substrate (`--substrate FR4` or overrides
  `--er`, `--h`, `--tan-delta`, `--t`, `--roughness`). Example:
  `filterdesk microstrip --z0 50 --substrate FR4 --frequency 1G --length 50m`.
- **`coax-stub`** — shunt coaxial notch stub. Use `--frequency`, `--z0`,
  `--vf`, `--kind open_quarter|short_half`, optional `--loss` (dB/m), or
  `--cable RG-58|RG-8X|RG-213|RG-174|RG-316|LMR-400|LMR-600` for typical
  Z0/vf/loss data. `--line-z0` sets the through-line impedance for the response
  estimate.
  ```bash
  filterdesk coax-stub --frequency 146M --cable RG-58 --kind open_quarter
  ```
- **`distributed`** — experimental microstrip stepped-impedance low-pass
  realization (Butterworth/Chebyshev-I, order 1–5; orders 4–5 use a gated
  numerical fit):
  `filterdesk distributed --family butterworth --response low_pass --order 3
  --cutoff 100M --substrate FR4 --export-s2p out.s2p --export-build-sheet bom.csv`.
  Use `--angle`, `--z0-min` and `--z0-max` to control the line geometry.
- **`tune-vna`** — synthesize from a spec, then trim component values to a
  measured `.s2p`: `filterdesk tune-vna measured.s2p --family chebyshev_type_i
  --response low_pass --order 4 --cutoff 100M --ripple 0.1 --bound 0.2`.
  Add `--holdout holdout.s2p` for post-fit evaluation and `--fit-phase` for
  phase/delay; metadata is read from `<measured>.s2p.vna.json` or `--metadata`.
- **`air-coil`** — single-layer close-wound air-core solenoid (Wheeler). Requires
  `--diameter mm` and either `--awg` or `--wire-mm`; use `--inductance` or
  `--turns`. Wire is enamelled grade 1 by default (`--bare-wire` or
  `--enamel-mm` to override); `--json` for machine output.
  ```bash
  filterdesk air-coil --diameter 10 --awg 24 --inductance 1u
  ```

---

## 11. File formats

### Specification JSON (`.json`, used with `--spec`)

```json
{
  "family": "chebyshev_type_i",
  "response": "high_pass",
  "order": 7,
  "passband_ripple_db": 0.01,
  "cutoff_hz": 140000000.0,
  "cutoff_definition": "ripple_edge",
  "z_source_ohm": 50.0,
  "z_load_ohm": 50.0,
  "topology_id": "ladder_hp_series_c_input"
}
```

| Field | Values / notes |
| --- | --- |
| `family` | `butterworth`, `chebyshev_type_i`, `chebyshev_type_ii`, `bessel`, `gaussian`, `legendre`, `elliptic`, `constant_k`, `m_derived` |
| `response` | `low_pass`, `high_pass`, `band_pass`, `band_stop` |
| `order` | integer |
| `cutoff_hz` | LP/HP cutoff (Hz) |
| `f_center_hz`, `bandwidth_hz` | BP/BS center and bandwidth (Hz) |
| `z_source_ohm`, `z_load_ohm` | port impedances (Ω) |
| `topology_id` | see below; optional (defaults per response) |
| `cutoff_definition` | `half_power_3db`, `ripple_edge`, `stopband_edge`; optional (defaults per family) |
| `passband_ripple_db` | required for Chebyshev I and elliptic |
| `stopband_attenuation_db` | required for Chebyshev II and elliptic |
| `m_parameter` | required for m-derived, in (0, 1) |

Topologies by response:

| Response | `topology_id` values |
| --- | --- |
| Low-pass | `ladder_lp_series_l_input`, `ladder_lp_shunt_c_input` |
| High-pass | `ladder_hp_series_c_input`, `ladder_hp_shunt_l_input` |
| Band-pass | `ladder_bp_series_resonator_input`, `ladder_bp_shunt_resonator_input` |
| Band-stop | `ladder_bs_series_tank_input`, `ladder_bs_shunt_tank_input` |

### Native project (`.filterdesk.json`)

A versioned JSON document (`format_version: 2`; v1 still loads) with
`metadata`, `specification`,
`circuit`, `analysis.sweep`, and an `extensions` bag that stores `markers` and
`limits`. It is written and read by the GUI and is lossless across a save/open
cycle. Saves are atomic and keep one `<name>.bak` backup of the previous
content; the system project (`.fdsys.json`) follows the same policy.

### System project (`.fdsys.json`)

The system designer stores its inputs as a versioned JSON object:

```json
{
  "format": "filterdesk.system",
  "version": 1,
  "kind": "multiplexer",
  "order": 5,
  "family": "chebyshev_type_i",
  "ripple_db": 0.1,
  "z0_ohm": 50.0,
  "sweep": {"f_start_hz": 5000000.0, "f_stop_hz": 50000000.0,
            "n_points": 4001, "spacing": "logarithmic"},
  "snap_series": "E24",
  "parasitics": null,
  "bands": [
    {"label": "low", "center_hz": 14000000.0, "bandwidth_hz": 300000.0}
  ]
}
```

Supported kinds are `lp-hp`, `bp-bp`, `duplexer`, `triplexer` and
`multiplexer`. Only configuration is stored; opening re-synthesizes and
reanalyzes the design.

### Schematic export validation

LTspice `.asc`, Qucs `.sch` and SPICE netlist exports have a structural
validation matrix (headers, symbol/instance blocks, ports, wires, net flags and
component refs). Qucs `.sch` exports are also exercised with Qucs-S 26.2.0 and
QucsatorRF: the series- and shunt-first LP/HP/BP/BS, elliptic and asymmetric
50→75 Ω cases reproduce the ABCD S21 within 4e-8 dB. The portable `.net` export
is the validated LTspice-compatible path; opening the graphical `.asc` in
LTspice remains a manual convenience check.

### Limits JSON (used with `--limits`)

A JSON **array** of regions:

```json
[
  {"id": "pb", "metric": "s21_db", "f_low_hz": 1000000.0,
   "f_high_hz": 100000000.0, "y_min": -0.5}
]
```

| Field | Notes |
| --- | --- |
| `metric` | `s21_db`, `s11_db`, `vswr`, `s11_mag`, `s22_mag` |
| `f_low_hz`, `f_high_hz` | band edges (Hz), `f_high > f_low` |
| `y_min`, `y_max` | bounds (at least one required) |
| `enabled` | default `true` |
| `label` | display label |

### Touchstone (`.s1p`/`.s2p`/`.sNp`)

FilterDesk reads Touchstone 1.0 with frequency units `HZ/KHZ/MHZ/GHZ`, formats
`RI/MA/DB`, and the `R <z0>` option line; it imports **S-parameters only**.
Export always writes Hz/RI and (for `.s2p`) requires equal real port impedances.

### CSV and SPICE

CSV columns are `frequency_hz`, `s21_db`, `s11_db`, `s22_db`, `s21_mag`,
`s11_mag`, `vswr`, `group_delay_s`, `il_db`, `rl_db`. The SPICE export is a flat,
LTspice-compatible netlist.

### Build sheet / BOM

**File → Export → build sheet / BOM…** (or `analyze --export-build-sheet PATH`)
writes one row per physical part, expanding compound elements (`X1.L`/`X1.C`,
Brune `Ls/Cs/Lp/Cp`). Before choosing the file, the GUI offers an optional
**E-series** snap and a **group identical parts** checkbox.

The format follows the extension:

- `.csv` — machine-readable BOM. Default columns: `ref`, `qty`, `role`, `type`,
  `value`, `value_si`, `unit`, `series`, `nearest_value`, `delta_pct`,
  `tolerance_pct`, `parasitic`, `dcr_ohm`, `srf_hz`, `core`, `turns`,
  `wire_awg`, `v_peak_v`, `i_peak_a`. Use `--bom-columns` to pick a subset.
- For microstrip circuits, the Markdown/HTML sheet adds **Practicality** notes:
  estimated board size, grounded via count, narrowest trace, warnings and
  alternatives. This is a construction guide, not a layout, DRC or EM result.
- When the specification matches a known guide (80–10 m TX LPF, 80–6 m RX
  BPF, etc.), the sheet adds a **Build guide** note pointing to
  **Design → Guided build…**. The 2 m diplexer system build sheet does the
  same for its guide.
- `.md` / `.html` — printable build sheet with the specification summary, the
  BOM table (values, tolerance, parasitics, DCR/SRF, winding, peak V/I) and
  optional notes. Peak V/I are marked as worst-case over the stress sweep when
  applicable. When a TX harmonic reference is available, these formats also
  include the harmonic-rejection table and the worst order. HTML has no
  external assets, so it prints or exports to PDF from a browser.

Options: `--bom-series E24` snaps L/C to a preferred series (showing the nearest
value and the relative change), and `--bom-group` merges identical parts into one
row with a combined reference list and a quantity.

Per-part tolerances (GUI) and the power-stress columns (when **TX Power** is set)
are included automatically.

### Band filter wizard

**Design → Band filter wizard…** combines the old quick presets and receive-BPF
wizard in one dialog. It covers every amateur allocation from 160 m to 70 cm and
the AM/FM broadcast rejection bands. Amateur bands support LPF, HPF, BPF and
BSF; AM/FM broadcast presets are rejection-only and offer just **Band-stop
(notch)**. The 1.25 m preset is a Region 2 allocation, and 70 cm uses the broad
420–450 MHz range; verify the limits that apply in your country. All designs are
Chebyshev-I.

- **Quick preset** uses the fixed order-5 recipe, matching the previous
  **Band preset** dialog. It is the fastest path for a transmit LPF or an
  AM/FM notch.
- **Guided design** builds from practical requirements and shows a candidate
  table. Choose the band, kind, source/load impedance, passband ripple, maximum
  insertion loss and minimum stopband attenuation. For LPF/HPF set the pass and
  stop edges; for BPF/BSF set the stopband guard as a percentage of the band
  span (default 50 %). The wizard searches orders 2…12 and selects the lowest
  order that meets both passband and rejection checks. Equal-port BPF/BSF
  designs use odd orders to avoid the ideal output transformer.
- **Transmit LPF** candidates also report rejection at 2× and 3× the upper band
  edge.
- **Apply to project** synthesizes the selected design and sets a band sweep.
  The optional **Snap after apply** uses the resonance-preserving strategy and
  lets you choose E24, E48 or E96; E96 is selected automatically for 2 m,
  1.25 m and 70 cm. If the snapped response no longer meets the target, the
  wizard warns you and you can undo with `Ctrl+Z`.

For a receive band-pass, choose **Guided design → Band-pass**. After applying,
use **File → Export → build sheet / BOM…** and the normal VNA measurement
compare/overlay. The wizard is a starting design: verify the final values,
parasitics and rejection with the normal analysis and measurement workflow.

### Updating the target spec from the circuit

If you edit component values manually, the project can intentionally have a
target specification that no longer matches the actual response. **Design →
Update spec from circuit…** derives a new target cutoff (or center/bandwidth
for BP/BS) from the current analyzed response. It uses the family's criterion:
ripple edge for Chebyshev I/elliptic, stopband edge for Chebyshev II, otherwise
−3 dB. Family, order, topology, ripple and stopband parameters are retained;
the circuit is not re-synthesized. The action is undoable. This changes the
**target**, not the circuit: pressing Synthesize afterwards creates a new ideal
circuit from the updated target.

### Coil calculator

**Tools → Coil calculator…** has two tabs; both are also available from the CLI.

**Toroid** (`filterdesk toroid`) computes windings from `L = AL * N^2`, with AL in
nH/N². The built-in table covers common Amidon/Fair-Rite iron-powder cores
(mixes 2, 6, 10) and ferrite mixes 31/43/52/61, including the HF power sizes
FT37/FT50/FT82/FT114/FT140/FT240/FT290; `--al`/`--od`/`--id`/`--height` accept a
custom core. With a
target inductance the turn count is rounded **up**, so the achieved L is at least
the requested value. It also reports:

- the thickest **AWG** that fits a single layer through the inner diameter
  (85 % fill), with the estimated wire length;
- peak flux density `B = L*I / (N*Ae)` and `B/Bsat` for ferrite cores
  (Bsat is the room-temperature typical value; derate it with temperature).

AL spread is typically ±20–25 % (vendor test conditions differ); ferrite AL
entries are typical μi/dimension-derived values, not individually measured. `Ae` is derived
geometrically from the catalog dimensions (coating ignored), and iron-powder
cores do not show a Bsat check. Mix 31 is intended for low-HF common-mode
chokes, 43 for general HF power, 52 for wideband/high-power, and 61 for the
higher HF bands.
Treat the result as a starting point and verify against the core datasheet.

**Air-core** (`filterdesk air-coil`) designs a single-layer, close-wound
solenoid using Wheeler's formula `L[uH] = a^2 N^2 / (9a + 10b)`, with `a` the
radius and `b = N * pitch` the winding length (inches internally). Inputs are the
target L (or fixed turns), coil diameter and the wire size — **AWG** or its
**bare diameter in mm**. By default the wire is **grade-1 enamelled**: the bare
copper sets the DC resistance, while a typical enamel build (interpolated from
IEC 60317-0-1) sets the pitch and length. Use a build of `0` for bare copper or
enter a custom build in mm. Outputs are turns, coil length, length/diameter,
bare/overall wire size, wire length and DC resistance; the best turn count below
the target is also shown, because air-core turn steps are coarse.

### Transformer / balun / unun

**Tools → Transformer / balun / unun…** is the single designer for
transformer-type ununs, baluns and power transformers. It combines the turns
calculator, the electrical model and the output-boundary insertion that were
previously split across two tools.

- **Design:** core, kind (`ideal`, `unun`, `guanella`, `ruthroff`, `choke`),
  topology, low/high impedance, lowest/highest frequency and power. The
  winding-options table shows compact / recommended / robust candidates for the
  same ratio. For 50 -> 2500 Ω these are typically **2:14**, **3:21** and
  **4:28**; all give 49:1, but they are not equivalent.
- **Topology:** the default is an **autotransformer** (one tapped winding:
  input across `Np`, output across `Ns`, total `Ns`, no galvanic isolation).
  Select **isolated** for two separate windings (total `Np + Ns`).
- **Model:** coupling/leakage, core `tan delta` (shunt `Rp`), winding
  capacitance and, for TLT kinds, line `Z0`, length, velocity factor and loss.
  Integer 1:N² Guanella ratios use an explicit **N-line parallel/series**
  network; 1:4/4:1 Ruthroff uses an equal-delay bootstrap network. Non-integer
  Guanella and other Ruthroff ratios use the first-order transformer + TEM-line
  model. The Model tab shows a five-point **mixed-mode** table (`Sdd21` and
  `|Scc|`) and, for chokes, a five-point common-mode sweep. The CLI JSON includes
  `mixed_mode` and `common_mode_sweep`. These are block-diagonal boundary
  estimates: cross-mode terms are zero, and they are not a full asymmetric
  4-port/EM model. For measured or externally simulated asymmetric data, use
  **Tools → 4-port mixed-mode…** to import an `.s4p`; the **Asymmetry** tab
  reports amplitude/phase imbalance, CMRR and mode conversion. This is a
  data diagnostic, not a physical asymmetric/EM model.
  Core loss uses Fair-Rite complex-permeability data for mixes 31/43/52/61;
  copper loss and a natural-convection thermal resistance give an estimated hot
  temperature. This is a sizing estimate, not a high-flux or thermal simulation.
- **Apply:** inserts the result as `BAL1` at the circuit output. It appears in
  the project, component table and BOM with core, turns, AWG, the selected
  winding option and the low/high DCR estimate. The DCR is a 20 °C copper
  estimate from mean turn length and AWG; skin/proximity, leads and temperature
  are not included. The dialog has only **Design** and **Model** tabs; winding
  diagrams were removed because they were not reliable enough.

The displayed ratio is explicit: for 50 → 2500 Ω with 3:21 it shows
**`1:7 turns / 1:49 Z`**, not an ambiguous `0.1429:1`. The options table uses
**`Bsat/B`** (safety margin), not `B/Bsat`. More turns increase `Lm` and lower
peak flux, but also add leakage and winding capacitance. At high HF (for example
28 MHz), prefer fewer turns: 4:28 is flagged as `HF 28T` when the highest
frequency is ≥20 MHz.

The **Flags** column is intentionally stricter and explicit: `LF X/Z ...`,
`SAT ...` (Bsat/B below 3), `FIT no`, `HF ...`, and `THERMAL ...`. The table
wraps the flags, stretches that column, and shows a full tooltip; a legend below
the table explains every code.
The thermal estimate uses vendor complex-permeability data (μ' and μ'') for
power-rated mix 61, evaluates core loss over the band, adds an approximate
copper loss, and applies a natural-convection thermal resistance for the core.
It reports the estimated hot temperature and flags `THERMAL` above 100 °C; above
the material's Curie point it reports `>Tc`. Mixes 31/43/52 are suppression
materials without public high-flux power-loss curves, so their thermal rise is
reported as **not evaluated** instead of extrapolating low-flux μ''. The model
assumes a matched sinusoidal load; mismatch, DC bias, duty cycle, mounting and
ambient temperature can make the real rise worse. Measure the actual rise for
power designs.

Ferrite material data for mixes 31/43/52/61 includes initial permeability,
saturation flux, Curie temperature and Fair-Rite complex-permeability points
(μ'/μ''). Core loss is calculated from those points; the project does not claim
fitted Steinmetz coefficients, because the complex-permeability model is used
instead. Ferrite AL entries are typical values derived from Fair-Rite μi and
nominal dimensions; confirm the actual core batch.

The model is **first-order and behavioral**: the TLT section is a single TEM
line, not a full multi-line Guanella/Ruthoff derivation or an EM simulation;
the differential two-port cannot represent a choke's common-mode stopband.
Verify the real winding, common-mode impedance, core loss and
temperature/DC-bias derating on hardware. SPICE/LTspice/Qucs exports represent
the ideal transformer part; SPICE adds the scalar leakage/core-loss terms, but
the TLT line section is not exported.

### Diplexer / multiplexer designer

**Tools → Diplexer / multiplexer designer…** supports five modes:

- **LPF + HPF** — low-pass cutoff and high-pass cutoff.
- **BPF + BPF** — independent center and bandwidth for the low and high bands.
- **Duplexer TX/RX** — independent TX/RX center frequencies and bandwidths,
  with a minimum isolation target and optional automatic order search.
- **Triplexer (3 bands)** — low/mid/high band-pass branches combined at a
  common input; ports are **1 = common**, **2 = low**, **3 = mid**, **4 = high**.
- **Multiplexer (N bands)** — editable table of label/center/bandwidth rows;
  add or remove bands. Ports are **1 = common**, then outputs in frequency
  order. Metrics, plot, branch schematics and BOM scale with the band count.

The first two modes share family, order, ripple/stopband rules and reference
impedance, then combine at a common input. Ports are **1 = common**, **2 = low
band**, **3 = high band**. The dialog reports the two passbands, worst insertion
loss, out-of-band transmission, input return loss and crossover, plus a
21-point sample table. It can export the combined `.s3p` and each branch as
`.s2p`; the same engines are available as `filterdesk diplexer` and
`filterdesk band-diplexer` (see [§10](#10-command-line-reference)).

Results are split into **Metrics**, **Magnitude** and **Schematic** tabs.
**Magnitude** plots the combined-network S-parameters versus frequency on a
logarithmic frequency axis and a dB vertical axis: output paths (S21/S31/S41),
input return loss (S11) and the worst output-to-output isolation. The plot uses
a −160 dB floor so the passbands and skirts remain readable; exact deeper nulls
are not physical.

**Schematic** reuses the same ladder drawing as the main filter designer and
shows one sub-tab per branch: Low/High for LPF+HPF and BPF+BPF, TX/RX for the
duplexer, and one tab per band for triplexer/multiplexer. It is a read-only
display. **Export schematic…** writes the current branch to **PNG, SVG or PDF**
with a white background and black lines, independent of the application theme.

**E-series snap** (None/E24/E48/E96) snaps every branch, reanalyzes the combined
network and updates the curves, metrics, schematic and BOM together. The default
strategy preserves each L·C resonance as closely as possible. If snapping makes
a duplexer miss its isolation target, the table shows **NOT met**; it is not
hidden. Narrow-band BPF branches are sensitive: E24 can detune them severely, so
use E48/E96 or no snap and check the recomputed metrics before exporting the BOM.

**Parasitics…** applies finite-Q / parasitic models to every branch and
reanalyzes the combined network. Available assumptions: inductor Q, DCR, parallel
capacitance, SRF, capacitor ESR and ESL. Q uses each branch center (BPF) or
cutoff (LP/HP) as its reference frequency. The model is global across branches
and first-order: it is not a vendor component model, thermal simulation or
high-power validation. As with snapping, the metrics, curves, schematic and BOM
all use the same non-ideal circuits.

**Open system… / Save system…** persist the designer configuration as a
`.fdsys.json` file: kind, bands, order/family, ripple/stopband, Z0, sweep,
E-series and parasitics. Derived circuits, metrics and S-matrices are not stored;
opening rebuilds them. This is separate from the single-filter project format.

**Sensitivity…** perturbs every L/C/R in every branch by ±delta and reanalyzes
the combined network. The table ranks components by impact and shows the change
in worst isolation (duplexer), insertion loss and out-of-band transmission. It is
deterministic, not a Monte Carlo/yield analysis.

**Monte Carlo…** draws random L/C/R tolerances (uniform ±tol or normal with
sigma = tol/100) and estimates yield. For duplexers, a trial passes when worst
isolation and maximum insertion loss meet their targets. For diplexers and
multiplexers, it passes when maximum insertion loss and worst out-of-band
transmission meet the configured targets. The report includes yield, pass/fail
counts and min/percentile/max statistics. Default is 200 trials; large runs can
take seconds. It does not include thermal, power, EM or vendor model data.

**Export build sheet…** writes a combined system BOM as Markdown, CSV or HTML.
It includes the system metrics, one row per physical component with a leading
**Branch** column, optional grouping, and the model assumptions. CSV always
starts with `branch,ref,qty,…` so duplicate refs in different branches remain
unambiguous. Because the BOM uses the already-analyzed snapped/parasitic
circuits, its values match the displayed response.

**Assign parts…** maps real library parts to physical L/C components. It offers
automatic nearest-part assignment within a configurable maximum delta, plus
manual selection from the filtered library. Components outside the delta remain
unassigned instead of receiving a poor substitute. Assignments appear as
manufacturer/MPN/package in the BOM and HTML/PDF report.

**Apply assigned parts** replaces each L/C value with the assigned part value
and applies available DCR/SRF or ESR/ESL, then reanalyzes the system. Series and
parallel LC resonators now carry separate sub-part models. Brune/dual-Brune
sub-parts receive the value but still report that their parasitic model is not
yet supported. Applying a far-away manual part can materially change the
response, so check the recomputed metrics.

**Compare measurements…** compares 2-port VNA captures with the simulated
system paths: common → each output, plus adjacent output ↔ output isolation
paths. Each `.s2p` is measured from the first to the second port with all other
system ports terminated in 50 Ω. The dialog reports S21/S11 RMS and maximum
error per path. This is not a true N-port VNA measurement.

**Export report…** writes a self-contained HTML or PDF report with the system
summary, magnitude plot, one schematic per branch, the combined BOM table and
the model notes. The HTML embeds its images, so it can be shared without extra
assets; the PDF is generated directly with Qt and is ready to print.

In **Duplexer TX/RX** mode, ports are **1 = antenna**, **2 = TX**, **3 = RX**.
Isolation is the combined `|S32|` in each band; the dialog reports TX/RX
isolation, worst isolation, insertion loss and return loss, and flags whether
the target was met. With **Auto order** enabled, the lowest order in the selected
range that meets the isolation and insertion-loss targets is chosen. If none
meets them, the best attempt is shown with a clear warning.

BPF passbands use the family's cutoff convention and must not overlap; the sweep
must cover both passbands. The metrics belong to the **combined** network,
including the interaction between both branch input admittances. The model is an
ideal common-node LC duplexer: it does not include an antenna, cavity resonators,
a circulator, isolation network, component parasitics beyond the selected
models, thermal behavior or high-power validation. Do not treat it as a repeater
duplexer without the required isolation analysis.

**Triplexer (3 bands)** uses the same common-node model with three band-pass
branches. It reports each band's insertion loss, worst out-of-band transmission
to the other outputs and input return loss, plus the low/mid and mid/high
crossovers. Adjacent passbands must not overlap and the sweep must cover all
three. The triplexer is available in the GUI and as `filterdesk triplexer`.

### Component library

**Tools → Component library…** (`filterdesk components`) browses a curated
catalog of real manufacturer part numbers. The starter catalog contains Murata
C0G 0603 capacitors and 18 Coilcraft 0603CS inductor values with catalog-level
values, package, tolerance, DCR/SRF/Q and source links. The Coilcraft parts
include datasheet Q(f) curves from 3.9 nH to 270 nH. Use **Load library…** /
**Export library…** for your own versioned `filterdesk.components` JSON.

The catalog is intentionally **not** a vendor model database: ESR/ESL/SRF/Q
fields that are not directly available remain unset, and no vendor SPICE or
model data is redistributed. Verify the current datasheet before ordering. This
v1 does not automatically replace circuit values or assign parts to BOM rows;
it is a lookup/selection tool.

#### Manufacturer models

A catalog part can include an optional frequency-dependent model:

```json
"model": {
  "model_id": "vendor-q-curve",
  "source": "datasheet figure 5",
  "confidence": "datasheet",
  "q_points": [[1e6, 100], [10e6, 60], [50e6, 35]],
  "esr_points": []
}
```

- `q_points` apply to inductors; `esr_points` apply to capacitors.
- Points are sorted by frequency and interpolated log-log; outside the range the
  nearest endpoint is used.
- **Apply assigned parts** applies curves to simple L/C arms. Composite
  series/parallel resonators keep constant DCR/ESR and show a warning.
- The catalog does not redistribute vendor SPICE decks; import only data you are
  allowed to use. Model confidence and source are shown in the part details.
- A ready-to-load example is in
  [`examples/component_library_models.json`](../examples/component_library_models.json):
  Coilcraft 0603CS Q curves from the public datasheet and Murata C0G parts
  without invented ESR curves.
- **Import Q/ESR curve…** attaches a two-column `frequency,value` CSV to the
  selected part. Comments start with `#` or `!`, the header is optional and SI
  suffixes are accepted (`1M`, `100m`). Inductors receive `q_points`;
  capacitors receive `esr_points`. The same operation is available from the CLI:

  ```bash
  filterdesk component-curve \
    --library components.json \
    --part 0603CS-10NXJRW \
    --curve q \
    --csv q_curve.csv \
    --output components_with_curve.json
  ```

  A template is in
  [`examples/component_curve_template.csv`](../examples/component_curve_template.csv).
- **Model vs measurement…** compares the selected part's Q or ESR model against
  a measured two-column CSV. The dialog shows measured/model values, absolute
  and relative error, marks points outside the model's frequency range, and
  reports RMS, maximum absolute error and mean relative error over the
  overlapping range. The same comparison is available from the CLI:

  ```bash
  filterdesk component-compare \
    --library components.json \
    --part 0603CS-10NXJRW \
    --curve q \
    --csv measured_q.csv \
    --json
  ```

  This is a curve-level comparison, not a full fixture de-embedding or a
  component-level VNA calibration workflow. Use a calibrated measurement and
  keep the fixture/reference-plane metadata with the data.


### Microstrip / distributed calculators

**Tools → Microstrip line…** (`filterdesk microstrip`) synthesizes a
microstrip width from a target `Z0`, substrate (`FR4`, `RO4350B`, `RO4003C`,
`PTFE`, `Alumina`, `Air`) and frequency, using the Hammerstad-Jensen
quasi-static model. It reports `eeff`, guided wavelength, quarter-wave length,
and first-order conductor/dielectric loss (`dB/m` and for an optional length).
`filterdesk qwt` sizes a quarter-wave transformer
(`Z0 = sqrt(Z_low*Z_high)`), and `filterdesk stub` gives the width, length and
input reactance of an open or short stub at a chosen electrical angle.

**Tools → Coaxial stub notch…** (`filterdesk coax-stub`) is a separate TEM
calculator for a shunt cable stub: an open λ/4 stub or a shorted λ/2 stub whose
input is a short at the chosen notch frequency. It offers typical cable presets
(`RG-58`, `RG-8X`, `RG-213`, `RG-174`, `RG-316`, `LMR-400`, `LMR-600`) or a
Custom cable, and reports the physical length, guided wavelength, loss estimate,
notch depth, −3 dB bandwidth and loaded Q. The response tab plots S21/S11 and
the dialog exports the full response to CSV. It is a narrowband notch starting
point, not a complete filter synthesis; verify the cable velocity factor,
connectors and real loss with a VNA.

Limitations: strip thickness is not included in `Z0`; conductor loss uses a
surface-resistance/skin-depth approximation and dielectric loss the standard
quasi-static formula. The distributed **analysis** applies Kirschning-Jansen
dispersion when substrate geometry is stored, but the standalone calculators
report quasi-static values. Discontinuities, radiation and finite-ground-plane
effects are not modelled. Verify the layout with a 2-D/3-D field solver or VNA.

### Distributed microstrip realization (experimental)

**Design → Distributed microstrip realization…** converts the current low-pass
specification into a cascade of microstrip lines, or the current high-pass
specification into a series/shunt-stub prototype. It is intended for PCB
filters, not for arbitrary distributed networks.

- Supported: **Butterworth** and **Chebyshev-I low-pass** (order **1–5**) and
  **high-pass** (order **1–5**). High-pass uses λ/8 series-open and
  shunt-short stubs whose `Z0` values are numerically fitted to the lumped HP
  response; the CLI/GUI report the pass/stop gates.
- Orders **1–3** use the analytical stepped-impedance formulas. Orders **4–5**
  use a bounded numerical fit and are accepted only if passband/stopband gates
  pass; otherwise the tool returns an explicit error instead of a questionable
  design.
- Choose substrate, requested electrical length and a `Z0` range (default
  **10–250 Ω**). The tool starts at the requested angle and adjusts it (up to
  80°) to keep every line inside the range; warnings report the adjustment and
  any very narrow/wide traces. High-order fits may sit near the impedance limits.
- Series inductors become high-impedance lines and shunt capacitors become
  low-impedance lines. The preview lists `Z0`, trace width, length and angle.
- Apply creates a normal circuit: it appears in the schematic, component table,
  project, BOM and Touchstone export. The action is undoable.
- The model is **experimental**: lines use Kirschning-Jansen dispersion and
  open stubs include the Hammerstad open-end fringing correction when substrate
  `er`/height/width are available. Step discontinuities, radiation, coupling and
  fabrication tolerances are not modeled. It is not a hardware-validated
  engine. Verify the board with Touchstone/VNA.
- **High-pass series stubs are an ideal TEM prototype**, not a direct
  microstrip layout. Use Kuroda transforms, coplanar/slotline structures or EM
  before fabrication. No bends, tees, dispersion, radiation, coupling or
  hardware validation are included.
- `--realization shunt` produces an **all-shunt microstrip** prototype with
  only series lines and shunt short stubs:
  - **Order 3** uses the bounded numerical Kuroda-style fit, with a wide
    `Z0` range recommended (default 10–250 Ω).
  - **Order 5** uses the exact Hong & Lancaster **optimum-distributed** table
    (Chebyshev-I, 0.1 dB): five shunt short stubs of electrical length
    `theta_c = 35°` and four series lines of `2 theta_c`, giving a
    commensurate response of order 9. It requires equal ports.
  - A symbolic Kuroda transform for a high-pass series capacitor would need an
    ideal transformer, so it is not used for the microstrip all-shunt path.
  - The distributed dialog exposes the same choice, explains unsupported
    order/family/ripple combinations before Compute, and runs the synthesis in
    a background worker. Both variants still need EM/hardware validation.
  - The dialog and build sheet show a **practicality estimate**: approximate
    board size, grounded via count, narrowest trace and an
    `ok`/`caution`/`impractical` level. For example, the order-5 HP at 100 MHz
    is estimated at ~1.3 m of board and is flagged as impractical for home
    fabrication; at 1 GHz it becomes practical. For HF, prefer a lumped LC
    filter or a coaxial stub. This is guidance only, not a layout or DRC.
- **SPICE netlist** export now represents series lines and shunt stubs with
  ideal lossless `T` elements (open/short stub terminated). Integer-ratio
  Guanella TLTs export as parallel/series `T` lines with an optional center-node
  `Lcm`; Ruthroff 1:4 step-up exports as one bootstrap `T` line with a floating
  balanced load. The Transformer / balun / unun dialog exposes **Export TLT
  SPICE…** for these supported kinds. Both are validated with ngspice. LTspice
  `.asc`, Qucs `.sch`
  and reverse/other Ruthroff ratios remain unsupported. Loss, dispersion,
  discontinuities and radiation are not in the exported model.

On the command line:

```bash
filterdesk distributed --family butterworth --response low_pass --order 3 \
  --cutoff 100M --substrate FR4 --json
filterdesk distributed --family chebyshev_type_i --ripple 0.1 --response low_pass \
  --order 5 --cutoff 100M --export-s2p out.s2p --export-build-sheet bom.csv
filterdesk distributed --family chebyshev_type_i --response high_pass \
  --order 3 --cutoff 100M --ripple 0.1 --substrate FR4 \
  --realization shunt --export-s2p highpass_microstrip.s2p --json
filterdesk distributed --family chebyshev_type_i --response high_pass \
  --order 5 --cutoff 100M --ripple 0.1 --substrate FR4 \
  --realization shunt --z0-min 10 --z0-max 250 \
  --export-s2p highpass_order5.s2p --json
```

### Coupled-line bandpass filter (experimental)

**Design → Coupled-line BPF…** (`filterdesk coupled-line`) synthesizes a
narrowband parallel-coupled half-wave-resonator BPF from a low-pass prototype.
It supports **Butterworth** (order 1–9) and **Chebyshev-I** (odd order, equal
50 Ω terminations). The result includes:

- the J-inverter value, even/odd impedances (`Z0e`, `Z0o`) and coupling for each
  coupled section;
- first-pass **width and gap** for the selected substrate, plus even/odd
  effective permittivity;
- a routed layout in **edge-coupled**, **hairpin** or **interdigital (vias)**
  style;
- the ideal 2-port S11/S21 response from cascaded J-inverters and shunt
  resonators;
- Touchstone `.s2p`, SVG/DXF sketches and **DRC + Gerber/drill** fabrication
  files for all routed modes.

Example:

```bash
filterdesk coupled-line --center 100M --bandwidth 10M --order 3 \
  --family chebyshev_type_i --ripple 0.1 --substrate FR4 \
  --layout hairpin --layout-output coupled_layout.svg \
  --output coupled.s2p --json
```

`--substrate NAME` selects the PCB stackup; `--layout {edge,hairpin,interdigital}`
with `--layout-output FILE.svg` or `FILE.dxf` writes the layout. Add
`--gerber-dir DIR` to write routed copper/outline Gerbers and an Excellon drill
file. Gerber export is available for **Edge-coupled (routed)**,
**Hairpin (routed)** and **Interdigital (vias)**. Interdigital vias are included
in the DRC, copper Gerber and drill file.

Edge-coupled uses the classic staggered parallel-coupled-line topology:
`sections + 1` half-wave lines, consecutive lines overlapping by one
quarter-wave section. The first line carries the input, the last the output and
the intermediate lines are open-ended resonators. The layout uses a uniform
average trace width and the per-section synthesized gaps.

```bash
filterdesk coupled-line --center 100M --bandwidth 10M --order 3   --substrate FR4 --layout hairpin --gerber-dir ./gerber   --output coupled.s2p
```

The DRC checks minimum width, gap between different nets, board-edge margin and
zero-length/width segments before writing Gerber. Unrouted layouts are rejected.
The DXF/Gerber output is a **geometry handoff**, not an EM-validated board:
width/gap use a zero-thickness quasi-static Hammerstad-Jensen fit; finite copper
thickness, coupled-line dispersion, bends, discontinuities, open-end effects,
the electrical effect of shorting vias and EM coupling are not modeled. Use a
2-D/3-D field solver or VNA before building the board.

Manual line and stub elements are also part of the canonical netlist and both
ABCD/skrf backends. Stubs are not produced by the v1 low-pass synthesis; series
stubs, Kuroda transforms, hairpin/interdigital layout for distributed synthesis
and higher-order all-response synthesis remain future work.

### Cavity coupling-matrix filter (electrical)

**Design → Cavity filter…** (`filterdesk cavity`) synthesizes an all-pole
bandpass cavity design from the low-pass prototype. It supports **Butterworth**
and **Chebyshev-I** orders 1–12 with equal source/load impedance (50 Ω by
default). `--bandwidth` is the 3 dB bandwidth for Butterworth and the ripple-edge
bandwidth for Chebyshev-I. The output is an electrical coupling-matrix model:

- normalized coupling matrix and inter-resonator coupling coefficients `k`;
- input/output external Q (`Qe_in`, `Qe_out`);
- the 2-port S11/S21 response and a Touchstone `.s2p` export;
- optional uniform unloaded Q (`--qu`) for an estimated insertion loss.

The dialog provides auto sweep, the optional unloaded Q, the coupling table and
an S11/S21 response plot; **Export Touchstone…** writes the `.s2p` file.

```bash
filterdesk cavity --center 100M --bandwidth 1M --order 3 \
  --family chebyshev_type_i --ripple 0.1 --qu 500 \
  --output cavity.s2p --json
```

`--qu` is optional; omit it for ideal lossless resonators. The default sweep is
`center ± 10·BW` (clamped at `center/10`); override it with `--f-start`,
`--f-stop`, `--points` and `--spacing`.

**Physical dimensions…** (GUI) or `--physical` adds a first-order coaxial TEM
worksheet: quarter-wave (shorted with an optional capacitive top gap) or
half-wave, outer/inner conductor diameters, inner-conductor length, overall
height, tuning capacitance/gap, conductor/dielectric Q and estimated insertion
loss. The GUI can copy the estimated Qu back into the electrical design. CLI
options are `--wave`, `--outer-diameter`, `--inner-diameter`,
`--metal-conductivity`, `--dielectric-er`, `--loss-tangent`, `--tuning-gap`,
`--length` and `--physical-output` (JSON).

This is **not a fabrication-ready cavity model**: the physical view is a
first-order estimate and does not synthesize coupling iris/loop dimensions,
connectors, surface roughness, radiation or thermal effects, nor has it been
validated with EM or a VNA. Use the `k`/`Qe` targets with an EM solver or
measurement before fabrication. The phase reference of the electrical response
is aligned with the lumped ladder analysis; magnitudes and group delay are the
design outputs. The models are documented in
[ADR-051](adr/ADR-051-cavity-coupling-matrix.md) and
[ADR-052](adr/ADR-052-coaxial-cavity-geometry.md).

### Cavity coupling calibration (EM/VNA table inversion)

When you have EM or VNA data for the coupling hardware, `filterdesk
cavity-calibrate` inverts a monotonic table to the dimension needed for each
required `k` or external `Qe`. **Coupling calibration…** in the cavity dialog
loads the same CSV, shows the target/dimension table and a `dimension` vs
`k`/`Qe` plot, and exports the result as JSON. The table is user-supplied;
FilterDesk does not include a validated iris/loop model.

CSV format:

```csv
dimension_mm,quantity,value
1.0,k,0.004
1.5,k,0.006
2.0,k,0.008
5.0,qe_in,200
6.0,qe_in,150
5.0,qe_out,200
6.0,qe_out,150
```

`quantity` is `k`, `qe_in` or `qe_out`; duplicate dimensions are reduced by the
median and each curve must be strictly monotonic. Generate the target JSON with
`filterdesk cavity --json` (or use the physical geometry JSON):

```bash
filterdesk cavity --center 145M --bandwidth 1M --order 3 \
  --output cavity.s2p --json > cavity_targets.json
filterdesk cavity-calibrate --csv coupling.csv \
  --target cavity_targets.json --json
```

The result lists the required dimension for each target. Targets outside the
table are linearly extrapolated and flagged; a missing quantity curve is an
error. The calibration is only as good as the supplied EM/VNA data, and no
fabrication or validation claim is made.

### VNA-guided tuning

The full measurement protocol is in [VNA measurement protocol](vna-measurement-protocol.md).

Import a measured 2-port Touchstone file (**File → Import → Touchstone…**),
synthesize/analyze the nominal design, then use **Design → Tune to VNA
measurement…** (`filterdesk tune-vna`). The dialog fits the circuit's L/C/R
values to the measured **magnitude** of S21 and/or S11 over the overlap band.
The fit is a bounded local trim (`±20 %` by default) around the current values;
it reports initial/final RMS error in dB, the per-component changes, and can
apply the tuned circuit as one undoable edit.

Phase fitting is optional (`--fit-phase`): it adds a shared delay and per-signal
phase offsets, and is only meaningful with a known calibration/reference plane.
Deep stopband points are floored at −80 dB to avoid fitting noise. Bounds can be
local, wide or multi-start global; the fit can be restricted to selected refs in
the API. The CLI accepts a second `--holdout` capture and reads a
`<capture>.vna.json` metadata sidecar; the holdout is evaluated only after the
fit. Quality notes flag high RMS, values at bounds, delay at a bound and a
holdout much worse than the fit. Use a calibrated measurement and verify against
component tolerances before committing to hardware.

It does **not** model self-capacitance/SRF, AC resistance or Q, and accuracy
drops for very short coils (`length/diameter < 0.2`, flagged in the result).

When opened with an inductor selected in the schematic/table, the calculator
shows an **Apply to selected inductor** button: it turns the ideal value into the
physical winding (achieved L, DCR from the wire, core/turns/gauge provenance) and
installs it in the circuit as an undoable edit. Applying a toroid also derives a
saturation current (`I_sat = Bsat·N·Ae/L`) so the analysis can derate the
inductance for a DC bias. The model is described in
[ADR-016](adr/ADR-016-inductor-model.md): Q may be entered at a reference
frequency, `srf_hz` sets the parallel resonance, and the optional `dc_skin` loss
model makes the resistance rise with `sqrt(f)`.

---

## 12. Approximation families reference

| Family | `family` value | Cutoff | Required extras | Order |
| --- | --- | --- | --- | --- |
| Butterworth | `butterworth` | −3 dB | — | ≥ 1 |
| Chebyshev Type I | `chebyshev_type_i` | ripple-edge | `passband_ripple_db` | ≥ 1 |
| Chebyshev Type II | `chebyshev_type_ii` | stopband-edge | `stopband_attenuation_db` | ≥ 1 |
| Elliptic (Cauer) | `elliptic` | ripple-edge | `passband_ripple_db` **and** `stopband_attenuation_db` (As > Ap) | odd ≥ 3 |
| Bessel | `bessel` | −3 dB | — | 1–10 |
| Gaussian | `gaussian` | −3 dB | — | 1–10 |
| Legendre | `legendre` | −3 dB | — | 2–9 |
| Constant-K | `constant_k` | −3 dB (image) | — | ≥ 1 |
| M-derived | `m_derived` | −3 dB (image) | `m_parameter` (0, 1) | ≥ 1 |

Butterworth/Bessel/Gaussian/Legendre/constant-*k*/m-derived must **not** set
ripple or stopband attenuation; Chebyshev Type I must not set stopband
attenuation; Chebyshev Type II must not set ripple. Even-order elliptic needs a
transformer or unequal terminations and is **rejected** (use an odd order).
Even-order Chebyshev I uses the classical equal-ripple prototype plus an
ideal output transformer, so its response and element values match the textbook
tables.

---

## 13. Units and notation

Numeric fields accept engineering notation: an SI prefix and an optional unit.

- Examples: `140M`, `4.7p`, `10n`, `50`, `33e-9`, `1.5GHz`, `0.2pF`, `2.2uH`.
- Prefixes: `f, p, n, u (µ), m, k/K, M, G, T`.
- Unit suffixes are optional: `Hz`, `H`, `F`, `Ohm`/`ohm`/`Ω`, `s`, `S`.
- Case matters only for **`M`** (mega, 1e6) versus **`m`** (milli, 1e-3);
  `k`/`K` are both 1e3.
- Plain decimals and scientific notation are always accepted.

Values are displayed in engineering form (e.g. `4.7 pF`, `140 MHz`), and plot
axes use plain-decimal SI-prefixed ticks.

### Glossary for newcomers

- **Passband / stopband** — frequencies the filter should pass / reject.
- **Cutoff / corner** — the transition frequency; the UI states whether it is
  the −3 dB point, ripple edge or stopband edge.
- **S11 / S21** — input reflection and forward transmission; dB values are
  relative to the incident wave.
- **VSWR / return loss** — measures of impedance match.
- **E-series** — standard commercial component values (E6, E12, E24, …).
- **Toroid** — a ring-shaped magnetic core for inductors and transformers.
- **Unun / balun** — unbalanced-to-unbalanced / balanced-to-unbalanced
  transformer.
- **VNA** — vector network analyzer; measures S-parameters of a real circuit.
- **Model confidence** — whether a result is validated, cross-checked,
  estimated, experimental or not evaluated.

---

## 14. Troubleshooting and FAQ

**Printing shows nothing / "No circuit — click Synthesize".** You have not
synthesized yet. Press **Synthesize + Analyze** (`Ctrl+Return`).

**I changed the Specification but nothing updated.** Specification edits are not
applied automatically — press **Synthesize + Analyze**. (Circuit-level edits like
tuning *are* applied automatically.)

**"Invalid specification" when synthesizing.** A required field for the chosen
family is missing or out of range; check [§12](#12-approximation-families-reference)
(families/orders) and the field rules in [§11](#11-file-formats).

**The GUI will not start on a headless machine.** Set
`QT_QPA_PLATFORM=offscreen`.

**Import says the file has the wrong number of ports.** Only 2-port Touchstone
files map to an analysis result; `.s1p` files can be inspected but not overlaid.

**Optimize says "Add at least one enabled limit region first."** Add a limit in
the **Limits** dock and make sure its **On** flag is enabled.

**The Monte-Carlo run takes long.** Reduce **Trials** or sweep points; the run
happens in the background and reports progress in the status bar.

---

## 15. Model confidence and limitations

The filter response panel shows a compact **Model status** strip: synthesis
(e.g. `validated`), analysis (`cross-checked`) and components (`ideal`, or
`estimated` after parasitics). If the project has a T1/BAL1, their model status
is shown too. **Help → Model confidence…** shows the full inventory. The
statuses are:

| Status | Meaning |
| --- | --- |
| **validated** | Reference/golden cases or an independent solver agree. |
| **cross-checked** | Compared against a second backend or import/export round-trip. |
| **estimated** | First-order/approximate model; assumptions are documented. |
| **experimental** | Useful workflow, but not yet validated on hardware. |
| **not evaluated** | Calculator or interface exists, but it is not a validated model. |

Important examples: LC synthesis and T1 are validated; ABCD↔scikit-rf and
Touchstone I/O are cross-checked; ideal filter components are a separate
`ideal` state (upgraded to `estimated` when parasitics are applied); ferrite
loss/temperature, microstrip and toroid calculators are estimated; VNA tuning,
Guanella/Ruthroff TLT and distributed microstrip synthesis are experimental. The
build sheet includes an **Assumptions** section with the same model limits. The
detailed test cases and tolerances are in
[Validation matrix](validation-matrix.md).

## 16. Known limitations

- **Lumped-element ladders only.** Distributed line/stub calculators exist, but
  transmission lines, stubs and coupled inductors are not ladder elements.
  Unequal ports use an ideal **output** transformer or a boundary `BAL1`;
  mid-ladder transformers are not implemented. The balun/TLT model is
  behavioral, not a full Guanella/Ruthroff or EM simulation.
- **Transformer exports**: the ideal `T1` is included in analysis, compliance,
  project files and the BOM. SPICE uses an exact E/F controlled-source model;
  LTspice `.asc` embeds the same directives; Qucs `.sch` uses a `Tr` component
  whose `T = Np/Ns`, already checked against Qucs-S 26.2.0.
- **Even-order elliptic** is rejected (it needs an unequal-R Cauer synthesis);
  **even-order Chebyshev I** uses the classical prototype + output transformer
  and matches textbook values (see §12).
- **Order caps** apply to some families (Bessel/Gaussian 1–10, Legendre 2–9).
- **Real-inductor model is approximate**: `dc_skin` is a simple `sqrt(f)` law, DC
  bias uses a core-agnostic `1/(1+(I/Isat)²)` derating, and air-core coils do not
  model SRF/Q (see [ADR-016](adr/ADR-016-inductor-model.md)).
- **Ferrite loss/thermal model**: thermal loss is evaluated only for power-rated
  mix 61 using low-flux complex-permeability data; 31/43/52 are marked not
  evaluated because public high-flux curves are unavailable. It is not a
  high-flux thermal simulation; validate power designs with the core datasheet or
  measurement. Ferrite AL values are typical μi/dimension-derived values; confirm
  the exact batch.
- **N-port connections are ideal**: connected ports use zero-length nodes and
  no discontinuity, isolation network or reference-plane de-embedding.
- **Circulators/isolators are first-order models**: IL/isolation/RL are
  independent magnitudes, not a ferrite-junction simulation. Cavity filters are
  not implemented.
- **Coupled-line BPF geometry is quasi-static**: width/gap use a zero-thickness
  Hammerstad-Jensen fit. Edge-coupled, hairpin and interdigital are routed with
  DRC, RS-274X Gerber and Excellon drill output; edge-coupled uses a uniform
  average trace width and per-section gaps. The electrical model does not
  include finite thickness, dispersion, bends/discontinuities, via parasitics or
  EM coupling, so the artwork is a geometry handoff and not an EM-validated
  board.
- **Markers** are limited to 8 and **limits** to 10.
- The GUI analyzes with the `abcd` backend; use the CLI `--backend skrf` for a
  cross-check.

---

## 17. License

FilterDesk is licensed under **Apache-2.0**. See [`../LICENSE`](../LICENSE) and
[`../NOTICE`](../NOTICE). The GUI dynamically links Qt via PySide6 (LGPL-3.0).

FilterDesk is developed by **LU2EFI**, an amateur radio operator (callsign).
