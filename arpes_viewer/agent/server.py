"""
agent/server.py
===============
ARPES viewer as an MCP server: ``arpes-viewer-mcp`` (or
``python -m arpes_viewer.agent``).

Any agent that speaks the Model Context Protocol -- Claude, GPT, Gemini,
a local model through an MCP-capable client -- starts this as a subprocess
and calls its tools. Two sets:

- **Headless tools**, which need no window: find and open data files with
  the program's own loaders, describe them, read curves and pictures out of
  them, fit the Fermi edge, convert to momentum, crop, save (``.nxs`` /
  Igor), and the crystal's Brillouin zone. They run in this process.
- **viewer_* tools**, which drive the program open on screen -- when it was
  started with ``--agent-bridge`` (see :mod:`agent.bridge`): list and select
  rows, add files, run any tool-panel button, take screenshots of its
  windows, and run Python inside it.

Everything stays on the machine: the data are read and written locally,
and only what a tool returns (numbers, text, pictures) goes to the client.
"""
from __future__ import annotations

import base64
import os
import sys

from arpes_viewer.agent import bridge
from arpes_viewer.agent.protocol import Image, Server, Tool
from arpes_viewer.agent.workspace import Workspace

__all__ = ["build_server", "main", "INSTRUCTIONS"]

INSTRUCTIONS = """\
ARPES viewer: angle-resolved photoemission data on this machine.
Headless tools work on files directly: find_files -> open_dataset (gives an id
such as d1) -> describe / get_profile / get_image / fit_fermi_edge ->
convert_cut_to_k / convert_map_to_k / shift_energy / crop -> save_datasets.
Axes are named by index, slot (x, y, k, z) or a word of the label (energy,
slit, deflector, kx). Ranges are [lo, hi] in the axis's units; a single number
takes the nearest plane.
viewer_* tools drive the program on screen when it was started with
`arpes-viewer --agent-bridge`: viewer_status, viewer_rows, viewer_add_files,
viewer_select, viewer_run_tool (any tool-panel button, e.g. "fermi", "kmap",
"bz3d", "figure"), viewer_screenshot, viewer_figure, viewer_render_figure,
viewer_python. With the program on screen, every documented operation is also a
tool of its own, op_<name> (op_fermi_edge, op_kz_align_fermi, op_map_to_k,
op_smooth, op_figure_from, op_panel_set, op_panel_annotate, op_extract_cut,
op_fit_peaks ...): call it directly with its arguments, row names from
viewer_rows / op_rows. viewer_api_help gives an operation's full description
and viewer_api calls any operation by name (the same as L in viewer_python);
use them before anything else, and ask the person before going around them with
viewer_python (say why: name the missing operation). If your app defers tool
schemas, load every arpes-viewer tool in one search, and say what you are doing
before a long step. Keep outputs small: op_rows(compact=True), op_profile(...,
summary=True or path=...), pictures written to files. Publication colormaps:
"blue" with flip=True gives white background and deep blue intensity; diverging
dichroism uses "RdBu_r" with flip=False (or "redwhiteblue" with flip=True) for
red = positive/high, blue = negative/low, and symmetric levels. Check a figure
with viewer_figure / op_figure_describe (numbers) and viewer_render_figure (the
PNG as printed) rather than a screenshot. In viewer_python a modal dialog
raises ModalDialogBlocked instead of waiting: call the tool's function (e.g. a
ContourWindow's slice_figure(values=...)). save_datasets(..., ".nxs") then
viewer_add_files puts a headless result in the on-screen list."""

NANO_INSTRUCTIONS = """\
ARPES viewer live MCP server (nano profile).
Call viewer_api_help("quick") for the compact workflow cheat sheet.
1) Load: op_add_files(paths), op_rows(compact=True), op_describe(name).
2) Fermi + k: op_fermi_edge_search -> op_fermi_edge (raw data) -> op_map_to_k / op_cut_to_k / op_batch_process_cuts.
3) Dichroism / analysis: op_cut_arithmetic, op_extract_cut, op_fit_peaks, op_bz_overlay.
4) Figures: op_slice_series or op_figure_from -> op_figure_add_panel -> op_figure_arrange -> op_figure_style(journal=...) -> op_panel_set -> op_panel_annotate -> viewer_render_figure / op_figure_export.
Colormaps: "blue" + flip=True (white bg); diverging "RdBu_r" + flip=False (or "redwhiteblue" + flip=True, red=pos, symmetric levels).
Use viewer_api(operation, args) for any operation not listed as op_*."""

_RANGES = {"type": "object",
           "description": "Ranges of the other axes to average over: "
                          "{axis: [lo, hi]} or {axis: value} (nearest "
                          "plane); axes not given are averaged whole.",
           "additionalProperties": {}}
_AXIS = {"description": "An axis: index, slot (x, y, k, z) or a word of its "
                        "label (energy, slit, kx...)."}


def _str(description):
    return {"type": "string", "description": description}


def _num(description):
    return {"type": "number", "description": description}


def _int(description):
    return {"type": "integer", "description": description}


def _bool(description):
    return {"type": "boolean", "description": description}


#: Operations not offered as tools of their own: the reference itself
#: (viewer_api_help), and those handing back Python objects rather than
#: something a tool can return.
_NOT_TOOLS = {"help", "data"}

#: ``ARPES_VIEWER_MCP_TOOLS`` controls which tools the server exposes:
#:   - ``""`` / ``"full"`` (default): all headless, viewer_*, and op_* tools.
#:   - ``"compact"``: headless + viewer_* only (no op_*; operations stay
#:     reachable via ``viewer_api``).
#:   - ``"small"`` / ``"live"``: curated ~44-tool profile for small/local
#:     models (7B-14B / Helium class) driving the live viewer.
#:   - ``"nano"``: ultra-lean ~26-tool profile with 1-sentence descriptions
#:     for 3B-4B models with 8k-16k context windows.
TOOLS_ENV = "ARPES_VIEWER_MCP_TOOLS"

#: ``ARPES_VIEWER_MCP_MODE`` controls headless vs live tool sets:
#:   - ``""`` / ``"auto"`` (default): all tools (subject to ``TOOLS_ENV``).
#:   - ``"live"``: only ``viewer_*`` and ``op_*`` tools (no duplicate headless tools).
#:   - ``"headless"``: only headless file/workspace tools (no ``viewer_*`` / ``op_*``).
MODE_ENV = "ARPES_VIEWER_MCP_MODE"

#: Curated tool list for small models driving the live viewer (``small``/``live``).
SMALL_PROFILE_TOOLS = frozenset({
    "viewer_status", "viewer_api_help", "viewer_api", "viewer_render_figure",
    "viewer_screenshot", "viewer_close_window", "viewer_python",
    "op_add_files", "op_rows", "op_describe", "op_metadata", "op_rename",
    "op_remove", "op_save", "op_picture", "op_profile",
    "op_fermi_edge_search", "op_fermi_edge", "op_shift_energy",
    "op_batch_process_cuts",
    "op_normalise", "op_crop", "op_smooth", "op_derivative", "op_curvature",
    "op_minimum_gradient", "op_cut_arithmetic", "op_extract_cut",
    "op_fit_peaks", "op_cut_to_k", "op_map_to_k",
    "op_bz_overlay", "op_bz3d_picture",
    "op_slice_series", "op_figure_from", "op_figure_add_panel",
    "op_figure_style", "op_panel_set", "op_panel_annotate",
    "op_figure_arrange", "op_figure_describe", "op_figure_render",
    "op_figure_export", "op_session_script",
})

#: Ultra-lean ~26-tool list for 3B-4B / 8k-16k models (``nano``).
NANO_PROFILE_TOOLS = frozenset({
    "viewer_status", "viewer_api_help", "viewer_api",
    "viewer_render_figure", "viewer_close_window",
    "op_add_files", "op_rows", "op_describe",
    "op_fermi_edge_search", "op_fermi_edge", "op_batch_process_cuts",
    "op_cut_to_k", "op_map_to_k", "op_cut_arithmetic",
    "op_extract_cut", "op_fit_peaks", "op_bz_overlay",
    "op_slice_series", "op_figure_from", "op_figure_add_panel",
    "op_figure_style", "op_panel_set", "op_panel_annotate",
    "op_figure_arrange", "op_figure_describe", "op_figure_export",
})


def _json_type(parameter) -> dict:
    """The JSON-Schema of one parameter, from its annotation or default."""
    import inspect
    annotation = parameter.annotation
    default = parameter.default
    names = {"str": "string", "int": "integer", "float": "number",
             "bool": "boolean", "dict": "object", "list": "array",
             "tuple": "array"}
    if isinstance(annotation, str):
        kind = names.get(annotation.split("[")[0].strip())
    elif annotation is not inspect.Parameter.empty:
        kind = names.get(getattr(annotation, "__name__", ""))
    else:
        kind = None
    if kind is None and default is not inspect.Parameter.empty and default is not None:
        kind = names.get(type(default).__name__)
    schema = {"type": kind} if kind else {}
    if kind == "array":
        schema["items"] = {}
    if default is not inspect.Parameter.empty and default is not None \
            and not isinstance(default, (list, tuple, dict)):
        schema["default"] = default
    return schema


_ARRAY = {"type": "array", "items": {}}
_NUM_PAIR = {"type": "array", "items": {"type": "number"}}
_INT_PAIR = {"type": "array", "items": {"type": "integer"}}
_AXIS_REF = {"anyOf": [{"type": "integer"}, {"type": "string"}]}
_PANEL_INDEX = {"anyOf": [{"type": "integer"}, {"type": "string"},
                          {"type": "array", "items": {"type": "integer"}}],
                "description": "Panel index (0-based int), list of indices "
                               "(e.g. [0, 1, 3, 4]), or 'all'."}
#: The parameters whose annotation says nothing (a default of None): what
#: they take, so that every argument of every tool has a type -- some
#: clients, and the smaller models behind them, refuse or misuse a
#: property without one.
_UNTYPED = {
    "x": _AXIS_REF, "y": _AXIS_REF, "along": _AXIS_REF, "axis": _AXIS_REF,
    "index": _PANEL_INDEX,
    "panel_title": {"anyOf": [{"type": "string"}, {"type": "array", "items": {"type": "string"}}],
                    "description": "Panel title (string, or list of strings matching index)."},
    "ranges": {"type": "object"}, "info": {"type": "object"},
    "energy_window": _NUM_PAIR,
    "normalise_axes": {"anyOf": [{"type": "integer"}, _ARRAY]},
    "centres": {"anyOf": [{"type": "number"}, _NUM_PAIR]},
    "fit_range": _NUM_PAIR,
    "points": _ARRAY,
    "span": _INT_PAIR,
    "lines": {"type": "array", "items": {"type": "object"}},
    "texts": {"type": "array", "items": {"type": "object"}},
    "arrows": {"type": "array", "items": {"type": "object"}},
    "overlays": {"type": "array", "items": {"type": "object"}},
    ("batch_process_cuts", "names"): {"type": "array", "items": {"type": "string"}},
    ("batch_process_cuts", "temperature"): {"anyOf": [{"type": "number"}, {"type": "object"}]},
    ("cut_arithmetic", "ranges"): _ARRAY,
}

#: Explicit typed properties for operations that accept ``**kwargs``, so small
#: models can pass common fields directly without guessing hidden names.
_KW_PROPERTIES = {
    "figure_style": {
        "journal": _str("Journal preset ('nature_1col', 'nature_2col', 'prb_1col', 'prb_2col', 'science_1col', 'elsevier_1col', 'elsevier_2col', 'slide')."),
        "width_mm": _num("Page width in mm (e.g. 89 single-col, 170-183 double-col)."),
        "height_mm": _num("Page height in mm (0 = automatic from panel aspect)."),
        "font_pt": _num("Base font size in pt (e.g. 7 or 8)."),
        "dpi": _int("Export resolution in DPI (e.g. 300 or 600)."),
        "gap_x_mm": _num("Horizontal gap between panels in mm."),
        "gap_y_mm": _num("Vertical gap between panels in mm."),
        "edge_labels_only": _bool("Show axis labels on outer edges only."),
        "inner_tick_numbers": _bool("Show tick numbers on inner panels too."),
        "shared_levels": _bool("Share one colour scale across all panels."),
        "shared_ranges": _bool("Share x/y axis limits across all panels."),
        "equal_aspect": _bool("Lock 1:1 data aspect ratio (True for kx-ky maps)."),
        "panel_label_position": _str("Panel letter corner ('top left', 'top right', ...)."),
        "panel_label_inside": _bool("Draw panel letter inside the axes frame."),
    },
    "panel_set": {
        "colormap": _str("Colour map name (e.g. 'blue' with flip=True for white background; "
                         "'RdBu_r' with flip=False or 'redwhiteblue' with flip=True for red=positive)."),
        "flip": _bool("Reverse the colour map."),
        "levels": {"type": "array", "items": {"type": "number"},
                   "description": "[lo, hi] colour scale limits."},
        "gamma": _num("Gamma exponent of the colour scale (1.0 = linear)."),
        "smooth": _bool("Smooth image interpolation (default True)."),
        "label": _str("Panel letter label (e.g. '(a)')."),
        "x_label": _str("X-axis label (supports _ and ^ markup, e.g. 'k_x (Å^-1)')."),
        "y_label": _str("Y-axis label (e.g. 'E − E_F (eV)')."),
        "x_range": {"type": "array", "items": {"type": "number"},
                    "description": "[x_min, x_max] axis limits."},
        "y_range": {"type": "array", "items": {"type": "number"},
                    "description": "[y_min, y_max] axis limits."},
        "invert_x": _bool("Invert x-axis direction."),
        "invert_y": _bool("Invert y-axis direction."),
        "colorbar": _bool("Show a colour bar on this panel."),
        "colorbar_position": _str("Where to draw the colour bar: 'right' or 'below'."),
        "colorbar_ends": _str("Colour bar end labels: 'values', 'high-low', or 'none'."),
        "colorbar_label": _str("Text label beside the colour bar."),
        "colorbar_length": _num("Colour bar length fraction (0..1)."),
        "span": {"type": "array", "items": {"type": "integer"},
                 "description": "[rows, cols] grid cells spanned at next figure_arrange."},
        "font_pt": _num("Override font size in pt for this panel (0 = figure default)."),
        "x_labels": _bool("Show x-axis ticks/label on a free-layout page."),
        "y_labels": _bool("Show y-axis ticks/label on a free-layout page."),
    },
}

#: Varargs operations where the row-name list is required.
_VARARGS_REQUIRED = {"select", "remove"}


def _parameter_notes(doc: str, name: str) -> str:
    """The sentence of an operation's description that names ``name``
    (in double back-quotes), as the parameter's own description."""
    import re
    text = " ".join(doc.split())
    for sentence in re.split(r"(?<=[.;:])\s+", text):
        if f"``{name}``" in sentence:
            return sentence.replace("``", "")[:300]
    return ""


def operation_tools() -> list:
    """One tool per documented operation of the program on screen
    (``L.<name>``, :mod:`ui.common.live`), named ``op_<name>``, its
    arguments and description read from the operation itself -- so they
    cannot fall behind it. Calling one is ``viewer_api`` with that
    operation, in one step: what a smaller model gets right where a
    look-up in ``viewer_api_help`` followed by ``viewer_api`` it does not."""
    import inspect
    from arpes_viewer.ui.common.live import operations

    out = []
    for group, name, method in operations():
        if name in _NOT_TOOLS:
            continue
        doc = inspect.getdoc(method) or ""
        signature = inspect.signature(method)
        properties, required = {}, []
        for parameter in list(signature.parameters.values())[1:]:
            if parameter.kind == parameter.VAR_POSITIONAL:
                note = (_parameter_notes(doc, parameter.name)
                        or "List of row names from the program's list (op_rows / viewer_rows).")
                properties[parameter.name] = {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": note,
                }
                if name in _VARARGS_REQUIRED:
                    required.append(parameter.name)
                continue
            if parameter.kind == parameter.VAR_KEYWORD:
                extra_props = _KW_PROPERTIES.get(name, {})
                for k, v in extra_props.items():
                    if k not in properties:
                        properties[k] = dict(v)
                properties[parameter.name] = {
                    "type": "object",
                    "description": (_parameter_notes(doc, parameter.name)
                                    or f"Additional keyword options for {name}."),
                }
                continue
            schema = _json_type(parameter)
            if "type" not in schema:
                schema.update(_UNTYPED.get((name, parameter.name))
                              or _UNTYPED.get(parameter.name) or _ARRAY)
            note = _parameter_notes(doc, parameter.name)
            if parameter.name == "name" and not note:
                note = "A row of the program's list, by its name (viewer_rows)."
            if note and "description" not in schema:
                schema["description"] = note
            properties[parameter.name] = schema
            if parameter.default is inspect.Parameter.empty:
                required.append(parameter.name)
        description = (f"[{group}] {' '.join(doc.split())}"[:1200]
                       + " (Needs the program open with --agent-bridge.)")

        def call(_operation=name, **args):
            return bridge.request("api", operation=_operation, args=args,
                                  timeout=600)

        out.append(Tool(f"op_{name}", description, call, properties,
                        tuple(required)))
    return out


def _first_sentence(text: str, limit: int = 180) -> str:
    """Shorten a description to a single sentence of at most ``limit`` chars."""
    import re
    clean = " ".join(str(text or "").split())
    clean = clean.replace(" (Needs the program open with --agent-bridge.)", "")
    parts = re.split(r"(?<=[.!?])\s+", clean, maxsplit=1)
    first = parts[0] if parts else clean
    if len(first) <= limit:
        return first
    return first[: max(1, limit - 3)].rstrip(" ,;:") + "..."


def _condense_tool(tool: Tool) -> Tool:
    """Compact copy of a Tool for the ``nano`` profile (tiny context budget)."""
    props = {}
    for k, schema in (tool.properties or {}).items():
        copied = dict(schema)
        if "description" in copied:
            copied["description"] = _first_sentence(copied["description"], 120)
        props[k] = copied
    return Tool(tool.name, _first_sentence(tool.description, 180),
                tool.function, props, tool.required, read_only=tool.read_only)


def build_server(workspace: Workspace = None, *, tools_profile: str = None,
                 mode: str = None) -> Server:
    """The server with tools on ``workspace`` (a new one by default).
    ``tools_profile`` overrides ``ARPES_VIEWER_MCP_TOOLS`` (``full``,
    ``compact``, ``small``/``live``, ``nano``); ``mode`` overrides
    ``ARPES_VIEWER_MCP_MODE`` (``auto``, ``live``, ``headless``)."""
    from arpes_viewer.version import VERSION

    ws = workspace or Workspace()

    def get_image(id, x, y, ranges=None, colormap="gray", flip=False,
                  width=700, height=520, levels=None, gamma=1.0,
                  save_png=None, save_csv=None):
        png, summary = ws.image(id, x, y, ranges, colormap, flip, width, height,
                                levels, gamma, save_png, save_csv)
        return [summary, Image(png, f"{summary['y']} against {summary['x']}")]

    def viewer_screenshot(window="", save_png=""):
        shot = bridge.request("screenshot", window=window, path=save_png)
        png = base64.b64decode(shot.pop("png"))
        return [shot, Image(png, f"Window: {shot['title']}")]

    def viewer_render_figure(path, window="", dpi=0):
        result = bridge.request("render_figure", path=path, window=window,
                                dpi=int(dpi))
        png = base64.b64decode(result.pop("png_data"))
        return [result, Image(png, f"Figure: {result['title']}")]

    tools = [
        # -- files and datasets ------------------------------------------------
        Tool("list_loaders", "The beamline readers this program has, with the "
             "file patterns each reads.", ws.loaders, read_only=True),
        Tool("find_files", "Data files in a folder that a reader recognises, "
             "with the datasets each holds (entry, kind).",
             lambda folder, pattern="*", recursive=False, limit=300:
             ws.find_files(folder, pattern, recursive, limit),
             {"folder": _str("Folder to look in."),
              "pattern": _str("Glob, e.g. '*.nxs' (default '*')."),
              "recursive": {"type": "boolean"}, "limit": _int("At most this many.")},
             ("folder",), read_only=True),
        Tool("open_dataset", "Read one dataset (a cut, map, kz map, k-map, "
             "spatial scan, curve) with the program's loaders; returns its id "
             "and a description of its axes.",
             lambda path, entry=None, loader=None, name=None:
             ws.open(path, entry, loader, name),
             {"path": _str("File (or scan folder)."),
              "entry": _str("Which dataset of a file holding several."),
              "loader": _str("A reader's name (list_loaders), if detection "
                             "guesses wrong."),
              "name": _str("Name to give it.")}, ("path",)),
        Tool("list_datasets", "The datasets open in this session.",
             ws.listing, read_only=True),
        Tool("describe", "Kind, axes (label, range, points, step) and key "
             "metadata of a dataset.", lambda id: ws.describe(id),
             {"id": _str("Dataset id, e.g. d1.")}, ("id",), read_only=True),
        Tool("metadata", "The dataset's metadata (photon energy, temperature, "
             "analyser settings, motors...), filtered by words.",
             lambda id, contains="", limit=200: ws.metadata(id, contains, limit),
             {"id": _str("Dataset id."), "contains": _str("Words to filter by."),
              "limit": _int("At most this many fields.")}, ("id",), read_only=True),
        Tool("close_dataset", "Forget a dataset of this session.",
             lambda id: ws.close(id), {"id": _str("Dataset id.")}, ("id",)),
        # -- reading values ----------------------------------------------------
        Tool("get_profile", "A curve -- an EDC or an MDC -- along one axis, "
             "averaged over ranges of the others; numbers back as text, "
             "optionally saved as CSV.",
             lambda id, along, ranges=None, max_points=400, save_csv=None:
             ws.profile(id, along, ranges, max_points, save_csv),
             {"id": _str("Dataset id."), "along": _AXIS, "ranges": _RANGES,
              "max_points": _int("Thin the returned numbers to about this many "
                                 "(the CSV keeps all)."),
              "save_csv": _str("Write the full curve here.")},
             ("id", "along")),
        Tool("get_image", "A 2-D picture of the data -- a cut, a constant-"
             "energy map, a dispersion through a map -- as PNG, the other "
             "axes averaged over ranges. Optionally saved as PNG / CSV.",
             get_image,
             {"id": _str("Dataset id."), "x": _AXIS, "y": _AXIS, "ranges": _RANGES,
              "colormap": _str("A colour map name (gray, viridis, inferno, "
                               "blue...)."),
              "flip": {"type": "boolean"}, "width": _int("Pixels."),
              "height": _int("Pixels."),
              "levels": {"type": "array", "items": {"type": "number"},
                         "description": "[min, max] of the colour scale "
                                        "(default: 1st-99.5th percentile)."},
              "gamma": _num("Gamma of the colour scale."),
              "save_png": _str("Write the picture here."),
              "save_csv": _str("Write the 2-D numbers here (first row: y, "
                               "first column: x).")},
             ("id", "x", "y")),
        # -- analysis ------------------------------------------------------------
        Tool("fit_fermi_edge", "Fit the Fermi edge (Fermi-Dirac x linear DOS, "
             "Gaussian resolution) of the EDC averaged over ranges of the "
             "other axes: E_F, resolution, their errors.",
             lambda id, energy_window=None, temperature=30.0, ranges=None,
             fit_temperature=False: ws.fermi_edge(id, energy_window, temperature,
                                                  ranges, fit_temperature),
             {"id": _str("Dataset id."),
              "energy_window": {"type": "array", "items": {"type": "number"},
                                "description": "[lo, hi] of the fit, on the "
                                               "energy axis."},
              "temperature": _num("Sample temperature (K), held fixed unless "
                                  "fit_temperature."),
              "ranges": _RANGES, "fit_temperature": {"type": "boolean"}},
             ("id",), read_only=True),
        Tool("shift_energy", "A copy of the dataset on E - E_F, E_F given on "
             "its own energy axis (e.g. from fit_fermi_edge).",
             lambda id, ef, name=None: ws.shift_energy(id, ef, name),
             {"id": _str("Dataset id."), "ef": _num("E_F on the energy axis (eV)."),
              "name": _str("Name of the copy.")}, ("id", "ef")),
        Tool("crop", "A copy cut to ranges of its axes.",
             lambda id, ranges, name=None: ws.crop(id, ranges, name),
             {"id": _str("Dataset id."), "ranges": _RANGES, "name": _str("Name.")},
             ("id", "ranges")),
        Tool("convert_cut_to_k", "Convert a cut from angle to momentum, as the "
             "k conversion (cut) tool: Γ's slit angle, the cut's deflector "
             "angle (and Γ's, if Γ is off the cut). The energy axis must be "
             "kinetic (or the cut shifted to E - E_F by this program); "
             "output_fermi_level_eV puts the result on E - E_F.",
             lambda id, gamma_slit_deg=0.0, deflector_deg=0.0,
             gamma_deflector_deg=None, azimuth_deg=0.0, energy_offset_eV=0.0,
             output_fermi_level_eV=None, n_k=None, name=None:
             ws.convert_cut(id, gamma_slit_deg, deflector_deg, gamma_deflector_deg,
                            azimuth_deg, energy_offset_eV, output_fermi_level_eV,
                            n_k, name=name),
             {"id": _str("Dataset id (a cut)."),
              "gamma_slit_deg": _num("Slit angle of Γ."),
              "deflector_deg": _num("Deflector angle the cut was taken at."),
              "gamma_deflector_deg": _num("Deflector angle of Γ (default: the "
                                          "cut's, Γ on the cut)."),
              "azimuth_deg": _num("Sample rotation."),
              "energy_offset_eV": _num("Added to the energy axis first -- only "
                                       "for an axis that is not kinetic. Not "
                                       "E_F."),
              "output_fermi_level_eV": _num("E_F on the cut's energy axis: the "
                                            "result is on E - E_F."),
              "n_k": _int("Points in k."), "name": _str("Name.")}, ("id",)),
        Tool("convert_map_to_k", "Convert an angle map (deflector, slit, "
             "energy) to a k-map (kx, ky, E), as the k conversion (map) tool.",
             lambda id, gamma_deflector_deg=0.0, gamma_slit_deg=0.0,
             azimuth_deg=0.0, energy_offset_eV=0.0, output_fermi_level_eV=None,
             n_kx=None, n_ky=None, name=None:
             ws.convert_map(id, gamma_deflector_deg, gamma_slit_deg, azimuth_deg,
                            energy_offset_eV, output_fermi_level_eV, n_kx, n_ky,
                            name=name),
             {"id": _str("Dataset id (an angle map)."),
              "gamma_deflector_deg": _num("Deflector angle of Γ."),
              "gamma_slit_deg": _num("Slit angle of Γ."),
              "azimuth_deg": _num("Sample rotation."),
              "energy_offset_eV": _num("Only for an axis that is not kinetic. "
                                       "Not E_F."),
              "output_fermi_level_eV": _num("E_F on the map's energy axis: the "
                                            "k-map is on E - E_F."),
              "n_kx": _int("Points in kx."), "n_ky": _int("Points in ky."),
              "name": _str("Name.")}, ("id",)),
        Tool("save_datasets", "Save datasets: .nxs (this program's own -- the "
             "viewer opens it, several per file), .itx (Igor text) or .ibw "
             "(one Igor wave).",
             lambda ids, path, format=None: ws.save(ids, path, format),
             {"ids": {"type": "array", "items": {"type": "string"},
                      "description": "Dataset ids."},
              "path": _str("File to write."),
              "format": _str("nxs, itx or ibw (default: from the extension).")},
             ("ids", "path")),
        # -- the crystal --------------------------------------------------------
        Tool("brillouin_zone", "The Brillouin zone's high-symmetry points "
             "(Cartesian, Å⁻¹) and reciprocal vectors for a space group and "
             "cell; parameters the space group fixes are set by it.",
             lambda space_group, a, b=None, c=None, alpha=90.0, beta=90.0,
             gamma=None: ws.brillouin_zone(space_group, a, b, c, alpha, beta, gamma),
             {"space_group": _int("1-230."), "a": _num("Å"), "b": _num("Å"),
              "c": _num("Å"), "alpha": _num("°"), "beta": _num("°"),
              "gamma": _num("°")}, ("space_group", "a"), read_only=True),
        Tool("read_cif", "A CIF file's cell, space group and atom sites.",
             lambda path: ws.read_cif(path), {"path": _str("CIF file.")},
             ("path",), read_only=True),
        # -- the program on screen ----------------------------------------------
        Tool("viewer_status", "Whether the program is open with the agent "
             "bridge; its version, rows and open windows.",
             lambda: bridge.request("status"), read_only=True),
        Tool("viewer_rows", "The rows of the program's data list (name, kind, "
             "path, selected).", lambda: bridge.request("rows"), read_only=True),
        Tool("viewer_add_files", "Add files to the program's list (as Quick "
             "add: reader detected).",
             lambda paths: bridge.request("add_files", paths=list(paths)),
             {"paths": {"type": "array", "items": {"type": "string"}}},
             ("paths",)),
        Tool("viewer_select", "Select rows of the list by name (part of it, "
             "or exact) or number.",
             lambda names=(), rows=(), exact=False:
             bridge.request("select", names=list(names), rows=list(rows),
                            exact=bool(exact)),
             {"names": {"type": "array", "items": {"type": "string"}},
              "rows": {"type": "array", "items": {"type": "integer"}},
              "exact": {"type": "boolean"}}),
        Tool("viewer_run_tool", "Press a tool-panel button (or list button / "
             "right-click entry) for the selected rows, e.g. open, fermi, kcut, "
             "kmap, bz, bz3d, figure, slices3d, notch3d, combine, lattice, "
             "tbfit, bands. The window opens on screen; look with "
             "viewer_screenshot.",
             lambda action: bridge.request("run_tool", action=action),
             {"action": _str("The action's name.")}, ("action",)),
        Tool("viewer_windows", "The program's open windows.",
             lambda: bridge.request("windows"), read_only=True),
        Tool("viewer_screenshot", "A picture of one of the program's windows "
             "(the main window by default; else by part of its title).",
             viewer_screenshot,
             {"window": _str("Part of the window's title."),
              "save_png": _str("Also save it here.")}),
        Tool("viewer_api_help", "The program's documented operations "
             "(L.<name>): all of them one line each, one group, or one in "
             "full. Read this before driving the program: it replaces "
             "reading the source.",
             lambda topic="": bridge.request("api_help", topic=topic),
             {"topic": _str("An operation's or group's name (empty: all).")},
             read_only=True),
        Tool("viewer_api", "Call one documented operation of the running "
             "program on the rows of its list, e.g. operation='fermi_edge', "
             "args={'name': 'cut1', 'energy_window': [-0.15, 0.1]}. Every "
             "operation that makes data adds a new row and returns its name.",
             lambda operation, args=None: bridge.request(
                 "api", operation=operation, args=dict(args or {}), timeout=600),
             {"operation": _str("The operation's name (viewer_api_help)."),
              "args": {"type": "object",
                       "description": "Its arguments by name."}},
             ("operation",)),
        Tool("viewer_figure", "A figure window in numbers, without a "
             "picture: page size, each panel's frame (mm), title, axis names, "
             "colour scale and text sizes. Check a layout with this.",
             lambda window="": bridge.request("figure", window=window),
             {"window": _str("Part of the figure window's title (default: "
                             "the last one opened).")}, read_only=True),
        Tool("viewer_render_figure", "Write a figure window as a PNG, as it "
             "will be printed (not a screenshot), and return it with its "
             "numbers (viewer_figure).",
             viewer_render_figure,
             {"path": _str("PNG file to write (a new name each time)."),
              "window": _str("Part of the figure window's title."),
              "dpi": _int("Resolution; 0 = the figure's own.")}, ("path",)),
        Tool("viewer_close_window", "Close one of the program's windows (by "
             "part of its title).",
             lambda window: bridge.request("close_window", window=window),
             {"window": _str("Part of the window's title.")}, ("window",)),
        Tool("viewer_python", "Run Python inside the running program (globals: "
             "A = arpes_viewer.app, L = the documented operations, QtCore, "
             "QtWidgets, np, os, re, inspect, json); what it prints comes "
             "back. For anything the operations (viewer_api) do not cover; "
             "never to edit the program's internal tables -- ask the person "
             "first and name the missing operation.",
             lambda code: bridge.request("python", code=code),
             {"code": _str("Python source.")}, ("code",)),
    ]
    profile = (os.environ.get(TOOLS_ENV, "") if tools_profile is None
               else tools_profile).strip().casefold()
    eff_mode = (os.environ.get(MODE_ENV, "") if mode is None
                else mode).strip().casefold()
    if eff_mode == "headless":
        tools = [t for t in tools if not t.name.startswith("viewer_")]
        return Server("arpes-viewer", VERSION, tools, INSTRUCTIONS)
    if profile != "compact":
        tools += operation_tools()
    if eff_mode == "live":
        tools = [t for t in tools
                 if t.name.startswith("viewer_") or t.name.startswith("op_")]
    instructions = INSTRUCTIONS
    if profile in ("small", "live"):
        tools = [t for t in tools if t.name in SMALL_PROFILE_TOOLS]
    elif profile == "nano":
        tools = [_condense_tool(t) for t in tools if t.name in NANO_PROFILE_TOOLS]
        instructions = NANO_INSTRUCTIONS
    return Server("arpes-viewer", VERSION, tools, instructions)


def main(argv=None) -> int:
    """Serve on stdin/stdout until the client goes.

    Optional flags:
      --tools full|compact|small|nano   (or ARPES_VIEWER_MCP_TOOLS)
      --mode  auto|live|headless        (or ARPES_VIEWER_MCP_MODE)
    """
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        print("Options:\n"
              "  --tools full|compact|small|nano  Tool profile (default: full)\n"
              "  --mode  auto|live|headless       Server mode (default: auto)")
        return 0
    tools_profile = None
    mode = None
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--tools" and i + 1 < len(argv):
            tools_profile = argv[i + 1]
            i += 2
        elif arg.startswith("--tools="):
            tools_profile = arg.split("=", 1)[1]
            i += 1
        elif arg == "--mode" and i + 1 < len(argv):
            mode = argv[i + 1]
            i += 2
        elif arg.startswith("--mode="):
            mode = arg.split("=", 1)[1]
            i += 1
        else:
            i += 1
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    # stdout carries the protocol: anything printed by a loader goes to stderr
    real_stdout = sys.stdout
    sys.stdout = sys.stderr
    try:
        build_server(tools_profile=tools_profile, mode=mode).serve(
            sys.stdin, real_stdout)
    except KeyboardInterrupt:
        pass
    finally:
        sys.stdout = real_stdout
    return 0


if __name__ == "__main__":
    sys.exit(main())
