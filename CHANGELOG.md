# Changelog

Round-by-round history of ARPES viewer, newest first. Each entry says what
changed and, more usefully, *why*. The minor versions before the current
one are each merged into one summary (1.3, 1.2, 1.1, 1.0), and the forty-eight rounds
before 1.0.0 ten at a time at the end. When a new minor version starts
(1.2.x to 1.3.0, say), the previous one's entries are merged into one
summary of it.

What the program does and how to use it is in [README.md](README.md); this
file is the record of how it got that way.

---

## 1.5.1 — 2026-12-30

Added SOLEIL ANTARES MBS A-1 angular scale calibration, separated the three
detector corrections into independent modes with distinct dataset tags, and
enforced de-grid-first processing order (addresses issue #23).

- **SOLEIL ANTARES MBS A-1 angular scale calibration (`ANTARES_MBS_L4Ang0d8_v1`):**
  - Added Qt-free `arpes_viewer.tools.processing.antares_angle_calib` (re-exported
    from `tools.processing.detector`) implementing the universal $R = E_k / E_p$
    angular compression model for wide-angle `L4Ang0d8` across all pass energies
    (anchored to 2H-WSe₂ PE100 and 30° twisted graphene PE200 benchmarks for
    $R \in [0.40, 1.50]$), plus manual `(S_slit, S_defl)` overrides for
    unbenchmarked modes (`L4MAng0d7`, `L4Ang1d6`, `L4Ang3d9`).
  - Automatic metadata detection from `MBS.*` keys (`MBS.lens_mode`,
    `MBS.passenergy`, `MBS.Acqui_mode`, `MBS.center_ke`), spatial-mode rejection
    (`scan.no_angle_axis`), `cut`/`map`/`kz_map` & `axis0.role` axis-role guards,
    double-correction guard (`det.angle_scale.applied`), zero-copy axis rescaling,
    and canonical `det.angle_scale.*` provenance.
- **Independent detector-correction modes & tags:**
  - `DetectorDialog` (`Tools -> Basic -> Detector corrections...`) now asks on
    opening which of the three independent corrections to run — **Angular scale
    calibration** (`[angle]`), **Keystone correction** (`[keystone]`), or
    **Bad regions** (`[badpx]`) — instead of stepping through a single combined
    pipeline.
  - Added `[angle]`, `[keystone]`, and `[badpx]` to `tools.runtime.naming`
    (keeping `[det]` for combined or legacy datasets).
  - Updated `L.detector_correction` (and MCP `op_detector_correction`) with the
    optional `angle_scale` parameter (`"auto"`, `(s_slit, s_defl)`, float, or
    dict) and automatic mode-specific tagging.
- **De-grid-first processing order:**
  - `degrid.not_pixel_locked` now rejects datasets that have already undergone
    detector corrections (`detcorr.*`, `det.angle_scale.*`, or `detector` step),
    so detector grid removal always runs first on the raw data before angular
    scale calibration, keystone, or bad-region patching.

## 1.5.0 — 2026-12-17

A comprehensive physics, numerical-accuracy, concurrency, and performance pass
across the crystal, spectral, momentum, processing, loader, and viewer modules,
plus selectable deflector geometry modes and optional photon-momentum correction.

- **Momentum conversion geometry & photon-momentum correction:**
  - `momentum.kspace`, `momentum.cutk`, Map/Cut k-conversion dialogs, and
    `live.py`/`workspace.py`: added a 3-way **Deflector mode** selector
    (`Polar (default)`, `Scienta DA30` radial electrostatic deflector per
    Ishida & Shin RSI 89, 043903, and `MBS deflector` radially symmetric
    electrostatic octupole deflector confirmed from A1Soft/CALIB#28 DEFL and
    LAC calibration tables).
  - `tools.constants`: centralized CODATA 2018 physical constants (`K0_PER_SQRT_EV`,
    `A_CONST`, `K_PHOTON_PER_EV`, `K_B`, `BOHR_ANGSTROM`, `RYDBERG_EV`) shared
    across `kspace`, `kzconv`, `bands`, `bandfiles`, `fermi`, and `process`.
  - `momentum.kspace`, `momentum.cutk`, `momentum.kzconv`, and all three
    k-conversion dialogs: added an optional **Photon momentum** checkbox
    (off by default) with photon energy and incidence angle controls.
- **Crystal, Brillouin-zone & band-comparison physics fixes:**
  - `crystal.bz2d.reciprocal_vectors_2d`: reversed the cross products so the
    2-D reciprocal basis satisfies `a_i · b_j = +2π δ_ij`.
  - `crystal.bandfiles.read_hr`: preserve file order of `R` vectors within
    chunked `np.unique` so Wannier90 degeneracy weights stay aligned; also
    scan past degeneracy lines in `detect()` for large `_hr.dat` files and
    handle lowercase Fortran `d` exponents and hyphenated `BANDGRID_3D`
    headers in `read_bxsf()`.
  - `crystal.bandfiles.read_spaghetti`: convert Wien2k momentum and path
    distance from `bohr⁻¹` to `Å⁻¹`.
  - `crystal.moire.hex_moire_lattice_fast` & `_mini_bz_rotation`: use the
    exact heterobilayer period `a_top * a_bot / sqrt(a_top^2 + a_bot^2 - 2 a_top a_bot cos(theta))`
    and `arctan2` for quadrant- and sign-safe rotations.
  - `crystal.compare`: fixed azimuth rotation sign (`+source.rotation_deg`) in
    `experiment_along_path()` and refined `symmetry_fold()` for trigonal (3-fold),
    tetrahedral cubic (2-fold), and triclinic (1-fold) space groups.
  - `crystal.spacegroups`: corrected centering of `Amm2`–`Aea2` (SG 38–41) from
    `'C'` to `'A'`.
  - `crystal.bands.named_path`: fixed index shifting when a path contains two
    or more `|` jumps.
- **Spectral analysis & momentum fixes:**
  - `momentum.cutk.convert_cut(radial=True)`: interpolate negative and positive
    `k_par` branches independently so `k_par = 0` is not misplaced at `k = 0`
    and the `±|k_perp|` gap is never bridged.
  - `momentum.kzconv.kz_bounds`: NaN-safe endpoint combination when one energy
    endpoint has no real `k_z`.
  - `spectra.peaks`: fixed peak area calculation when `fermi=True` (using
    pre-convolution area factor), added Fermi cutoff to `LineFit.component()`,
    added optional intrinsic `gaussian_width` to `"voigt"` profiles, and
    replaced numerical `np.trapezoid` in `_area_factor` with the exact
    closed-form Voigt integral via `wofz` (also restoring NumPy 1.x support).
  - `spectra.dispersion.self_energy`: replaced Gaussian quadrature subtraction
    with Olivero–Longbothum Voigt deconvolution and Jacobian error propagation
    for Lorentzian MDC widths; optimized `suggest_bare_velocity()` to a 1-step
    linear least-squares solve (~50× faster).
  - `spectra.fermi`: switch `fermi_edge_model()` to direct Gaussian quadrature
    when `kT > sigma`, include instrumental resolution in `divide_fermi()`
    cutoff, and clarify `thermal_width` docstring.
  - `spectra.corelevel` & `corelevel_table`: corrected inverted spin-orbit
    doublets for `Na 2p` and `Co 3p`, incorporated `DOUBLET_RATIO` in doublet
    partner scoring, respected `chemical_states` in higher-order lines, and
    used the fitted kinetic Fermi level for Auger lines.
  - `spectra.spin` & `spectra.pocket`: replaced the small-`P` instrumental
    asymmetry approximation with exact `tanh((L+ - L-)/4)` averaged across all
    magnetisation pairs, and propagated `area_error` into
    `PocketSeries.fermi_velocity()`.
- **Signal processing, loaders, concurrency & UI fixes:**
  - `processing.process`: clamp Savitzky–Golay windows down on even-length
    axes (preventing `ValueError`), respect descending axis sign for odd-order
    derivatives, deduplicate and close `symmetry_operations()` under inversion
    and mirrors, and vectorize `tougaard_background()` (100–1000× faster).
  - `processing.volume`: optimized `sample_plane()` to interpolate only 1–2
    adjacent 2-D slices instead of copying the full 3-D cube twice (100–500×
    less memory), added `1e-9` boundary tolerance, and fixed `project_volume`
    MIP mode returning `NaN` instead of `-inf` on empty rays.
  - `ui.panels.kzconv` & `ui.panels.degrid`: fixed half-pixel `setRect` offset
    on preview images so Brillouin-zone lines align accurately.
  - `ui.panels.volume`: aligned 3-D gamma (`scaled ** gamma`) with 2-D viewers.
  - `ui.common.crashguard`, `loader.scan`, `ui.viewers.widgets`: fixed
    cross-thread `QTimer.singleShot(0, app, show)`, added `RLock` to
    `HANDLES` and `NxsData`, added `copy=None` to `LazyCube`/`LazyArray.__array__`
    for NumPy 2.0+, and fixed 1-D kinetic energy broadcasting in `to_kspace_cube`.
  - `loader` & `agent`: guarded SES binding-energy sign negation, Diamond I09
    explicit-eV `< 30` heuristic, CASSIOPEE descending energy axis bounds,
    `workspace.shift_energy` cumulative `fitEF.ef_subtracted`, atomic `0o600`
    creation for `agent_bridge.json`, C-level `np.fromstring` parsing in
    `cassiopee.parse_scienta` and `bandfiles._line_chunks`, BLAS matmul in
    `WannierModel._hamiltonians`, and display caching in `_for_display`.
  - **VASP `ISPIN=2`, job lifecycle, NaN/axis edge cases, EPS & memmap cleanup:**
    - `crystal.bandfiles`: preserved spin-down bands in `read_eigenval()` and
      `read_procar()` for `ISPIN=2`, added `CONTCAR` fallback, snapped tiny
      negative fractional coordinates before `mod 1.0`, and mapped `x2-y2`/
      `z2`/`xy`/`yz`/`xz` orbital columns to `d`.
    - `ui.common.jobs`, `ui.viewers.windows`, `ui.panels.process`,
      `ui.panels.kzconv`, `app.py`: called `deleteLater()` on finished job Qt
      objects, guarded `one_at_a_time` callbacks against deleted widgets,
      prevented busy-job synchronous HDF5 fallback on the GUI thread,
      snapshotted `kzconv` provenance settings at submission time, and cleared
      unreferenced `current_data` in `free_memory()`.
    - `processing.analysis`, `momentum.kzmap`, `processing.degrid`,
      `processing.dataops`, `spectra.curves`, `spectra.fermi`: fixed descending
      energy axes in `shift_bins()`/`fs_correction()`, removed out-of-bounds
      edge smearing in `arbitrary_cut()`, hardened `kzmap` (`region_edc`,
      `fit_levels` with `hv`, `align` NaN/zero-step guards), made `degrid`
      NaN-safe with Hermitian notch taper and `(0, 2)` empty `_fundamentals`,
      kept all-NaN blocks as `NaN` in `compress()` and `rebin()`, and required
      finite `ef` error in `fit_channels()`.
    - `tools.output.export`, `agent.server`, `loader.formats.ses`,
      `loader.beamlines.cassiopee_spin`: enforced 7-bit ASCII escaping and
      3-char hex colors in EPS export, marked file-writing MCP tools
      (`get_profile`, `get_image`, `viewer_screenshot`) non-read-only and
      fixed keyword forwarding in `convert_cut_to_k`/`convert_map_to_k`, and
      closed/avoided `np.memmap` leaks during `list_entries()`.
  - **Crystal fixes, UI rendering caches, momentum loop speedup & UI modularization:**
    - `crystal.lattice`, `crystal.planecut`, `crystal.fermisurface`:
      detected primitive rhombohedral-axes input in `primitive_vectors()`,
      added orthogonality check with conventional-cell fallback in
      `to_model_frame()`, and replaced 26-neighbour clipping with exact
      `bz3d.face_planes` sequential Sutherland–Hodgman clipping.
    - `ui.panels.figure_painter`, `ui.panels.figure_canvas`, `ui.panels.volume`,
      `ui.viewers.widgets`: added bounded panel `QImage` cache and moved
      `setMinimumSize` out of `paintEvent`, cached coloured 3-D slice
      `QImage`s across interactive rotations, and folded `gamma` into the
      256-entry colormap LUT.
    - `momentum.kspace`, `momentum.kzconv`: pre-masked `convert_map()` to the
      light cone before inverse trig with an affine fast path for uniform
      angle axes; hoisted `alpha_index` and `hv`-step regularity checks out of
      the energy loop in `to_kz_cube()` and added `rebin.box_filter`
      anti-aliasing.
    - **UI modularization:** split `figure.py` (`figure_painter`,
      `figure_canvas`, `figure_tools`), `widgets.py` (`data_model`,
      `export_dialog`, `controls`), and `windows.py` (`bz_dialog`,
      `fermi_dialog`, `kconv_dialog`, `data_ops_dialog`) with full backwards-
      compatible re-exports, and encapsulated `app.py` runtime state in
      `app_state.AppController`.
  - **Scientific colormaps, superconducting/spectral & DFT/crystal/spin extensions:**
    - `tools.output.colormaps`, `ui.viewers.controls`, `ui.viewers.widgets`:
      curated 16 publication-grade colormaps (`gray`, `viridis`, `inferno`,
      `magma`, `plasma`, `cividis`, `bone`, `hot`, `copper`, `blackbody`,
      `bluehot`, `blue`, `terrain`, `RdBu_r`, `coolwarm`, `redwhiteblue`) and
      added display-only **Log** (`log10`) and **Sym** (zero-symmetric `-M..+M`)
      toggles to `LevelBar`.
    - `processing.process`, `spectra.peaks`, `processing.detector`: added
      energy symmetrisation around `E_F` (`symmetrise_energy`), iterative
      `lucy_richardson` deconvolution, `doniach_sunjic` and `fano` peak
      profiles, superconducting `dynes_dos` / `fit_dynes_gap`, 2-D sub-pixel
      FFT phase-correlation drift alignment (`subpixel_shift_2d`,
      `align_frames_subpixel`), and `mcp_nonlinearity_correction`.
    - `crystal.bandfiles`, `crystal.bands`, `crystal.bz2d`, `crystal.highsym`,
      `spectra.spin`: added `read_vasprun` (`vasprun.xml`), `read_qe_bands`
      (`bands.dat.gnu`), non-collinear `read_procar_spin`, spinor Wannier
      `WannierModel.spin_expectation`, Popescu–Zunger `unfold_bands`,
      arbitrary `(hkl)` 2-D `surface_brillouin_zone`, 3-D `rotate_spin_vector`,
      and completed Setyawan–Curtarolo high-symmetry point tables for all 14
      Bravais lattices (`ORCC`, `ORCI`, `ORCF`, `MCL`, `MCLC`, `TRI`).
    - Regenerated all User Guide screenshots in `docs/images/` using
      `devtools/guide_screenshots.py` on synthetic demo data.
  - **SOLARIS URANOS & Scienta SES `.zip` photon-energy scans:**
    - `loader.formats.ses`, `loader.beamlines.solaris`: fixed loading of
      URANOS `.zip` hv scans and multi-region zips against the beamline's Igor
      loaders (`Zipped_data_loader.ipf`, `loadDimAndScales_2022.ipf`).
      `viewer.ini` now parses semicolon-separated `region_list`/`channel_list`,
      reads underscore axis scales (`width_offset`/`width_delta`/etc.) when
      `Spectrum_*.ini` is absent, handles bare-CR/UTF-8-BOM/subfolder zips,
      exposes every channel in a multi-channel region, honours `[SES]`
      `Energy Scale=Binding` and `[Run Mode Information]` CIS photon energies,
      stacks multi-region 2-D hv-scan zips and zipped per-hv `.ibw` folders
      (with `_LOGBOOK.txt` metadata such as sample temperature and undulator
      phase) into a `kz_map` on `E - E_F`, avoids decompressing `.bin`
      members during `list_entries()`, and recognises URANOS analyser serials
      when `Location` is left as the `Scienta` default.
  - **AI Assistant, MCP small/nano model tiers, Live API & publication figure fixes:**
    - `agent.server`, `agent.protocol`, `agent.catalog`, `ui.common.agentbridge`:
      fixed `*args`/`**kwargs` MCP schema exposure and bridge unpacking for
      `op_figure_from`, `op_figure_style`, `op_panel_set`, `op_select`,
      `op_run_tool`; added `ARPES_VIEWER_MCP_TOOLS` / `--tools` profiles
      (`full`, `compact`, `small`, `nano`) and `--mode auto|live|headless`;
      added compact `L.help("quick")` / `viewer_api_help("quick")` cheat sheet
      and structured parameter self-recovery hints on bad MCP arguments.
    - `ui.common.live`, `ui.panels.figure`, `ui.panels.figure_tools`:
      added `batch_process_cuts`, `extract_cut`, `fit_peaks`,
      `figure_add_panel`, `panel_annotate`, `figure_style(journal=...)`,
      batch `panel_set(index=[...]|"all", panel_title=[...])`, auto-reflow of
      arranged grids after `figure_style`/`panel_set`, wide-axis warning in
      `fermi_edge`, auto-mkdir on figure writes, `zone_labels` & explicit
      `zone_color` priority on BZ labels, and richer `FigureWindow.describe()`.
    - `tools.output.figure`, `ui.panels.figure_painter`: made
      `edge_labels_only` axis-label-aware (preserving inner panels' y/x labels
      when adjacent panels show different physical axes) and fitted
      below-panel colorbars + `Low`/`High` end labels cleanly within panel
      widths without overflow.
    - `ui.common.assistant` & tri-lingual User Guides (`docs/guide/{en,zh,fr}/07_ai_agents.md`):
      added MCP model-tier selector (`full`/`small`/`nano`), 4 quick ARPES
      task templates, inline step PNG thumbnail preview, updated screenshots,
      and new §7.8 documenting Nano / Small / Frontier capability boundaries
      with illustrated publication-figure examples.


## 1.4 — 1.4.0 to 1.4.3, 2026-12-02 to 2026-12-17

Non-ARPES dataset guards, SPEM drag-box and cursor integration, ANTARES Python
Control support, and the technical extending guide.

- **1.4.3** (2026-12-17): added `docs/EXTENDING_en.md`, `docs/EXTENDING_zh.md`,
  and templates (`docs/extending/templates/`) for lab-specific readers and tool
  panel extensions.
- **1.4.2** (2026-12-08 to 2026-12-16): simplified picture right-click menus,
  added *Integrate around the cursor*, axis-swap dataset operation, manual
  core-level peak picking, ANTARES spatial lens mode and beamline-optics scans,
  and ANTARES per-frame `Fermi_level_KE` reference.
- **1.4.1** (2026-12-08): drag-to-draw SPEM integration box (`DragBox`) and
  disabled mouse-drag panning in viewers (wheel zoom only).
- **1.4.0** (2026-12-02 to 2026-12-07): non-angle/non-energy dataset guards
  (`no_angle_axis`, `no_energy_axis`), per-point recorded Tango values in
  ANTARES (`scan.per_point`), COOX piezo stage `PIX`/`PIY`, and EDC-based SPEM
  maps.

## 1.3 — 1.3.0 to 1.3.6, 2026-11-02 to 2026-12-02

The program made usable by an AI agent through documented operations;
more readers; the Fermi-level tools reworked on measured data.

- **AI agents** (1.3.0–1.3.5): a beginner's guide, prompts and examples in
  `agentic/`; `L`, the documented operations of the running program
  (`ui/common/live.py`) and `API.md` generated from it (1.3.2); the **AI
  assistant...** started in one step; every operation and tool-panel
  button an MCP tool of its own (`op_<name>`, 1.3.5); the agent's steps
  saved as a script (1.3.3). Fixes from days of real data processed by an
  agent (1.3.1–1.3.2): the kz conversion's defaults, a Fermi fit with no
  edge refused, unfinished CASSIOPEE maps and stopped maps opened as far
  as they went, paths written the system's way, one naming rule for
  processed data.
- **Readers**: Diamond I09 (1.3.5); ANTARES scans of sensors (case 7) and
  focus scans with spectra (1.3.5); the files of ANTARES Python Control
  (srv11 / srv12) read in full, with every motor, the temperature, the
  ring current and the polarisation in every entry, so the experiment
  log's PIX / PIY are filled for any scan (1.3.6); SGM4 after the
  beamline's Igor loader (1.3.2).
- **Fermi level** (1.3.4–1.3.5): the Fermi edge fit and the Fermi-surface
  correction reworked on soft X-ray data (fit and offset channel by
  channel); kz Fermi levels aligned by hand or from a reference.
- **Analysis and viewers** (1.3.3): a Fermi-pocket analysis (under test),
  minimum gradient, a corrected self-energy (Kramers-Kronig), the SPEM
  viewer as two windows; viewer windows open where they were last moved
  (1.3.6); the plot tools' angled line measured from the vertical, as SRn
  turns it (1.3.6).
- **Experiment log**: the ANTARES log by default, many files at once
  (1.3.5).
- **Housekeeping** (1.3.6): outdated code removed after a review; Pillow a
  declared dependency, `pip install -e ".[test]"` for the tests. The user
  guides rewritten in eight parts (1.3.2) and kept up to date.

## 1.2 — 1.2.0 to 1.2.4, 2026-10-28 to 2026-11-02

The pip package, the step-by-step tools, the crystal and the calculation
side of the program, and the first ways for an AI agent to use it. The
last items below were made after 1.2.4 had been uploaded to PyPI, and first
published with 1.3.0.

- **Packaging and terms** (1.2.1–1.2.2): `pip install arpes-viewer`
  (`arpes-viewer` command), the PolyForm Noncommercial licence, the
  authorship stated in `NOTICE`, `CITATION.cff` with a Zenodo DOI, and the
  repository renamed `DingPei1995/ARPES-viewer` (1.2.3). Errors kept in a
  log file instead of a console window to close by mistake; a progress bar
  for every long step; Enter in a field takes the value, never presses a
  button.
- **Step-by-step tools** (1.2.0): sum repeated scans (with χ² checks of
  whether the sample changed), ridge detection, detector corrections
  (keystone and bad regions), a tight-binding fit, a crystal-structure
  view, calculated bands and stacked slices, each leading through numbered
  steps; the windows ask before closing and remember their settings
  (1.2.1).
- **Calculated bands** (1.2.0–1.2.1): Wannier90, Wien2k, VASP, Quantum
  ESPRESSO and the FPLO + Wannier tools' files recognised by content; bands
  along a path, contours on any plane, a 3-D Fermi surface; a fitted
  renormalisation Z and shift against a measured cut.
- **The figure composer** gets its own `.afig` format with the data and the
  source files, and arranging tools; Igor Pro export; demo data and example
  figures (1.2.0).
- **k-maps and the 3-D views** (1.2.4): the k conversions' energy rows
  (*Energy axis as E − E_F*, the offset behind a tick box); 3-D views of a
  k-map open on the filled planes; a slice-series figure of a map not on
  screen no longer vanishes.
- **The list and Combine** (1.2.4): a search box and sorting by name or
  type; *Combine* stacks cuts that share one axis (the other truncated to
  the common range) and sums repeated scans.
- **Crystal, Brillouin zone and tight binding** (1.2.4 and after): the
  space group first and the cell it allows; CIF files read block by block
  (a FullProf file had failed); **3D BZ** with any number of planes, each
  able to carry a measured map, and of coloured paths; *BZ overlap* for
  the old zone tool; the **Figure** tab (figure composer on top). The
  tight-binding fit groups neighbours by **symmetry orbit**, says it fits
  **one band**, and can fit **two hybridised bands** with their coupling
  and gap.
- **AI agents** (1.2.3–1.2.4): the file-based agentic workflow
  (`agentic/`, `docs/AGENTIC_WORKFLOW_en.md`) and the **MCP server**
  (`arpes-viewer-mcp`; `arpes-viewer --agent-bridge` to drive the window).
- **Code and documents** (after 1.2.4): `loader/nxs_file.py` split into
  `loader/scan.py`, `loader/native.py` and `loader/beamlines/antares.py`,
  with the loaders registered on first use; the code's comments describe
  each tool by what it does; the README reorganised (features first, each
  thing said once); this changelog condensed.

## 1.1 — 1.1.0 to 1.1.1, 2026-10-27 to 2026-10-28

Every tool put in sight, and the experiment log.

- **A tool panel beside the list**, with Basic and Advanced tabs, every
  tool grouped by the dimension of data it takes and greyed out, with the
  reason, until the selection fits. The k conversions, the Fermi-edge fit,
  Align Fermi levels, Remove detector grid and the Brillouin zone became
  tool-panel buttons; a viewer's Functions menu no longer repeats them.
  Under the list, one button per data operation (Combine, Truncate,
  Compress, Self-normalise); the right-click menu keeps only what is done
  to the rows, and a **Datasets box** gathers row actions such as
  Experiment info.
- **One window per operation**: Smooth, Second derivative, Curvature,
  Symmetrise and Background subtraction, in 2D and 3D; MDC fit and EDC fit
  as two tools with a guided fit; the 3-D view as three tools (3D slices,
  Notched cube, Volume projection) that open at a balanced sampling and
  resample on request; the multi-slice figure as *Slice series figure*.
- **The figure composer is a manuscript page**, and smoothed data is
  tagged as such.
- **The experiment log**: *Log format...* sets the columns once from a
  reference dataset's fields (renamed, reordered, saved per beamline);
  *Auto Exp. log* appends the selected datasets with no window.
- **Fixes**: Save the view and To figure composer failing on click; Diamond
  maps losing the positions that followed the scan; the tool panel
  overlapping on macOS (where a double-click now starts the program); tall
  windows now fit the screen; Close is always last in a dialog's buttons.
- Terms of use stated; user guides (en, zh, fr), PDFs and screenshots
  updated.

## 1.0 — 1.0.0 to 1.0.8, 2026-10-25 to 2026-10-26

The first numbered versions: the number and the date in the title bar and
at the foot of the main window, with a link for bug reports, so a user can
tell which build they have.

- **New beamlines**: ALS MAESTRO (1.0.3); ALBA LOREA, Diamond I05 and
  I05-1 (1.0.4); MAX IV Bloch (1.0.5); Elettra APE and ASTRID2 SGM4, after
  the readers in peaks and untested on real files (1.0.6); BESSY One Cube /
  One Square and SOLARIS URANOS (1.0.7); swept-mode kz maps from CASSIOPEE
  (1.0.1).
- **Combine datasets**: stack cuts into a map or join pieces of any kind
  end to end.
- **Plot tools on every viewer**, and names that say what they do.
- **k conversion**: a converted map stored in float16 by default (half the
  memory; its steps far below the counting noise); a grid coarser than the
  measurement averages instead of picking samples; the map conversion keeps
  the measured resolution; greyed-out inputs show what is actually used.
- **Better starting values**: self-normalisation on the usual choice; the
  3-D smoothing effective when applied at once; symmetrisation mirrors k,
  not energy; the Fermi cut-off starts at an E_F on the axis; joining
  starts on the axis the pieces differ along.
- The real reason is shown when a text file fails to load; the code is
  grouped into subpackages; user guides updated.

## Before 1.0.0

Forty-eight rounds of work, from the first reader of SOLEIL ANTARES
nano-ARPES files to the program that became 1.0.0, merged ten rounds at a
time (newest first). The detail of each round is in the git history.

### Rounds 41–48 and the run-up to 1.0.0 (to 2026-10-25)

Rounds 46–48 were saved together as the version of 12 October 2026.

- **Combining and comparing.** Cuts measured with the same settings
  (a temperature, gate or photon-energy series) can be stacked into a map;
  the new axis gets a role, a name, a unit and a step, and a photon-energy
  series becomes a kz map. Level min/max now hold while a slice moves, and
  pop-out snapshots keep the panel's colour scale.
- **Core-level check** (right-click a cut). Names the peaks of a wide
  core-level EDC against the X-ray Data Booklet's Table 1-1: Fermi edge
  fitted or hν − W, spin-orbit partners, solid-state values for gaseous
  elements, second- and third-order light, Auger lines, charging shifts,
  levels expected but missing. Weak lines are found beside a strong one
  (*Min height*, *Log counts*, peaks by hand), with a peak table and a zoom
  window showing −d²I/dE² / I.
- **Loaders.** ANTARES photon-energy (PhD) files open as one kz map, each
  frame referred to E_F by its own hν. A CASSIOPEE folder adds one row,
  named with its photon energy and polarisation. ANTARES spatial scans are
  titled and oriented from their real actuator names (coarse ST/SZ in mm,
  piezo PIX/PIY in µm), and open the way the beamline draws them.
- **Brillouin zone.** High-symmetry points marked in 3-D and on the
  contour, with a *Through point* list of offsets that put the cut plane
  through one of them (a static table per Bravais lattice, after Setyawan &
  Curtarolo); the zone on a k_z map is right for any surface, not only
  (001); tiling works for a plane far from Γ; the last crystal is
  remembered.
- **Speed and memory.** A map's sliders slice memory, not the file (one
  contour from a file in energy-fastest order reads every page: 55–130 ms a
  tick before); a memory box on the main panel; autosaved working copies
  written uncompressed (gzip cost 1.6 s per 100 MB) and deleted at a
  confirmed normal close, kept only after a crash; old session folders
  swept.
- **The main panel.** *Clear list* asks and offers to save what is
  unsaved; the right-click menu fits the selection and greys out the rest
  (and now looks greyed out); tooltips without the lag; a decimal point in
  every number box whatever the system language.
- **User guides** in English, Chinese and French, with reproducible
  screenshots from synthetic demo data, and PDF editions; running every
  window for them turned up a failed cut conversion on E − E_F data, a
  slower-than-needed map conversion and several layout faults, all fixed.

### Rounds 31–40

- **kz maps calibrated against their own Fermi edges** (31): fit the edge
  in every spectrum, shift each onto it, crop to the common range,
  normalise -- so absolute energies no longer rest on nominal photon
  energies and a work-function table.
- **k_z conversion** (32): the photon-energy map inverted in closed form
  rather than projected and re-gridded (which took 200 s on a real cube),
  with the in-plane component of a tilted manipulator taken out of k_z
  (0.26 Å⁻¹ at 20°), points without a real k_z left blank, an inner-
  potential scan, and which lattice planes a measured k_z period could
  come from.
- **Set rotation from contour** (33): two picked points make a line, so
  click order and side no longer flip the answer by 180°.
- **Cut arithmetic** (34): LH − LV, circular dichroism, division by a
  reference, differences, ratios and sums of two cuts, with uncertainties
  and a check that the two cuts are on one grid.
- **The spin end station and 1-D data** (35): a reader for MBS A-1 `.krx`
  and `.txt`; EDCs, MDCs and spin EDCs as kinds of their own with a curve
  viewer, curve fitting and spin analysis (polarisation, spin-resolved
  spectra, Sherman function 0.2 by default).
- **De-grid** (36): the MCP hexagon or Scienta mesh removed from a cut or a
  whole map with no reference measurement, its Fourier peaks found
  automatically and only those removed; settings chosen by measurement on
  real grids.
- **Crashes on closing windows** (37, 39): reads from a closed HDF5 file
  and a segmentation fault after closing a map with its cut open, traced to
  how file handles and child windows were released; closing a map now
  closes its cut windows.
- **A leaner viewer** (38–40): one row of view controls and a *Functions*
  menu; one readout cursor shared by a map and its cuts, while each window
  keeps its own integration widths; *Functions* in the curve viewer; slit
  and deflector cuts from the main list's menu.

### Rounds 21–30

- **One export** (21): from each panel's right-click menu -- the data as
  `.nxs`, an image at a chosen size, or vector axes as `.eps` -- in place
  of two toolbar buttons that wrote whatever the window held.
- **The plot box takes the data's shape** (22): an equal-aspect image no
  longer widens the view past the data (a deflector axis to ±40° for data
  ending at 12°).
- **k conversion for a single cut** (23): where normal emission is (it
  sets the k scale) kept apart from where Γ is (a translation), Γ taken
  from a converted map, the file's geometry or typed; one interpolation per
  energy row.
- **The figure composer** (24): one model and one painter for screen, PNG,
  PDF and vector axes; panels that share scales and labels; a page of
  slices from a cube.
- **Processing, 2-D and 3-D** (25): smoothing, Savitzky–Golay derivatives,
  dimensionless curvature, symmetrisation that says how much it invented,
  backgrounds, despiking, a notched cube and orthogonal slices; every
  operation makes a new dataset and records its steps.
- **MDC / EDC fitting** (26): bands as objects seeded at a few energies,
  variable projection, the Fermi cut-off in the model, errors on the fitted
  axis, and v_F, m* and the self-energy read off the band; image
  orientation fixed (axes exchanged, upside down, squashed).
- **Brillouin-zone overlay** (27): conventional, irreducible and moiré
  zones on a converted contour, space group first, with a 3-D view of the
  cut plane.
- **Nothing is lost** (28): long work off the GUI thread, every derived
  dataset written to a session folder the moment it exists, maps kept on
  disk, a loader window and one reader per beamline.
- **ARPES viewer** (29): the program renamed and its modules arranged in
  packages; an import check added after the rename shipped a bug; a session
  log; one table for which axes each kind has.
- **CASSIOPEE** (30): Scienta text spectra from both SES versions, a folder
  of numbered spectra read as one map or kz map, the stepped quantity
  worked out and declared, and the folder read without freezing the window.

### Rounds 11–20

- **Large files open instantly** (11): a 1.5 GB spatial scan is no longer
  read whole -- the cube stays on disk and the overview comes from the
  file's own reduced preview.
- **Several measurements in one file** (12): each entry its own row,
  classified by content.
- **Angle → momentum for maps** (13–14): the origin picked on the
  constant-energy contour, the output grid chosen, a non-blocking dialog, named results that cannot collide,
  a right-click menu in the list, and the program's own saved format.
- **The view controls** (15–16): out of pyqtgraph's right-click menu into a
  visible row; *Smooth* that interpolates on screen instead of blurring on
  the data grid; slice positions typed as a value or an index.
- **Intensity and cuts** (17): gamma and min/max as a percentage of the
  image; arbitrary cuts along a path through the contour; Fermi-surface
  correction from a feature that should be flat.
- **The launcher operates on data** (18–19): sample rotation picked off the
  contour; the output grid by resolution or count; truncate, self-normalise
  and compress; spatial axes called X and Y; a separate information window.
- **Fermi-level fitting** (20): a resolution-convolved Fermi function with
  a sloped background, Poisson weights and errors, the temperature held by
  default, an energy offset or division by the cut-off, and a
  channel-by-channel fit for a gold reference.

### Rounds 1–10

- **The first reader** (1–2): SOLEIL ANTARES `.nxs` files read by matching
  each raw axis to its axis vector by length, entries classified by content
  rather than by name, calibration scalars that arrive as arrays, and
  several entries in one file.
- **Viewing** (3–7): 32 colormaps, a readout cursor with EDC and MDC in the
  standard ARPES arrangement, rectangle selection with two-way
  integration, axis labels with units, a slim level bar, pop-out windows for
  comparison, and the full metadata.
- **The program's shape** (8–10): a launcher with a separate window per
  dataset, the data kind shown in the list, a colormap per window, and
  frames that hug the data.
