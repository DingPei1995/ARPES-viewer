# For developers: the layout of the code, and the tests

Where everything is and how it is tested. The technical references sit beside the code: [loader](../arpes_viewer/loader/README.md) · [ui](../arpes_viewer/ui/README.md) · [tools](../arpes_viewer/tools/README.md).

To add a lab's own reader or a tool-panel button of one's own, step by step with templates, see [EXTENDING_en.md](EXTENDING_en.md) ([中文](EXTENDING_zh.md)).

## Layout of the code

```
ARPES_viewer.py      the launcher in a checkout: runs arpes_viewer.app.main
ARPES viewer.pyw     the Windows launcher (no console window)
ARPES viewer.app/    the macOS launcher: double-click to start   (bash)
pyproject.toml       the package for pip: `pip install arpes-viewer`
arpes_viewer/        the package itself
  app.py             the main window: the dataset list, and everything it opens
  version.py         the version number and date shown in the launcher
  __main__.py        `python -m arpes_viewer`
  loader/            reading data in, and keeping it              (no Qt)
    beamlines/       one reader per beamline
    formats/         what several readers share: NeXus layouts, Scienta SES
  tools/             the algorithms                               (no Qt)
    momentum/        angle and photon energy to momentum
    crystal/         lattices, space groups, Brillouin zones
    processing/      2-D / 3-D operations, combining, de-gridding
    spectra/         EDCs/MDCs, spin, fits, core levels
    output/          export, the figure model, colormaps
    runtime/         memory, system stand-ins, the error logs, result names
  agent/             the MCP server for AI agents                 (no Qt)
  ui/                the windows                                  (Qt)
    launcher/        the main window, the Loader window, the list's menu
    viewers/         the per-dataset viewers and their widgets
    panels/          the tool windows a viewer opens
    common/          long jobs, messages, the GC guard
devtools/            one-off generators, run by hand
docs/                the user guides (en, zh, fr; assembled from docs/guide/), their screenshots and PDFs;
                     EXTENDING_{en,zh}.md and extending/templates/: adding a lab's reader, customising the tool panel
test/                the tests: loaders/, tools/, ui/ and the code checks
```

The top-level split is by *dependency*, which is why it is worth having:
`tools/` and `loader/` are importable from a plain script with no display,
and are tested that way; `ui/` is the only package that imports Qt. A
module's folder tells you what it may depend on. Inside each, the
subpackages group modules by what they are for.

| File | Role |
|---|---|
| `arpes_viewer/app.py` | The main window: the dataset list, the session folder, and the wiring between them. `main()` starts it; `ARPES_viewer.py`, `python -m arpes_viewer` and the `arpes-viewer` command all call it. |
| **`arpes_viewer/loader/`** | |
| `registry.py` | Which beamline wrote a file and who reads it, plus the load-time axis order and scanned-axis role. |
| `scan.py` | `NxsScan` (what every reader returns), the kinds and their axis-slot table, and the lazy arrays and file handles that keep a measurement on disk. Start here. |
| `native.py` | This program's own saved format: the writer (`save_dataset`), the reader, and its loader -- detected, never chosen. |
| `cubecache.py` | `CubeCache`: a map cube read into memory once it is being browsed, so the energy slider and the cut sliders slice an array rather than the file. |
| `session.py` | Where a computed dataset lives: the folder it is written to as soon as it exists, the memory budget, and the operations log. |
| `formats/nexus_arpes.py` | What the NeXus readers share: the layout, the kind it opens as, kz-map energy referencing, the lazy `NexusView`, the metadata. |
| `formats/ses.py` | Scienta SES files: Igor `.ibw`, the map `.zip`, multi-region `.txt`, the run-mode table, and `SESLoader`, which each SES beamline subclasses. |
| `beamlines/antares.py` | SOLEIL ANTARES `.nxs` files: spatial scans, deflector maps, cuts and photon-energy scans, and the entry dispatcher that also hands this program's saved entries to `native.py`. |
| `beamlines/alba.py` | ALBA LOREA (BL20) `.nxs` files. **Copy this file to add an HDF5 beamline.** |
| `beamlines/cassiopee.py` | SOLEIL CASSIOPEE: Scienta text spectra, and folders of them assembled into a map or a kz map. |
| `beamlines/cassiopee_spin.py` | CASSIOPEE's spin end station: MBS A-1 `.krx` and `.txt` files, as a cut, a map or a spin EDC. |
| `beamlines/maestro.py` | ALS MAESTRO (BL 7.0.2) `.h5` files: cuts, deflector maps, XY spatial scans, two-motor lines and focus scans, read lazily. |
| `beamlines/diamond.py` | Diamond I05 (HR-ARPES) and I05-1 (nano-ARPES) `.nxs` files, as two loaders. |
| `beamlines/maxiv.py`, `beamlines/ape.py` | MAX IV Bloch and Elettra APE (SES). Bloch is also the fallback for any SES file no other beamline claims. |
| `beamlines/bessy.py`, `beamlines/solaris.py` | BESSY One Cube / One Square and SOLARIS URANOS (SES), told apart by the header's `Location` and `Instrument`. |
| `beamlines/sgm4.py` | ASTRID2 SGM4 `.h5` files, read lazily. |
| **`arpes_viewer/tools/`** | |
| `momentum/kspace.py`, `momentum/cutk.py` | Angle-to-momentum conversion, for a map and for a single cut, and the rotation read off a picked direction. |
| `momentum/kzmap.py` | Calibrating a photon-energy scan against its own Fermi edges: fit per spectrum, align, crop, normalise. |
| `momentum/kzconv.py` | The k_z conversion: the analytic forward and inverse maps, the resampling, and the inner-potential scan. |
| `crystal/lattice.py`, `crystal/spacegroups.py`, `crystal/bz3d.py`, `crystal/bz2d.py`, `crystal/moire.py`, `crystal/highsym.py` | The Brillouin-zone geometry: lattices and point groups, the 3-D and 2-D zones and their irreducible wedges, the moiré zone, and the named high-symmetry points (a static table per Bravais lattice, after Setyawan & Curtarolo 2010). |
| `crystal/cleavage.py` | From a measured k_z period to which lattice planes could have produced it. |
| `processing/analysis.py` | Arbitrary-direction cut and Fermi-surface correction. |
| `processing/dataops.py` | Truncate / self-normalise / compress, and the axis tables derived from `loader/scan.py`. |
| `processing/stackcuts.py`, `processing/combine.py` | Combining datasets: stacking cuts along a new axis, and joining pieces end to end along one of their own axes. |
| `processing/process.py`, `processing/volume.py` | Smoothing, derivatives, curvature, backgrounds, symmetrisation -- in 2-D and over a cube. |
| `processing/degrid.py` | Removing the detector grid: the map's own grid estimate, the per-slice contrast / shift / local fit, the single-cut paths, and the pixel-lock check. |
| `processing/repeats.py` | Summing repeated scans: grid check, χ² of each scan against the others, energy shifts, the sum. |
| `processing/ridge.py` | Ridge detection, on a plane or plane by plane through a cube. |
| `processing/detector.py`, `processing/antares_angle_calib.py` | Keystone correction, bad-region patches, finding bad pixels, SOLEIL ANTARES MBS A-1 angular scale calibration, and the on-the-detector check. |
| `crystal/tightbinding.py` | Neighbour shells, the linear (and robust) tight-binding fit, the azimuth scan, reading band points. |
| `crystal/structure.py`, `crystal/last_crystal.py` | Crystal structures: CIF reading and symmetry expansion, cells of atoms, Miller planes and atomic layers; and the Brillouin-zone tool's last crystal, for the tools that reuse it. |
| `processing/cutops.py` | Arithmetic between two cuts: scaling, resampling, dichroism, reference division, Poisson uncertainty, and which recorded conditions differ. |
| `spectra/curves.py` | One-dimensional data as tables: channel names, the σ convention, and the σ-aware crop / bin / normalise / background operations. |
| `spectra/spin.py` | Spin channels from their labels, the cross ratio, the instrumental asymmetry, polarisation and spin-resolved spectra with counting errors. |
| `spectra/fermi.py`, `spectra/peaks.py`, `spectra/dispersion.py` | The Fermi-edge model, MDC/EDC peak fitting, and what the fitted band says (`v_F`, `m*`, self-energy). |
| `spectra/corelevel.py`, `spectra/corelevel_table.py` | The core-level check: the integrated EDC, the energy reference, peak finding, assignment against Table 1-1 and typical chemical states, contaminants, higher-order light, the rigid-shift test. The table is generated. |
| `output/figure.py`, `output/export.py` | What a publication figure *is*, and what leaves the program. |
| `output/colormaps.py` | Generated colormap tables. |
| `output/igor.py` | Igor Pro export: `.itx` text and `.ibw` binary waves with scaling, units and notes. |
| `output/explog.py` | The experiment log: its format, each dataset's row (scanned ranges included), continuing a CSV log after its last record, and reformatting it in place. |
| `runtime/memory.py`, `runtime/system.py` | Memory use, and the stand-ins for the lab's `tools_packages`. |
| `runtime/naming.py` | How a result is named: its source's name plus one bracketed tag per step, from the ordered table `TAGS` (`tagged`, `tag_for`); `tags_in` reads old and new names, and `type_sort_key` is what **Sort by data type** orders the list by. A new operation adds its tag here (and in `STEP_TAGS`), and names its result with `tagged`. |
| **`arpes_viewer/agent/`** | |
| `agent/server.py` | The MCP server (`arpes-viewer-mcp`, `python -m arpes_viewer.agent`): every tool, its description and argument schema. |
| `agent/workspace.py` | The headless operations behind the tools: open with the loaders, describe, curves and pictures (PNG written without Pillow), Fermi fit, k conversions, crop, save; the zone and CIFs. |
| `agent/protocol.py` | MCP's JSON-RPC 2.0 over stdio (initialize, ping, tools/list, tools/call), with no dependency. |
| `agent/bridge.py` | The client side of the live-viewer bridge: the token file and one-line JSON requests over 127.0.0.1. |
| **`arpes_viewer/ui/`** | |
| `launcher/main_window.py` | The launcher window's layout. |
| `launcher/loader_dialog.py` | The Load-data window: files, reader, axis options. |
| `launcher/list_actions.py` | Which right-click entries and tool-panel buttons of the main list fit a selection (by kind and row count), Qt-free. |
| `viewers/windows.py`, `viewers/widgets.py` | The per-file viewers, and the image panels they are built from. |
| `viewers/curves.py` | The curve viewer, its curve fit panel and the spin analysis panel. |
| `viewers/cursorlink.py` | The readout cursor shared by a map's contour and its cut windows (positions only; widths stay in each window). |
| `viewers/functions_menu.py` | The Functions menu shared by every viewer (`add_function`). |
| `viewers/plot_tools.py` | Plot tools: guide lines and labels on a live viewer, and drawing them into an image export. |
| `panels/figure.py`, `panels/fit.py`, `panels/process.py`, `panels/volume.py` | The figure composer, the MDC/EDC fit panel, and the 2-D and 3-D processing panels. |
| `panels/kzmap.py`, `panels/kzconv.py` | The Align Fermi levels (kz map) window, and the kz-to-momentum window: V0, the zone lines, the period tool. |
| `panels/stackcuts.py`, `panels/cutops.py` | The Combine datasets window (stack or join), and the cut arithmetic window. |
| `panels/corelevel.py`, `panels/degrid.py` | The core-level check (elements, energy reference, results window), and the Remove detector grid window. |
| `panels/explog.py` | The experiment log's format window, and logging the selection in that format. |
| `panels/repeats.py`, `panels/ridge.py`, `panels/detector.py` | Sum repeated scans, ridge detection, and the detector corrections. |
| `panels/tightbinding.py`, `panels/crystal.py` | The tight-binding fit and the crystal-structure viewer (the Figure tab). |
| `panels/bz3d.py` | The 3-D Brillouin zone (Figure tab, *3D BZ*): planes -- any of which can carry a k-map from the list -- and coloured paths in the zone, drawn by `crystal.CrystalView`. |
| `common/agentbridge.py` | The running program open to an AI agent on the same machine (`--agent-bridge`): a 127.0.0.1 socket with a token, answering the MCP server's `viewer_*` tools. |
| `common/cellinput.py` | A cell typed space group first, the parameters it fixes greyed out (crystal structure, 3D BZ, tight-binding fit). |
| `common/stepper.py` | The numbered steps with Back / Next that the multi-step tool windows are built on. |
| `common/jobs.py` | Running one long operation at a time off the GUI thread. |
| `common/gcguard.py` | Cyclic garbage collection from the event loop only, never inside a Qt call (prevents random crashes on opening and closing windows). |
| `common/notify.py` | The message boxes. |
| **`devtools/`, `test/`** | |
| `devtools/gen_colormaps.py`, `devtools/gen_spacegroups.py`, `devtools/gen_corelevels.py` | Generate the tables in `tools/`; need scipy + the lab's `.mat`, `spglib`, and poppler's `pdftotext` with `Table_1-1.pdf`, none of which the program itself does. |
| `devtools/demo_data.py`, `devtools/guide_screenshots.py`, `devtools/build_guide.py`, `devtools/build_guide_pdfs.py` | Synthetic data to try the program on, the script that re-takes the user guides' screenshots from it (offscreen), the one that assembles each guide from its parts in `docs/guide/<lang>/` (see `docs/guide/README.md`), and the one that prints the guides to PDF (pandoc + Playwright). |
| `test/loaders/`, `test/tools/`, `test/ui/` | The tests of each package. |
| `test/test_imports.py` | Checks on the shape of the code: that no local shadows an imported module, that no package is referenced by its bare name, that everything imports, that every package has a docstring, and that `loader/` and `tools/` stay Qt-free. |

## Tests

```
pip install -e ".[test]"
python -m pytest                        # full suite (before releases / core edits)
python -m pytest -m "loaders or contract"
python -m pytest -m "tools or contract"
python -m pytest -m "agent or contract"
python -m pytest -m ui
python -m pytest -m "not ui"            # all non-GUI tests
```

`test/conftest.py` tags every test automatically from its directory under
`test/` (`loaders`, `tools`, `agent`, `ui`, or `contract` for top-level
`test/test_*.py`), so a localized change only needs its own partition (or
the matching test file plus the contract guards).

The first line installs the program's dependencies (PyQt5, pyqtgraph,
numpy, scipy, h5py, Pillow) and pytest; nothing else is needed (no
pytest-qt: each GUI test module makes its own QApplication).

from this folder. 859 of them, no display needed -- `conftest.py` puts the
project root on `sys.path` and pins `QT_QPA_PLATFORM=offscreen`, and
`test/conftest.py` runs garbage collection only between tests, the rule
`ui/common/gcguard.py` applies in the program.

## The agent's operations and their reference

`arpes_viewer/ui/common/live.py` is the layer an AI agent drives the running
program through: `L.<name>(...)` operations on the rows of the main list,
each documented, each adding new rows rather than changing old ones, none
waiting on a modal dialog. The command folder (`ui/common/agentfolder.py`,
route 3), the bridge's `viewer_python` and the MCP tool `viewer_api` (route
1) all reach the same object. `arpes_viewer/agent/API.md` (package data,
so pip installs and downloads read the same file in place) is generated from it, the
tool panel, the MCP tools and the public functions under `tools/` by
`python -m arpes_viewer.agent.catalog --write`; `test/agent/test_catalog.py`
fails while it is out of date. A new tool or a changed dialog therefore
needs (1) an operation in `live.py` when an agent should be able to do it
without the window, (2) the reference regenerated.

## Versions and the changelog

The number and its date are in `arpes_viewer/version.py`, and repeated in
the README, `CITATION.cff`, the macOS `Info.plist`, the user guides'
headers and the changelog's first entry; `test/test_version_consistency.py`
checks they agree.

`CHANGELOG.md` keeps one entry per release **within the current minor
version** (1.2.0, 1.2.1, ...). When a new minor version starts -- 1.2.5 to
1.3.0, say -- the previous minor version's entries are merged into one
shorter summary headed `## 1.2 — 1.2.0 to 1.2.5, <first date> to <last
date>`, placed above the older summaries (1.1, 1.0) and the rounds before
1.0.0. The detail stays in the git history.
