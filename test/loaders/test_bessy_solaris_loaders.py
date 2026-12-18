"""The BESSY One Cube / One Square and SOLARIS URANOS (Scienta SES) readers.

The files are built here as SES writes them, with the headers of the
uploads in ``for loader/BESSY`` and ``for loader/SOLARIS``: Igor waves
whose note is the SES header, the deflector-map zip, and the multi-region
text export. Where the uploaded header dumps are present, waves are also
built from them directly -- their own note, their own scan axes -- with a
tiny angle and energy range, so the run-mode tables are read exactly as
they were written.
"""
import os
import re
import zipfile

import numpy as np
import pytest

from arpes_viewer.loader import registry
from arpes_viewer.loader.formats import ses
from test.loaders.test_maxiv_loader import _cube, _write_ibw

NA, NE = 5, 6
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
UPLOADS = os.path.join(ROOT, "for loader")


def _note(location, instrument, manipulator, run_mode=(), scale="Kinetic",
          hv=100.0):
    lines = ["[SES]", "Version=1.2.5", "Region Name=scan",
             "Lens Mode=DA30L_01", "Pass Energy=20",
             f"Excitation Energy={hv}", f"Energy Scale={scale}",
             "Acquisition Mode=Fixed", "Spectrum Name=scan",
             f"Instrument={instrument}", f"Location={location}",
             "Sample=S", "Date=2025-12-19", "Time=10:47:29",
             "[Run Mode Information]", *run_mode, "",
             "[User Interface Information]", "[Manipulator]", *manipulator,
             ""]
    return "\r".join(lines)


def _cube_note(**kwargs):
    return _note("Scienta", "DA30L_8000-11623", ["Z=0.090", "Polar=0.000"],
                 **kwargs)


def _square_note(**kwargs):
    return _note("ARPES 1^2", "R8000-8ES202",
                 ["P-Axis=-6.800", "R-Axis=0.000", "Z-Axis=90.598"], **kwargs)


def _uranos_note(**kwargs):
    return _note("URANOS", "VLeed-12609",
                 ["X:=1.800", "Y:=1.300", "Z:=3.030", "R1:=90.000",
                  "R2:=0.000", "R3:=0.000"], **kwargs)


def _cut(path, note):
    _write_ibw(path, _cube((NA, NE)), (116.5, -17.6), (0.003, 0.0456),
               ("Kinetic Energy [eV]", "Y-Scale [deg]"), note)


# --------------------------------------------------------------------------
# Telling the beamlines apart
# --------------------------------------------------------------------------
@pytest.mark.parametrize("note, name", [
    (_cube_note(), "BESSY One Cube"),
    (_square_note(), "BESSY One Square"),
    (_uranos_note(), "SOLARIS URANOS"),
    (_note("Bloch", "DA30L", ["X=0"]), "MAX IV Bloch"),
])
def test_cut_is_claimed_by_its_beamline(tmp_path, note, name):
    path = str(tmp_path / "cut.ibw")
    _cut(path, note)
    assert registry.detect(path).name == name
    scan = registry.load(path)
    assert scan.kind == "cut" and scan.info["facility"] == name
    np.testing.assert_array_equal(np.asarray(scan.value), _cube((NA, NE)))


def test_one_cube_is_also_told_by_its_location(tmp_path):
    path = str(tmp_path / "cut.ibw")
    _cut(path, _note("BESSY 1^3", "DA30L", ["Z=0"]))
    assert registry.detect(path).name == "BESSY One Cube"


# --------------------------------------------------------------------------
# One Cube
# --------------------------------------------------------------------------
def test_one_cube_photon_energy_scan(tmp_path):
    """Binding energy, Delta < 0, hv in the layers: a kz map on E - E_F."""
    path = str(tmp_path / "kz.ibw")
    data = _cube((3, NA, NE))
    run_mode = ["Name=CIS", "Point 1=20 eV", "Point 2=22 eV", "Point 3=24 eV"]
    _write_ibw(path, data, (5.7628, -19.23, 20.0), (-0.001368, 0.0905, 2.0),
               ("Binding Energy [eV]", "Y-Scale [deg]",
                "Photon Energy [eV]"),
               _cube_note(run_mode=run_mode, scale="Binding", hv=20.0))
    assert registry.detect(path).name == "BESSY One Cube"
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "kz map"
    scan = registry.load(path)
    assert scan.kind == "kz_map"
    np.testing.assert_allclose(scan.x, [20, 22, 24])
    np.testing.assert_allclose(scan.z, -(5.7628 - 0.001368 * np.arange(NE)))
    np.testing.assert_array_equal(scan.value, data)


def _zip(path, note, data, depth_label="Thetay [deg]"):
    depth, height, width = data.shape
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("viewer.ini", "\r\n".join([
            "[viewer.region_1]", "ini_path=qmap.ini", "name=qmap",
            "channel_list=channel_0", "[viewer]", "name=SES 3D Viewer",
            "region_list=region_1", "current_region=region_1",
            "[viewer.region_1.channel_0]", f"width={width}",
            f"height={height}", f"depth={depth}", "name=qmap",
            "path=Spectrum_qmap.bin"]))
        z.writestr("Spectrum_qmap.ini", "\r\n".join([
            "[spectrum]", f"width={width}", f"height={height}",
            f"depth={depth}", "byteperpoint=4", "widthoffset=49.236520",
            "widthdelta=0.001368", "heightoffset=-19.230769",
            "heightdelta=0.090498", "depthoffset=-15.000000",
            "depthdelta=0.500000", "widthlabel=Energy [eV]",
            "heightlabel=Thetax [deg]", f"depthlabel={depth_label}",
            "name=qmap"]))
        z.writestr("qmap.ini", note.replace("\r", "\r\n"))
        z.writestr("Spectrum_qmap.bin",
                   np.ascontiguousarray(data, "<f4").tobytes())


@pytest.mark.parametrize("note, name", [(_cube_note(), "BESSY One Cube"),
                                        (_uranos_note(), "SOLARIS URANOS")])
def test_deflector_map_zip(tmp_path, note, name):
    path = str(tmp_path / "qmap.zip")
    data = _cube((4, NA, NE))
    _zip(path, note, data)
    assert registry.detect(path).name == name
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "Map"
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "map" and registry.role_is_angle(scan)
    np.testing.assert_allclose(scan.x, -15 + 0.5 * np.arange(4))
    np.testing.assert_array_equal(np.asarray(scan.value), data)
    assert scan.info["facility"] == name


# --------------------------------------------------------------------------
# One Square
# --------------------------------------------------------------------------
def test_one_square_polar_map(tmp_path):
    """Layers labelled ``Point [deg]``; the run-mode table (here with every
    value on a line of its own, as in the upload) lists a running number and
    the ``P-Axis`` readback, which repeats the wave's own axis -- so the map
    is over the polar angle and can go to k."""
    polar = -15 + 0.5 * np.arange(4)
    rows = ["Point [deg]", "P-Axis", "R-Axis", "Z-Axis"]
    for i, p in enumerate(polar):
        rows += [str(i + 1 if i == 0 else i + 2), f"{p:.3f}", "0.000",
                 "0.000"]
    path = str(tmp_path / "map.ibw")
    data = _cube((4, NA, NE))
    _write_ibw(path, data, (97.97, -17.58, -15.0), (0.0015, 0.0456, 0.5),
               ("Kinetic Energy [eV]", "Y-Scale [deg]", "Point [deg]"),
               _square_note(run_mode=rows))
    assert registry.detect(path).name == "BESSY One Square"
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "Map"
    scan = registry.load(path)
    assert scan.kind == "map" and registry.role_is_angle(scan)
    assert scan.labels["x"].startswith("Polar")
    np.testing.assert_allclose(scan.x, polar)


def test_one_square_manipulator_scan_is_spatial(tmp_path):
    """``Point`` steps the polar (P-Axis), ``Position`` steps Z: two motors,
    so a spatial scan, the slow one first."""
    points = -0.5 + 0.1 * np.arange(4)
    positions = -0.2 + 0.1 * np.arange(3)
    rows = ["Name=Manipulator Scan", "Position [mm]", "Point [deg]",
            "P-Axis", "R-Axis", "Z-Axis"]
    for z in positions:
        for p in points:
            rows += [f"{z:.3f}", f"{p:.3f}", f"{p:.3f}", "0.000", f"{z:.3f}"]
    path = str(tmp_path / "scan2D.ibw")
    data = _cube((3, 4, NA, NE))
    _write_ibw(path, data, (91.97, -17.58, -0.5, -0.2),
               (0.0015, 0.0456, 0.1, 0.1),
               ("Kinetic Energy [eV]", "Y-Scale [deg]", "Point [deg]",
                "Position [mm]"), _square_note(run_mode=rows))
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "SPEM"
    scan = registry.load(path)
    assert scan.kind == "spem_4d"
    np.testing.assert_allclose(scan.y, positions)
    np.testing.assert_allclose(scan.x, points)
    assert scan.labels["y"] == "Z (mm)"
    assert scan.labels["x"].startswith("Polar")
    np.testing.assert_array_equal(np.asarray(scan.value4d), data)


# --------------------------------------------------------------------------
# URANOS
# --------------------------------------------------------------------------
@pytest.mark.parametrize("separator", ["\x0b", "\r"])
def test_uranos_spatial_scan_takes_its_axes_from_the_motors(tmp_path,
                                                            separator):
    """SES numbers the points ``1, 2, 3 ...`` (``[au]``); the motors that
    move along each dimension -- ``X:`` fast, ``Y:`` slow -- give the real
    positions."""
    xs = 1.2 + 0.16 * np.arange(4)
    ys = 0.6 + 0.16 * np.arange(3)
    header = ["Position [au]", "Point [au]", "X:", "Y:", "Z:", "R1:", "R2:",
              "R3:"]
    rows = [separator.join(header)]
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            rows.append(separator.join(
                f"{v:.3f}" for v in (j + 1, i + 1, x, y, 3.03, 90, 4, 0)))
    path = str(tmp_path / "2D_scan.ibw")
    data = _cube((3, 4, NA, NE))
    _write_ibw(path, data, (43.11, -15.04, 1.0, 1.0),
               (0.0008, 0.055, 1.0, 1.0),
               ("Kinetic Energy [eV]", "Y-Scale [deg]", "Point [au]",
                "Position [au]"),
               _uranos_note(run_mode=["Name=Manipulator Scan"] + rows))
    assert registry.detect(path).name == "SOLARIS URANOS"
    scan = registry.load(path)
    assert scan.kind == "spem_4d"
    np.testing.assert_allclose(scan.x, xs)
    np.testing.assert_allclose(scan.y, ys)
    assert scan.labels["x"] == "X (mm)" and scan.labels["y"] == "Y (mm)"
    np.testing.assert_array_equal(np.asarray(scan.value4d), data)


def _write_text(path, regions, location="Solaris"):
    """SES 1.3.1 text export: ``regions`` is ``[(hv, energy, angle,
    values (angle, energy))]``."""
    lines = ["[Info]", "Number of Regions=%04d" % len(regions),
             "Version=1.3.1", ""]
    for n, (hv, e, a, v) in enumerate(regions, start=1):
        lines += [f"[Region {n}]", f"Region Name=Region_{n - 1}",
                  "Dimension 1 name=Kinetic Energy [eV]",
                  f"Dimension 1 size={len(e)}",
                  "Dimension 1 scale=" + " ".join(f"{x:.6g}" for x in e),
                  "Dimension 2 name=Y-Scale [deg]",
                  f"Dimension 2 size={len(a)}",
                  "Dimension 2 scale=" + " ".join(f"{x:.6g}" for x in a),
                  "", f"[Info {n}]", f"Region Name=Region_{n - 1}",
                  "Lens Mode=DA30L_01", "Pass Energy=20",
                  f"Excitation Energy={hv:g}", "Energy Scale=Kinetic",
                  "Instrument=DA30L-9ES211L", f"Location={location}",
                  "Date=2023-04-27", "Time=22:53:54",
                  f"[Run Mode Information {n}]", "Name=Add Dimension", "",
                  f"[User Interface Information {n}]", f"[Manipulator {n}]",
                  "X=-0.425", "", "", f"[Data {n}]"]
        for row, energy in enumerate(e):
            lines.append(f" {energy:.14E}  " + "  ".join(
                f"{x:.14E}" for x in np.asarray(v)[:, row]))
        lines.append("")
    with open(path, "w", newline="\r\n", encoding="latin-1") as f:
        f.write("\n".join(lines))


@pytest.mark.parametrize("offset", [0.0, 0.02])
def test_uranos_text_photon_energy_scan(tmp_path, offset):
    """One region per hv, each window moving with hv: a kz map on E - E_F.
    When the windows line up after referring, the spectra stack untouched;
    when they do not, they go onto the range they share."""
    angle = -16.4 + 0.048 * np.arange(NA)
    hvs = [18.0, 21.0, 24.0]
    regions = []
    for i, hv in enumerate(hvs):
        energy = 10.0 + (hv - 18.0) + i * offset + 0.04 * np.arange(NE)
        values = (i + 1) * 1000 + _cube((NA, NE))
        regions.append((hv, energy, angle, values))
    path = str(tmp_path / "Kz.txt")
    _write_text(path, regions)
    assert registry.detect(path).name == "SOLARIS URANOS"
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "kz map" and entry["name"] == "Kz 18-24eV"
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "kz_map" and scan.info["axis0.role"] == "photon_energy"
    np.testing.assert_allclose(scan.x, hvs)
    np.testing.assert_allclose(scan.k, angle, atol=1e-5)
    w = scan.info["work_function_eV"]
    assert scan.labels["z"].startswith("E - E_F")
    if offset == 0.0:
        np.testing.assert_allclose(scan.z, 10 - 18 + w + 0.04 * np.arange(NE))
        np.testing.assert_allclose(
            scan.value, np.stack([r[3] for r in regions]), rtol=1e-6)
    else:
        assert "energy_resampled" in scan.info
        assert scan.z[0] == pytest.approx(10 - 18 + w + 2 * offset)
        assert np.all(np.isfinite(scan.value))
    assert scan.info["facility"] == "SOLARIS URANOS"


def test_uranos_text_single_region_is_a_cut(tmp_path):
    angle = -16.4 + 0.048 * np.arange(NA)
    energy = 10.0 + 0.04 * np.arange(NE)
    path = str(tmp_path / "cut.txt")
    _write_text(path, [(18.0, energy, angle, _cube((NA, NE)))])
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "Cut"
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "cut" and scan.info["facility"] == "SOLARIS URANOS"
    np.testing.assert_allclose(scan.value, _cube((NA, NE)))


def test_a_text_file_from_elsewhere_stays_with_cassiopee(tmp_path):
    angle = -16.4 + 0.048 * np.arange(NA)
    energy = 10.0 + 0.04 * np.arange(NE)
    path = str(tmp_path / "cut.txt")
    _write_text(path, [(18.0, energy, angle, _cube((NA, NE)))],
                location="Soleil")
    assert registry.detect(path).name == "SOLEIL CASSIOPEE"


# --------------------------------------------------------------------------
# The uploaded headers themselves
# --------------------------------------------------------------------------
_DIM = re.compile(r"^(Rows|Columns|Layers|Chunks):\s*(\d+)\s+Start:\s*(\S+)"
                  r"\s+Delta:\s*(\S+)\s+Units:\s*(.*)$")


def _wave_from_dump(dump, path, n_angle=NA, n_energy=NE):
    """An ``.ibw`` with the dump's note and scan axes, a small detector."""
    if not os.path.exists(dump):
        pytest.skip("reference dump not present")
    with open(dump, encoding="latin-1") as f:
        text = f.read().replace("\r\n", "\n")
    head, note = text.split("Note:\n", 1)
    dims = []
    for line in head.splitlines():
        m = _DIM.match(line.strip())
        if m:
            dims.append((int(m.group(2)), float(m.group(3)),
                         float(m.group(4)), m.group(5).strip()))
    sizes = [n_energy, n_angle] + [d[0] for d in dims[2:]]
    data = _cube(tuple(reversed(sizes)))
    _write_ibw(path, data, [d[1] for d in dims], [d[2] for d in dims],
               [d[3] for d in dims], note.replace("\n", "\r"))
    return data


def test_uploaded_one_square_spem(tmp_path):
    path = str(tmp_path / "SPEM.ibw")
    data = _wave_from_dump(os.path.join(UPLOADS, "BESSY", "One Square",
                                        "SPEM.txt"), path)
    assert registry.detect(path).name == "BESSY One Square"
    scan = registry.load(path)
    assert scan.kind == "spem_4d"
    assert scan.labels["y"] == "Z (mm)" and scan.labels["x"].startswith("Polar")
    np.testing.assert_allclose(scan.y, -0.2 + 0.1 * np.arange(10))
    np.testing.assert_allclose(scan.x, -0.5 + 0.1 * np.arange(18))
    assert np.asarray(scan.value4d).shape == data.shape


def test_uploaded_one_square_map(tmp_path):
    path = str(tmp_path / "Map.ibw")
    _wave_from_dump(os.path.join(UPLOADS, "BESSY", "One Square", "Map.txt"),
                    path)
    scan = registry.load(path)
    assert scan.kind == "map" and registry.role_is_angle(scan)
    assert scan.labels["x"].startswith("Polar")
    np.testing.assert_allclose(scan.x, -15 + 0.5 * np.arange(61))


@pytest.mark.parametrize("station, hv", [("One Cube", 20 + 2 * np.arange(51)),
                                         ("One Square", 50 + 2 * np.arange(41))])
def test_uploaded_bessy_kz(tmp_path, station, hv):
    path = str(tmp_path / "kz.ibw")
    _wave_from_dump(os.path.join(UPLOADS, "BESSY", station, "KzMap.txt"),
                    path)
    assert registry.detect(path).name == f"BESSY {station}"
    scan = registry.load(path)
    assert scan.kind == "kz_map"
    assert scan.labels["z"].startswith("E - E_F")
    np.testing.assert_allclose(scan.x, hv)


def test_uploaded_uranos_spem(tmp_path):
    path = str(tmp_path / "SPEM.ibw")
    _wave_from_dump(os.path.join(UPLOADS, "SOLARIS", "SPEM.txt"), path)
    assert registry.detect(path).name == "SOLARIS URANOS"
    scan = registry.load(path)
    assert scan.kind == "spem_4d"
    np.testing.assert_allclose(scan.x, 1.2 + 0.16 * np.arange(11), atol=1e-9)
    np.testing.assert_allclose(scan.y, 0.6 + 0.16 * np.arange(11), atol=1e-9)
    assert scan.labels["x"] == "X (mm)" and scan.labels["y"] == "Y (mm)"


@pytest.mark.parametrize("station", ["One Cube", "One Square"])
def test_uploaded_bessy_cut(tmp_path, station):
    path = str(tmp_path / "cut.ibw")
    _wave_from_dump(os.path.join(UPLOADS, "BESSY", station, "Cut.txt"), path)
    assert registry.detect(path).name == f"BESSY {station}"
    assert registry.load(path).kind == "cut"


def test_uploaded_uranos_cut(tmp_path):
    path = str(tmp_path / "cut.ibw")
    _wave_from_dump(os.path.join(UPLOADS, "SOLARIS", "Cut.txt"), path)
    assert registry.detect(path).name == "SOLARIS URANOS"


def test_uploaded_uranos_text_scan():
    """The real text export, cut down to its first photon energy (and the
    header of the second): one spectrum, read as a cut."""
    path = os.path.join(UPLOADS, "SOLARIS",
                        "Kz_only first cut other cuts deleted.txt")
    if not os.path.exists(path):
        pytest.skip("reference file not present")
    assert registry.detect(path).name == "SOLARIS URANOS"
    [entry] = registry.list_entries(path)
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "cut"
    assert np.asarray(scan.value).shape == (661, 96)
    assert scan.info["photon_energy_eV"] == 18.0


def test_uploaded_zip_headers():
    """The ``.ini`` files of the two map zips, zipped with a small ``.bin``
    in place of the real one."""
    for folder, name in ((("BESSY", "One Cube"), "qmap"),
                         (("SOLARIS",), "60 eV map")):
        base = os.path.join(UPLOADS, *folder)
        if not os.path.exists(os.path.join(base, f"{name}.ini")):
            pytest.skip("reference headers not present")
        with open(os.path.join(base, f"{name}.ini"), encoding="latin-1") as f:
            header = ses._keys(ses.parse_ses_note(f.read()).get("SES"))
        expected = "BESSY One Cube" if folder[0] == "BESSY" \
            else "SOLARIS URANOS"
        claimed = [loader.name for loader in registry.loaders()
                   if isinstance(loader, ses.SESLoader)
                   and loader.name != "MAX IV Bloch" and loader.claims(header)]
        assert claimed == [expected]


# --------------------------------------------------------------------------
# URANOS .zip hv scans and viewer.ini-only / semicolon-list layouts
# --------------------------------------------------------------------------
def _uranos_viewer_only_zip(path, regions, *, sep=";", eol="\r\n",
                            bom=False, prefix="", compression=zipfile.ZIP_DEFLATED):
    """Build an SES zip whose scales live only in ``viewer.ini`` (with
    underscore keys ``width_offset`` etc., as in URANOS's
    ``loadDimAndScales_2022.ipf`` and ``Zipped_data_loader.ipf``) and no
    ``Spectrum_*.ini`` files.

    Each entry in ``regions`` is a dict with keys ``name``, ``data``
    ``(depth, height, width)``, ``w_off``, ``w_delta``, ``w_label``,
    ``h_off``, ``h_delta``, ``h_label``, ``d_off``, ``d_delta``, ``d_label``,
    ``note`` and optional ``bin_name`` / ``ini_name``.
    """
    reg_ids = [f"region_{i}" for i in range(len(regions))]
    viewer = [
        "[viewer]",
        "name=SES 3D Viewer",
        f"region_list={sep.join(reg_ids)}",
        f"current_region={reg_ids[0]}",
    ]
    with zipfile.ZipFile(path, "w", compression) as z:
        for reg_id, r in zip(reg_ids, regions):
            data = np.asarray(r["data"], dtype="<f4")
            depth, height, width = data.shape
            name = r["name"]
            bin_name = r.get("bin_name", f"{name}_0.bin")
            ini_name = r.get("ini_name", f"{name}.ini")
            viewer += [
                f"[viewer.{reg_id}]",
                f"ini_path={ini_name}",
                f"name={name}",
                "channel_list=channel_0;",
                "current_channel=channel_0",
                f"[viewer.{reg_id}.channel_0]",
                f"width={width}",
                f"height={height}",
                f"depth={depth}",
                f"name={name}",
                f"path={bin_name}",
                f"width_offset={r['w_off']}",
                f"width_delta={r['w_delta']}",
                f"width_label={r.get('w_label', 'energy')}",
                f"height_offset={r['h_off']}",
                f"height_delta={r['h_delta']}",
                f"height_label={r.get('h_label', 'theta_x')}",
                f"depth_offset={r.get('d_off', 0.0)}",
                f"depth_delta={r.get('d_delta', 1.0)}",
                f"depth_label={r.get('d_label', 'theta_y')}",
            ]
            z.writestr(prefix + bin_name, np.ascontiguousarray(data, "<f4").tobytes())
            if r.get("note") is not None:
                z.writestr(prefix + ini_name, r["note"].replace("\r", eol))
        raw_viewer = eol.join(viewer).encode("utf-8")
        if bom:
            raw_viewer = b"\xef\xbb\xbf" + raw_viewer
        z.writestr(prefix + "viewer.ini", raw_viewer)


@pytest.mark.parametrize("eol,bom,prefix", [
    ("\r\n", False, ""),
    ("\r", True, "hv_folder/"),
])
def test_uranos_viewer_ini_only_deflector_map_zip(tmp_path, eol, bom, prefix):
    """A zip with no ``Spectrum_*.ini`` (scales only in ``viewer.ini`` with
    underscore keys, ``path=DA30F_Ek380Ep20_0.bin`` as in
    ``loadDimAndScales_2022.ipf``) opens cleanly."""
    path = str(tmp_path / "da30_map.zip")
    data = _cube((4, NA, NE))
    _uranos_viewer_only_zip(path, [{
        "name": "DA30F_Ek380Ep20",
        "data": data,
        "w_off": 854.14, "w_delta": 0.002, "w_label": "energy",
        "h_off": -15.0, "h_delta": 0.5, "h_label": "theta_x",
        "d_off": -10.0, "d_delta": 0.2, "d_label": "theta_y",
        "note": _note("Scienta", "DA30L-9ES211L", ["X:=0"]),
    }], eol=eol, bom=bom, prefix=prefix)
    assert registry.detect(path).name == "SOLARIS URANOS"
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "Map"
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "map" and registry.role_is_angle(scan)
    np.testing.assert_allclose(scan.x, -10.0 + 0.2 * np.arange(4))
    np.testing.assert_allclose(scan.k, -15.0 + 0.5 * np.arange(NA))
    np.testing.assert_allclose(scan.z, 854.14 + 0.002 * np.arange(NE))
    np.testing.assert_array_equal(np.asarray(scan.value), data)


@pytest.mark.parametrize("offset,compression", [
    (0.0, zipfile.ZIP_DEFLATED),
    (0.02, zipfile.ZIP_STORED),
])
def test_uranos_multiregion_zip_hv_scan_kinetic(tmp_path, offset, compression):
    """Semicolon-separated multi-region zip with one 2-D cut per photon
    energy and scales only in ``viewer.ini`` stacks into a ``kz_map`` on
    ``E - E_F``, just like URANOS's multi-region ``.txt`` export."""
    path = str(tmp_path / "hv_scan.zip")
    hvs = [18.0, 21.0, 24.0]
    regions = []
    frames = []
    for i, hv in enumerate(hvs):
        frame = (i + 1) * 1000 + _cube((NA, NE))
        frames.append(frame)
        regions.append({
            "name": f"Region_{i}",
            "data": frame[None, :, :],
            "w_off": 10.0 + (hv - 18.0) + i * offset,
            "w_delta": 0.04,
            "w_label": "energy",
            "h_off": -16.4, "h_delta": 0.048, "h_label": "theta_x",
            "d_off": 0.0, "d_delta": 1.0, "d_label": "theta_y",
            "note": _uranos_note(hv=hv, run_mode=["Name=Add Dimension"]),
        })
    _uranos_viewer_only_zip(path, regions, sep=";", compression=compression)
    assert registry.detect(path).name == "SOLARIS URANOS"
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "kz map" and entry["name"] == "hv_scan 18-24eV"
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "kz_map" and scan.info["axis0.role"] == "photon_energy"
    np.testing.assert_allclose(scan.x, hvs)
    np.testing.assert_allclose(scan.k, -16.4 + 0.048 * np.arange(NA))
    w = scan.info["work_function_eV"]
    assert scan.labels["z"].startswith("E - E_F")
    if offset == 0.0:
        np.testing.assert_allclose(scan.z, 10.0 - 18.0 + w + 0.04 * np.arange(NE))
        np.testing.assert_allclose(scan.value, np.stack(frames), rtol=1e-6)
    else:
        assert "energy_resampled" in scan.info
        assert scan.z[0] == pytest.approx(10.0 - 18.0 + w + 2 * offset)
        assert np.all(np.isfinite(scan.value))
    # Individual regions can still be opened on request.
    single = registry.load(path, "region Region_1")
    assert single.kind == "cut"
    np.testing.assert_array_equal(np.asarray(single.value), frames[1])


def test_uranos_multiregion_zip_hv_scan_binding_and_duplicate_names(tmp_path):
    """Multi-region binding-energy hv scan zip where ``width_label=energy``
    and ``Energy Scale=Binding`` in ``[SES]`` (even if every region shares the
    same ``name`` in ``viewer.ini``)."""
    path = str(tmp_path / "hv_be.zip")
    hvs = [30.0, 35.0, 40.0]
    regions = []
    frames = []
    for i, hv in enumerate(hvs):
        frame = (i + 1) * 100 + _cube((NA, NE))
        frames.append(frame)
        regions.append({
            "name": "hv_region",
            "bin_name": f"hv_{i}.bin",
            "ini_name": f"hv_{i}.ini",
            "data": frame[None, :, :],
            "w_off": 2.0, "w_delta": -0.1, "w_label": "energy",
            "h_off": -15.0, "h_delta": 0.5, "h_label": "theta_x",
            "d_off": 0.0, "d_delta": 1.0, "d_label": "theta_y",
            "note": _uranos_note(hv=hv, scale="Binding"),
        })
    _uranos_viewer_only_zip(path, regions, sep=";")
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "kz map"
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "kz_map"
    np.testing.assert_allclose(scan.x, hvs)
    np.testing.assert_allclose(scan.z, -(2.0 - 0.1 * np.arange(NE)))
    np.testing.assert_array_equal(scan.value, np.stack(frames))


@pytest.mark.parametrize("scale,d_label,run_mode,d_off,d_delta,expected_hv", [
    ("Kinetic", "Photon Energy [eV]", [], 20.0, 2.0, [20.0, 22.0, 24.0]),
    ("Binding", "hv", [], 30.0, 5.0, [30.0, 35.0, 40.0]),
    ("Binding", "theta_y",
     ["Name=CIS", "Point 1=20 eV", "Point 2=22 eV", "Point 3=30 eV"],
     0.0, 1.0, [20.0, 22.0, 30.0]),
])
def test_uranos_3d_zip_hv_scan(tmp_path, scale, d_label, run_mode,
                               d_off, d_delta, expected_hv):
    """Single-region 3-D hv scan zip: either labelled photon energy / hv on
    the depth axis, or a CIS run-mode table giving non-uniform photon
    energies even when ``viewer.ini`` wrote default indices/labels."""
    path = str(tmp_path / "hv3d.zip")
    data = _cube((3, NA, NE))
    w_off, w_delta = (2.5, -0.1) if scale == "Binding" else (15.0, 0.02)
    _uranos_viewer_only_zip(path, [{
        "name": "hv3d",
        "data": data,
        "w_off": w_off, "w_delta": w_delta, "w_label": "energy",
        "h_off": -15.0, "h_delta": 0.5, "h_label": "theta_x",
        "d_off": d_off, "d_delta": d_delta, "d_label": d_label,
        "note": _uranos_note(hv=expected_hv[0], scale=scale, run_mode=run_mode),
    }])
    assert registry.detect(path).name == "SOLARIS URANOS"
    [entry] = registry.list_entries(path)
    assert entry["kind"] == "kz map"
    scan = registry.load(path, entry["entry"])
    assert scan.kind == "kz_map"
    np.testing.assert_allclose(scan.x, expected_hv)
    np.testing.assert_allclose(scan.info["axis0_measured"], expected_hv)
    assert scan.labels["z"].startswith("E - E_F")
    if scale == "Binding":
        np.testing.assert_allclose(scan.z, -(w_off + w_delta * np.arange(NE)))
    else:
        w = scan.info["work_function_eV"]
        np.testing.assert_allclose(
            scan.z, w_off + w_delta * np.arange(NE) - expected_hv[0] + w)
    np.testing.assert_array_equal(scan.value, data)


def test_uranos_multiregion_3d_maps_semicolon_list(tmp_path):
    """Semicolon-separated multi-region zip where each region is a 3-D
    deflector map lists and loads every region independently."""
    path = str(tmp_path / "multi_map.zip")
    first, second = _cube((3, NA, NE)), _cube((4, NA, NE)) + 500
    _uranos_viewer_only_zip(path, [
        {"name": "map_40eV", "data": first,
         "w_off": 35.0, "w_delta": 0.01, "h_off": -15.0, "h_delta": 0.5,
         "d_off": -10.0, "d_delta": 1.0, "d_label": "theta_y",
         "note": _uranos_note(hv=40.0)},
        {"name": "map_60eV", "data": second,
         "w_off": 55.0, "w_delta": 0.01, "h_off": -15.0, "h_delta": 0.5,
         "d_off": -10.0, "d_delta": 1.0, "d_label": "theta_y",
         "note": _uranos_note(hv=60.0)},
    ], sep=";")
    entries = registry.list_entries(path)
    assert [(e["entry"], e["kind"]) for e in entries] == [
        ("region map_40eV", "Map"), ("region map_60eV", "Map")]
    s1 = registry.load(path, "region map_40eV")
    s2 = registry.load(path, "region map_60eV")
    np.testing.assert_array_equal(np.asarray(s1.value), first)
    np.testing.assert_array_equal(np.asarray(s2.value), second)


def test_uranos_multichannel_region_zip(tmp_path):
    """A region with multiple channels in ``channel_list=channel_0;channel_1``
    (as in ``Zipped_data_loader.ipf``) exposes every channel."""
    path = str(tmp_path / "spin_ch.zip")
    up, down = _cube((3, NA, NE)), _cube((3, NA, NE)) + 200
    with zipfile.ZipFile(path, "w") as z:
        viewer = "\r\n".join([
            "[viewer]", "region_list=region_0;", "current_region=region_0",
            "[viewer.region_0]", "ini_path=spin.ini", "name=spin",
            "channel_list=channel_0;channel_1", "current_channel=channel_0",
            "[viewer.region_0.channel_0]",
            f"width={NE}", f"height={NA}", "depth=3", "name=spin_up",
            "path=spin_0.bin", "width_offset=30", "width_delta=0.05",
            "width_label=energy", "height_offset=-10", "height_delta=0.5",
            "height_label=theta_x", "depth_offset=-5", "depth_delta=1.0",
            "depth_label=theta_y",
            "[viewer.region_0.channel_1]",
            f"width={NE}", f"height={NA}", "depth=3", "name=spin_down",
            "path=spin_1.bin", "width_offset=30", "width_delta=0.05",
            "width_label=energy", "height_offset=-10", "height_delta=0.5",
            "height_label=theta_x", "depth_offset=-5", "depth_delta=1.0",
            "depth_label=theta_y",
        ])
        z.writestr("viewer.ini", viewer)
        z.writestr("spin.ini", _uranos_note().replace("\r", "\r\n"))
        z.writestr("spin_0.bin", np.ascontiguousarray(up, "<f4").tobytes())
        z.writestr("spin_1.bin", np.ascontiguousarray(down, "<f4").tobytes())
    entries = registry.list_entries(path)
    assert [e["entry"] for e in entries] == ["region spin_up", "region spin_down"]
    np.testing.assert_array_equal(
        np.asarray(registry.load(path, "region spin_up").value), up)
    np.testing.assert_array_equal(
        np.asarray(registry.load(path, "region spin_down").value), down)


@pytest.mark.parametrize("compression",
                         [zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED])
def test_uranos_zipped_ibw_hv_scan(tmp_path, compression):
    """A zipped folder of per-hv ``.ibw`` cuts with ``_LOGBOOK.txt`` sidecars
    and a ``.pxt`` / folder logbook (exact layout of URANOS
    ``PtSe2 hv scan LV.zip``) opens as one ``kz_map`` sorted by hv."""
    zip_path = str(tmp_path / "PtSe2 hv scan LV.zip")
    # Write in alphabetical order (100, 101, 98, 99) to verify numeric/hv sort.
    hvs_written = [100.0, 101.0, 98.0, 99.0]
    frames_by_hv = {}
    with zipfile.ZipFile(zip_path, "w", compression) as z:
        z.writestr("PtSe2 hv scan LV/", "")
        z.writestr("PtSe2 hv scan LV/PtSe2 hv0001.pxt", b"packed")
        z.writestr("PtSe2 hv scan LV/___PTSE2 HV SCAN LV_FOLDER_LOGBOOK___.csv",
                   "hv,T\n")
        for idx, hv in enumerate(hvs_written):
            frame = (idx + 1) * 500 + _cube((NA, NE))
            frames_by_hv[hv] = frame
            ibw_tmp = str(tmp_path / f"tmp_{hv}.ibw")
            note = _note("SOLARIS", "VLeed-12609",
                         ["X:=2.518", "Y:=1.470", "Z:=-0.280"],
                         hv=hv).replace("Sample=S", "Sample=PtSe2 hv LV")
            _write_ibw(ibw_tmp, frame, (hv - 7.27857, -15.036),
                       (0.00418, 0.05508),
                       ("Kinetic Energy [eV]", "Y-Scale [deg]"), note)
            stem = f"PtSe2 hv scan LV/PtSe2 hv0001kz_{hv:.1f}"
            z.write(ibw_tmp, f"{stem}.ibw")
            z.writestr(f"{stem}_LOGBOOK.txt", "\n".join([
                "=========================== URANOS BEAMLINE - SOLARIS ===========================",
                "Average sample temperature: 30.85±0.01 [K] | MAX: 30.88 [K] | MIN: 30.83 [K]",
                "Average cryostat temperature: 30.45±0.01 [K]",
                "Average pressure: 2.22e-11 [mbar]",
                f"- Monochromator energy [eV]: {hv:.2f}",
                "- Beam current [mA]: 215.55",
                "- Undulator phase: 60.00",
            ]))

    assert registry.detect(zip_path).name == "SOLARIS URANOS"
    [entry] = registry.list_entries(zip_path)
    assert entry["kind"] == "kz map"
    assert entry["name"] == "PtSe2 hv scan LV 98-101eV"
    assert entry["title"] == "PtSe2 hv LV"

    calls = []
    scan = registry.load(zip_path, entry["entry"],
                         progress=lambda done, total, label: calls.append((done, total)))
    assert scan.kind == "kz_map"
    assert scan.info["facility"] == "SOLARIS URANOS"
    assert scan.info["axis0.role"] == "photon_energy"
    assert scan.info["SampleTemperature_K"] == pytest.approx(30.85)
    assert scan.info["uranos.undulator_phase"] == pytest.approx(60.0)
    assert len(calls) == len(hvs_written)
    hvs_sorted = sorted(hvs_written)
    np.testing.assert_allclose(scan.x, hvs_sorted)
    np.testing.assert_allclose(scan.k, -15.036 + 0.05508 * np.arange(NA))
    w = scan.info["work_function_eV"]
    np.testing.assert_allclose(scan.z, -7.27857 + w + 0.00418 * np.arange(NE))
    np.testing.assert_allclose(
        scan.value, np.stack([frames_by_hv[h] for h in hvs_sorted]), rtol=1e-6)
    # Individual .ibw member can still be opened on request.
    cut = registry.load(zip_path, "region PtSe2 hv0001kz_100.0")
    assert cut.kind == "cut"
    np.testing.assert_array_equal(np.asarray(cut.value), frames_by_hv[100.0])


def test_zipped_non_hv_ibw_files_list_individually(tmp_path):
    """A zip containing multiple .ibw cuts at the same photon energy lists
    each .ibw individually instead of merging them into a kz_map."""
    zip_path = str(tmp_path / "cuts.zip")
    d1, d2 = _cube((NA, NE)), _cube((NA, NE)) + 100
    with zipfile.ZipFile(zip_path, "w") as z:
        for name, data in (("cut_a", d1), ("cut_b", d2)):
            p = str(tmp_path / f"{name}.ibw")
            _write_ibw(p, data, (50.0, -15.0), (0.01, 0.5),
                       ("Kinetic Energy [eV]", "Y-Scale [deg]"),
                       _uranos_note(hv=60.0))
            z.write(p, f"folder/{name}.ibw")
    entries = registry.list_entries(zip_path)
    assert [(e["entry"], e["kind"]) for e in entries] == [
        ("region cut_a", "Cut"), ("region cut_b", "Cut")]
    np.testing.assert_array_equal(
        np.asarray(registry.load(zip_path, "region cut_b").value), d2)


