"""Values recorded at every scan point (ANTARES Python Control's "Data
format", 2026-12-07): datasets of ``scan_data`` marked ``recorded`` with the
Tango attribute as ``long_name`` -- ``[point]`` beside a map, ``[y][x]``
beside a spatial cube, ``[x][y]`` among the sensors of a two-motor scan --
and, in a photon-energy scan, the marked values of each frame's ANTARES
group. They become ``scan.per_point`` (a table, one row per point, for
Experiment info's "Per-point values"), one ``PerPoint.*`` info row each, and
the experiment log's temperature range. The scan itself reads as before, and
a COOX file has no table."""
import csv

import h5py
import numpy as np
import pytest

from arpes_viewer.loader import registry
from arpes_viewer.loader.beamlines.antares import PER_POINT_POSITIONS

from test.loaders.test_antares_pythoncontrol import DEFLX, _map_entry

TC = "i12-m-cx1/ex/tc.2/temperature"
RING = "ans/ca/machinestatus/current"


def _mark(dataset, name):
    dataset.attrs["long_name"] = name
    dataset.attrs["recorded"] = "every point (Data format)"


def _recorded_map(path):
    with h5py.File(path, "w") as f:
        g = _map_entry(f)
        sd = g["scan_data"]
        sd["data_13"] = np.array([20.0, 21.0, 22.5])
        _mark(sd["data_13"], TC)
        sd["data_14"] = np.array([450.0, 449.5, np.nan])   # a read that failed
        _mark(sd["data_14"], RING)


def test_a_map_has_its_per_point_table(tmp_path):
    path = str(tmp_path / "map.nxs")
    _recorded_map(path)
    [row] = registry.list_entries(path)
    with registry.load(path, row["entry"]) as scan:
        assert scan.kind == "map" and scan.value.shape[0] == DEFLX.size   # the map as before
        table = scan.per_point
        assert list(k for k in table if k != PER_POINT_POSITIONS) == ["point", "deflx", TC, RING]
        assert table[PER_POINT_POSITIONS] == 1
        assert list(table["point"]) == [1, 2, 3] and list(table["deflx"]) == list(DEFLX)
        assert list(table[TC]) == [20.0, 21.0, 22.5]
        assert scan.info[f"PerPoint.{TC}"].startswith("20..22.5")
        assert "2 points" in scan.info[f"PerPoint.{RING}"]
        # the single value of the start stays: Experiment info, the log's columns
        assert scan.info["SampleTemperature_K"] == pytest.approx(20.0)


def test_a_coox_file_has_no_table(tmp_path):
    path = str(tmp_path / "coox.nxs")
    with h5py.File(path, "w") as f:
        _map_entry(f)
    with registry.load(path, "MapCut_0001") as scan:
        assert scan.per_point == {} and not any(k.startswith("PerPoint.") for k in scan.info)


def test_a_spatial_scan_lists_its_points_in_the_order_measured(tmp_path):
    """[y][x] beside data_12; X the slow axis: rows (x0, y0), (x0, y1)..."""
    path = str(tmp_path / "spem.nxs")
    nx, ny = 3, 2
    with h5py.File(path, "w") as f:
        g = f.create_group("SPEM_0001")
        g.create_group("ANTARES/MBSAcquisition_1")
        sd = g.create_group("scan_data")
        sd["data_12"] = np.ones((ny, nx, 4, 5))
        sd["data_11"] = np.ones((ny, nx, 4))
        sd["data_01"] = np.ones((ny, nx, 5))
        for key, value in zip(("data_04", "data_05", "data_06", "data_07", "data_08", "data_09"),
                              (90.0, 0.1, 90.4, -2.0, 1.0, 1.0)):
            sd[key] = value
        for index, (name, first, step, last) in enumerate((("i12-m-cx1/ex/pi/X", 100.0, 1.0, 102.0),
                                                            ("i12-m-cx1/ex/pi/Y", 50.0, 1.0, 51.0)), 1):
            t = g.create_group(f"scan_config/trajectory/actuator_{index}_1")
            t["name"], t["from"], t["delta"], t["to"] = name, first, step, last
        temp = np.full((ny, nx), np.nan)
        temp[0, 0], temp[1, 0], temp[0, 1] = 20.0, 20.5, 21.0     # a scan stopped after 3 points
        sd["data_13"] = temp
        _mark(sd["data_13"], TC)
    with registry.load(path, "SPEM_0001") as scan:
        assert scan.kind == "spem_4d"
        table = scan.per_point
        positions = [k for k in table if k not in ("point", TC, PER_POINT_POSITIONS)]
        assert len(positions) == 2 and table[PER_POINT_POSITIONS] == 2
        x, y = (table[k] for k in positions)
        assert list(zip(x, y, table[TC])) == [(100.0, 50.0, 20.0), (100.0, 51.0, 20.5), (101.0, 50.0, 21.0)]
        assert list(table["point"]) == [1, 2, 3]


def test_a_photon_energy_scan_has_one_row_per_frame(tmp_path):
    path = str(tmp_path / "phd.nxs")
    with h5py.File(path, "w") as f:
        for k, (hv, temp) in enumerate(((100.0, 20.0), (100.1, 20.4)), start=1):
            g = f.create_group(f"Phd_{k:04d}")
            g.create_group("ANTARES/MBSAcquisition_1")
            g["ANTARES/i12-m-c04-op-mono1/energy"] = hv
            g["ANTARES/i12-m-cx1-ex-tc.2/temperature"] = temp
            _mark(g["ANTARES/i12-m-cx1-ex-tc.2/temperature"], TC)
            mbs = g.create_group("MBS_0_0")
            mbs["Image32_1"] = np.ones((5, 6))
            for name, value in zip(("Escale_Min_1", "Escale_Mult_1", "Escale_Max_1", "Xscale_Min_1",
                                    "Xscale_Mult_1", "Xscale_Max_1"), (90.0, 0.1, 90.5, -2.0, 1.0, 2.0)):
                mbs[name] = value
            mbs["hv"] = hv
    [row] = registry.list_entries(path)
    with registry.load(path, row["entry"]) as scan:
        assert scan.kind == "kz_map"
        assert list(scan.per_point["hv"]) == [100.0, 100.1] and list(scan.per_point[TC]) == [20.0, 20.4]


@pytest.fixture(scope="module")
def qapp():
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_the_experiment_log_writes_the_temperature_range(tmp_path, qapp):
    """T /K: first..last of the temperature recorded at every point (in K);
    a COOX file keeps its single value."""
    from arpes_viewer.tools.output import explog as EL
    from arpes_viewer.ui.viewers.widgets import NxsData
    path = str(tmp_path / "map.nxs")
    _recorded_map(path)
    coox = str(tmp_path / "coox.nxs")
    with h5py.File(coox, "w") as f:
        _map_entry(f)
    template = EL.antares_template()
    cells = {}
    for name, p in (("per_point", path), ("coox", coox)):
        data = NxsData.acquire(p, "MapCut_0001")
        try:
            cells[name] = dict(zip(template.headers(), EL.row(template, data)))
        finally:
            data.close()
    assert cells["per_point"]["T /K"] == "293.15..295.65"
    assert cells["coox"]["T /K"] == "20"
    assert EL.first_last([290.0, 291.0, 292.0]) == "290..292"      # never start/stop/step
    assert EL.first_last([290.0, 290.0]) == "290"


def test_the_per_point_window_and_its_csv(tmp_path, qapp):
    from arpes_viewer import app
    from arpes_viewer.ui.launcher.main_window import PerPointWindow
    path = str(tmp_path / "map.nxs")
    _recorded_map(path)
    with registry.load(path, "MapCut_0001") as scan:
        table = scan.per_point
    window = PerPointWindow()
    window.fill("map.nxs", table)
    assert window.Table.rowCount() == 3 and window.Table.columnCount() == 4
    assert [window.Table.horizontalHeaderItem(c).text() for c in range(4)] == ["point", "deflx", TC, RING]
    assert window.Table.item(2, 2).text() == "22.5" and window.Table.item(2, 3).text() == "nan"
    out = str(tmp_path / "per_point.csv")
    app.write_per_point_csv(out, window.columns)
    with open(out, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    assert rows[0] == ["point", "deflx", TC, RING] and rows[1][:3] == ["1", "-1", "20"]
