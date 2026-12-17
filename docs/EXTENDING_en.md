# Extending ARPES viewer: your own lab's loader, and a tool panel of your own

*[中文版](EXTENDING_zh.md)*

*A technical guide, separate from the [user guide](USER_GUIDE_en.md). For ARPES viewer v1.4.x.*

This guide is for users who want the program to **read their own lab's data**, or to **add
functions of their own to the tool panel**. The two parts stand alone; read only the one you need:

- **[Part 1 — Adding your own lab's loader](#part-1--adding-your-own-labs-loader)**: how the program
  recognises and reads a file, where the code goes, whether the main loader has to change (it does
  not), and the quick way for Scienta (SES) and MBS analysers.
- **[Part 2 — Customising the tool panel and adding functions](#part-2--customising-the-tool-panel-and-adding-functions)**:
  where the layout of the buttons is set, and which files a new button touches; then a complete
  example, turning the Richardson–Lucy deconvolution of another GitHub project (PyARPES) into a
  button (**an example only: this function is not added to the program**).

The template code used here is in [`docs/extending/templates/`](extending/templates/), ready to
copy and edit. Every screenshot is of the running program, on the **synthetic data** of
`devtools/demo_data.py`.

## Contents

- [0 Before you start](#0-before-you-start)
- [Part 1 — Adding your own lab's loader](#part-1--adding-your-own-labs-loader)
  - [1.1 How the program reads a file](#11-how-the-program-reads-a-file)
  - [1.2 Does the main loader have to change?](#12-does-the-main-loader-have-to-change)
  - [1.3 Where the code goes: two ways](#13-where-the-code-goes-two-ways)
  - [1.4 Scienta analysers (SES): a dozen lines](#14-scienta-analysers-ses-a-dozen-lines)
  - [1.5 MBS analysers: adding the photon energy the file lacks](#15-mbs-analysers-adding-the-photon-energy-the-file-lacks)
  - [1.6 Any other format: the general template, and filling an NxsScan](#16-any-other-format-the-general-template-and-filling-an-nxsscan)
  - [1.7 The recommended code format (checklist)](#17-the-recommended-code-format-checklist)
  - [1.8 Checking and testing](#18-checking-and-testing)
- [Part 2 — Customising the tool panel and adding functions](#part-2--customising-the-tool-panel-and-adding-functions)
  - [2.1 Where the tool panel's layout is written](#21-where-the-tool-panels-layout-is-written)
  - [2.2 Changing the layout: moving buttons, renaming, a tab of your own](#22-changing-the-layout-moving-buttons-renaming-a-tab-of-your-own)
  - [2.3 The places a new function touches](#23-the-places-a-new-function-touches)
  - [2.4 Example: PyARPES's Richardson–Lucy deconvolution as a button](#24-example-pyarpess-richardsonlucy-deconvolution-as-a-button)
  - [2.5 Larger functions: a window of their own](#25-larger-functions-a-window-of-their-own)

---

## 0 Before you start

**How to install.** To change the code, install from the source, so that changes take effect at
once:

```bash
git clone https://github.com/DingPei1995/ARPES-viewer.git
cd ARPES-viewer
pip install -e ".[test]"      # the program + pytest
python ARPES_viewer.py         # start it
python -m pytest               # every test, no display needed
```

If you installed with `pip install arpes-viewer`, you can still keep your loader in a folder of
your own without touching the program ([§1.3, way B](#13-where-the-code-goes-two-ways)).

**How the code is layered.** The program is split by *dependency* into three layers; the layer a
piece of code sits in decides what it may import (see [For developers](DEVELOPER.md)):

| Folder | What is in it | May it import Qt? |
|---|---|---|
| `arpes_viewer/loader/` | reading data: one reader per beamline (`beamlines/`), shared formats (`formats/`) | **no** |
| `arpes_viewer/tools/` | the algorithms: k conversion, fits, smoothing, derivatives... | **no** |
| `arpes_viewer/ui/`, `arpes_viewer/app.py` | windows, buttons, dialogs | yes |

`test/test_imports.py` checks that `loader/` and `tools/` import no Qt. That is what lets the
algorithms and readers be used and tested from a plain script with no display, and from the AI
agent's MCP server.

**Licence.** The program is for non-commercial use only (see the
[README](../README.md#terms-of-use-citation-and-licence)). The loaders released with it cover
public large-scale facilities only; **formats of an individual lab's own set-up are added by the
user, as described here.** When borrowing code from another project, mind its licence
([§2.4](#24-example-pyarpess-richardsonlucy-deconvolution-as-a-button) has a concrete case).

---

## Part 1 — Adding your own lab's loader

### 1.1 How the program reads a file

![From a file to a dataset: the registry asks each loader in priority order; the first to claim the file returns an NxsScan](images/extending_loader_flow.png)

1. Once files are chosen in the **Load data...** window, `detect()` in `loader/registry.py` asks
   every loader, highest **priority** first: `can_open(path)` — is this file yours?
2. The first loader to say yes takes the file: `list_entries()` lists the datasets inside (the
   structure only, no data), and when the user opens one, `load()` reads it and returns an
   **`NxsScan`** (`loader/scan.py`).
3. Everything from the `NxsScan` on — the axis order and the scanned axis's meaning in the Loader
   window, trimming a scan stopped part-way, every viewer and tool, saving, the experiment log,
   the AI agent — is done by the program in one way for all, **whichever loader read the file**.

So adding a lab means **writing only the one class in orange**.

The priorities of the loaders there are (higher is asked first):

| priority | loader |
|---|---|
| 100 | this program's own saved `.nxs` (self-describing, always first) |
| 22 | Elettra APE, BESSY One Cube / One Square, SOLARIS URANOS (SES, told apart by the header's `Location`) |
| 21 | SOLEIL CASSIOPEE spin (MBS `.krx` / `.txt`) |
| 20 | SOLEIL CASSIOPEE (Scienta `.txt`) |
| 10–15 | ANTARES, MAESTRO, Diamond, ALBA, SGM4, I09... |
| 12 | MAX IV Bloch — also the fallback for **any SES file no one else claims** |

**Give a lab's loader 25–30**, ahead of every beamline — provided its `can_open` is strict enough
to claim only the lab's own files.

### 1.2 Does the main loader have to change?

**No.** The main loader (`detect` / `load` / `apply_options` in `registry.py`, and the Loader
window `ui/launcher/loader_dialog.py`) is written for "any object with this interface"; a new
reader, once registered, appears by itself in:

- the Loader window's **Reader** list (named by `name`) and its "Detected: ..." line;
- the file dialog's type filter (from `patterns`);
- Experiment info, the experiment log, saving, the AI agent's `L.add_files`, and everywhere else.

The only existing file to touch is one tuple in `registry.py`, where the module's name is added
(way A) — or none at all (way B).

### 1.3 Where the code goes: two ways

**Way A: inside the program (recommended; easy to share with the group, and follows git).**

1. Copy a template into `arpes_viewer/loader/beamlines/`, for example `mylab_scienta.py`;
2. add the module's name to `_install_default_loaders()` at the end of
   `arpes_viewer/loader/registry.py`:

```python
    beamlines = ("antares", "cassiopee", "cassiopee_spin", "maestro", "alba",
                 "diamond", "i09", "maxiv", "ape", "bessy", "solaris", "sgm4",
                 "mylab_scienta")                      # <- only this is added
```

Each module is imported on its own: one that fails gives a warning and leaves the other readers
working.

**Way B: in a folder of your own, without a line of the program changed.**

A reader module calls `register(...)` itself when it is imported, so it only has to be imported
before the program starts. With the template [`my_launcher.py`](extending/templates/my_launcher.py):

```python
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mylab_scienta  # noqa: F401  -- your reader modules: importing registers them
import mylab_mbs      # noqa: F401

from arpes_viewer.app import main
sys.exit(main())
```

```
D:\MyLab\arpes_readers\
    my_launcher.py        <- start the program with python my_launcher.py from now on
    mylab_scienta.py
    mylab_mbs.py
```

The advantage: updating the program (`git pull`, `pip install -U arpes-viewer`) never touches
your code. Note that the MCP server (`arpes-viewer-mcp`, for AI agents) is a separate process and
does not go through your launcher; for an agent to read your format as well, use way A, or write a
similar launcher that imports your modules and then calls `arpes_viewer.agent.server.main()`.

### 1.4 Scienta analysers (SES): a dozen lines

SES writes the same three formats in every lab — Igor `.ibw` (cuts and every kind of scan), `.zip`
(deflector maps), multi-region `.txt` — and `loader/formats/ses.py` already reads them all,
including manipulator scans and photon-energy scans from the run-mode table. A lab's reader only
has to **give them a name and say which files are its own**. What tells them apart is the
`Location` the acquisition PC writes into every header (set in SES under *Setup → Location*), or
the analyser's serial number, `Instrument`.

> To see your files' `Location` without writing any code: open one with **Load data...** (the
> fallback MAX IV Bloch reader reads it), select it, click **Experiment info**, and type
> `Location` in the filter box.

The full template: [`templates/mylab_scienta.py`](extending/templates/mylab_scienta.py)

```python
from __future__ import annotations

import re

from arpes_viewer.loader.formats.ses import SESLoader
from arpes_viewer.loader.registry import register

_LOCATION = re.compile(r"my\s*lab", re.IGNORECASE)     # EDIT: your Location
_INSTRUMENTS = ("DA30L_0000-00000",)                     # EDIT: optional, the analyser's serial


class MyLabScientaLoader(SESLoader):
    name = "My lab (Scienta)"          # the name in the Reader list
    description = "Scienta SES files from <your lab>: .ibw, .zip, .txt."
    patterns = ("*.ibw", "*.zip", "*.txt")
    reads_text = True                  # the .txt exports too; False: .ibw/.zip only
    priority = 25                      # above every beamline's SES reader (22 at most)
    facility = "My lab"                # written to info["facility"]
    prefix = "MYLAB_"

    def claims(self, header: dict) -> bool:
        """header: the file's [SES] keys, as text."""
        return bool(_LOCATION.search(header.get("Location", ""))) or \
            header.get("Instrument", "").strip() in _INSTRUMENTS


register(MyLabScientaLoader())
```

`SESLoader` does `can_open` itself (first that the file is SES at all, then your `claims`), as well
as `list_entries` and `load`; the photon energy (`Excitation Energy`), pass energy, lens mode,
temperature and so on are already read from the header into `info`. The existing
`loader/beamlines/solaris.py` and `bessy.py` are written this way and are worth a look.

### 1.5 MBS analysers: adding the photon energy the file lacks

MBS A-1 `.krx` (binary) and `.txt` (text export) files are read by
`loader/beamlines/cassiopee_spin.py`: cuts, deflector maps and spin EDCs, told apart by the
header. MBS files **record no photon energy, work function or sample angles**, so a lab's reader
has a real job: **recognise its own files, and add what the lab knows and the file does not** —
the line of the helium lamp, for instance.

The full template: [`templates/mylab_mbs.py`](extending/templates/mylab_mbs.py)

```python
from __future__ import annotations

from arpes_viewer.loader.beamlines.cassiopee_spin import (
    CassiopeeSpinLoader, load_mbs, read_krx, read_mbs_text)
from arpes_viewer.loader.registry import register

PHOTON_ENERGY_EV = 21.2182     # He I alpha; He II alpha is 40.8133
WORK_FUNCTION_EV = 4.35        # your analyser's work function (from a gold Fermi edge)


def _header(path: str) -> dict:
    frames = read_krx(path) if path.lower().endswith(".krx") \
        else read_mbs_text(path)
    return frames[0][0]


class MyLabMBSLoader(CassiopeeSpinLoader):
    name = "My lab (MBS)"
    description = "MBS A-1 files from <your lab>: .krx or .txt, He lamp."
    patterns = ("*.krx", "*.txt")
    priority = 25                  # ahead of CASSIOPEE's MBS reader (21)

    def claims(self, header: dict) -> bool:
        """MBS writes no Location: use a field your set-up always fills in its
        own way. return True claims every MBS file (fine if no one else's MBS
        data ever reaches your computer)."""
        return header.get("MBS A1Soft", "").startswith("LV 2016")

    def can_open(self, path: str) -> bool:
        if not super().can_open(path):        # is it an MBS file at all?
            return False
        try:
            return self.claims(_header(path))
        except Exception:
            return False

    def load(self, path: str, entry: str = None, progress=None):
        scan = load_mbs(path, progress=progress)
        scan.info.update({
            "facility": "My lab",
            "photon_energy_eV": PHOTON_ENERGY_EV,
            "work_function_eV": WORK_FUNCTION_EV,
            "light_source": "He I alpha",
        })
        return scan


register(MyLabMBSLoader())
```

The `claims` test above (`MBS A1Soft` starting with `LV 2016`) is a placeholder: replace it with a
field that is fixed on your own set-up.

The energy axis stays **kinetic**: the Fermi level is found from the data with **Fermi edge fit**,
which is more reliable than an assumed work function. `photon_energy_eV` and `work_function_eV`
are the keys the k conversion, the core-level check and other tools look for
([the table in §1.6](#16-any-other-format-the-general-template-and-filling-an-nxsscan)).

What it looks like once loaded — three files, each recognised by its lab reader, and the added
fields in Experiment info:

![The Loader window: Detected: 1 × My lab (HDF5), 1 × My lab (MBS), 1 × My lab (Scienta)](images/extending_loader_detected.png)

![Experiment info: facility = My lab, photon_energy_eV = 21.2182, work_function_eV = 4.35](images/extending_loader_info.png)

### 1.6 Any other format: the general template, and filling an NxsScan

For a format that is neither SES nor MBS (an acquisition program of your own, HDF5, text,
`.npz`...), start from [`templates/mylab_generic.py`](extending/templates/mylab_generic.py). It
reads an invented, simple HDF5 layout, and its shape is the three things every reader does:

```python
class MyLabLoader(Loader):
    name = "My lab (HDF5)"
    description = "Cuts and deflector maps from <your lab>, as HDF5 files."
    patterns = ("*.h5", "*.hdf5")
    priority = 30

    def can_open(self, path) -> bool:
        """Cheap, strict, never raises: open, look, close."""
        if not path.lower().endswith((".h5", ".hdf5")):
            return False
        try:
            with h5py.File(path, "r") as f:
                return "spectrum" in f and "energy" in f and "angle" in f
        except Exception:
            return False

    def list_entries(self, path) -> list:
        """One dict per dataset in the file. Shapes only, no data."""
        with h5py.File(path, "r") as f:
            ndim = f["spectrum"].ndim
        return [{"entry": "spectrum", "kind": "Cut" if ndim == 2 else "Map",
                 "name": os.path.splitext(os.path.basename(path))[0],
                 "title": None, "start_time": None}]

    def load(self, path, entry=None, progress=None):
        return load_mylab(path)          # returns an NxsScan


register(MyLabLoader())
```

The heart of `load_mylab` is putting the array and its axes into the `NxsScan`'s slots:

```python
    if spectrum.ndim == 2:                       # cut: value[angle, energy]
        scan = NxsScan(kind="cut")
        scan.x, scan.y = angle, energy
        scan.value = spectrum
        scan.labels = {"x": "Angle (deg)", "y": "Kinetic energy (eV)"}
    else:                                        # map: value[deflector, angle, energy]
        scan = NxsScan(kind="map")
        scan.x, scan.k, scan.z = deflector, angle, energy
        scan.y = scan.k
        scan.value = spectrum
        scan.labels = {"x": "Deflector angle (deg)", "k": "Angle (deg)",
                       "z": "Kinetic energy (eV)"}
        info["axis0.role"] = "angle"             # the first axis is an angle: k conversion allowed
    scan.info.update(info)
```

**Array shapes and axis slots** (the one authority is `AXIS_SLOTS` in `loader/scan.py`):

| kind | shape of `value` | axis slots (in the array's order) |
|---|---|---|
| `cut` | (angle, energy) | `x`, `y` |
| `map` | (deflector/polar, slit angle, energy) | `x`, `k`, `z` |
| `kz_map` | (photon energy, slit angle, energy) | `x`, `k`, `z` |
| `spem_1d` | (position, angle, energy) | `x`, `y`, `z` |
| `spem_4d` | (y, x, angle, energy), in `value4d` | `y`, `x`, `k`, `z` |
| `edc` / `mdc` / `spin_edc` | (energy or angle, channel) | `x`, `y`; channel names in `info["curve.channels"]` |

A file whose dimensions come in another order is fine: put them in the table's order with
`np.transpose`, or return them as they are and let the user reorder them under **Axis order** in
the Loader window.

**Put the units in the `labels`** (`"Kinetic energy (eV)"`); the viewers use them as axis titles
verbatim.

**Keys of `info` that mean something** (every other key is shown in Experiment info as it is, and
saved with every result):

| key | meaning | used by |
|---|---|---|
| `photon_energy_eV` | photon energy (eV) | k conversion, core-level check, calculated bands |
| `work_function_eV` | work function (eV), 4.5 if absent | the same |
| `SampleTemperature_K` | sample temperature (K) | Fermi edge fit, experiment log |
| `axis0.role` | what a map's first axis is: `angle`, `photon_energy`, `temperature`, `position`... (`registry.AXIS_ROLES`) | only `angle` allows a k conversion |
| `energy_reference` | `"kinetic"`, or a note that it is already E − E_F | display and log |
| `facility`, `title`, `start_time` | origin, title, start time | the list, the experiment log |
| `pass_energy_eV`, `lens_mode` | analyser settings | Experiment info, log |
| `scan.no_angle_axis` / `scan.no_energy_axis` | a sentence saying why: no angle / no energy axis | stops a meaningless k conversion or Fermi fit |

**Very large files** (spatial scans of several GB) should not be read into memory at once: see
`LazyArray` / `LazyCube` in `loader/scan.py`, and `beamlines/maestro.py`. A slow reader may accept
a `progress(done, total, label)` argument; the program then reads it on a worker thread and shows
the progress.

### 1.7 The recommended code format (checklist)

- **One file per lab**, in `loader/beamlines/`, opening with a docstring that says which
  instrument, which files, what kind each opens as, and how a file is recognised (the table at the
  top of `bessy.py` is a good model).
- A last line `register(MyLoader())`; `__all__` lists the public names.
- **No Qt imports** (`PyQt5`, `pyqtgraph`).
- `can_open`: **cheap** (read the header only), **strict** (claim no one else's files), **never
  raises** (return False on error).
- `list_entries`: structure only; `[]` on error.
- `load`: on failure, raise an exception that says why (`ValueError(f"{name}: ...")`); the
  program shows it to the user.
- Reuse what is there: SES subclasses `SESLoader`, MBS uses `load_mbs`, NeXus layouts see
  `formats/nexus_arpes.py`.
- Numbers as `float`; axes as 1-D `numpy` arrays, as long as the matching array dimension.
- **Write a test** (next section) that makes a small file in code; do not put real data in the
  repository.
- Add a line under the current version's entry in `CHANGELOG.md`.

### 1.8 Checking and testing

**In the program:** choose the files in **Load data...** and check that "Detected:" names your
reader; double-click to open the data and check the axes and units; look in **Experiment info**
for the fields you added.

**Write a test** (in `test/loaders/test_mylab.py`); after every update of the program it will
tell you whether your files are still read:

```python
import h5py
import numpy as np

from arpes_viewer.loader import registry


def test_my_lab_cut(tmp_path):
    path = str(tmp_path / "cut.h5")
    with h5py.File(path, "w") as f:
        f["spectrum"] = np.ones((30, 40))
        f["angle"] = np.linspace(-15, 15, 30)
        f["energy"] = np.linspace(16, 17, 40)
        f.attrs["hv"] = 21.2182
    assert registry.detect(path).name == "My lab (HDF5)"
    scan = registry.load(path)
    assert scan.kind == "cut" and scan.value.shape == (30, 40)
    assert scan.info["photon_energy_eV"] == 21.2182
```

To make SES and MBS files, borrow the functions of the existing tests: `_write_ibw` in
`test/loaders/test_maxiv_loader.py`, `_note` in `test/loaders/test_bessy_solaris_loaders.py`,
`header` and `write_krx` in `test/loaders/test_cassiopee_spin.py`. Then:

```bash
python -m pytest test/loaders/test_mylab.py      # yours only
python -m pytest                                 # everything
```

---

## Part 2 — Customising the tool panel and adding functions

### 2.1 Where the tool panel's layout is written

The tool panel on the left of the main window is made entirely from **two tables** in
`arpes_viewer/ui/launcher/main_window.py`; no layout code needs touching:

![The main window: the tool panel's Basic tab on the left](images/main_window.png)

```python
#: every tool: action name -> (button text, tooltip)
TOOLS = {
    "fermi": ("Fermi edge fit...", "Fit the Fermi edge: E_F and the resolution, ..."),
    "kcut":  ("k conversion (cut)...", "Convert a cut to momentum. ..."),
    ...
}

#: the layout: (tab, ((heading, (action name, ...)), ...)), top to bottom
TOOL_SECTIONS = (
    ("Basic", (
        ("2D && 3D \u2014 cuts, maps", ("fermi", "fscorr", "degrid", "detcorr")),
        ("2D only \u2014 cuts", ("background", "kcut", "corelevel")),
        ("3D only \u2014 maps", ("kmap", "kzalign", "kzconv", "bz")),
    )),
    ("Advanced", ( ... )),
    ("Figure", ( ... )),
)
```

- The order of the tabs is the order of `TOOL_SECTIONS`; the order of the buttons is the order of
  the action names in their tuple.
- `&&` in a heading shows as `&` (Qt takes a single `&` as a shortcut marker).
- An action name may appear in several tabs (one function in two places).
- When a button is enabled (or greyed out) is decided by `RULES` in
  `ui/launcher/list_actions.py`, whatever its place.
- The panel's width follows the longest button text by itself.

### 2.2 Changing the layout: moving buttons, renaming, a tab of your own

**Example 1: move "Smooth..." from Advanced to Basic.** Take `"smooth"` out of Advanced's tuple
and add it to a row of Basic:

```python
        ("2D && 3D \u2014 cuts, maps", ("fermi", "fscorr", "degrid", "detcorr", "smooth")),
```

**Example 2: rename a button.** Change only the first item of its tuple in `TOOLS`; leave the
action name (the dictionary's key) alone:

```python
    "fermi": ("E_F fit...", "Fit the Fermi edge: ..."),
```

**Example 3: a tab of the group's everyday tools, third in line.**

```python
TOOL_SECTIONS = (
    ("Basic", ( ... )),
    ("Advanced", ( ... )),
    ("My lab", (
        ("Every day", ("fermi", "kcut", "kmap")),
        ("Our own tools", ("deconvolve",)),       # a function of your own, see 2.4
    )),
    ("Figure", ( ... )),
)
```

The result (the *Deconvolve (energy)...* in the picture is the example function of §2.4):

![The tool panel with a My lab tab: Every day and Our own tools](images/extending_tool_panel.png)

**A few tests pin the present layout** and fail once it changes; update them to the new layout:
`test/ui/test_round_124.py` (`test_the_tool_panel_places_the_moved_tools`, the tabs' names),
`test/ui/test_gradient_and_self_energy.py` and `test/ui/test_pocket_window.py` (single buttons in
Advanced). `test/agent/test_catalog.py` checks that the AI agent's reference is up to date; after
the change, regenerate it with `python -m arpes_viewer.agent.catalog --write`.

### 2.3 The places a new function touches

![The five places of a new button: the algorithm, the button, the enabling rule, the click handler, the agent's operation](images/extending_tool_wiring.png)

They are all tied together by **one action name** (`"deconvolve"` below):

| # | File | What goes there |
|---|---|---|
| 1 | `tools/processing/<name>.py` (or `tools/spectra/`...) | the algorithm: numpy arrays in, numpy arrays out, **no Qt**, tested on its own |
| 2 | `ui/launcher/main_window.py` | an entry in `TOOLS` (button text, tooltip), and a place in `TOOL_SECTIONS` |
| 3 | `ui/launcher/list_actions.py` | an entry in `RULES`: how many rows, which kinds, what to say when greyed out |
| 4 | `app.py` | an entry in `run_list_action`'s `handlers`, pointing at an `open_<name>()` function |
| — | `tools/runtime/naming.py` | the result's name tag: one entry each in `TAGS` and `STEP_TAGS` |
| 5 | `ui/common/live.py`, `test/agent/test_live.py` | (recommended) an `L.<name>` operation, so AI agents can use it too; then regenerate `agent/API.md` |

The click is already wired, by action name, in `app.SetConnect()`, and enabling/greying out is
handled for every button by `update_tool_buttons()`; neither needs changing.

### 2.4 Example: PyARPES's Richardson–Lucy deconvolution as a button

> **An example only: this function is not added to the program.** All the code below has been
> run, and the screenshots are its result (in a temporary copy).

**The source.** `arpes/analysis/deconvolution.py` of [PyARPES](https://github.com/chstan/arpes)
has `deconvolve_rl`: Richardson–Lucy iterative deconvolution of the data by a Gaussian point
spread function (PSF), to remove the broadening of the energy resolution. This program has no such
function, which makes it a good example.

**Look at the licence first.** PyARPES is **GPLv3**; this program is PolyForm Noncommercial. GPL
code cannot be copied into this program and distributed with it. The right way is to **write the
algorithm anew from the papers (Richardson 1972, Lucy 1974)**, saying in a comment which project
it follows, rather than pasting the other project's code. Richardson–Lucy is a few lines, so this
is easy; and the PyARPES version depends on xarray and its own data structures, so it could not be
used on numpy arrays as it is anyway. (Importing an installed `arpes` package privately on your own
computer is another matter, but it adds a heavy dependency, and is not recommended.)

#### Step 1: the algorithm (no Qt)

A new file, `arpes_viewer/tools/processing/deconvolve.py`
(also in [`templates/deconvolve.py`](extending/templates/deconvolve.py)):

```python
"""tools/processing/deconvolve.py -- Richardson-Lucy deconvolution along one
axis. After PyARPES (github.com/chstan/arpes, arpes/analysis/deconvolution.py,
deconvolve_rl); written anew from Richardson (1972) and Lucy (1974).

Nothing in here imports Qt."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter1d

__all__ = ["richardson_lucy", "sigma_in_steps"]

FWHM_PER_SIGMA = 2.0 * np.sqrt(2.0 * np.log(2.0))      # 2.3548


def sigma_in_steps(fwhm: float, axis_values) -> float:
    """A Gaussian's FWHM, in the axis's units, as a sigma in steps."""
    step = abs(float(axis_values[1]) - float(axis_values[0]))
    return fwhm / FWHM_PER_SIGMA / step


def richardson_lucy(image, sigma: float, axis: int = -1,
                    iterations: int = 20) -> np.ndarray:
    """Richardson-Lucy deconvolution along ``axis`` by a Gaussian of
    ``sigma`` steps."""
    data = np.clip(np.nan_to_num(np.asarray(image, dtype=float)), 0.0, None)
    estimate = np.full_like(data, data.mean() if data.size else 0.0)
    for _ in range(int(iterations)):
        blurred = gaussian_filter1d(estimate, sigma, axis=axis, mode="nearest")
        ratio = data / np.maximum(blurred, 1e-12)
        estimate *= gaussian_filter1d(ratio, sigma, axis=axis, mode="nearest")
    return estimate
```

Its test, `test/tools/test_deconvolve.py` — a line broadened by a Gaussian should come out
narrower:

```python
import numpy as np
from scipy.ndimage import gaussian_filter1d

from arpes_viewer.tools.processing.deconvolve import richardson_lucy


def test_a_blurred_line_gets_narrower():
    line = np.zeros((3, 200)); line[:, 100] = 1000.0
    blurred = gaussian_filter1d(line, 4.0, axis=1) + 1.0
    sharp = richardson_lucy(blurred, 4.0, axis=1, iterations=30)
    width = lambda y: (y[0] > y[0].max() / 2).sum()
    assert width(sharp) < 0.7 * width(blurred)
```

#### Step 2: the button (`ui/launcher/main_window.py`)

```python
TOOLS = {
    ...
    "deconvolve": ("Deconvolve (energy)...",
                   "Sharpen a cut along energy: Richardson-Lucy deconvolution "
                   "with a Gaussian of the energy resolution (after PyARPES)."),
}
```

Then put `"deconvolve"` in a group of `TOOL_SECTIONS`: Advanced's "2D only — cuts", say, or a tab
of your own as in [§2.2, example 3](#22-changing-the-layout-moving-buttons-renaming-a-tab-of-your-own).

#### Step 3: when it is enabled (`ui/launcher/list_actions.py`)

```python
RULES = {
    ...
    # one row at a time, cuts only; greyed out with "Works on a cut ..."
    "deconvolve": ("one", frozenset({"cut"}), "a cut"),
}
```

The first item may be `"one"`, `"two"`, `"many"` (two or more), `"any"`, `"optional"` (nothing
selected is fine too) or `"none"`; the second is the kinds it takes (`PLANES` = a cut and every
map, `CUBES` = every map, `None` = all).

#### Step 4: what a click does (`app.py`)

One line in `run_list_action`'s `handlers`:

```python
        "deconvolve": open_deconvolution,
```

and the handler (beside `open_stack_plot` and the like):

```python
def open_deconvolution():
    """Richardson-Lucy deconvolution of the selected cut along energy
    (tools.processing.deconvolve); the result is a new row."""
    from PyQt5.QtWidgets import QInputDialog
    from arpes_viewer.tools.processing import process as P
    from arpes_viewer.tools.processing.deconvolve import (
        richardson_lucy, sigma_in_steps)
    from arpes_viewer.tools.runtime.naming import tagged
    from arpes_viewer.ui.viewers.widgets import MemoryData

    key = selected_key()
    if key is None:
        return None
    fwhm, ok = QInputDialog.getDouble(
        win, "Deconvolve (energy)", "Energy resolution, FWHM (meV):",
        20.0, 1.0, 500.0, 1)
    if not ok:
        return None
    data = load_dataset(key)
    try:
        if data.kind != "cut":
            QMessageBox.information(win, "Deconvolve", "Select a cut.")
            return None
        scan = data.scan
        iterations = 20
        values = richardson_lucy(scan.value,
                                 sigma_in_steps(fwhm / 1000.0, scan.y),
                                 axis=1, iterations=iterations)
        name = label_for(key)
        parameters = {"fwhm_meV": fwhm, "iterations": iterations}
        # the processing history: the step and its parameters go into the
        # result's info, and stay there once it is saved
        info = P.record_step(dict(scan.info or {}),
                             P.Step("deconvolve", parameters, source=name))
        result = MemoryData("cut", (scan.x, scan.y), values,
                            dict(scan.labels or {}),
                            source_label=tagged(name, "deconvolve"),
                            parameters=parameters, prefix="deconv",
                            source_path=getattr(data, "path", ""),
                            source_info=info)
    finally:
        data.close()                 # let the file go; the result is a copy
    return add_memory_dataset(result, result.source_label)
```

The points to note:

- `selected_key()` / `label_for(key)` / `load_dataset(key)`: the selected row, its name, and its
  data, read (`data.scan` is the `NxsScan` the loader returned; `data.close()` when done).
- The result is wrapped in a `MemoryData` and handed to `add_memory_dataset`, which adds a row to
  the list and auto-saves it to the session folder at once; from then on it opens, processes and
  exports like a measured dataset. **The original is not changed.**
- The result is named with `naming.tagged(...)`: `"Gamma_cut_0001 [deconv]"`. Add
  `("deconv", "deconvolved (Richardson-Lucy)")` to `TAGS` in `tools/runtime/naming.py` (after
  `"bg"`), and `"deconvolve": "deconv"` to `STEP_TAGS`; without them it still works, the tag only
  reads `[deconvolve]`.
- A `QInputDialog` is enough for a simple parameter; for a preview or several parameters, see
  [§2.5](#25-larger-functions-a-window-of-their-own).

After a click, the list has one more row, the deconvolved cut (when the screenshot was taken,
`naming.py` had no tag for it yet, hence `[deconvolve]`):

![After Deconvolve (energy)..., the list has a new row, Gamma_cut_0001 [deconvolve]](images/extending_tool_result.png)

Before and after (synthetic data, FWHM 30 meV, 20 iterations) — the bands and the Fermi edge are
clearly sharper:

| The cut as measured | Deconvolved |
|---|---|
| ![Before deconvolution](images/extending_tool_before.png) | ![After deconvolution](images/extending_tool_after.png) |

#### Step 5 (recommended): for AI agents too

The program's AI agents drive it through the `L.<name>` operations in `ui/common/live.py`. Add one,
modelled on `L.smooth`:

```python
    @operation("Processing")
    @_keeps_selection
    def deconvolve(self, name: str, fwhm: float, iterations: int = 20,
                   new_name: str = "") -> str:
        """Richardson-Lucy deconvolution of a cut along energy (tool panel,
        Deconvolve (energy)): a Gaussian of FWHM ``fwhm`` (eV). Returns the
        new row (tagged deconv)."""
        from arpes_viewer.tools.processing.deconvolve import (
            richardson_lucy, sigma_in_steps)
        data = self.data(name)
        if data.kind != "cut":
            raise ValueError(f"{name!r} is a {data.kind}: a cut is deconvolved")
        values = richardson_lucy(data.values, sigma_in_steps(fwhm, data.axes[1]),
                                 axis=1, iterations=iterations)
        return self._derive(name, values, data.axes, "deconvolve",
                            {"fwhm_eV": fwhm, "iterations": iterations}, new_name)
```

Add a test to `test/agent/test_live.py` (modelled on its use of `L.smooth`), then regenerate the
reference:

```bash
python -m arpes_viewer.agent.catalog --write    # updates arpes_viewer/agent/API.md
python -m pytest                                 # test_catalog checks it is up to date
```

#### Step 6: finishing

- `python -m pytest` passes in full;
- a line under the current version's entry in `CHANGELOG.md`: what was done, and why;
- a short note in `arpes_viewer/tools/processing/README.md` on the algorithm and what it assumes
  (along energy only, a Gaussian PSF, too many iterations amplify the noise).

### 2.5 Larger functions: a window of their own

For a preview, sliders or several steps, write a `QDialog` in `ui/panels/`. The simplest model is
`ui/panels/ridge.py` (Ridge detection):

- its constructor takes `[(name, data), ...]`; `app._load_selection(title, kinds)` reads the
  selected rows;
- its results are a list of `MemoryData`, sent out by a signal
  `datasetsCreated = pyqtSignal(list)`;
- `app.py` opens it with `_show_tool(dialog, datasets)`: the results go into the list by
  themselves, and the data is let go when the window closes.

```python
def open_deconvolution():
    from arpes_viewer.ui.panels.deconvolve import DeconvolveDialog
    datasets = _load_selection("Deconvolve", ("cut",))
    if not datasets:
        return None
    return _show_tool(DeconvolveDialog(datasets, win, default_colormap), datasets)
```

A long computation goes to a worker thread with `run_blocking` from `ui/common/jobs.py`, so the
window does not freeze (`ridge.py` shows how). A function that works on an open viewer rather than
on rows of the list can go into every viewer's **Functions** menu: see `add_function` in
`ui/viewers/functions_menu.py`.

---

*See also: [For developers (the code's layout, the tests)](DEVELOPER.md) ·
[Reading data: technical reference](../arpes_viewer/loader/README.md) ·
[The windows: technical reference](../arpes_viewer/ui/README.md) ·
[Analysis: technical reference](../arpes_viewer/tools/README.md)*
