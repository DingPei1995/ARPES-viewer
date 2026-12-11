"""ANTARES files written by ANTARES Python Control (srv11 / srv12,
acquisition/nexus_file.py of the ANTARES-srv repository): the beamline's
(COOX) layout, with every motor in every entry, the file's own record in its
attributes, and the EDCs of a scan that keeps no cut. COOX's files, which
have none of these, read as before."""
import h5py
import numpy as np
import pytest

from arpes_viewer.loader import registry
from arpes_viewer.loader.beamlines.antares import _read_fourd_info

DEFLX = np.array([-1.0, 0.0, 1.0])


def _map_entry(f, name="MapCut_0001", piezo_case=str.lower):
    """A deflector map as Python Control writes it, with the beamline's
    state at the start of the step."""
    g = f.create_group(name)
    g["title"] = "Map/Cut Scan (ANTARES Python Control)"
    g["start_time"] = "2026-12-02T10:00:00"
    mbs = g.create_group("ANTARES/MBSAcquisition_1")
    mbs["lens_mode"], mbs["pass_energy"], mbs["mode"] = "L4Ang0d8", "PE050", "Fixed"
    mbs["fix_energy"], mbs["center_ke"] = 95.0, 95.0
    mbs["step_time_ms"], mbs["n_scans"] = 100, 2
    ant = g["ANTARES"]
    ant["i12-m-c04-op-mono1/energy"] = 100.0
    ant["i12-m-cx1-ex-sample-mt_sz/position"] = 39.8
    ant["i12-m-cx1-ex-sample-mt_st/position"] = -2.5
    for axis, value in (("x", 150.0), ("y", 75.5), ("z", 10.0)):
        ant[f"i12-m-cx1-ex-pi/{piezo_case(axis)}"] = value
    ant["i12-m-cx1-ex-tc.2/temperature"] = -253.15
    ant["hu60/polarisation"] = "LH"
    sd = g.create_group("scan_data")
    sd["actuator_1_1"] = DEFLX
    sd["actuator_1_1"].attrs["long_name"] = "i12-m-cx1/ex/mbs/deflx"
    for key, value in zip(("data_04", "data_05", "data_06", "data_07", "data_08", "data_09"),
                          (90.0, 0.1, 91.1, -15.0, 1.0, 15.0)):
        sd[key] = np.full(DEFLX.size, value)
    sd["data_11"] = np.ones((DEFLX.size, 31, 12))
    return g


def test_the_positions_not_scanned_are_read(tmp_path):
    path = str(tmp_path / "S1_2026-12-02_10-00-00.nxs")
    with h5py.File(path, "w") as f:
        f.attrs.update({"state": "stopped", "creator": "ANTARES Python Control",
                        "setup": "zone_plate"})
        _map_entry(f)
    [row] = registry.list_entries(path)
    with registry.load(path, row["entry"]) as scan:
        assert scan.kind == "map"
        motors = scan.fourd_info
        assert motors["fine_x"] == 150.0 and motors["fine_y"] == 75.5
        assert motors["roughX"] == 39.8 and motors["roughY"] == -2.5
        info = scan.info
        assert info["MBS.center_ke"] == 95.0
        assert info["SampleTemperature_K"] == pytest.approx(20.0)
        assert info["HU60.polarisation"] == "LH"
        assert info["File.state"] == "stopped" and info["File.setup"] == "zone_plate"


def test_the_piezo_stage_is_read_in_either_letter_case(tmp_path):
    path = str(tmp_path / "upper.nxs")
    with h5py.File(path, "w") as f:
        _map_entry(f, piezo_case=str.upper)
    with h5py.File(path, "r") as f:
        motors = _read_fourd_info(f, "MapCut_0001")
    assert (motors["fine_x"], motors["fine_y"], motors["fine_z"]) == (150.0, 75.5, 10.0)


def test_a_coox_file_without_them_reads_as_before(tmp_path):
    """No piezo group, no file attributes, offsets subtracted."""
    path = str(tmp_path / "coox.nxs")
    with h5py.File(path, "w") as f:
        g = _map_entry(f)
        del g["ANTARES/i12-m-cx1-ex-pi"]
        g["ANTARES/i12-m-cx1-ex-sample-mt_sz/offset"] = 0.8
    with registry.load(path, "MapCut_0001") as scan:
        assert "fine_x" not in scan.fourd_info
        assert scan.fourd_info["roughX"] == pytest.approx(39.0)
        assert not any(key.startswith("File.") for key in scan.info)


def test_the_experiment_log_has_the_fixed_piezo_position(tmp_path, qapp):
    """The issue: PIX / PIY were empty in the log for a scan of anything
    else (a deflector map, S-Z / S-T)."""
    from arpes_viewer.tools.output import explog as EL
    from arpes_viewer.ui.viewers.widgets import NxsData
    path = str(tmp_path / "S1_map.nxs")
    with h5py.File(path, "w") as f:
        _map_entry(f)
    data = NxsData.acquire(path, "MapCut_0001")
    try:
        template = EL.antares_template()
        cells = dict(zip(template.headers(), EL.row(template, data)))
    finally:
        data.close()
    assert cells["PIX[um]"] == "150" and cells["PIY[um]"] == "75.5"
    assert cells["S-Z[mm]"] == "39.8" and cells["Polarization"] == "LH"
    assert cells["Deflector"] == "-1/1/1"


def test_the_plain_PI_group_of_a_deflector_cut_is_read(tmp_path, qapp):
    """A DeflX line scan (S2_2026-12-03_06-25-55) keeps the piezo stage in
    ``ANTARES/PI/PI_X`` / ``PI_Y`` / ``PI_Z``: the metadata and the log
    carry them."""
    from arpes_viewer.tools.output import explog as EL
    from arpes_viewer.ui.viewers.widgets import NxsData
    path = str(tmp_path / "S2_cut.nxs")
    with h5py.File(path, "w") as f:
        g = _map_entry(f)
        del g["ANTARES/i12-m-cx1-ex-pi"]
        for axis, value in (("X", 142.0), ("Y", 156.0), ("Z", 150.0)):
            g[f"ANTARES/PI/PI_{axis}"] = np.array([value])
    with h5py.File(path, "r") as f:
        motors = _read_fourd_info(f, "MapCut_0001")
    assert (motors["fine_x"], motors["fine_y"], motors["fine_z"]) == (142.0, 156.0, 150.0)
    data = NxsData.acquire(path, "MapCut_0001")
    try:
        template = EL.antares_template()
        cells = dict(zip(template.headers(), EL.row(template, data)))
    finally:
        data.close()
    assert cells["PIX[um]"] == "142" and cells["PIY[um]"] == "156"


def test_the_stage_group_wins_over_the_plain_PI_group(tmp_path):
    path = str(tmp_path / "both.nxs")
    with h5py.File(path, "w") as f:
        g = _map_entry(f)
        g["ANTARES/PI/PI_X"] = np.array([1.0])
    with h5py.File(path, "r") as f:
        assert _read_fourd_info(f, "MapCut_0001")["fine_x"] == 150.0


def _edc_scan(path, points=4):
    st = np.linspace(1.0, 2.5, 4)[:points]
    energy = np.linspace(90.0, 91.0, 11)
    edcs = np.outer(np.arange(1.0, points + 1), np.exp(-(energy - 90.5) ** 2))
    with h5py.File(path, "w") as f:
        g = f.create_group("MotorScan_0001")
        g["title"] = "Motor scan (ANTARES Python Control)"
        g.create_group("ANTARES/MBSAcquisition_1")
        sd = g.create_group("scan_data")
        sd["actuator_1_1"] = st[::-1]                 # scanned downwards
        sd["actuator_1_1"].attrs["long_name"] = "i12-m-cx1/ex/sample-mt_st/position"
        sd["data_01"] = edcs.sum(axis=1)[::-1]
        sd["data_01"].attrs["long_name"] = "total"
        own = g.create_group("pythoncontrol")
        own["edc"] = edcs[::-1]
        own["edc_energy"] = energy
    return st, energy, edcs


def test_the_edcs_of_a_scan_without_cut_open_as_a_cut(tmp_path):
    path = str(tmp_path / "edc.nxs")
    st, energy, edcs = _edc_scan(path)
    rows = registry.list_entries(path)
    assert [(r["entry"], r["kind"]) for r in rows] == [
        ("MotorScan_0001#edc", "Cut"), ("MotorScan_0001", "MDC")]
    with registry.load(path, "MotorScan_0001#edc") as scan:
        assert scan.kind == "cut" and scan.labels["x"] == "ST (mm)"
        np.testing.assert_allclose(scan.x, st)                  # ascending
        np.testing.assert_allclose(scan.y, energy)
        np.testing.assert_allclose(scan.value, edcs)
        assert scan.labels["y"].startswith("Energy")
    with registry.load(path, "MotorScan_0001") as curve:        # the total, as before
        assert curve.kind == "mdc"


def test_a_stopped_edc_scan_opens_with_the_points_measured(tmp_path):
    path = str(tmp_path / "edc_stopped.nxs")
    _edc_scan(path, points=2)
    with registry.load(path, "MotorScan_0001#edc") as scan:
        assert scan.value.shape == (2, 11)


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _phd_file(path, lens_mode=None):
    with h5py.File(path, "w") as f:
        for k, hv in enumerate((100.0, 100.1), start=1):
            g = f.create_group(f"Phd_{k:04d}")
            group = g.create_group("ANTARES/MBSAcquisition_1")
            if lens_mode:
                group["lens_mode"] = lens_mode
            g["ANTARES/i12-m-cx1-ex-pi/x"] = 42.0
            g["ANTARES/i12-m-c04-op-mono1/energy"] = hv
            mbs = g.create_group("MBS_0_0")
            mbs["Image32_1"] = np.ones((5, 6))
            for name, value in zip(("Escale_Min_1", "Escale_Mult_1", "Escale_Max_1", "Xscale_Min_1",
                                    "Xscale_Mult_1", "Xscale_Max_1"), (90.0, 0.1, 90.5, -2.0, 1.0, 2.0)):
                mbs[name] = value
            mbs["hv"] = hv


def test_a_photon_energy_scan_has_the_sample_position(tmp_path):
    path = str(tmp_path / "phd.nxs")
    _phd_file(path)
    [row] = registry.list_entries(path)
    with registry.load(path, row["entry"]) as scan:
        assert scan.kind == "kz_map" and scan.fourd_info["fine_x"] == 42.0
        assert scan.labels["k"] == "Angle along slit (\u00b0)"


def test_a_photon_energy_scan_in_the_spatial_lens_mode(tmp_path):
    path = str(tmp_path / "phd_spat.nxs")
    _phd_file(path, "L4MSpat5")
    [row] = registry.list_entries(path)
    with registry.load(path, row["entry"]) as scan:
        assert scan.kind == "kz_map" and scan.labels["k"] == "Position along slit (mm)"
        assert registry.k_conversion_problem(scan)


# -- the spatial lens mode (L4MSpat5): the slit axis is a position, not an angle

def _lens_entry(f, deflx, **fields):
    """A Map (several DeflX) or a Cut (one DeflX), with these fields in
    ANTARES/MBSAcquisition_1 (lens_mode, slit_axis, xscale_name)."""
    g = _map_entry(f)
    sd = g["scan_data"]
    del sd["actuator_1_1"]
    sd["actuator_1_1"] = np.asarray(deflx, dtype=float)
    sd["actuator_1_1"].attrs["long_name"] = "i12-m-cx1/ex/mbs/deflx"
    for key in ("data_04", "data_05", "data_06", "data_07", "data_08", "data_09"):
        value = float(sd[key][0])
        del sd[key]
        sd[key] = np.full(len(deflx), value)
    del sd["data_11"]
    sd["data_11"] = np.ones((len(deflx), 31, 12))
    mbs = g["ANTARES/MBSAcquisition_1"]
    for key, value in fields.items():
        if key in mbs:
            del mbs[key]
        mbs[key] = value
    return g


@pytest.mark.parametrize("fields", [
    {"lens_mode": "L4MSpat5", "slit_axis": "Position along slit (mm)", "xscale_name": "Y Position(mm)"},
    {"lens_mode": "L4MSpat5", "xscale_name": "Y Position(mm)"},
    {"lens_mode": "L4MSpat5"},                       # an older file: the lens mode alone
])
@pytest.mark.parametrize("deflx", [[-1.0, 0.0, 1.0], [0.0]])
def test_a_spatial_lens_mode_has_a_position_along_the_slit(tmp_path, fields, deflx):
    path = str(tmp_path / "spat.nxs")
    with h5py.File(path, "w") as f:
        _lens_entry(f, deflx, **fields)
    with registry.load(path, "MapCut_0001") as scan:
        slot = "k" if scan.kind == "map" else "x"
        assert scan.kind == ("map" if len(deflx) > 1 else "cut")
        assert scan.labels[slot] == "Position along slit (mm)"
        assert scan.info["SlitAxis"] == "Position along slit (mm)"
        if scan.kind == "map":
            assert scan.labels["x"].startswith("Angle, deflector")   # DeflX stays an angle
        problem = registry.k_conversion_problem(scan)
        assert problem and "spatial lens mode" in problem


@pytest.mark.parametrize("fields", [
    {"lens_mode": "L4Ang0d8"},
    {"lens_mode": "L4Ang0d8", "slit_axis": "Angle (deg)", "xscale_name": "Y Angle(Degrees)"},
])
def test_an_angle_lens_mode_reads_as_before(tmp_path, fields):
    path = str(tmp_path / "ang.nxs")
    with h5py.File(path, "w") as f:
        _lens_entry(f, [-1.0, 0.0, 1.0], **fields)
    with registry.load(path, "MapCut_0001") as scan:
        assert scan.labels["k"] == "Angle along slit (°)"
        assert "SlitAxis" not in scan.info
        assert registry.k_conversion_problem(scan) is None


# -- the Beamline scan of ANTARES Python Control (staff, 2026-12-11): any motor
#    of the beamline optics x any detectors, each detector a data_NN named by
#    its Tango attribute

DETECTORS = {"data_01": "i12-m-cx0/dt/vg.1-lima/image", "data_02": "i12-m-c08/dt/dtc_diode.1/value",
             "data_03": "i12-m-cx0/dt/dtc_diode.1/value"}


def _beamline_scan(path, two_d=False, coox=False):
    """As ANTARES Python Control writes it; ``coox``: the same layout without
    its ``creator`` attribute, as COOX's files have it."""
    with h5py.File(path, "w") as f:
        if not coox:
            f.attrs["creator"] = "ANTARES Python Control (acquisition/nexus_file.py)"
        g = f.create_group("BeamlineScan_0001")
        g["title"] = "Beamline scan (staff) (ANTARES Python Control)"
        g.create_group("ANTARES")
        sd = g.create_group("scan_data")
        if two_d:                                  # X slow = Grating Rx (2), Y fast = M1 (3)
            sd["actuator_1_1"] = np.array([0.0, 1.0, 2.0])
            sd["actuator_1_1"].attrs.update({"long_name": "i12-m-c02/op/mir1-mt_rz.1/position", "units": "UU"})
            sd["actuator_2_1"] = np.array([0.0, 1.0])
            sd["actuator_2_1"].attrs.update({"long_name": "i12-m-c04/op/mono1-mt_rx.1/position"})
            for key, name in DETECTORS.items():
                sd[key] = np.arange(6, dtype=float).reshape(2, 3)
                sd[key].attrs.update({"long_name": name, "recorded": "every point"})
        else:
            sd["actuator_1_1"] = np.array([0.0, 1.0, 2.0])
            sd["actuator_1_1"].attrs.update({"long_name": "i12-m-c08/op/wolt-mt_tz.1/position", "units": "UU"})
            for key, name in DETECTORS.items():
                sd[key] = np.array([1.0, 3.0, 2.0])
                sd[key].attrs.update({"long_name": name, "recorded": "every point"})


def test_a_beamline_scan_names_its_motor_and_detectors(tmp_path):
    path = str(tmp_path / "bl1.nxs")
    _beamline_scan(path)
    [row] = registry.list_entries(path)
    with registry.load(path, row["entry"]) as scan:
        assert scan.kind == "mdc"
        assert scan.labels["x"] == "M3Z (UU)"
        assert scan.info["curve.channels"].split("|") == ["MCP (CX0)", "Diode C05", "Diode CX0"]


def test_a_2d_beamline_scan_has_one_image_per_detector(tmp_path):
    path = str(tmp_path / "bl2.nxs")
    _beamline_scan(path, two_d=True)
    rows = registry.list_entries(path)
    titles = sorted(row["title"] for row in rows)
    assert [t.split(" against ")[0] for t in titles] == ["Diode C05", "Diode CX0", "MCP (CX0)"], titles
    with registry.load(path, rows[0]["entry"]) as scan:
        assert scan.kind == "cut"
        assert {scan.labels["x"], scan.labels["y"]} == {"M1 (A+B+C) (UU)", "Grating Rx"}
        assert registry.k_conversion_problem(scan)


def test_coox_files_keep_their_names_and_titles(tmp_path):
    """The beamline's names (Grating Rx, Diode CX0...) and the rows titled by
    sensor are for ANTARES Python Control's files only: a file without its
    creator attribute (COOX) reads exactly as before."""
    one, two = str(tmp_path / "coox1.nxs"), str(tmp_path / "coox2.nxs")
    _beamline_scan(one, coox=True)
    _beamline_scan(two, two_d=True, coox=True)
    [row] = registry.list_entries(one)
    with registry.load(one, row["entry"]) as scan:
        assert scan.labels["x"] == "wolt-mt_tz.1 (UU)"
        assert scan.info["curve.channels"].split("|") == ["vg.1-lima", "dtc_diode.1", "dtc_diode.1"] or \
            "Diode" not in scan.info["curve.channels"]
    rows = registry.list_entries(two)
    assert {row["title"] for row in rows} == {"Beamline scan (staff) (ANTARES Python Control)"}
    with registry.load(two, rows[0]["entry"]) as scan:
        assert "M1 (A+B+C)" not in scan.labels["x"] + scan.labels["y"]
