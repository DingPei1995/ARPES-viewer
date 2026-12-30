"""The documented operations ``L`` on a running program (route 3), the
command folder that runs them, and the generated reference they are read
from."""
import json
import os

import numpy as np
import pytest

pytest.importorskip("PyQt5")

SLIT = np.linspace(-10, 10, 41)
DEFL = np.linspace(-6, 6, 13)
EKIN = np.linspace(16.0, 16.6, 61)
EF = 16.45


def _edge(energy, ef=EF, kt=0.01):
    return 1.0 / (np.exp((energy - ef) / kt) + 1.0) + 0.02


_QT_APP = None


@pytest.fixture
def program(tmp_path, monkeypatch):
    """The program's main window, its list holding a cut, an angle map and a
    photon-energy scan."""
    from PyQt5.QtWidgets import QApplication
    global _QT_APP
    _QT_APP = QApplication.instance() or QApplication([])
    monkeypatch.setenv("ARPES_VIEWER_CONFIG_DIR", str(tmp_path / "config"))
    import arpes_viewer.app as av
    from arpes_viewer.ui.launcher import main_window as main_window_ui
    from arpes_viewer.ui.viewers.widgets import MemoryData
    from arpes_viewer.tools.runtime import remembered
    monkeypatch.setattr(av, "loaded_items", {})
    monkeypatch.setattr(remembered, "recall", lambda *a, **k: None)
    win = av._MainWindow()
    ui = main_window_ui.Ui_MainWindow()
    ui.setupUi(win)
    monkeypatch.setattr(av, "win", win)
    monkeypatch.setattr(av, "ui", ui)
    monkeypatch.setattr(av, "autosave", lambda data, name: None)
    av.SetConnect()
    cut = np.tile(_edge(EKIN), (SLIT.size, 1)) * 100
    av.add_memory_dataset(MemoryData(
        "cut", (SLIT, EKIN), cut,
        {"x": "Angle, slit (deg)", "y": "Kinetic energy (eV)"},
        source_label="cut1"), "cut1")
    cube = np.tile(cut, (DEFL.size, 1, 1))
    av.add_memory_dataset(MemoryData(
        "map", (DEFL, SLIT, EKIN), cube,
        {"x": "Angle, deflector (deg)", "k": "Angle, slit (deg)",
         "z": "Kinetic energy (eV)"}, source_label="map1"), "map1")
    hv = np.linspace(40, 120, 21)
    energy = np.linspace(-0.5, 0.1, 13)
    rng = np.random.default_rng(1)
    av.add_memory_dataset(MemoryData(
        "kz_map", (hv, np.linspace(-12, 12, 25), energy),
        rng.random((hv.size, 25, energy.size)) + 1,
        {"x": "Photon energy (eV)", "k": "Angle (deg)", "z": "E - E_F (eV)"},
        source_label="hv1"), "hv1")
    yield av
    for window in list(QApplication.topLevelWidgets()):
        if window is not win and window.isVisible():
            window.close()
    win.deleteLater()


def test_the_operations_work_on_named_rows(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    names = {r["name"] for r in L.rows()}
    assert names == {"cut1", "map1", "hv1"}
    with pytest.raises(KeyError, match="no row"):
        L.describe("nothing")
    assert L.describe("cut1")["axes"][1]["points"] == EKIN.size

    fit = L.fermi_edge("cut1", energy_window=(16.3, 16.6), temperature=30)
    ef = fit["values"]["ef"]
    assert ef == pytest.approx(EF, abs=0.01)
    shifted = L.shift_energy("cut1", ef=ef)
    assert shifted in {r["name"] for r in L.rows()}
    assert "E - E_F" in L.describe(shifted)["axes"][1]["label"]
    k = L.cut_to_k(shifted, gamma_slit_deg=0.0)
    assert "k" in L.describe(k)["axes"][0]["label"].lower()

    data_shape = (SLIT.size, EKIN.size)
    cropped = L.crop(shifted, [(-5, 5), (None, None)])
    assert L.describe(cropped)["axes"][0]["max"] <= 5.0 + 1e-9
    history = L.metadata(cropped, "proc.step")
    assert any("truncate" in str(v) for v in history.values())
    normalised = L.normalise(shifted, axes=1)
    sums = np.nansum(L.data(normalised).values, axis=1)
    assert L.data(normalised).values.shape == data_shape
    assert np.allclose(sums, sums[0])                  # every line alike
    flat = L.background(shifted, method="percentile", axis=1)
    assert flat in {r["name"] for r in L.rows()}
    smoothed = L.smooth(shifted, [0.5, 0.01])
    second = L.derivative(shifted, axis=1, order=2)
    curved = L.curvature(shifted, mode="y", a0=1.0)
    valleys = L.minimum_gradient(shifted, floor=0.1)
    assert valleys.endswith("[grad]")
    assert L.data(valleys).values.shape == data_shape
    assert any("gradient" in str(v) and "form=ratio" in str(v)
               for v in L.metadata(valleys, "proc.step").values())
    of_a_map = L.minimum_gradient("map1", form="modulus")
    assert L.data(of_a_map).values.shape == (DEFL.size, SLIT.size, EKIN.size)
    binned = L.bin(shifted, [2, 1])
    assert L.describe(binned)["axes"][0]["points"] == SLIT.size // 2
    for row in (smoothed, second, curved):
        assert row in {r["name"] for r in L.rows()}

    kmap = L.map_to_k("map1")
    assert L.describe(kmap)["kind"] == "k_map"
    picture = L.picture("cut1", 0, 1, path=str(tmp_path / "cut.png"))
    assert os.path.exists(str(tmp_path / "cut.png")) and picture["shape"]

    # a computation of one's own, listed with its history
    data = L.data("cut1")
    assert data.values.shape == (SLIT.size, EKIN.size)
    mine = L.add("cut1 squared", "cut", data.axes, data.values ** 2,
                 labels=data.labels, made_from="cut1", step="square")
    assert mine in {r["name"] for r in L.rows()}

    saved = L.save([shifted, k], str(tmp_path / "out.nxs"))
    assert os.path.exists(str(tmp_path / "out.nxs")) and saved
    with pytest.raises(FileExistsError):
        L.save([shifted], str(tmp_path / "out.nxs"))

    assert L.rename(mine, "mine") == "mine"
    assert L.remove("mine") == ["mine"]


def test_swap_axes_as_an_operation_and_from_the_datasets_box(program):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    swapped = L.swap_axes("cut1", 0, 1)
    described = L.describe(swapped)["axes"]
    assert "Kinetic energy" in described[0]["label"]
    assert "slit" in described[1]["label"]
    np.testing.assert_allclose(L.data(swapped).values, L.data("cut1").values.T)
    # a map: the deflector and the energy exchanged
    of_map = L.swap_axes("map1", 0, 2)
    assert L.data(of_map).values.shape == (EKIN.size, SLIT.size, DEFL.size)
    assert "Kinetic energy" in L.describe(of_map)["axes"][0]["label"]
    with pytest.raises(ValueError):
        L.swap_axes("cut1", 1, 1)
    # the Datasets box's button, on one selected cut
    L.select("cut1")
    before = {r["name"] for r in L.rows()}
    dialog = program.run_list_action("swapaxes")
    result = dialog.apply(0, 1)
    added = {r["name"] for r in L.rows()} - before
    assert len(added) == 1 and "swap" in next(iter(added))
    np.testing.assert_allclose(np.asarray(result.scan.value),
                               L.data("cut1").values.T)


def test_the_crystal_and_figure_operations(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    kmap = L.map_to_k("map1")
    drawn = L.bz_overlay(kmap, space_group=221, a=3.0)
    assert "zone" in drawn["drawn"]
    stored = program.loaded_items[L._key(kmap)]
    assert json.loads(L._scan(kmap).info["bz.overlay"])["layers"]

    figure = L.slice_series(kmap, values=[16.45, 16.3], half_width=0.02,
                            cols=2, title="slices test")
    assert [p["title"] for p in figure["panels"]][:1] == ["16.45 eV"]
    assert "slices test" in L.figures()
    L.figure_style("slices test", font_pt=8.0, inner_tick_numbers=True)
    L.panel_set("slices test", 0, colormap="bluehot", gamma=0.6)
    described = L.figure_describe("slices test")
    assert described["panels"][0]["colormap"] == "bluehot"
    rendered = L.figure_render("slices test", str(tmp_path / "fig.png"), dpi=100)
    assert os.path.exists(rendered["png"])
    with pytest.raises(FileExistsError):
        L.figure_render("slices test", str(tmp_path / "fig.png"))

    picture = L.bz3d_picture(str(tmp_path / "bz.png"), space_group=221, a=3.0,
                             planes=[(0, 0, 1, 0.0)], paths=["G-X-M-G"],
                             frame="sample", surface_hkl=(0, 0, 1),
                             panel_mm=30, size=(600, 600))
    assert os.path.exists(picture["path"])
    assert picture["axes"] == ["k_x", "k_y", "k_z"]
    assert picture["label_px"] == pytest.approx(8 * 25.4 / 72 * 600 / 30)
    filled = L.panel_picture("slices test", 1, str(tmp_path / "bz.png"),
                             span=(1, 1))
    assert filled["panels"][1]["kind"] == "picture"
    L.figure_arrange("slices test", 1, 2)
    files = L.figure_export("slices test", str(tmp_path / "fig.pdf"))
    assert files and os.path.exists(files[0])
    zone = L.brillouin_zone(221, 3.0)
    assert zone
    plane = L.slice_series(kmap, values=[16.45], cols=1)
    sym = L.symmetrise(kmap, fold=4, centre=(0.0, 0.0))
    assert sym["row"] in {r["name"] for r in L.rows()} and sym["residual"] >= 0


def test_the_kz_operations(program):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    result = L.kz_to_k("hv1", space_group=221, a=3.0, gamma_hv=80.0)
    assert result["row"] in {r["name"] for r in L.rows()}
    assert result["gamma_zone_order"] >= 1
    kz = np.sqrt(0.262466 * (80.0 - 4.5 + result["inner_potential_eV"]))
    assert kz == pytest.approx(result["gamma_zone_order"]
                               * result["surface_period_invA"], rel=1e-4)
    with pytest.raises(ValueError, match="hv_calibration|kz_align_fermi"):
        L.kz_to_k("hv1", space_group=221, a=3.0, inner_potential=12.0,
                  calibrate_hv=True)


def test_tool_windows_open_by_action(program):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    actions = {t["action"] for t in L.tools()}
    assert {"mdcfit", "tbfit", "bands", "kzconv", "bz3d"} <= actions
    title = L.run_tool("edcfit", "cut1")
    assert title and title in L.windows()
    assert L.close(title) == title


def test_the_help_is_the_generated_reference(program, capsys):
    from arpes_viewer.ui.common.live import Live, operations
    L = Live(program)
    text = L.help()
    for _group, name, _method in operations():
        assert f"L.{name}(" in text
    assert "kz_to_k" in L.help("kz_to_k") and "gamma_hv" in L.help("kz_to_k")
    assert "L.slice_series" in L.help("Figures")
    assert "fit_fermi_edge" in L.functions("spectra.fermi")


def test_the_command_folder_runs_files_with_L(program, tmp_path):
    from arpes_viewer.ui.common.agentfolder import CommandFolder
    folder = CommandFolder(program, str(tmp_path / "agent")).start()
    try:
        command = tmp_path / "agent" / "viewer_cmd" / "c01.py"
        command.write_text("print(len(L.rows()), sorted(r['name'] for r in L.rows())[0])\n"
                           "d = QtWidgets.QDialog(); d.exec_()\n", encoding="utf-8")
        folder.poll()
        log = (tmp_path / "agent" / "out" / "cmd_c01.log").read_text(encoding="utf-8")
        assert log.startswith("3 cut1")
        assert "ModalDialogBlocked" in log
        assert (tmp_path / "agent" / "viewer_done" / "c01.py").exists()
        assert (tmp_path / "agent" / "heartbeat.txt").exists()
        assert program._agent_folder == str(tmp_path / "agent")
    finally:
        folder.stop()
    assert not (tmp_path / "agent" / "heartbeat.txt").exists()


def test_the_bridge_calls_the_operations(program):
    from arpes_viewer.ui.common import agentbridge
    bridge = agentbridge.start(program)
    try:
        ask = lambda op, **args: bridge.answer(json.dumps(
            {"token": bridge.token, "op": op, "args": args}))[0]
        reply = ask("api", operation="rows")
        assert reply["ok"] and len(reply["result"]) == 3
        fit = ask("api", operation="fermi_edge",
                  args={"name": "cut1", "energy_window": [16.3, 16.6]})
        assert fit["ok"] and fit["result"]["values"]["ef"] == pytest.approx(EF, abs=0.01)
        assert not ask("api", operation="nothing")["ok"]
        assert "L.kz_to_k" in ask("api_help")["result"]["reference"]
        out = ask("python", code="print(L.rows()[0]['name'])")
        assert out["result"]["output"].strip() == "cut1"
    finally:
        bridge.stop()


def test_a_kz_scan_is_aligned_then_converted_with_its_own_calibration(program):
    """kz_align_fermi records each photon energy's E_F; with the loader's
    member windows, the conversion's hv calibration is then on offer."""
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.ui.viewers.widgets import MemoryData
    L = Live(program)
    hv = np.linspace(40, 120, 9)
    energy = np.linspace(-0.4, 0.2, 61)
    shifts = 0.02 * np.sin(hv / 20.0)
    cube = np.stack([np.tile(100 * (1 / (np.exp((energy - s) / 0.01) + 1) + 0.02),
                             (15, 1)) for s in shifts])
    info = {"cassiopee.member_photon_energy_eV": hv,
            "cassiopee.member_work_function_eV": np.full(hv.size, 4.2),
            "cassiopee.member_kinetic_start_eV": hv - 4.6 - 0.4}
    program.add_memory_dataset(MemoryData(
        "kz_map", (hv, np.linspace(-7, 7, 15), energy), cube,
        {"x": "Photon energy (eV)", "k": "Angle (deg)", "z": "E - E_F (eV)"},
        source_label="hv2", source_info=info), "hv2")
    aligned = L.kz_align_fermi("hv2", angle_range=(0, 14), energy_range=(20, 60),
                               temperature=30)
    assert aligned["row"] and all(aligned["fitted"])
    assert np.allclose(aligned["fermi_levels_eV"], shifts, atol=0.005)
    result = L.kz_to_k(aligned["row"], space_group=221, a=3.0,
                       inner_potential=12.0, calibrate_hv=True)
    assert result["row"]
    assert L.metadata(result["row"], "hv_calibrated")


def test_a_kz_scan_is_aligned_by_hand_and_from_a_reference(program):
    """E_F clicked on the Scan-axis cut, one function or two segments; then
    a second scan aligned with the first's levels, the photon energies
    outside them cut off."""
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.ui.viewers.widgets import MemoryData
    L = Live(program)
    hv = np.linspace(40, 120, 9)
    energy = np.linspace(-0.4, 0.2, 61)

    def scan(name, hv, shifts):
        cube = np.stack([np.tile(100 * (1 / (np.exp((energy - s) / 0.01) + 1) + 0.02),
                                 (15, 1)) for s in shifts])
        program.add_memory_dataset(MemoryData(
            "kz_map", (hv, np.linspace(-7, 7, 15), energy), cube,
            {"x": "Photon energy (eV)", "k": "Angle (deg)", "z": "E - E_F (eV)"},
            source_label=name), name)

    shifts = 0.001 * (hv - 80)
    scan("hvA", hv, shifts)
    with pytest.raises(ValueError, match="order-1 fit needs"):
        L.kz_align_fermi("hvA", points=[(40, -0.04)])
    one = L.kz_align_fermi("hvA", points=[(40, -0.04), (80, 0.0), (120, 0.04)])
    assert one["row"]
    assert np.allclose(one["fermi_levels_eV"], shifts, atol=1e-9)
    two = L.kz_align_fermi("hvA", points=[(40, -0.04), (60, -0.02), (100, 0.05),
                                          (120, 0.07)], segments=2, breaks=[80])
    levels = np.asarray(two["fermi_levels_eV"])
    assert levels[0] == pytest.approx(-0.04) and levels[-1] == pytest.approx(0.07)

    hv_b = np.linspace(20, 100, 9)
    scan("hvB", hv_b, 0.001 * (hv_b - 80))
    aligned = L.kz_align_fermi("hvB", reference=one["row"])
    assert aligned["spectra_kept"] == 7 and aligned["spectra_cut_off"] == 2
    assert np.allclose(aligned["fermi_levels_eV"], 0.001 * (hv_b[2:] - 80))
    with pytest.raises(ValueError, match="cannot be the reference"):
        L.kz_align_fermi("hvB", reference="hvB")


def test_degrid_ridges_and_a_line_fit_are_operations(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.ui.viewers.widgets import MemoryData
    L = Live(program)
    k = np.linspace(-1, 1, 81)
    energy = np.linspace(-0.5, 0.1, 61)
    band = 0.5 * k ** 2 - 0.3                       # E(k)
    image = np.exp(-((energy[None, :] - band[:, None]) / 0.03) ** 2) + 0.05
    program.add_memory_dataset(MemoryData(
        "cut", (k, energy), image, {"x": "k (1/Å)", "y": "E - E_F (eV)"},
        source_label="band"), "band")
    traced = L.ridges("band", save_csv=str(tmp_path / "r.csv"))
    assert traced["row"] and traced["points"] > 20
    fit = L.line_fit("band", direction="mdc", background="constant",
                     bands=[{"name": "right", "seeds": [[-0.1, 0.6, 0.1]]}],
                     bounds=(-0.2, 0.0))
    centres = np.asarray(fit["bands"]["right"]["centres"])
    positions = np.asarray(fit["bands"]["right"]["positions"])
    assert np.allclose(centres, np.sqrt((positions + 0.3) / 0.5), atol=0.02)
    with pytest.raises(ValueError, match="no detector grid"):
        L.degrid("band")
    rng = np.random.default_rng(1)
    i, j = np.meshgrid(np.arange(120), np.arange(160), indexing="ij")
    gridded = 1000 * (1 + 0.3 * np.cos(2 * np.pi * i / 6) * np.cos(2 * np.pi * j / 6))
    gridded = rng.poisson(gridded).astype(float)
    program.add_memory_dataset(MemoryData(
        "cut", (np.linspace(-10, 10, 120), np.linspace(80, 81, 160)), gridded,
        {"x": "Angle (deg)", "y": "Kinetic energy (eV)"}, source_label="grid"), "grid")
    cleaned = L.degrid("grid")
    assert cleaned["row"]
    assert cleaned["grid_power_after"] < cleaned["grid_power_before"]


def test_the_remaining_tools_are_operations(program, tmp_path):
    """Detector corrections, the core-level check, the stack plot, the 3-D
    views, the crystal, a tight-binding fit and calculated bands: each an
    operation, so an agent needs no window for them."""
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.ui.viewers.widgets import MemoryData
    L = Live(program)
    rng = np.random.default_rng(4)

    # detector: a dead patch found and filled
    angle, energy = np.linspace(-10, 10, 60), np.linspace(80, 81, 50)
    frame = 100 + rng.normal(0, 1, (60, 50))
    frame[20:23, 30:33] = 0.0
    program.add_memory_dataset(MemoryData(
        "cut", (angle, energy), frame, {"x": "Angle (deg)", "y": "Kinetic energy (eV)"},
        source_label="dead"), "dead")
    fixed = L.detector_correction("dead", find_bad=True)
    assert fixed["regions"]
    assert fixed["row"].endswith("[badpx]")
    assert np.nanmin(L.data(fixed["row"]).values[20:23, 30:33]) > 90
    with pytest.raises(ValueError, match="nothing to correct"):
        L.detector_correction("dead")

    # detector: ANTARES L4Ang0d8 angular scale calibration (auto, zero-copy)
    program.add_memory_dataset(MemoryData(
        "map", (np.linspace(-6, 6, 7), np.linspace(-18, 18, 19), np.linspace(77, 93, 9)),
        np.ones((7, 19, 9)),
        {"x": "Deflector (deg)", "k": "Slit (deg)", "z": "Kinetic energy (eV)"},
        source_label="antares_gr",
        source_info={"MBS.lens_mode": "L4Ang0d8", "MBS.passenergy": "PE200",
                     "MBS.Acqui_mode": "Fixed", "MBS.center_ke": 85.0,
                     "axis0.role": "angle"},
    ), "antares_gr")
    scaled = L.detector_correction("antares_gr", angle_scale="auto")
    assert scaled["row"].endswith("[angle]")
    assert scaled["angle_scale"]["s_slit"] == pytest.approx(0.688974, abs=1e-5)
    assert scaled["angle_scale"]["s_defl"] == pytest.approx(0.6028, abs=1e-5)
    assert L.data(scaled["row"]).info["det.angle_scale.applied"] is True
    with pytest.raises(ValueError, match="already applied"):
        L.detector_correction(scaled["row"], angle_scale="auto")

    # core levels: Au 4f on a kinetic axis (hv 150, W 4.5)
    kinetic = np.linspace(50, 70, 400)
    edc = 10 + sum(h * np.exp(-((kinetic - (145.5 - b)) / 0.4) ** 2)
                   for b, h in ((84.0, 400), (87.7, 300)))
    program.add_memory_dataset(MemoryData(
        "cut", (np.linspace(-5, 5, 8), kinetic), np.tile(edc, (8, 1)),
        {"x": "Angle (deg)", "y": "Kinetic energy (eV)"}, source_label="au"), "au")
    levels = L.core_levels("au", "Au", fermi_level=145.5, photon_energy=150.0,
                           work_function=4.5)
    bindings = sorted(round(p["binding_eV"], 1) for p in levels["peaks"])
    assert bindings[:2] == pytest.approx([84.0, 87.7], abs=0.15)
    assert "Au" in levels["report"]
    # by hand: the two peaks guessed as the Au 4f doublet, then fitted together
    guess = L.guess_elements([84.0, 87.7], sample="Au")
    assert [p["level"] for p in guess["peaks"]] == ["Au 4f7/2", "Au 4f5/2"]
    assert guess["peaks"][0]["doublet_with"] == 1
    assert guess["elements"][0]["element"] == "Au"
    assert guess["elements"][0]["role"] == "sample"
    fitted = L.fit_core_levels("au", [83.8, 87.9], window=(81, 91),
                               fermi_level=145.5, photon_energy=150.0,
                               work_function=4.5)
    assert [p["binding_eV"] for p in fitted["peaks"]] == pytest.approx(
        [84.0, 87.7], abs=0.05)
    assert L.data(fitted["row"]).values.shape[1] == 5     # data, fit, bg, 2
    assert "Binding" in L.describe(fitted["row"])["axes"][0]["label"]

    # stack plot: twelve EDCs as one curve row
    stack = L.stack_curves("au", direction="edc", count=4)
    assert len(stack["positions"]) == 4
    assert L.data(stack["row"]).values.shape == (kinetic.size, 4)

    # 3-D views of a small cube
    cube = rng.random((12, 10, 14))
    program.add_memory_dataset(MemoryData(
        "map", (np.linspace(-5, 5, 12), np.linspace(-8, 8, 10), np.linspace(-1, 0, 14)),
        cube, {"x": "Angle, deflector (deg)", "k": "Angle, slit (deg)",
               "z": "E - E_F (eV)"}, source_label="cube"), "cube")
    for mode in ("slices", "notch", "projection", "stack"):
        out = L.view3d("cube", str(tmp_path / f"{mode}.png"), mode=mode,
                       stack_positions=[-0.8, -0.4, 0.0] if mode == "stack" else None,
                       azimuth=30)
        assert os.path.getsize(out["path"]) > 1000
    with pytest.raises(FileExistsError):
        L.view3d("cube", str(tmp_path / "slices.png"))

    # the crystal: typed in, and from a CIF
    from test.tools.test_new_analysis import NACL_CIF
    cif = tmp_path / "nacl.cif"
    cif.write_text(NACL_CIF, encoding="utf-8")
    nacl = L.crystal_picture(str(tmp_path / "nacl.png"), cif=str(cif),
                             plane_hkl=(1, 1, 1), plane_height=0.5)
    assert nacl["atoms"] == 8 and os.path.getsize(nacl["path"]) > 1000
    iron = L.crystal_picture(str(tmp_path / "fe.png"), space_group=229,
                             cell=(2.87, None, None, None, None, None),
                             atoms=[("Fe", 0, 0, 0)])
    assert iron["atoms"] == 2 and iron["space_group"] == 229

    # tight binding on a square lattice: e0 = 0.1, t1 = -0.3
    a = 3.0
    k = rng.uniform(-np.pi / a, np.pi / a, (60, 2))
    e = 0.1 - 0.3 * 2 * (np.cos(k[:, 0] * a) + np.cos(k[:, 1] * a))
    tb = L.tight_binding_fit(points=np.column_stack([k, e]).tolist(), a=a, shells=1)
    values = {row["name"].split()[0]: row["value"] for row in tb["parameters"]}
    assert values["e0"] == pytest.approx(0.1, abs=1e-6)
    assert values["t1"] == pytest.approx(-0.3, abs=1e-6)

    # calculated bands over a cut: Z and the shift
    from arpes_viewer.tools.crystal import bandfiles
    from arpes_viewer.tools.crystal import bands as B
    lattice = np.array([[a, 0, 0], [-a / 2, a * np.sqrt(3) / 2, 0], [0, 0, 6.0]])
    hop = {(0, 0, 0): np.array([[-0.75 + 0.72]]) / 0.8 + 0.05 / 0.8}
    for R in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (1, 1, 0), (-1, -1, 0)):
        hop[R] = np.array([[-0.12 / 0.8]])
    calc = str(tmp_path / "c_hr.dat")
    bandfiles.write_hr(calc, lattice, hop, 1, fermi=0.0)
    kk = np.linspace(-1.0, 1.0, 161)
    ee = np.linspace(-1.0, 0.1, 111)
    band = 0.8 * B.bands_along_cut(bandfiles.read(calc), kk, 90.0, kz=0.0)[0] - 0.05
    program.add_memory_dataset(MemoryData(
        "cut", (kk, ee), 1 / ((ee[None] - band[:, None]) ** 2 + 0.02 ** 2),
        {"x": "k (Å⁻¹)", "y": "E - E_F (eV)"}, source_label="kcut"), "kcut")
    bands = L.calculated_bands(calc, "kcut", direction_deg=90.0, kz=0.0,
                               spectrum=True)
    assert bands["z"] == pytest.approx(0.8, abs=0.02)
    assert bands["shift"] == pytest.approx(-0.05, abs=0.01)
    assert L.data(bands["row"]).values.shape == (kk.size, ee.size)


def test_the_assistant_starts_the_agent_from_two_folders(program, tmp_path, monkeypatch):
    """Two folders, a few options, one prompt: the command folder started in
    the results folder with API.md in it, the prompt on the clipboard with
    the folders, the rules and the options; then the steps watched, and a
    pause that stops the agent's commands."""
    from PyQt5.QtWidgets import QApplication
    from arpes_viewer.ui.common import assistant
    monkeypatch.setenv("ARPES_VIEWER_CONFIG_DIR", str(tmp_path / "config"))
    data = tmp_path / "beamtime"
    data.mkdir()
    results = tmp_path / "results"
    dialog = program.open_assistant()
    assert program.open_assistant() is dialog            # one window
    assert dialog.copy_and_start() is None               # no folders yet
    dialog.data_edit.setText(str(data))
    dialog.results_edit.setText(str(data))
    assert dialog.copy_and_start() is None               # results != data
    dialog.results_edit.setText(str(results))
    dialog.option_boxes["hide"].setChecked(True)
    dialog.option_boxes["report"].setChecked(True)
    dialog.extra_edit.setPlainText("Make Fig. 1 at E_F and -0.2 eV.")
    text = dialog.copy_and_start()
    try:
        assert QApplication.clipboard().text() == text
        commands = assistant.command_folder_of(str(results))
        assert os.path.join(commands, "viewer_cmd") in text
        assert str(data) in text and "read only" in text
        from arpes_viewer.agent.catalog import path as reference
        assert reference() in text                       # read in place
        assert not os.path.exists(os.path.join(commands, "API.md"))
        assert "sample A" in text and "report" in text
        assert "Make Fig. 1 at E_F" in text
        assert "usage_log" not in text                    # not ticked
        running = program._command_folder
        assert running.running and running.folder == os.path.abspath(commands)
        assert "Ready" in dialog.status.text()            # before the first step

        # a step, watched
        with open(os.path.join(commands, "viewer_cmd", "01_rows.py"), "w") as f:
            f.write("print(L.rows()[0]['name'])\n")
        running.poll()
        dialog.refresh_status()
        assert dialog.steps.count() == 1 and "01_rows.py" in dialog.steps.item(0).text()
        assert dialog.step_log.toPlainText().strip() == "cut1"

        # paused: the agent's next command waits
        dialog.toggle_pause()
        assert "Paused" in dialog.status.text() and not running.timer.isActive()
        dialog.toggle_pause()
        assert running.timer.isActive()
    finally:
        program._command_folder.stop()
        program._command_folder = None
    dialog.close()
    again = assistant.AssistantDialog(program)          # the choices are kept
    assert again.results_edit.text() == str(results)
    assert again.option_boxes["hide"].isChecked()
    again.close()


def test_the_assistant_for_an_mcp_app_turns_the_bridge_on(program, tmp_path, monkeypatch):
    from arpes_viewer.ui.common import assistant
    monkeypatch.setenv("ARPES_VIEWER_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setattr(program, "_agent_bridge", None, raising=False)
    dialog = assistant.AssistantDialog(program)
    dialog.mode_mcp.setChecked(True)
    bridge = program._agent_bridge
    try:
        assert bridge is not None                         # on when chosen
        data = tmp_path / "data"
        data.mkdir()
        dialog.data_edit.setText(str(data))
        dialog.results_edit.setText(str(tmp_path / "out"))
        text = dialog.copy_and_start()
        assert "claude mcp add arpes-viewer" in text and "viewer_api_help" in text
        assert '"mcpServers"' in text
        ask = lambda op, **args: bridge.answer(json.dumps(
            {"token": bridge.token, "op": op, "args": args}))[0]
        assert ask("api", operation="rows")["ok"]
        dialog.refresh_status()
        assert any("api" in dialog.steps.item(i).text() for i in range(dialog.steps.count()))
        dialog.toggle_pause()
        refused = ask("api", operation="rows")
        assert not refused["ok"] and "paused" in refused["error"]
        assert ask("status")["ok"]                         # looking is allowed
        dialog.toggle_pause()
        assert ask("api", operation="rows")["ok"]
    finally:
        bridge.stop()
        program._agent_bridge = None
        program._agent_paused = False
    dialog.close()

def test_add_files_takes_a_folder(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.loader.native import save_dataset
    folder = tmp_path / "beamtime"
    (folder / "sub").mkdir(parents=True)
    cut = np.tile(_edge(EKIN), (SLIT.size, 1))
    for path, name in ((folder / "a.nxs", "cutA"), (folder / "sub" / "b.nxs", "cutB")):
        save_dataset(str(path), [{"name": name, "kind": "cut", "axes": (SLIT, EKIN),
                                  "value": cut, "labels": {"x": "Angle", "y": "E"},
                                  "info": {}}])
    (folder / "notes.txt").write_text("not data", encoding="utf-8")
    L = Live(program)
    added = L.add_files(str(folder))["added"]
    assert sorted(added) == ["cutA", "cutB"]


def test_the_status_light_follows_the_agent_with_the_window_closed(program, tmp_path, monkeypatch):
    """Grey not running, green running, yellow paused, red on a failed or
    stalled step -- on the main window's button, whether or not the AI
    assistant window is open; closing it does not stop the agent."""
    from arpes_viewer.ui.common import assistant
    monkeypatch.setenv("ARPES_VIEWER_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setattr(program, "_command_folder", None, raising=False)
    monkeypatch.setattr(program, "_agent_bridge", None, raising=False)
    monkeypatch.setattr(program, "_agent_paused", False, raising=False)
    light = program._status_light
    button = program.ui.AssistantButton
    assert light.update() == "idle" and assistant.LIGHTS["idle"][0] in button.styleSheet()

    data = tmp_path / "data"
    data.mkdir()
    dialog = assistant.AssistantDialog(program)
    dialog.data_edit.setText(str(data))
    dialog.results_edit.setText(str(tmp_path / "results"))
    dialog.copy_and_start()
    dialog.close()                                       # the agent goes on
    folder = program._command_folder
    try:
        assert folder.running
        commands = os.path.join(folder.folder, "viewer_cmd")
        with open(os.path.join(commands, "01.py"), "w") as handle:
            handle.write("print(L.rows()[0]['name'])\n")
        folder.poll()
        assert light.update() == "running"
        assert assistant.LIGHTS["running"][0] in button.styleSheet()
        assert "running" in button.toolTip().lower()

        program._agent_paused = True                     # paused by the person
        assert light.update() == "paused"
        program._agent_paused = False

        with open(os.path.join(commands, "02.py"), "w") as handle:
            handle.write("L.describe('no such row')\n")
        folder.poll()
        assert light.update() == "error"                 # a failed step
        assert assistant.LIGHTS["error"][0] in button.styleSheet()
        with open(os.path.join(commands, "03.py"), "w") as handle:
            handle.write("print('ok')\n")
        folder.poll()
        assert light.update() == "running"               # a good step clears it

        # a command left unrun: the commands stopped being run
        with open(os.path.join(commands, "04.py"), "w") as handle:
            handle.write("print('late')\n")
        stale = os.path.getmtime(os.path.join(commands, "04.py")) - 120
        os.utime(os.path.join(commands, "04.py"), (stale, stale))
        assert light.update() == "error"
        folder.poll()
        # quiet for long enough: not running
        state, _words = assistant.agent_state(program, now=folder.last_run + 3600)
        assert state == "idle"
        folder.timer.stop()                              # stopped unexpectedly
        assert light.update() == "error"
    finally:
        folder.stop()
        program._command_folder = None
    assert light.update() == "idle"


def test_the_agent_leaves_the_persons_selection_alone(program):
    """The person looks at map1 while the agent works on cut1."""
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    widget = program.ui.FilePathListWidget
    L.select("map1")                                     # the person's choice
    before = [widget.item(i).text() for i in range(widget.count())
              if widget.item(i).isSelected()]
    shifted = L.shift_energy("cut1", ef=16.45)           # lists a new row
    L.cut_to_k(shifted)
    title = L.run_tool("edcfit", "cut1")
    after = [widget.item(i).text() for i in range(widget.count())
             if widget.item(i).isSelected()]
    assert after == before and "map1" in after[0]
    assert "map1" in widget.currentItem().text()
    L.close(title)


def test_paths_are_written_the_systems_way(monkeypatch):
    """A folder from a Qt dialog (forward slashes) joined with file names
    must not give D:/Data\\_agent on Windows: the prompt, its JSON and the
    dialogs all use the system's separators."""
    import ntpath
    import os as _os
    from arpes_viewer.ui.common import assistant, paths
    monkeypatch.setattr(_os, "path", ntpath)            # as on Windows
    assert paths.native("D:/Data/LHhv/") == "D:\\Data\\LHhv"
    text = assistant.build_prompt("folders", "D:/Data/LHhv", "D:/Data/LHhv_out",
                                  options=["usage", "report", "slides"])
    assert "D:\\Data\\LHhv_out\\_agent\\viewer_cmd" in text
    assert "D:\\Data\\LHhv_out\\_agent\\out\\cmd_<name>.log" in text
    assert "D:\\Data\\LHhv_out\\usage_log.md" in text
    assert "D:\\Data\\LHhv_out\\slides\\summary.pptx" in text
    assert "D:/" not in text
    mcp = assistant.build_prompt("mcp", "D:/Data/LHhv", "D:/Data/out")
    assert '{"paths": "D:\\\\Data\\\\LHhv"}' in mcp     # valid JSON


def test_file_dialogs_return_native_paths(monkeypatch):
    from PyQt5.QtWidgets import QApplication, QFileDialog
    from arpes_viewer.ui.common import paths
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(QFileDialog, "_native_paths", False, raising=False)
    monkeypatch.setattr(QFileDialog, "getExistingDirectory",
                        staticmethod(lambda *a, **k: "/tmp//data/../results/"))
    monkeypatch.setattr(QFileDialog, "getOpenFileNames",
                        staticmethod(lambda *a, **k: (["/tmp//a.nxs"], "*.nxs")))
    paths.install_native_dialogs()
    assert QFileDialog.getExistingDirectory() == paths.native("/tmp/results")
    assert QFileDialog.getOpenFileNames()[0] == [paths.native("/tmp/a.nxs")]
    paths.install_native_dialogs()                          # once only
    assert QFileDialog.getExistingDirectory() == paths.native("/tmp/results")


# ----------------------------------------------------------------------
# From a day of real data processed by an agent (CASSIOPEE, 2026-11-04)
# ----------------------------------------------------------------------
def test_rows_by_number_and_path_and_compact(program):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    rows = L.rows()
    assert L.describe(rows[1]["row"])["kind"] == "map"
    assert L.rename(0, "cut one") == "cut one"
    with pytest.raises(KeyError, match="row number"):
        L.describe(99)
    text = L.rows(compact=True)
    assert text.splitlines()[0].startswith("0 | cut one | ")


def test_profile_summary_and_file(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    short = L.profile("cut1", "energy", summary=True)
    assert "x" not in short and short["steepest_fall_at"] == pytest.approx(EF, abs=0.02)
    path = tmp_path / "edc.csv"
    full = L.profile("cut1", "energy", path=str(path), max_points=10)
    assert path.exists() and len(full["x"]) <= 11


def test_fermi_edge_picture_search_and_a_refusal_that_says_where(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    fit = L.fermi_edge("cut1", (16.3, 16.6), picture=str(tmp_path / "ef.png"))
    assert os.path.exists(fit["picture"])
    with pytest.raises(ValueError, match="energy axis runs 16.0000..16.6000"):
        L.fermi_edge("cut1", (16.0, 16.1), picture=str(tmp_path / "bad.png"))
    assert os.path.exists(str(tmp_path / "bad.png"))   # the refusal, drawn too
    found = L.fermi_edge_search("cut1")
    best = found["candidates"][0]
    assert best["highest"] and best["energy"] == pytest.approx(EF, abs=0.02)
    assert best["fit"]["ef"] == pytest.approx(EF, abs=0.01)


def test_edge_candidates_put_a_weak_last_edge_first():
    """Pass-energy-20 data: a strong drop under a weak tail; the Fermi edge
    is the tail's end, not the steeper drop."""
    from arpes_viewer.tools.spectra.fermi import edge_candidates, fermi_function
    rng = np.random.default_rng(0)
    e = np.linspace(110.0, 111.9, 400)
    y = rng.poisson(1000 * fermi_function(e, 111.45, 60)
                    + 60 * fermi_function(e, 111.80, 16) + 5).astype(float)
    found = edge_candidates(e, y)
    assert found[0]["energy"] == pytest.approx(111.80, abs=0.02)
    assert found[1]["energy"] == pytest.approx(111.45, abs=0.02)


def test_map_to_k_in_one_call_lists_only_the_k_map(program):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    before = len(L.rows())
    k = L.map_to_k("map1", ef=EF, normalise_axes=(1, 2))
    assert len(L.rows()) == before + 1 and k == "map1 [E-E_F] [norm] [k]"
    axes = L.describe(k)["axes"]
    assert axes[0]["points"] == 2 * DEFL.size          # twice the scan
    assert axes[2]["max"] < 0.2                        # on E - E_F
    history = " ".join(str(v) for v in L.metadata(k, "proc.step").values())
    assert "E - E_F" in history and "normalise" in history
    from arpes_viewer.agent.workspace import default_kx_points
    assert default_kx_points(61) == 100 and default_kx_points(150) == 150
    assert default_kx_points(20) == 40


def test_cut_arithmetic_makes_a_row(program):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    data = L.data("cut1")
    L.add("cut2", "cut", data.axes, data.values * 2.0, labels=data.labels)
    out = L.cut_arithmetic("cut1", "cut2", operation="asymmetry",
                           normalise="total")
    assert out["scale_b"] == pytest.approx(0.5)
    values = L.data(out["row"]).values
    assert np.nanmax(np.abs(values)) < 1e-9            # same after scaling


def test_slice_grid_and_a_saved_figure_keeps_its_title(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    k = L.map_to_k("map1", ef=EF)
    L.bz_overlay(k, space_group=221, a=3.0)
    k2 = L.map_to_k("map1", ef=EF, new_name="map2 [k]")
    figure = L.slice_grid([k, k2], [0.0, -0.1], column_titles=["LH", "LV"],
                          percentiles=(3, 99.7), high_factor=1.4,
                          zone_style="dashed", zone_color="#B8D62020",
                          title="grid")
    titles = [p["title"] for p in figure["panels"]]
    assert titles == ["LH, 0 eV", "LV, 0 eV", "LH, −0.1 eV", "LV, −0.1 eV"]
    L.figure_save("grid", str(tmp_path / "grid.afig"))
    assert "grid" in L.figures()                       # still found by title
    L.close("grid")


def test_windows_an_operation_opens_and_closes_never_show(program):
    """A window made and closed inside an agent's step is never mapped on
    a screen; one left open is shown at the end."""
    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QWidget
    from arpes_viewer.ui.common.quietwindows import agent_windows
    with agent_windows():
        flash = QWidget()
        flash.setWindowTitle("flash")
        flash.show()
        assert flash.isVisible() and flash.testAttribute(Qt.WA_DontShowOnScreen)
        flash.close()
        stays = QWidget()
        stays.setWindowTitle("stays")
        stays.show()
        with agent_windows():                      # nested: still hidden
            pass
        assert stays.testAttribute(Qt.WA_DontShowOnScreen)
    assert stays.isVisible() and not stays.testAttribute(Qt.WA_DontShowOnScreen)
    stays.close()


def test_garbled_characters_in_an_agents_code_are_reported():
    from arpes_viewer.ui.common.agentbridge import mojibake_warning
    garbled = "−".encode("utf-8").decode("cp1252")
    assert "encoding" in mojibake_warning(f"title = '{garbled}0.2 eV'")
    assert mojibake_warning("title = '−0.2 eV'") == ""


def test_a_lone_spectrum_in_a_map_folder_is_reported_not_listed(program, tmp_path):
    from arpes_viewer.ui.common.live import Live
    from test.loaders.test_cassiopee import make_series, write_spectrum
    folder = tmp_path / "beamtime" / "Map150eV"
    folder.mkdir(parents=True)
    make_series(str(folder), base="Map150eV", count=3, thetas=[-1.0, 0.0, 1.0])
    write_spectrum(str(folder / "CSS0009.txt"), np.linspace(115.6, 116.0, 4),
                   np.linspace(-15, 15, 5), np.ones((5, 4)))
    (tmp_path / "beamtime" / "notes.docx").write_text("x", encoding="utf-8")
    L = Live(program)
    out = L.add_files(str(tmp_path / "beamtime"))
    assert len(out["added"]) == 1 and out["added"][0].startswith("Map150eV")
    assert [os.path.basename(p) for p in out["left_out"]] == ["CSS0009.txt"]
    assert out["unrecognised"] == ["notes.docx"]
    again = L.add_files(str(folder / "CSS0009.txt"))
    assert len(again["added"]) == 1


def test_naming_gives_the_ordered_tag_table(program):
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.tools.runtime.naming import TAGS
    rule = Live(program).naming()
    assert "[norm]" in rule and "[E-E_F]" in rule and "[k]" in rule
    assert rule.index("[norm]") < rule.index("[E-E_F]") < rule.index("[k]")
    assert len(TAGS) == rule.count("\n  [")


def test_the_steps_are_saved_as_one_script(program, tmp_path, monkeypatch):
    """Everything the agent ran -- command files and MCP requests -- as one
    Python file: the record of the processing, and a script that runs
    again. A failed step is kept as comments."""
    from arpes_viewer.ui.common import agentsteps, assistant
    from arpes_viewer.ui.common.live import Live
    monkeypatch.setenv("ARPES_VIEWER_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setattr(program, "_agent_bridge", None, raising=False)
    data = tmp_path / "beamtime"
    data.mkdir()
    results = tmp_path / "results"
    dialog = assistant.AssistantDialog(program)
    assert dialog.save_script(str(tmp_path / "none.py")) is None   # nothing yet
    assert not (tmp_path / "none.py").exists()
    dialog.data_edit.setText(str(data))
    dialog.results_edit.setText(str(results))
    text = dialog.copy_and_start()
    assert "session_script" in text and os.path.join(str(results), "agent_steps.py") in text
    folder = program._command_folder
    dialog.mode_mcp.setChecked(True)                     # and an MCP app too
    bridge = program._agent_bridge
    try:
        queue = os.path.join(folder.folder, "viewer_cmd")
        with open(os.path.join(queue, "01_smooth.py"), "w", encoding="utf-8") as f:
            f.write("made = L.smooth('cut1', [0.5, 0.01])\nprint('made', made)\n")
        folder.poll()
        with open(os.path.join(queue, "02_broken.py"), "w", encoding="utf-8") as f:
            f.write("L.smooth('no such row', [1, 1])\n")
        folder.poll()
        ask = lambda op, **args: bridge.answer(json.dumps(
            {"token": bridge.token, "op": op, "args": args}))[0]
        assert ask("api", operation="minimum_gradient",
                   args={"_args": ["cut1"], "floor": 0.1})["ok"]
        assert ask("python", code="print(len(L.rows()))")["ok"]
        assert ask("status")["ok"]                         # looking: not a step

        steps = agentsteps.steps(program)
        assert [s["name"] for s in steps] == [
            "01_smooth.py", "02_broken.py", "api minimum_gradient", "python"]
        assert [s["ok"] for s in steps] == [True, False, True, True]
        assert steps[2]["code"] == "print(L.minimum_gradient('cut1', floor=0.1))"

        saved = dialog.save_script(str(results / "steps.py"))
        assert saved["steps"] == 4 and saved["failed"] == 1
        assert "Saved" in dialog.message.text()
        with open(saved["path"], encoding="utf-8") as handle:
            script = handle.read()
        compile(script, saved["path"], "exec")             # it is Python
        assert "made = L.smooth('cut1', [0.5, 0.01])" in script
        assert "#     L.smooth('no such row', [1, 1])" in script   # commented
        assert "FAILED" in script and "#   made cut1 [sm]" in script
        assert script.index("01_smooth.py") < script.index("api minimum_gradient")

        # and it runs again, as a command file of its own
        rows = len(Live(program).rows())
        with open(os.path.join(queue, "03_again.py"), "w", encoding="utf-8") as f:
            f.write(script)
        folder.poll()
        with open(os.path.join(folder.folder, "out", "cmd_03_again.log"),
                  encoding="utf-8") as handle:
            log = handle.read()
        assert "Traceback" not in log, log
        assert len(Live(program).rows()) == rows + 2       # smooth, gradient

        # the agent can ask for it itself
        answer = Live(program).session_script(str(results / "by_agent.py"),
                                              with_output=False)
        assert answer["steps"] == 5 and os.path.exists(answer["path"])
        with open(answer["path"], encoding="utf-8") as handle:
            bare = handle.read()
        # (step 5 is the script itself, comments and all, so count them)
        full = agentsteps.script(program)
        assert bare.count("# It printed:") < full.count("# It printed:")
        compile(bare, answer["path"], "exec")
    finally:
        folder.stop()
        program._command_folder = None
        bridge.stop()
        program._agent_bridge = None
    dialog.close()


def test_bridge_requests_as_python():
    from arpes_viewer.ui.common.agentsteps import bridge_code
    assert bridge_code("add_files", {"paths": "D:/Data"}) == \
        "print(L.add_files('D:/Data'))"
    assert bridge_code("select", {"names": ["a", "b"]}) == "L.select('a', 'b')"
    assert bridge_code("run_tool", {"action": "mdcfit"}) == \
        "print(L.run_tool('mdcfit'))"
    assert bridge_code("render_figure", {"path": "f.png", "window": "Fig"}) == \
        "print(L.figure_render(path='f.png', title='Fig'))"
    assert bridge_code("api", {"operation": "rows"}) == "print(L.rows())"
    assert bridge_code("python", {"code": "x = 1\n"}) == "x = 1"
    assert bridge_code("something_else", {"a": 1}).startswith("#")


def test_a_fermi_pocket_through_the_operation(program, tmp_path):
    """L.fermi_pocket: the contour, its area and what it gives for a
    quasi-2D sample, with the notice in the answer; a picture to check it,
    and the contour as rows."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
    import test_pocket as synthetic
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.ui.viewers.widgets import MemoryData
    program.add_memory_dataset(MemoryData(
        "k_map", (synthetic.KX, synthetic.KY, synthetic.ENERGY),
        synthetic.cube(0.01),
        {"x": "kx (Å⁻¹)", "k": "ky (Å⁻¹)", "z": "E - E_F (eV)"},
        source_label="FS [k-map]"), "FS [k-map]")
    L = Live(program)
    assert "QUASI-TWO-DIMENSIONAL" in L.help("fermi_pocket")
    assert "UNDER TEST" in L.help("fermi_pocket")
    rows = len(L.rows())
    found = L.fermi_pocket("FS [k-map]", (0.0, 0.0), 0.1, 0.6, energy=-0.05,
                           half_width=0.006, symmetry=6, cell=(3.3, 3.3, 120),
                           energies=[-0.02, -0.06, -0.1, -0.14, -0.18],
                           picture=str(tmp_path / "pocket.png"), to_list=True)
    assert found["area"] == pytest.approx(synthetic.area_of(-0.05), rel=0.01)
    assert found["centre"] == pytest.approx(list(synthetic.CENTRE), abs=0.008)
    assert found["rays_kept"] == found["rays"] == 72
    assert 0 < found["per_cell"] < 2 and found["frequency"] > 0
    assert found["carrier"] == "electron" and found["mass"] > 0
    assert len(found["series"]["areas"]) == 5
    assert "quasi-two-dimensional" in found["notice"]
    assert os.path.getsize(found["picture"]) > 10_000
    assert found["rows"] == ["FS [k-map] [pocket]", "FS [k-map] [pocket area]"]
    assert len(L.rows()) == rows + 2
    json.dumps(found)                                  # plain types only
    plain = L.fermi_pocket("FS [k-map]", synthetic.CENTRE, 0.1, 0.6,
                           energy=-0.05, recentre=False)
    assert "per_cell" not in plain and "mass" not in plain
    with pytest.raises(ValueError, match="k-map"):
        L.fermi_pocket("map1", (0, 0), 1, 5)
    with pytest.raises(ValueError, match="no contour"):
        L.fermi_pocket("FS [k-map]", (0.0, 0.0), 0.02, 0.08, energy=-0.05)
    assert "pocket" in {tool["action"] for tool in L.tools()}


def test_fs_correction_by_points_and_from_a_reference(program):
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    before = len(L.rows())
    out = L.fs_correction("cut1", points=[(-8, EF - 0.02), (0, EF), (8, EF - 0.02)])
    assert len(L.rows()) == before + 1 and "FS corr" in out["row"]
    assert out["points"] == 3 and out["coefficients"][0] < 0
    # only a row whose Fermi edge has been fitted is a reference
    with pytest.raises(ValueError, match="fitted"):
        L.fs_correction("map1", reference="cut1", mode="offset")
    L.fermi_edge("cut1", energy_window=(16.3, 16.6), temperature=30)
    with pytest.raises(ValueError, match="channel-by-channel"):
        L.fs_correction("map1", reference="cut1", mode="channels")
    out = L.fs_correction("map1", reference="cut1", mode="offset",
                          new_name="map1 on E-E_F")
    assert out["row"] == "map1 on E-E_F" and out["mode"] == "offset"
    axes = L.describe(out["row"])["axes"]
    assert axes[2]["min"] < 0 < axes[2]["max"]
    with pytest.raises(ValueError, match="either points"):
        L.fs_correction("cut1")


def test_exp_log_logs_rows_and_files_on_disk(program, tmp_path):
    import csv
    from arpes_viewer.ui.common.live import Live
    from arpes_viewer.loader.native import save_dataset
    from arpes_viewer.tools.output import explog as EL
    L = Live(program)
    with pytest.raises(ValueError, match="not set up"):
        L.exp_log("cut1")
    EL.save_settings(EL.Settings(str(tmp_path), "log.csv", EL.Template(
        [EL.Column("File Name", "@stem"), EL.Column("Data Type", "@kind")],
        delimiter=",", decimal="."), configured=True))
    files = []
    for name in ("b", "a"):
        path = str(tmp_path / f"{name}.nxs")
        save_dataset(path, [{"name": name, "kind": "cut", "axes": (SLIT, EKIN),
                             "value": np.ones((SLIT.size, EKIN.size)),
                             "labels": {"x": "Angle", "y": "E"}, "info": {}}])
        files.append(path)
    done = L.exp_log("map1", files=files)
    assert done["written"] == 3 and done["path"].endswith("log.csv")
    with open(tmp_path / "log.csv", encoding="utf-8-sig") as handle:
        rows = list(csv.reader(handle))
    assert rows == [["File Name", "Data Type"], ["map1", "Map"],
                    ["a", "Cut"], ["b", "Cut"]]


def test_per_point_values_of_a_scan(program, tmp_path):
    """L.per_point: the values recorded at every point, as Experiment info's
    Per-point values window; none for data that recorded none."""
    import h5py
    from arpes_viewer.ui.common.live import Live
    from test.loaders.test_antares_per_point import TC, _recorded_map
    path = tmp_path / "map.nxs"
    _recorded_map(str(path))
    L = Live(program)
    [added] = L.add_files(str(path))["added"]
    table = L.per_point(added)
    assert table["columns"][:3] == ["point", "deflx", TC] and table["points"] == 3
    assert table["values"][TC] == [20.0, 21.0, 22.5]
    assert L.per_point("cut1")["columns"] == []


def test_extract_cut_and_fit_peaks(program):
    """L.extract_cut takes constant-axis and arbitrary cuts from a 3-D map;
    L.fit_peaks fits single-MDC peaks and computes two-peak separation."""
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    # Constant-axis slit cut from angle map
    slit_cut = L.extract_cut("map1", axis=0, value=0.0, half_width=1.0)
    assert L.describe(slit_cut)["kind"] == "cut"
    assert L.data(slit_cut).values.shape == (SLIT.size, EKIN.size)
    # Arbitrary path cut from k-map
    kmap = L.map_to_k("map1")
    arb = L.extract_cut(kmap, points=[(-0.1, -0.1), (0.1, 0.1)])
    assert L.describe(arb)["kind"] == "cut"
    assert L.data(arb).values.ndim == 2
    # Two-peak MDC fit via fit_peaks
    k = np.linspace(-1.0, 1.0, 201)
    e = np.linspace(-0.5, 0.1, 61)
    g = 0.06
    mdc = 100.0 * (g / 2) ** 2 / ((k + 0.35) ** 2 + (g / 2) ** 2) \
        + 80.0 * (g / 2) ** 2 / ((k - 0.15) ** 2 + (g / 2) ** 2) + 5.0
    img = np.tile(mdc[:, None], (1, e.size))
    row = L.add("two_peak", "cut", [k, e], img, labels=["k (Å⁻¹)", "E - E_F (eV)"])
    fit = L.fit_peaks(row, along="k", centres=[-0.33, 0.17],
                      ranges={"energy": [-0.12, -0.08]}, fit_range=[-0.8, 0.6],
                      width=0.07)
    assert fit["success"] and len(fit["peaks"]) == 2
    assert fit["peaks"][0]["centre"] == pytest.approx(-0.35, abs=0.01)
    assert fit["peaks"][1]["centre"] == pytest.approx(0.15, abs=0.01)
    assert fit["delta"] == pytest.approx(0.50, abs=0.01)
    assert fit["delta_error"] >= 0.0


def test_mixed_figure_batch_panel_set_annotations_and_bz_labels(program, tmp_path):
    """Mixed map+cut+XY figure composition, batch panel_set with panel_title,
    panel_annotate (lines/texts/arrows/overlays), and zone_color/zone_labels."""
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    kmap = L.map_to_k("map1")
    L.bz_overlay(kmap, space_group=221, a=3.0)

    # BZ labels inherit zone_color when specified, and zone_labels=False hides them
    fig_black = L.slice_series(kmap, values=[16.45], cols=1, colormap="blue",
                               flip=True, zone_color="#000000", title="bz_black")
    win_black = L._figure("bz_black")
    assert all(t.color == "#000000" for t in win_black.figure.panels[0].texts)
    fig_nolab = L.slice_series(kmap, values=[16.45], cols=1, zone_labels=False,
                               title="bz_nolab")
    assert fig_nolab["panels"][0]["texts"] == 0

    # slice_grid gives a helpful error on a 2-D cut
    with pytest.raises(ValueError, match="figure_from"):
        L.slice_grid(["cut1"], values=[16.4])

    # figure_from accepts a list argument
    fig = L.figure_from(["cut1", "cut1"], title="mixed_fig")
    assert len(fig["panels"]) == 2
    # Insert a map slice as panel (a) spanning 2 rows, and append a blank XY panel
    fig = L.figure_add_panel("mixed_fig", name=kmap, axis=2, value=16.45,
                             colormap="blue", flip=True, zone_color="#000000",
                             span=(2, 1), position=0, panel_title="16.45 eV")
    assert len(fig["panels"]) == 3 and fig["panels"][0]["title"] == "16.45 eV"
    fig = L.figure_add_panel("mixed_fig", name="", panel_title="Delta k vs T")
    assert len(fig["panels"]) == 4 and fig["panels"][3]["kind"] == "stack"

    # Batch panel_set + panel_title (string and per-panel list; no collision with figure window title)
    fig = L.panel_set("mixed_fig", index=[1, 2], colormap="blue", flip=True,
                      panel_title=["LH", "LV"],
                      colorbar=True, colorbar_position="below",
                      colorbar_ends="high-low")
    assert fig["panels"][1]["colorbar"] is True
    assert fig["panels"][1]["colorbar_position"] == "below"
    assert fig["panels"][1]["colorbar_ends"] == "high-low"
    assert [fig["panels"][1]["title"], fig["panels"][2]["title"]] == ["LH", "LV"]

    # figure_arrange followed by figure_style(width_mm=180) automatically reflows frames
    arranged = L.figure_arrange("mixed_fig", rows=2, cols=3)
    right_before = max(p["frame_mm"][0] + p["frame_mm"][2] for p in arranged["panels"])
    widened = L.figure_style("mixed_fig", width_mm=180.0, font_pt=8.0)
    right_after = max(p["frame_mm"][0] + p["frame_mm"][2] for p in widened["panels"])
    assert right_after > right_before + 40.0

    # panel_annotate: reference line, text, arrow, and error-bar scatter overlay
    fig = L.panel_annotate(
        "mixed_fig", index=0,
        lines=[{"axis": "x", "value": 0.0, "color": "#d62020", "style": "solid"}],
        texts=[{"x": 0.0, "y": 0.0, "text": "Γ", "color": "#000000", "bold": True}],
        arrows=[{"x0": -0.1, "y0": 0.0, "x1": 0.1, "y1": 0.0, "color": "#000000"}])
    assert fig["panels"][0]["lines"] == 1 and fig["panels"][0]["arrows"] == 1
    fig = L.panel_annotate(
        "mixed_fig", index=3,
        overlays=[{"xs": [15, 50, 80, 120], "ys": [0.21, 0.19, 0.18, 0.17],
                   "y_errors": [0.002, 0.002, 0.002, 0.002],
                   "marker": "o", "line": False, "color": "#1f4fa8"}])
    assert fig["panels"][3]["overlays"] == 1
    assert fig["panels"][3]["x_range"][0] < 15 and fig["panels"][3]["x_range"][1] > 120
    # figure_render creates missing parent directories automatically
    rendered = L.figure_render("mixed_fig", str(tmp_path / "nested" / "mixed.png"), dpi=100)
    assert os.path.exists(rendered["png"])


def test_batch_process_cuts_fermi_warning_journal_and_quick_help(program, tmp_path):
    """L.help('quick'), fermi_edge wide-axis warning, batch_process_cuts, and
    figure_style(journal=...) all work end to end."""
    from arpes_viewer.ui.common.live import Live
    L = Live(program)
    quick = L.help("quick")
    assert len(quick) < 5000 and "batch_process_cuts" in quick and "RdBu_r" in quick

    # Wide energy axis (>0.6 eV) with energy_window=None emits a warning
    wide_e = np.linspace(15.5, 16.8, 260)
    wide_cut = np.tile(_edge(wide_e), (SLIT.size, 1))
    wide_row = L.add("wide_cut", "cut", [SLIT, wide_e], wide_cut,
                     labels=["Angle (°)", "Kinetic energy (eV)"],
                     info={"temperature": 20.0})
    fit = L.fermi_edge(wide_row, energy_window=None, temperature=20.0)
    assert "warning" in fit and "energy_window" in fit["warning"]

    # batch_process_cuts runs Fermi fit + cut_to_k in one call and writes PNGs
    batch = L.batch_process_cuts(
        ["cut1", wide_row], deflector_deg=0.0,
        picture_dir=str(tmp_path / "fermi_pics"))
    assert len(batch["rows"]) == 2
    assert len(batch["results"]) == 2
    assert all(os.path.isfile(r["picture"]) for r in batch["results"])
    assert batch["ef_spread_meV"] >= 0.0

    # figure_style(journal=...) applies preset width_mm and font_pt
    fig = L.figure_from(batch["rows"], title="journal_fig")
    styled = L.figure_style("journal_fig", journal="nature_2col")
    assert styled["page_mm"][0] == pytest.approx(183.0, abs=0.5)
    assert styled["font_pt"] == 7.0
    overridden = L.figure_style("journal_fig", journal="prb_1col", font_pt=9.0)
    assert overridden["page_mm"][0] == pytest.approx(85.725, abs=0.5)
    assert overridden["font_pt"] == 9.0
    L.close("journal_fig")


def test_assistant_profiles_templates_and_step_preview(program, tmp_path, monkeypatch):
    """MCP model-tier selector (full/small/nano), quick ARPES task templates,
    and PNG thumbnail preview in Section 4."""
    from PyQt5.QtGui import QImage, QColor
    from arpes_viewer.ui.common import assistant
    monkeypatch.setenv("ARPES_VIEWER_CONFIG_DIR", str(tmp_path / "config"))
    monkeypatch.setattr(program, "_agent_bridge", None, raising=False)
    monkeypatch.setattr(program, "_command_folder", None, raising=False)

    # mcp_settings and build_prompt for small / nano tiers
    small_cfg = json.loads(assistant.mcp_settings("small"))
    assert small_cfg["mcpServers"]["arpes-viewer"]["env"]["ARPES_VIEWER_MCP_TOOLS"] == "small"
    nano_prompt = assistant.build_prompt(
        "mcp", str(tmp_path), str(tmp_path / "out"), mcp_profile="nano")
    assert "--tools nano" in nano_prompt
    assert 'viewer_api_help("quick")' in nano_prompt
    assert "op_add_files" in nano_prompt

    # Dialog widgets: templates, profile persistence, and PNG step preview
    dialog = assistant.AssistantDialog(program)
    try:
        dialog.mode_mcp.setChecked(True)
        idx_nano = dialog.mcp_profile_combo.findData("nano")
        assert idx_nano >= 0
        dialog.mcp_profile_combo.setCurrentIndex(idx_nano)
        assert dialog.mcp_profile() == "nano"
        assert "--tools nano" in dialog.prompt()

        first_tmpl = next(iter(dialog.template_buttons.values()))
        first_tmpl.click()
        assert "Brillouin zone" in dialog.extra_edit.toPlainText()

        # Save settings and verify mcp_profile restores
        dialog._save()
        again = assistant.AssistantDialog(program)
        try:
            assert again.mode() == "mcp"
            assert again.mcp_profile() == "nano"
        finally:
            again.close()

        # Step PNG preview displays thumbnail when a step log mentions an existing PNG
        img_path = tmp_path / "preview_fig.png"
        img = QImage(64, 48, QImage.Format_RGB32)
        img.fill(QColor("#2ca6cd"))
        assert img.save(str(img_path), "PNG")
        dialog._update_step_preview(f"Rendered figure to {img_path}\n")
        assert not dialog._preview_box.isHidden()
        assert dialog.step_preview.pixmap() is not None
        assert not dialog.step_preview.pixmap().isNull()
        dialog._update_step_preview("plain text with no image")
        assert dialog._preview_box.isHidden()
    finally:
        bridge = getattr(program, "_agent_bridge", None)
        if bridge is not None:
            bridge.stop()
            program._agent_bridge = None
        dialog.close()


