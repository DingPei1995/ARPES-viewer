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

## 1.4.3 — 2026-12-17

The program can be made one's own: a guide, in English and Chinese, to
reading a lab's own files and laying out the tool panel, with templates.

- **Extending the program: a technical guide** (owner's request).
  `docs/EXTENDING_en.md` and `docs/EXTENDING_zh.md`, apart from the user
  guide, with screenshots and diagrams: how a file reaches a reader (`registry.detect`,
  priorities), why a lab's reader needs no change to the main loader, where
  its code goes (in `loader/beamlines/` with one line in
  `_install_default_loaders`, or outside the program with a launcher of its
  own), the quick way for Scienta SES (`SESLoader` + `claims`) and MBS
  (`load_mbs` + the lamp's photon energy), and how to fill an `NxsScan`;
  then how the tool panel is laid out (`TOOLS`, `TOOL_SECTIONS`) and the
  places a new button touches, worked through on PyARPES's Richardson-Lucy
  deconvolution as an example only (not added to the program; the licence
  question is discussed). Templates, tried on synthetic files:
  `docs/extending/templates/`. No change to the program itself.

- **The README says so**: a section, *Make it your own*, on adding a lab's
  reader and rearranging or extending the tool panel, pointing to the guide.

## 1.4.2 — 2026-12-08

The pictures' right-click menu keeps only what is used there, axes are
swapped as a dataset operation, and the core-level check takes its peaks by
hand and guesses the elements in a window of its own.

- **ANTARES photon-energy scans: the measured Fermi level** (2026-12-16).
  ANTARES Python Control now moves the energy window with hv and, with a
  gold Fermi-edge calibration, records each frame's Fermi edge
  (``Fermi_level_KE``; also ``Energy_shift_eV``). When every frame has it,
  the frames are referred to it instead of to the assumed 4.5 eV work
  function (a monochromator a little off no longer tilts the bands across
  hv), and the work function handed to the k_z conversion is the mean
  measured hv - E_F. Files without it, all the older ones, are read exactly
  as before. Tests: ``test/loaders/test_antares_phd.py``.

- **The right-click menu** (owner's request) holds the readout cursor and
  the pop-out only. *View all* is gone (no drag moves the data any more);
  *Export* moved to each viewer's **Functions → Export** (Data, Image, Axes
  only; asking which panel where a window has several) and to a pop-out's
  *Export* button -- it was not dropped, since the figure composer does not
  keep guide lines, the BZ overlay or EPS axes; *Remove the box* is gone:
  a single click on the picture dismisses a SPEM box, as on a desktop.
- **SPEM: moving the cursor leaves a box's integration** (owner's
  request). A spectrum summed over a box on the map gives way to the
  spectrum at the cursor as soon as the cursor goes to another pixel, and a
  map integrated over a box on the spectrum gives way to the full map when
  the spectrum's readout cursor moves; the right-click entries that did it
  (*Spectrum at the cursor again*, *Full map again*) are gone.
- **Right-click → Integrate around the cursor** (owner's request), a
  tick-box just under *Readout cursor*, greyed while the cursor is off, and
  set by dragging rather than typing: ticked, a window two points (two
  pixels) either way appears around the cursor. On a cut the EDC and MDC
  are summed over it, the edges of the shaded bands dragged to widen or
  narrow it; on a SPEM spatial map the spectrum is summed over the pixels
  in a dashed box with eight handles, dragged to resize it about the cursor
  and snapped to whole pixels. The window follows the cursor; unticked,
  the single point again. Not on a map's pictures.
- **A SPEM scan stopped part-way opens as far as it went** (owner's
  request): only its complete rows (or columns, for a scan along y) are
  kept -- the line being measured and the empty ones after it are left out
  at load, as the empty steps of a map already were, and the status bar
  says so. A spatial line loses only its empty steps. Read untrimmed, a sum
  over a region reaching unmeasured (NaN) pixels is the sum of the measured
  ones rather than NaN.
- **The wheel zooms out no further than the whole picture** (owner's
  request): zoomed out all the way, a plot is exactly as it opened, and no
  blank shows beyond the data's edges -- before, it shrank to a speck that
  was hard to zoom back to.
- **Swap axes** (owner's request) replaces the spatial map's *Swap X Y*: in
  the Datasets box, for any dataset, it exchanges any two axes (values,
  axis values and labels) into a new row; for agents `L.swap_axes`.
- **Core-level check, redesigned** (owner's request):
  - the elements are no longer asked for on opening, only the Fermi level
    (the dialog comes with E_F fitted on the edge, or hν − W, to check);
    then the raw angle-integrated EDC is shown on the binding-energy scale
    -- the automatic peak search and assignment, which often went wrong,
    are no longer run;
  - peaks are marked by hand only: *Click to add peak* (refined by a local
    fit), then dragged to move; typing an energy and *Add* is gone. A
    peak's line runs up to the spectrum only, with its label above the
    peak, not across the whole plot;
  - a separate **Elements** window, beside it, guesses the elements from
    the marked peaks: the sample's elements are typed there, so the others
    read as contamination; spin-orbit doublets count -- both components of a
    2p, 3p, 3d, 4f... marked add to the element, a partner that should be
    in the window and is not marked counts against it. The sample's levels
    on the plot, the chemical states and the peak table moved there, and
    the old *Comparison* panel is gone;
  - the **zoom window** fits every peak of its range together (one
    Gaussian each on a sloping background; with none marked, the maxima of
    the second derivative are the starts), lists centres, widths and areas,
    can move the marked peaks to the fitted centres, and sends the range
    and its fit to the **main list** (an EDC row: data, fit, background and
    one channel per peak) or to the **figure composer**;
  - the window is narrower and can be resized freely;
  - for agents: `L.guess_elements` and `L.fit_core_levels`
    (`tools.spectra.corelevel.guess_elements` and `fit_multiplet`).
- The user guides (§2, §3, §4, §8) say so.
- **ANTARES: the spatial lens mode** (2026-12-11, owner's request). In the
  MBS analyser's spatial lens mode `L4MSpat5`, the detector axis along the
  slit is a position on the sample in mm (A1Soft's lens table:
  `Position(mm)`, +-2.5 mm), not an emission angle; it was labelled
  *Angle along slit* for every file, and a k conversion would have taken
  millimetres for degrees. The ANTARES reader now reads
  `ANTARES/MBSAcquisition_1/slit_axis` and `xscale_name` (written by ANTARES
  Python Control since 2026-12-11), else the lens mode (a name with "spat"):
  in a spatial mode that axis is *Position along slit (mm)* (Cut, Map, SPEM,
  photon-energy scans; DeflX stays an angle), the info table has `SlitAxis`,
  and the k conversion is refused with the reason (`scan.no_angle_axis`).
  Angle-mode files, COOX's included, read as before
  (`antares.slit_axis`).
- **ANTARES: scans of the beamline optics** (2026-12-11, owner's request).
  ANTARES Python Control's *Beamline scan* (staff) scans any motor of the
  beamline optics (M1, slits, monochromator, Wolter mirrors, pinhole...)
  against any detectors (the MCP, the photodiodes, any Tango attribute), each
  a `data_NN` named by its Tango attribute. Their axes and sensors are now
  titled as the beamline names them -- *Grating Rx (UU)*, *Diode CX0*, *MCP
  (CX0)* -- instead of the last part of the Tango path
  (`antares.ANTARES_DEVICE_NAMES`), and in the file list each sensor of a
  two-motor scan of sensors is a row titled by its sensor (*Diode C05
  against M1 (A+B+C)*), not three rows with the file's one title. Both only
  in the files of ANTARES Python Control (their `creator` attribute): COOX's
  files read exactly as before -- checked on every ANTARES file of the test
  suite, read by the version before and after (same rows, kinds, labels,
  shapes and data; only the spatial-lens-mode files differ, as intended).

## 1.4.1 — 2026-12-08

The integration box of a spatial scan is drawn with the mouse and applied
from the right-click menu, and the mouse no longer drags the data.

- **SPEM: the box is drawn by dragging** (owner's request). On the spatial map and on its spectrum a
  left drag draws the integration box as a desktop selection does (a dashed,
  see-through rectangle with no grips; a new drag replaces it), the
  picture's right-click menu applies it, and once used it disappears: *Update the spectrum with this box* /
  *Update the map with this box*, *Spectrum at the cursor again* / *Full map
  again*, *Remove the box*. The old row above each picture (the *Selection
  box* checkbox, the typed corners, Refresh and Reset) is gone, and so is
  its class (`SelectionBar`, replaced by `DragBox`).
- **No drag moves the data** (owner's request). Everywhere in the
  viewers a drag -- left (pan), right (stretch), middle, or on an axis --
  no longer moves the data, which used to slide the picture to odd axis
  ranges that only *View all* brought back; the wheel is the one way to
  zoom. Cursors and lines on a picture are dragged as before.
- The user guides (§3.1, §3.7, §5) say so.

## 1.4.0 — 2026-12-02

Data that is not an angle-resolved cut or map is now recognised as such,
and refused by the tools that would give it a meaning it does not have; an
EDC-based SPEM opens as the x–y–energy map it is.

- **Values recorded at every scan point** (2026-12-07; ANTARES Python
  Control's new *Data format* can read any Tango attribute -- the sample
  temperature, the ring current -- at every point, as the SOLEIL ScanServer
  did). The ANTARES reader gives them as `scan.per_point`, a table with one
  row per point measured (the point number, the scanned positions, then each
  value; `scan_data/data_NN` marked `recorded`, and the marked values of each
  frame of a photon-energy scan), and one `PerPoint.<attribute>` row each in
  the metadata (`first..last`, min, max, points). **Experiment info** has a
  *Per-point values...* button (enabled only when there are some) opening
  the table in a window of its own, with a CSV export; agents read it with
  `L.per_point`. The **experiment log**'s temperature column (T /K) writes
  `first..last` when the temperature was recorded at every point, the
  single value otherwise. The single value at the start stays in the
  ANTARES group (Python Control writes it there too), so Experiment info's
  fields and the log's other columns are unchanged, and COOX's files read
  exactly as before.
- **Not every 2-D or 3-D dataset is a cut or a map** (a bug found while
  reading the files of ANTARES Python Control): an image of a sensor
  against two motors, the EDCs of a motor scan, a momentum-microscope
  detector image, a constant-energy or spatial slice saved to the list --
  all were shown as cuts or maps, and k conversion and the Fermi-edge
  tools took them as angle × energy. A reader now says what a dataset's
  axes are not (`scan.no_angle_axis`, `scan.no_energy_axis`, with the
  reason; kept by everything derived from it), and
  `loader.registry.k_conversion_problem` / `energy_axis_problem` are asked
  by every route in: the cut and map k conversions (window, launcher,
  agent workspace), the Fermi edge fit and the Fermi-surface correction
  (window, `L.fermi_edge_search`, `L.fs_correction`, workspace
  `fermi_edge`). A cut whose first axis is in mm, µm, nm or pixels is
  refused as well, and a map whose first axis is not an angle
  (`axis0.role`), as before. Data that says nothing -- every file read
  before, ANTARES's cuts and maps among them -- works as it did.
- **Marked by their readers:** ANTARES sensor images (both flags), the
  EDCs of an ANTARES Python Control scan (no angle axis), Diamond I09's
  detector images (both) and momentum-microscope maps (no angle axis);
  slices saved from a constant-energy contour (no energy axis) or a
  spatial map (both).
- **PIX / PIY of a scan that does not move them** (a deflector cut such as
  `S2_2026-12-03_06-25-55`): the COOX files keep the piezo stage in a plain
  `ANTARES/PI/PI_X`, `PI_Y`, `PI_Z` group, which was not read. It now is
  (`fine_x/y/z`, micrometres, as from `i12-m-cx1-ex-pi`, which wins when
  both exist), so the metadata and the Auto experiment log's PIX / PIY
  columns are filled for every ANTARES scan.
- **An EDC-based SPEM is a map** (x, y, energy; `<entry>#edc`, the first
  axis a position): ANTARES Python Control kept a two-motor scan's EDCs
  flat, in the order measured, where nothing read them; it now writes them
  on the grid [x][y][energy], and both layouts open here (the first files
  placed by each point's own `ix` / `iy`). A one-motor scan's EDCs remain a
  cut, motor × energy. The motors' read-backs (`x_read`, `y_read`), which
  the srv had written as sensors, are no longer listed as images.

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
