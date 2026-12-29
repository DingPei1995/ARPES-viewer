# Part 7 — AI agents

An AI agent (Claude, or any app that can read and write files or call MCP tools) can drive the program on your screen, step by step, while you watch and can take over. This part explains how that works, how to start and watch an agent, and gives an example from set-up to figure.

## 7.1 How it works, and what leaves your computer

The program has no chat of its own. You talk to your AI app (the Claude
desktop app, Claude Code, or another agent) in plain words, and the program
is that agent's tool. The agent sends the program small steps: list the
data, fit a Fermi edge, convert to momentum, make a figure. The program runs
each step on your screen, so you see every result as a new row in the list
or a new window, and you can pause the agent and work by hand at any time.

**What stays on your computer, and what does not:**

- Your raw data files stay where they are and are read and processed by the
  program, locally. The program does not upload anything.
- What the **agent reads** is sent to the AI provider as part of the
  conversation: the text a step prints (row names, fitted values, axis
  ranges), and any picture the agent opens to judge a result. Ask for
  compact outputs, and the conversation holds numbers and a few pictures,
  not your data arrays.
- Whether the provider may use conversation content for training depends
  on the provider and your account settings. Check them before you start.
- Keep private code, unpublished manuscripts and anything you do not want
  read out of the folders the agent can reach. Give it the data folder
  (read only) and the results folder only.

As with any analysis, check what an agent produced before you use it.

## 7.2 Architecture: operations, reference, routes

```
 you  ⇄  AI app (chat)                       ARPES viewer (on your screen)
            │                                 ┌──────────────────────────┐
            │  writes <results>/_agent/        │  runs each command file, │
            ├──── viewer_cmd/01_….py  ───────▶ │  or each MCP call, with  │
            │                                 │  L = its operations      │
            │  reads out/cmd_01_….log  ◀────── │  new rows, windows, files│
            │  (or MCP tool results)           └──────────────────────────┘
```

- **The operations `L`.** Over sixty documented operations on the named
  rows of the main list (`arpes_viewer/ui/common/live.py`): `L.rows()`,
  `L.add_files(...)`, `L.fermi_edge_search(...)`, `L.fermi_edge(...)`,
  `L.batch_process_cuts(...)`, `L.map_to_k(...)`, `L.kz_to_k(...)`,
  `L.bz_overlay(...)`, `L.cut_arithmetic(...)`, `L.extract_cut(...)`,
  `L.fit_peaks(...)`, `L.slice_series(...)`, `L.figure_from(...)`,
  `L.figure_add_panel(...)`, `L.figure_style(journal=...)`,
  `L.panel_set(...)`, `L.panel_annotate(...)`, `L.figure_render(...)` …
  Each one adds new rows rather than changing old ones, never overwrites a
  file, and never waits for a click. A row can be named by its name, its
  number in `L.rows()` or the path of its file.
- **The reference `API.md`** (`arpes_viewer/agent/API.md`, inside the
  installed program) lists every operation, the tool-panel buttons, the MCP
  tools and the computations in `tools/`, with their parameters. It is
  generated from the program, so it is always current; the agent reads it
  instead of the source. `L.help()` prints the same list, and
  `L.help("quick")` (or `viewer_api_help("quick")`) returns a compact ~3 KB
  ARPES workflow cheat sheet designed for smaller models.
- **Three routes** to the same operations:
  1. **Command folder** (zero setup, best for frontier models): the agent
     writes one small Python file per step into `<results>/_agent/viewer_cmd/`;
     the program runs it and writes what it printed to `<results>/_agent/out/`.
     Any AI app that can read and write files works, and every step is kept as
     a file.
  2. **MCP** (recommended for all models, and essential for smaller/local
     models): the AI app calls the program through its MCP server
     (`arpes-viewer-mcp`); with the program started with the agent bridge,
     every operation is also an MCP tool of its own, `op_<name>`
     (`op_fermi_edge`, `op_batch_process_cuts`, `op_map_to_k`,
     `op_slice_series`, `op_panel_set`, `op_panel_annotate` …), its arguments
     typed and described from the operation itself, so a model calls it in
     one step without writing Python; `viewer_api` calls any operation by
     name. Four tool profiles (`ARPES_VIEWER_MCP_TOOLS` or `--tools`) match
     different model sizes and context budgets:
     - `full` (default): all headless, `viewer_*` and `op_*` tools;
     - `small` (`--tools small`): ~44 curated live-viewer tools (no duplicate
       headless tools) for 7B–14B / Helium-class models;
     - `nano` (`--tools nano`): ~26 core tools with 1-sentence descriptions
       (<25% of the full schema size) for 3B–4B models with 8k–16k context;
     - `compact` (`--tools compact`): headless + `viewer_*` only (no `op_*`).
     Use `--mode live` or `--mode headless` (`ARPES_VIEWER_MCP_MODE`) to
     expose only live-window or only headless tools. When an agent passes
     wrong arguments, the server replies with the required parameters and a
     minimal JSON example so smaller models can self-correct on the next turn.
  3. **Scripts without a screen**: the computations in `arpes_viewer/tools/`
     and the headless workspace, for a script to keep.
- **Windows.** A window an operation opens only to drive it (a conversion
  dialog, a temporary figure) never appears on screen; the windows still
  open when a step ends (a figure, a viewer, a tool waiting for you) appear
  on the screen of the main panel, not on the screen you are working on.

## 7.3 Starting from the AI assistant panel

![The AI assistant button: a status light](../../images/assistant_button.png)

Press **AI assistant...** at the top of the tool panel.

![The AI assistant window before starting](../../images/assistant_setup.png)

1. **Folders.** The **data** folder (the agent only reads it) and a
   **results** folder (everything the agent writes goes there; its commands
   go in `<results>/_agent`).
2. **What you want.** Tick what applies:
   - *Ask me before choosing a physical parameter*: Γ, an energy window,
     the inner potential, a threshold;
   - *Show me each step and wait for my go-ahead*;
   - *Record token / plan usage per step*: a usage log, one line per step;
   - *Hide the sample's real identity* in everything written;
   - *Write a report*, *Make slides*;
   - *Save every step as one Python script at the end* (on by default):
     the agent writes `agent_steps.py` in the results folder;
   - *Keep the list tidy*: offer to remove intermediate rows at the end.

   Click one of the four **Quick ARPES templates** (*Iso-energy + BZ*,
   *Dichroism (LD/CD)*, *Temp series + MDC fit*, *kz Dispersion*) to fill a
   ready-to-edit request, or write your request in your own words: which data,
   which steps, which figures.
3. **Your AI app.** Choose *Works in folders (frontier models)* (zero setup)
   or *Uses MCP tools (best for small/local models)* and pick the **MCP model
   tier** (*Frontier / full*, *Small 7B–14B / small*, or *Nano 3B–4B / nano*).
   Selecting `small` or `nano` automatically adds `ARPES_VIEWER_MCP_TOOLS`
   (and `--tools`) to the generated MCP configuration and switches to a
   shorter, small-model-friendly prompt (see [§7.8](#78-model-tiers-and-capability-boundaries)).
4. Press **Copy the prompt and start**. The program starts listening and the
   prompt is on the clipboard. **Show the prompt** shows it: the folders,
   where `API.md` is, how to send steps, and the working rules
   ([§7.6](#76-the-working-rules-the-agent-follows)).
5. Paste the prompt into your AI app and send it. Allow the app to read the
   data folder and to read and write the results folder when it asks.

## 7.4 Watching and stepping in

![The AI assistant window while the agent works](../../images/assistant_running.png)

- **The list of steps** (right): each step the agent ran, with its time and
  ✓, or ✗ in red if it failed. Click a step to see what it printed — and
  whenever a step wrote a PNG figure or Fermi-fit check picture, a scaled
  **thumbnail preview** opens right beside the log so you can inspect it
  without leaving the window.
- **The status light** on the **AI assistant** button, also with the window
  closed: grey not running, green running, yellow paused, red a failed step
  or commands no longer being run. Closing the window does not stop the
  agent.
- **Pause the agent** holds its next commands (the light turns yellow), so
  you can work by hand; **Resume** lets them through. The agent is told to
  wait and ask you when its commands are held.
- **Your work goes on.** The agent's steps leave your selection in the list
  as it was, so you can look at data while it works, and windows it opens
  only to drive them never appear on your screens.
- **Save the steps as a script...** writes everything the agent ran, in
  order, as one Python file: each step's code, when it ran, whether it
  failed (those are kept as comments) and what it printed. It is the record
  of the whole processing, and it runs again: copy it into
  `<results>/_agent/viewer_cmd` of a program started on that results
  folder. Steps sent through MCP are kept in memory only, so save them
  before closing the program. Steps you did by hand are not in it; they are
  in each dataset's history (*Experiment info*).
- **Open results** opens the results folder: the agent's command files and
  logs in `_agent`, the pictures and figures it wrote.

## 7.5 Other ways to start

- **Claude Code or another MCP app.** In the AI assistant choose *Uses MCP
  tools* and pick your model tier: the program turns its agent bridge on and
  the prompt holds the command to add the server, for Claude Code
  `claude mcp add arpes-viewer -- python -m arpes_viewer.agent` (adding
  `--tools small` or `--tools nano` for smaller models). If your app loads
  tool definitions on demand, have it load all the arpes-viewer tools at once.
- **By hand.** Start the program with the bridge on
  (`arpes-viewer --agent-bridge`), add `arpes-viewer-mcp` to the app's MCP
  servers (optionally with `args: ["--tools", "small"]` or `env: {"ARPES_VIEWER_MCP_TOOLS": "nano"}`),
  and point the agent to `API.md` (or `viewer_api_help("quick")`).
- **The command folder without the panel.** `agentic/launch_viewer.py`
  starts the program listening on a folder of your choice;
  `agentic/README.md` is the step-by-step guide, with requests to copy in
  `agentic/PROMPTS.md` and runnable examples in `agentic/examples/`.
- **A script to keep.** The computations in `arpes_viewer/tools/` need no
  window; `devtools/figure_tests.py` builds two complete figures from the
  demo data that way.

The details of the MCP server, for reference:

ARPES viewer is also an **MCP server** (Model Context Protocol), so an AI
agent of any model — Claude, GPT, Gemini, or a local model in an
MCP-capable client (Claude Desktop / Claude Code, Cursor, VS Code, Cline,
LM Studio…) — can call it as a set of tools. Everything stays on your
machine: files are read and written locally; only what a tool returns
(numbers, text, pictures) goes to the client.

**Set it up.** Installing the program installs the command
`arpes-viewer-mcp` (from a checkout: `python -m arpes_viewer.agent`). Add it
to the client's MCP servers, e.g. in a `claude_desktop_config.json`,
`.mcp.json`, or the client's settings:

```json
{
  "mcpServers": {
    "arpes-viewer": {
      "command": "arpes-viewer-mcp",
      "args": ["--tools", "small"]
    }
  }
}
```

(Omit `"args"` for the default `full` profile; pass `"--tools", "nano"` for
3B–4B local models, or `"--mode", "headless"` if you do not run the GUI.
With a checkout instead of `pip install`: `"command": "python", "args":
["-m", "arpes_viewer.agent", "--tools", "small"], "cwd": "<the ARPES-viewer folder>"`.)
The server speaks MCP over stdin/stdout and needs nothing beyond the program's
own requirements.

**Headless tools** — no window needed; they use the program's own readers
and algorithms:

| Tool | What it does |
|---|---|
| `find_files`, `list_loaders` | the data files in a folder that a reader recognises, and the readers |
| `open_dataset`, `list_datasets`, `describe`, `metadata`, `close_dataset` | open a dataset (gives an id, e.g. `d1`), its axes and metadata |
| `get_profile` | an EDC or MDC: values along one axis, averaged over ranges of the others (optionally saved as CSV) |
| `get_image` | a picture (PNG) of a cut, a constant-energy map or a dispersion, with colour map and levels (optionally saved as PNG / CSV) |
| `fit_fermi_edge` | E_F and the resolution, with errors |
| `shift_energy`, `crop` | a copy on E − E_F, a copy cut to ranges |
| `convert_cut_to_k`, `convert_map_to_k` | the k conversions, with the same choices as their windows (Γ, rotation; *energy offset* only for an axis that is not kinetic; *output_fermi_level_eV* for an E − E_F result) |
| `save_datasets` | `.nxs` (opens in the program), `.itx` / `.ibw` (Igor Pro) |
| `brillouin_zone`, `read_cif` | the zone's high-symmetry points for a space group and cell; a CIF's cell and sites |

Axes are named by number, by slot (`x`, `y`, `k`, `z`) or by a word of their
label (`energy`, `slit`, `deflector`, `kx`); ranges are `[lo, hi]` in the
axis's own units, or one number for the nearest plane.

**The program on screen** — start it with the bridge on:

```bash
arpes-viewer --agent-bridge
```

(or `python -m arpes_viewer --agent-bridge`; or set
`ARPES_VIEWER_AGENT_BRIDGE=1`). The status bar says *Agent bridge on
127.0.0.1:…*. The `viewer_*` tools then drive that window: `viewer_status`,
`viewer_rows`, `viewer_add_files`, `viewer_select`, `viewer_run_tool` (any
tool-panel button for the selection — `fermi`, `kcut`, `kmap`, `bz3d`,
`figure`, `notch3d`, `combine`…), `viewer_windows`, `viewer_screenshot`
(a picture of any of its windows, so the agent can check what it did),
`viewer_api_help` and `viewer_api` (the documented operations above: list
them, call one, or pass `"quick"` for the compact cheat sheet), the
`op_<name>` tools (each operation as a typed tool of its own),
`viewer_figure` and `viewer_render_figure` (a figure window in numbers —
page, frames, titles, levels, text sizes — and written as the PNG it will
print as), `viewer_close_window` and `viewer_python` (Python run inside the program,
with `A` = the program's main module — for setting a dialog's fields and
pressing its buttons). A headless result reaches the list with
`save_datasets` to a `.nxs` and `viewer_add_files`.

**Safety.** The bridge is off unless asked for; it listens on 127.0.0.1
only (not on the network) and answers only requests carrying the random
token it writes, at start, to `~/.arpes_viewer/agent_bridge.json`
(readable by you alone); the file is removed when the program closes.
`viewer_python` runs code in the program — let an agent use it as you would
let it type in a Python console on your computer.

The command-folder route is described in more detail in
[docs/AGENTIC_WORKFLOW_en.md](../../AGENTIC_WORKFLOW_en.md); the MCP server
is the same idea without the folder.

## 7.6 The working rules the agent follows

The prompt gives the agent rules learnt from real sessions; `API.md`
repeats them. You can add your own, or override one, in your request.

| Rule | Why |
|---|---|
| After adding the data, compare the rows with the folder and report what was left out, not recognised or warned about | single spectra in a map's folder, and files no reader takes, must not pass unnoticed |
| Say which part of a row name comes from the file name and which from recorded metadata; mark guesses | names are what everyone reads afterwards |
| Name a processed row after its source plus one tag in square brackets per step, from the table of `L.naming()` (`Map80eV [norm] [E-E_F] [k]`), also for names of its own | the list sorts by what was done ([§1.5](#15-data-kinds)) |
| Look for an operation (`L.help()`, `L.help("quick")`, `L.tools()`, `L.functions()`) before computing anything; never edit the program's internal tables; if an operation is missing, say which and ask | results stay reproducible, with their history |
| Fermi level: fit raw data, per row, on that row's own axis (`L.fermi_edge_search`, or `L.batch_process_cuts` for a cut series), draw each fit; rows of the same photon and pass energy must agree; when the data cannot decide, ask once | the steepest drop is not always the edge; one window does not fit every axis |
| Chain steps in one call (`L.map_to_k(row, ef=…, normalise_axes=(1, 2))`, `L.batch_process_cuts(...)`) so only final rows are listed; remove rows only when you agree | a list you can still read |
| Try figures in `check/`, publish one version per figure in `figures/FigureN/`, move superseded versions aside; use journal presets (`figure_style(journal="nature_2col")`) | one final file per figure, consistent publication sizing |
| Signed quantities (dichroism, differences) get a diverging colour map (`RdBu_r` with `flip=False`, or `redwhiteblue` with `flip=True` for red = positive) with symmetric levels; intensity panels use `blue` with `flip=True` for a white background | sign and contrast remain immediately readable |
| Small outputs: `L.rows(compact=True)`, `L.profile(..., summary=True)`, arrays to files | fewer tokens, less sent to the provider |
| Never delete or overwrite; ask before each physical parameter (if ticked) | your data and your decisions stay yours |

## 7.7 Worked example: an agent from set-up to figure

This example follows a real day of processing CASSIOPEE data with an agent
(Fermi-surface maps and cuts in several polarisations, up to dichroism
figures), redone here on the demo data so you can repeat it. The program
changes that day's session asked for are in the
[CHANGELOG](../../../CHANGELOG.md) (1.3.2).

**1. Set-up.** AI assistant: data `demo_data`, results `results_demo`;
*ask before a physical parameter*, *step by step*, *report* and *tidy list*
ticked; the request: *"Process the Γ-plane map and the LH and LV cuts along
Γ-M: fit E_F per row, convert to k (Γ at normal emission), draw the zone
(P-3m1, a = 3.3, c = 6 Å), make constant-energy slices at E_F, −0.2 and
−0.4 eV, and the linear dichroism of the two cuts."* → **Copy the prompt and
start**, paste into the AI app.

**2. Looking first.** The agent's first command file:

```python
print(L.add_files(DATA))           # added, left_out, unrecognised, warnings
print(L.rows(compact=True))        # one line per row
```

It reports what is in the folder and proposes a plan; with *step by step*
it waits for your go-ahead.

**3. The Fermi level, per row.** For each row, on its own energy axis:

```python
found = L.fermi_edge_search(row, temperature=20)   # the candidate edges
fit = L.fermi_edge(row, found["candidates"][0]["window"], temperature=20,
                   picture=os.path.join(HERE, "ef_" + row + ".png"))
```

![The agent's Fermi-edge fit, drawn for you to check](../../images/agent_fermi_fit.png)

`fermi_edge_search` lists every drop of the EDC that stands above the noise,
highest energy first, fits each and says which is the Fermi edge. When two
fit (a weak tail above a strong drop, as on the real pass-energy-20 data),
it says so and the agent asks you once. Each fit is drawn: grey the window,
red the fitted edge.

**4. To momentum, one row each.**

```python
k = L.map_to_k(MAP, ef=EF[MAP], normalise_axes=(1, 2), new_name="map Gamma plane k")
L.cut_to_k("cut_GM_LH", ef=EF["cut_GM_LH"], new_name="cut GM LH k")
```

The shift to E − E_F, the normalisation of every cut of the map and the
conversion are one call: only the final row is listed, and its history
records the three steps.

**5. The zone and the figure.**

```python
L.bz_overlay("map Gamma plane k", space_group=164, a=3.3, c=6.0, hkl=(0, 0, 1), offset=0.0)
L.slice_series("map Gamma plane k", values=[0, -0.2, -0.4], half_width=0.02, cols=3,
               colormap="blue", flip=True, shared=False, percentiles=(3, 99.7),
               high_factor=1.4, zone_style="dashed", zone_color="#B8D62020",
               title="Figure 1")
L.figure_render("Figure 1", os.path.join(HERE, "..", "figures", "Figure1.png"), dpi=150)
```

![The figure the agent made](../../images/agent_figure.png)

**6. Dichroism.**

```python
L.cut_arithmetic("cut GM LH k", "cut GM LV k", operation="asymmetry", normalise="total")
```

The program's own cut arithmetic, the same as the Cut arithmetic window
([§5.5](#55-cut-arithmetic-dichroism-and-reference-division)): LV scaled to
LH's total, (LH − LV)/(LH + LV), points of low intensity masked.

**7. Watching.** Meanwhile the AI assistant lists each step
([§7.4](#74-watching-and-stepping-in)); you can click one to read its
output, pause to look at a row yourself, and resume. At the end the agent
writes the report and, if you agree, removes intermediate rows; the results
folder holds the figures, the fit pictures and every command file, which
together record exactly what was done.

## 7.8 Model tiers and capability boundaries

Not every AI model handles ARPES workflows the same way. Small local models
(3B–4B) and compact fast models (7B–14B / Helium class) have shorter context
windows and weaker multi-file Python generation than frontier models, yet
they perform reliably on routine ARPES processing and publication figures
when connected through the **MCP** route with a matching tool profile.

| Tier (examples) | Recommended route & profile | Reliably handles | Capability boundary (where to split or step up) |
|---|---|---|---|
| **Nano** (3B–4B, 8k–16k context — Qwen-4B, Phi-4-mini, Gemma-4B) | **MCP** (`--tools nano`, ~26 compact tools) + `viewer_api_help("quick")` | Loading files, `batch_process_cuts`, `map_to_k`, `bz_overlay`, uniform multi-panel figures (`slice_series` + `figure_style(journal=...)`), PNG/PDF export | **Never use Folders mode** (freehand Python scripts frequently break). Keep to **one processing step or one uniform figure per turn**. Do not expect multi-figure orchestration, custom math, or ambiguous Fermi-edge judgement. |
| **Small / Local** (7B–14B or fast cloud — Helium, Qwen-7B/14B, Llama-8B) | **MCP** (`--tools small`, ~44 live tools) | Everything in Nano + **mixed-layout publication figures** (`figure_add_panel`, `span=(2,1)`, cut markers), **linear & circular dichroism** (`cut_arithmetic`, diverging `RdBu_r`), and **quantitative single-MDC/EDC peak fitting** (`fit_peaks`) + error-bar XY panels (`panel_annotate`) | Keep complex multi-figure tasks to **one figure per turn** (packing 8+ layout rules into a single turn causes skipped panel styles). Provide explicit peak seeds and Γ/lattice numbers; verify any non-trivial Fermi edge manually. |
| **Frontier** (Claude Opus/Sonnet, GPT-5, Gemini Pro) | **Folders** (zero setup) or **MCP** (`--tools full`) | Full multi-figure beamtime pipelines, ambiguous pass-energy-20 Fermi edges, `kz` photon-energy calibration (`kz_align_fermi`, `kz_to_k`), multi-band dispersion tracking (`line_fit`), DFT / Wannier comparisons, and Markdown/PDF/PPTX reports | Still requires physicist sign-off on physical parameters (`E_F`, `Γ`, `V_0`, sample alignment) and scientific interpretation. |

### Illustrated examples by tier

**Example A — Constant-energy contours with Brillouin zone (Nano & Small tier).**
A 4×2 iso-energy contour figure (`E_F` down to `−0.7 eV`, white-background
`blue` reversed colormap, black dashed hexagonal BZ, Nature double-column
width, non-overflowing below colorbar) requires only five structured MCP
calls: `op_fermi_edge_search` → `op_fermi_edge` → `op_map_to_k` →
`op_bz_overlay` → `op_slice_series` + `op_figure_style(journal="nature_2col")`.
Because every argument is explicitly typed in the `nano` and `small` schemas,
even a 4B-class model produces publication-ready output in one focused turn.

![Constant-energy contours with Brillouin zone (Nano and Small tier)](../../images/agent_isoenergy_example.png)

**Example B — Mixed Fermi surface and polarisation dichroism (Small / Helium tier).**
Combining a 2-row-spanning Fermi-surface contour (`E = E_F`, with a solid red
line marking the off-Γ cut position) alongside six dispersion panels (`LH`,
`LV`, `LD`, `CR`, `CL`, `CD` — diverging `RdBu_r` with symmetric levels on
`LD`/`CD`, and compact `Low/High` below colorbars) calls
`op_batch_process_cuts`, `op_cut_arithmetic`, `op_figure_from`,
`op_figure_add_panel(..., span=[2, 1], position=0)`, `op_figure_arrange`,
`op_panel_set(index=[...], panel_title=[...])`, and `op_panel_annotate`.
Notice that panels `(b)` and `(e)` automatically keep their `E − E_F (eV)`
y-axis labels next to panel `(a)`'s `k_y (Å⁻¹)` axis. **Small (7B–14B /
Helium)** models complete this cleanly in one dedicated figure turn; on a
**Nano (4B)** model, split it into two turns (turn 1: process cuts and
dichroism; turn 2: assemble and style the figure).

![Mixed Fermi surface and polarisation dichroism figure (Small tier)](../../images/agent_dichroism_example.png)

**Example C — Quantitative MDC peak fitting and temperature trend (Small → Frontier boundary).**
Left: 15 K ARPES dispersion cut with a dashed red line at `E − E_F = −0.10 eV`.
Right: two-peak Lorentzian MDC splitting `Δk(T)` with error bars measured
across 15 K, 50 K, 80 K, and 120 K via `op_batch_process_cuts` →
`op_fit_peaks` → `op_figure_add_panel(name="")` → `op_panel_annotate(overlays=...)`.
Because `edge_labels_only` is axis-label-aware, panel `(b)` preserves its
`Δk (Å⁻¹)` y-axis ticks and title beside panel `(a)`'s `E − E_F (eV)` axis.
**Small** models execute this pipeline accurately once you specify the MDC
energy window and initial peak positions; **Frontier** models cross the next
boundary — choosing peak shapes/backgrounds from noisy spectra, fitting
temperature-dependent order parameters or self-energies, and drafting the
physical discussion.

![ARPES cut with MDC marker and temperature-dependent peak splitting (Small to Frontier boundary)](../../images/agent_temp_mdc_example.png)

## 7.9 Limitations and good practice

- **Check the physics.** An agent can choose a plausible but wrong Fermi
  edge, Γ position or inner potential. Tick *Ask me before choosing a
  physical parameter*, and look at each fit picture.
- **Match the prompt to the model tier.** For 3B–14B / local models, always
  pick **MCP** (`small` or `nano`) instead of Folders, and ask for one figure
  or one processing group per message.
- **Keep the record.** The command files in `<results>/_agent/` and the rows'
  histories show what was done; keep them with the results (and use *Save the
  steps as a script...* before closing after an MCP session).
- **Usage.** The agent cannot see its own token use; if you want a usage
  log with numbers, give them to it.
- **Privacy.** Only what the agent reads leaves your computer
  ([§7.1](#71-how-it-works-and-what-leaves-your-computer)); keep anything
  private out of the folders it can reach.
- **Encoding.** Command files are UTF-8; the program warns when a step's
  code holds characters garbled by a wrong encoding ("âˆ’" for "−").
