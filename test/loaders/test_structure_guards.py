"""Data that is not an angle-resolved cut or map -- an image against two
motors, EDCs against motors, a detector image, a constant-energy or spatial
slice -- is refused by the tools that need an emission angle (k conversion)
or an energy axis (the Fermi-edge tools); ANTARES cuts and maps, old and new,
are not."""
import json

import h5py
import numpy as np
import pytest

from arpes_viewer.loader import registry
from arpes_viewer.loader.scan import NxsScan

NX, NY = 3, 4                       # outer (x), inner (y)
ENERGY = np.linspace(90.0, 91.0, 11)


def _edc_map_file(path, flat=False, shuffled=False):
    """An EDC-based SPEM as ANTARES Python Control writes it: the motors in
    scan_data (actuator_1_1 the fast one), the counts and the motors'
    read-backs as sensors, the EDCs [x][y][energy] -- or, in the first
    files, flat in the order measured with each point's ix / iy in
    record_json."""
    xs = np.linspace(-1.0, 1.0, NX)
    ys = np.linspace(10.0, 13.0, NY)
    edcs = np.arange(NX * NY * ENERGY.size, dtype=float).reshape(NX, NY, ENERGY.size)
    with h5py.File(path, "w") as f:
        g = f.create_group("MotorScan_0001")
        g.create_group("ANTARES/MBSAcquisition_1")
        sd = g.create_group("scan_data")
        sd["actuator_1_1"] = ys
        sd["actuator_1_1"].attrs["long_name"] = "i12-m-cx1/ex/pi/y"
        sd["actuator_2_1"] = xs
        sd["actuator_2_1"].attrs["long_name"] = "i12-m-cx1/ex/pi/x"
        for key, name, values in (("data_01", "total", edcs.sum(axis=2)),
                                  ("data_02", "x_read", np.tile(xs[:, None], (1, NY))),
                                  ("data_03", "y_read", np.tile(ys, (NX, 1)))):
            sd[key] = values
            sd[key].attrs["long_name"] = name
        own = g.create_group("pythoncontrol")
        own["edc_energy"] = ENERGY
        if not flat:
            own["edc"] = edcs
        else:
            places = [(i, j) for i in range(NX) for j in range(NY)]
            if shuffled:
                places = places[::-1]
            own["edc"] = np.array([edcs[i, j] for i, j in places])
            own["record_json"] = [json.dumps({"ix": i, "iy": j}) for i, j in places]
    return xs, ys, edcs


@pytest.mark.parametrize("flat,shuffled", [(False, False), (True, False), (True, True)])
def test_an_edc_based_spem_is_an_x_y_energy_map(tmp_path, flat, shuffled):
    path = str(tmp_path / "edc_map.nxs")
    xs, ys, edcs = _edc_map_file(path, flat, shuffled)
    rows = registry.list_entries(path)
    entries = {r["entry"]: r["kind"] for r in rows}
    assert entries["MotorScan_0001#edc"] == "Map"
    with registry.load(path, "MotorScan_0001#edc") as scan:
        assert scan.kind == "map" and scan.info["axis0.role"] == "position"
        np.testing.assert_allclose(scan.x, xs)
        np.testing.assert_allclose(scan.k, ys)
        np.testing.assert_allclose(scan.z, ENERGY)
        np.testing.assert_allclose(np.asarray(scan.value), edcs)
        assert registry.k_conversion_problem(scan)
        assert registry.energy_axis_problem(scan) is None      # it has energies


def test_the_motor_read_backs_are_not_listed_as_images(tmp_path):
    path = str(tmp_path / "edc_map.nxs")
    _edc_map_file(path)
    sensors = [r["entry"] for r in registry.list_entries(path) if "#data_" in r["entry"]]
    assert sensors == ["MotorScan_0001#data_01"]


def test_sensor_images_and_edc_cuts_are_refused(tmp_path):
    path = str(tmp_path / "edc_map.nxs")
    _edc_map_file(path)
    with registry.load(path, "MotorScan_0001#data_01") as image:
        assert registry.k_conversion_problem(image)
        assert registry.energy_axis_problem(image)


def _scan(kind, info=None, x_label="Angle (deg)"):
    scan = NxsScan(kind=kind, filename_prefix="")
    scan.info.update(info or {})
    scan.labels = {"x": x_label, "y": "Kinetic energy (eV)"}
    return scan


def test_what_says_nothing_is_an_angle_resolved_measurement():
    assert registry.k_conversion_problem(_scan("cut")) is None
    assert registry.k_conversion_problem(_scan("map")) is None
    assert registry.energy_axis_problem(_scan("cut")) is None


@pytest.mark.parametrize("info,x_label", [
    ({"scan.no_angle_axis": "EDCs against a motor"}, "Angle (deg)"),
    ({"scan.no_energy_axis": "both axes are angles"}, "Angle (deg)"),
    ({}, "X (mm)"), ({}, "Detector X (px)"), ({}, "PIX (µm)")])
def test_a_cut_without_an_angle_or_energy_axis_is_refused(info, x_label):
    assert registry.k_conversion_problem(_scan("cut", info, x_label))


def test_a_map_whose_first_axis_is_a_position_is_refused():
    assert registry.k_conversion_problem(_scan("map", {"axis0.role": "position"}))


def test_saved_slices_say_what_their_axes_are_not():
    from arpes_viewer.ui.viewers.windows import slice_source_info
    contour = _scan("cut", slice_source_info({}, "ConstE_contour"))
    assert registry.k_conversion_problem(contour) and registry.energy_axis_problem(contour)
    spatial = _scan("cut", slice_source_info({}, "SpatialMap"))
    assert spatial.info["scan.no_angle_axis"] and registry.energy_axis_problem(spatial)
    slit = _scan("cut", slice_source_info({"axis0.role": "angle"}, "Slit_vs_E"))
    assert registry.k_conversion_problem(slit) is None
    # a slice keeps its source's flags
    edc = _scan("cut", slice_source_info({"scan.no_angle_axis": "EDCs"}, "Slit_vs_E"))
    assert registry.k_conversion_problem(edc) == "EDCs"


def test_the_agent_refuses_too(tmp_path):
    from arpes_viewer.agent.workspace import Workspace
    path = str(tmp_path / "edc_map.nxs")
    _edc_map_file(path)
    ws = Workspace()
    image = ws.open(path, "MotorScan_0001#data_01")
    ident = image["id"]
    with pytest.raises(ValueError):
        ws.convert_cut(ident)
    with pytest.raises(ValueError):
        ws.fermi_edge(ident)
    edc_map = ws.open(path, "MotorScan_0001#edc")
    ident = edc_map["id"]
    with pytest.raises(ValueError):
        ws.convert_map(ident)


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_the_program_opens_the_edc_map_and_the_edc_cut(tmp_path, qapp):
    from arpes_viewer.ui.viewers.widgets import NxsData
    from arpes_viewer.ui.viewers import windows
    path = str(tmp_path / "edc_map.nxs")
    _edc_map_file(path)
    for entry, kind in (("MotorScan_0001#edc", "map"), ("MotorScan_0001#data_01", "cut")):
        data = NxsData.acquire(path, entry)
        assert data.kind == kind
        window = windows.open_viewer(data, entry, "gray", False)
        assert window is not None
        window.close()
        if kind == "cut":
            assert windows.cut_k_conversion_blocked(data)


def test_an_antares_cut_is_still_convertible(tmp_path, qapp):
    from arpes_viewer.ui.viewers.widgets import NxsData
    from arpes_viewer.ui.viewers import windows
    path = str(tmp_path / "cut.nxs")
    with h5py.File(path, "w") as f:
        g = f.create_group("MapCut_0001")
        g.create_group("ANTARES/MBSAcquisition_1")
        sd = g.create_group("scan_data")
        sd["actuator_1_1"] = np.array([0.0])
        sd["actuator_1_1"].attrs["long_name"] = "i12-m-cx1/ex/mbs/deflx"
        for key, value in zip(("data_04", "data_05", "data_06", "data_07", "data_08", "data_09"),
                              (90.0, 0.1, 91.1, -15.0, 1.0, 15.0)):
            sd[key] = np.full(1, value)
        sd["data_11"] = np.ones((1, 31, 12))
    [row] = registry.list_entries(path)
    data = NxsData.acquire(path, row["entry"])
    try:
        assert data.kind == "cut"
        assert windows.cut_k_conversion_blocked(data) is None
        assert registry.energy_axis_problem(data.scan) is None
    finally:
        data.close()
