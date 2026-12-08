"""The core-level check (tools/spectra/corelevel.py, ui/panels/corelevel.py): the table
read from Table 1-1, the energy reference, peak finding and assignment on
a synthetic NbSCl spectrum, and the window run from the main list.

Needs Qt for the last part; run headless with QT_QPA_PLATFORM=offscreen.
"""
import os

import numpy as np
import pytest

from arpes_viewer.tools.spectra import corelevel as CL
from arpes_viewer.tools.spectra.corelevel_table import BINDING_ENERGIES, ELEMENTS

HV, W = 600.0, 4.5
#: (E_B, height) of the synthetic lines: Nb 3d, Nb 4p, Nb 4s, S 2p,
#: chloride Cl 2p, and adventitious carbon the sample does not contain
LINES = [(202.3, 4000), (205.0, 2700), (30.8, 600), (32.6, 300), (56.4, 300),
         (162.5, 2000), (163.6, 1000), (198.8, 1500), (200.4, 750),
         (284.8, 800)]


def _spectrum(lo=-1.0, hi=320.0, step=0.05, shift=0.0, seed=1, angles=30):
    """A kinetic-energy cut of NbSCl at hv = 600 eV: Gaussians on a sloping
    background, cut off at E_F, with Poisson noise. ``shift`` moves every
    core level deeper (charging)."""
    rng = np.random.default_rng(seed)
    ekin = np.arange(HV - W - hi, HV - W - lo, step)
    be = HV - W - ekin
    intensity = 200 + 0.3 * be
    for centre, height in LINES:
        intensity = intensity + height * np.exp(
            -0.5 * ((be - centre - shift) / (0.6 / 2.355)) ** 2)
    intensity = intensity / (np.exp(-be / 0.003) + 1) + 5
    frame = rng.poisson(np.tile(intensity / angles, (angles, 1))).astype(float)
    return np.linspace(-15, 15, angles), ekin, frame


def _report(shift=0.0, **kwargs):
    _, ekin, frame = _spectrum(shift=shift, **kwargs)
    e, i = CL.integrated_edc(frame, ekin)
    fermi = CL.locate_fermi_edge(e, i, "kinetic", photon_energy=HV,
                                 work_function=W)
    reference = CL.EnergyReference("kinetic", fermi.level, HV, W)
    return CL.check(reference.binding(e), i, ["Nb", "S", "Cl"], reference)


def _at(report, energy):
    return min(report.assignments, key=lambda a: abs(a.peak.binding - energy))


# -- the table --------------------------------------------------------------
def test_the_table_has_every_element_and_reads_its_values():
    assert len(ELEMENTS) == 92 and ELEMENTS[1] == "H" and ELEMENTS[92] == "U"
    assert BINDING_ENERGIES["C"] == {"1s": 284.2}
    assert BINDING_ENERGIES["Nb"]["3d5/2"] == 202.3
    assert BINDING_ENERGIES["Au"]["4f7/2"] == 84.0
    assert BINDING_ENERGIES["Cd"]["4d5/2"] == 10.7          # "l0.7" in the PDF
    assert BINDING_ENERGIES["Ca"]["3s"] == 44.3              # "44.3 †"
    assert "3s" not in BINDING_ENERGIES["Pm"]                # "—"
    assert "4d3/2" not in BINDING_ENERGIES["Gd"]
    assert BINDING_ENERGIES["Gd"]["4d5/2"] == 142.6


def test_the_generator_reproduces_the_table():
    """The committed table is what the generator makes from the PDF."""
    pdf = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))), "Table_1-1.pdf")
    import shutil
    import subprocess
    if not os.path.exists(pdf) or shutil.which("pdftotext") is None:
        pytest.skip("needs Table_1-1.pdf and pdftotext")
    from devtools.gen_corelevels import parse
    text = subprocess.run(["pdftotext", "-layout", pdf, "-"], check=True,
                          capture_output=True, text=True).stdout
    table = parse(text)
    assert {table[z][0]: table[z][1] for z in table} == BINDING_ENERGIES


@pytest.mark.parametrize("text, elements", [
    ("NbSCl", ["Nb", "S", "Cl"]), ("Nb, S, Cl", ["Nb", "S", "Cl"]),
    ("nb s cl", ["Nb", "S", "Cl"]), ("Bi2Se3", ["Bi", "Se"]),
    ("(Ba,K)Fe2As2", ["Ba", "K", "Fe", "As"]), ("Fe3O4 Fe", ["Fe", "O"])])
def test_elements_are_read_from_symbols_or_a_formula(text, elements):
    assert CL.parse_elements(text) == (elements, [])


def test_what_is_not_an_element_is_reported():
    assert CL.parse_elements("Nb Xy")[1] == ["Xy"]
    assert CL.parse_elements("nb foo")[1] == ["foo"]


def test_equal_doublet_components_merge_and_partners_pair_up():
    names = [line.orbital for line in CL.element_lines("Fe", chemical_states=False)]
    assert "3p" in names and "3p3/2" not in names        # 52.7 and 52.7
    line = CL.Line("Nb", "3d5/2", 202.3)
    assert line.partner_orbital() == "3d3/2" and line.is_major()
    assert CL.Line("Au", "4f5/2", 87.6).partner_orbital() == "4f7/2"


def test_contaminants_leave_out_radioactive_and_toxic_elements():
    common = CL.common_elements(exclude=["C"])
    assert common[0] == "O" and "C" not in common
    for symbol in ("U", "Tc", "Po", "Hg", "Cd", "Pb", "As", "Be", "H"):
        assert symbol not in common
    assert "Ag" in common and "Ta" in common


# -- the energy reference -----------------------------------------------------
@pytest.mark.parametrize("label, energy, hv, scale", [
    ("Kinetic energy (eV)", [550, 590], 600, "kinetic"),
    ("E - E_F (eV)", [-10, 0.2], 600, "relative"),
    ("Binding Energy (eV)", [0, 300], None, "binding"),
    ("Energy (eV)", [550, 590], 600, "kinetic"),
    ("Energy (eV)", [-5, 0.3], None, "relative")])
def test_the_scale_is_read_from_the_label_then_the_numbers(label, energy, hv, scale):
    assert CL.detect_scale(np.asarray(energy, float), label, hv) == scale


def test_the_fermi_edge_is_fitted_not_taken_from_the_photon_energy():
    _, ekin, frame = _spectrum()
    e, i = CL.integrated_edc(frame, ekin)
    # the nominal photon energy is 0.4 eV off; the edge says where E_F is
    fermi = CL.locate_fermi_edge(e, i, "kinetic", photon_energy=HV + 0.4,
                                 work_function=W)
    assert fermi.found and abs(fermi.level - (HV - W)) < 0.02
    reference = CL.EnergyReference("kinetic", fermi.level, HV + 0.4, W)
    assert abs(reference.implied_work_function() - (W + 0.4)) < 0.02


def test_a_window_without_the_edge_falls_back_to_hv_minus_w():
    _, ekin, frame = _spectrum(lo=150, hi=320)
    e, i = CL.integrated_edc(frame, ekin)
    fermi = CL.locate_fermi_edge(e, i, "kinetic", photon_energy=HV,
                                 work_function=W)
    assert not fermi.found and fermi.level == pytest.approx(HV - W)
    assert "not inside this window" in fermi.message


def test_binding_energies_from_each_scale():
    assert CL.EnergyReference("kinetic", 595.5).binding(395.5) == 200.0
    assert CL.EnergyReference("relative", 0.1).binding(-199.9) == 200.0
    assert CL.EnergyReference("binding", -0.2).binding(199.8) == 200.0


# -- peaks and assignment -----------------------------------------------------
def test_every_line_is_found_close_to_where_it_was_put():
    report = _report()
    found = sorted(p.binding for p in report.peaks)
    assert len(found) == len(LINES)
    for centre, _ in LINES:
        assert min(abs(np.asarray(found) - centre)) < 0.05


def test_sample_peaks_get_their_orbital_and_doublet_partner():
    report = _report()
    nb = _at(report, 202.3)
    assert nb.status == "sample" and nb.matches[0].line.name == "Nb 3d5/2"
    assert nb.matches[0].partner is not None
    assert _at(report, 205.0).matches[0].line.name == "Nb 3d3/2"
    assert _at(report, 162.5).matches[0].line.name == "S 2p3/2"
    # chloride sits 1.2 eV below the gas-phase table value: the chemical
    # state table is what recognises it
    cl = _at(report, 198.8)
    assert cl.status == "sample" and cl.matches[0].line.source == "chloride"


def test_a_peak_the_sample_does_not_explain_gets_common_elements():
    carbon = _at(_report(), 284.8)
    assert carbon.status == "unexplained"
    assert carbon.contaminants[0].line.element == "C"
    assert "adventitious" in carbon.contaminants[0].note
    assert carbon.label.startswith("C 1s")


def test_a_shifted_peak_is_left_to_the_user():
    report = _report(shift=1.2)
    nb = _at(report, 203.5)
    assert nb.status == "uncertain"
    assert nb.nearby[0].line.name == "Nb 3d5/2"
    assert nb.nearby[0].delta == pytest.approx(1.2, abs=0.05)


def test_a_rigid_shift_is_suggested_for_a_charged_sample():
    report = _report(shift=1.2)
    assert report.shift is not None
    assert report.shift[0] == pytest.approx(1.2, abs=0.06)
    assert report.shift[1] > report.shift[2]
    assert "rigid shift" in report.text()


def test_missing_lines_and_elements_out_of_the_window_are_reported():
    report = _report()
    missing = {line.name for line, _ in report.missing}
    assert "S 2s" in missing and "Nb 3d5/2" not in missing
    _, ekin, frame = _spectrum(lo=150, hi=210)
    e, i = CL.integrated_edc(frame, ekin)
    reference = CL.EnergyReference("kinetic", HV - W, HV, W)
    report = CL.check(reference.binding(e), i, ["Nb", "O"], reference)
    assert "O" in report.out_of_window and "1s" in report.out_of_window["O"]


def test_second_order_light_is_recognised():
    """Nb 2p3/2 (2371 eV) cannot be reached by 600 eV light; through the
    third order (1800 eV) it can't either, but through 2hv ... a level at
    E_B shows at E_B - hv. Put one there and see it named."""
    hv = 1200.0
    be = np.arange(0.0, 1300.0, 0.1)
    intensity = 100 + 1500 * np.exp(-0.5 * ((be - (2371.0 - hv)) / 0.4) ** 2)
    reference = CL.EnergyReference("binding", 0.0, hv, W)
    report = CL.check(be, np.round(intensity), ["Nb"], reference)
    peak = _at(report, 1171.0)
    assert peak.status == "unexplained"
    assert any(m.order == 2 and m.line.name == "Nb 2p3/2"
               for m in peak.higher_order)


def _strong_and_weak(seed=3):
    """A Nb 3d doublet at ~10^6 counts and, 20 eV away, an S 2p3/2 line at
    0.3 % of its height (still ~70 sigma clear of the noise), plus a
    shoulder on the strong line's flank with no maximum of its own."""
    rng = np.random.default_rng(seed)
    be = np.arange(150.0, 230.0, 0.05)
    clean = 500 + 2.0 * be
    for centre, height, fwhm in ((202.3, 1.0e6, 0.8), (205.0, 6.7e5, 0.8),
                                 (162.5, 3000, 0.8), (207.6, 4.0e4, 1.0)):
        clean = clean + height * np.exp(-0.5 * ((be - centre)
                                                / (fwhm / 2.355)) ** 2)
    return be, rng.poisson(clean).astype(float)


def test_a_weak_line_next_to_a_strong_one_is_found():
    be, counts = _strong_and_weak()
    found = [p.binding for p in CL.find_peaks(be, counts)]
    assert any(abs(e - 162.5) < 0.1 for e in found)
    # the old 1 % cut lost it
    old = [p.binding for p in CL.find_peaks(be, counts, min_relative=0.01)]
    assert not any(abs(e - 162.5) < 0.1 for e in old)


def test_a_peak_added_by_hand_is_refined_and_named():
    be, counts = _strong_and_weak()
    peak = CL.peak_at(be, counts, 162.9)
    assert peak.manual and abs(peak.binding - 162.5) < 0.05
    assert 0.6 < peak.fwhm < 1.0 and peak.significance > 20
    # a position with nothing to fit keeps the click and says so
    flat = CL.peak_at(be, counts, 180.0)
    assert flat.binding == 180.0 and not np.isfinite(flat.fwhm)

    reference = CL.EnergyReference("binding", 0.0, HV, W)
    report = CL.check(be, counts, ["Nb"], reference, manual=[162.9])
    added = [a for a in report.assignments if a.peak.manual]
    assert len(added) == 1
    # the found peak at the same place made way for it
    assert sum(abs(a.peak.binding - 162.5) < 0.3 for a in report.assignments) == 1
    sample, others = added[0].suggestions
    assert not sample           # Nb has nothing within 2 eV of 162.5
    assert any(m.line.element == "S" and m.line.orbital.startswith("2p")
               for m in others)
    assert "[added by hand]" in report.text()


def test_a_removed_peak_stays_out():
    be, counts = _strong_and_weak()
    reference = CL.EnergyReference("binding", 0.0, HV, W)
    found = CL.check(be, counts, ["Nb", "S"], reference)
    assert any(abs(p.binding - 162.5) < 0.1 for p in found.peaks)
    removed = CL.check(be, counts, ["Nb", "S"], reference, ignored=[162.5])
    assert not any(abs(p.binding - 162.5) < 0.3 for p in removed.peaks)
    assert len(removed.peaks) == len(found.peaks) - 1


def test_candidates_within_two_ev_put_the_sample_first():
    sample, others = CL.candidates_near(530.5, ["Nb", "O"])
    assert sample and all(m.line.element == "O" for m in sample)
    assert all(abs(m.delta) <= CL.HINT_EV for m in sample + others)
    assert not any(m.line.element in ("Nb", "O") for m in others)
    assert [abs(m.delta) for m in others] == sorted(abs(m.delta) for m in others)
    assert "O 1s" in CL.describe_candidates(530.5, ["Nb", "O"])
    assert "no tabulated level" in CL.describe_candidates(-50.0, ["Nb"])


def test_the_reference_maps_binding_back_to_the_axis():
    for scale, level in (("kinetic", 595.5), ("relative", 0.0),
                         ("binding", 0.3)):
        reference = CL.EnergyReference(scale, level, HV, W)
        axis = np.array([10.0, 250.0, 590.0])
        assert np.allclose(reference.axis(reference.binding(axis)), axis)


# -- guessing elements and the multi-peak fit -----------------------------------
def _labels(report):
    return [p.label for p in report.peaks]


def test_marked_peaks_are_guessed_with_their_doublets():
    report = CL.guess_elements([162.5, 163.7, 202.3, 205.0, 284.8])
    assert _labels(report)[:4] == ["S 2p3/2", "S 2p1/2", "Nb 3d5/2", "Nb 3d3/2"]
    assert report.peaks[0].partner == 1 and report.peaks[2].partner == 3
    assert all(p.role == "candidate" for p in report.peaks)
    nb = next(g for g in report.elements if g.element == "Nb")
    assert nb.doublets == [(2, 3, nb.doublets[0][2])]
    assert "doublet" in report.text()


def test_the_sample_is_told_from_contamination():
    report = CL.guess_elements([162.5, 163.7, 202.3, 205.0, 284.8],
                               sample="NbS")
    roles = {g.element: g.role for g in report.elements}
    assert roles["Nb"] == roles["S"] == "sample"
    assert roles.get("C") == "contamination"
    assert report.peaks[-1].role == "contamination"
    assert report.elements[0].role == "sample"


def test_a_lone_doublet_component_counts_against_its_element():
    # Cu 3p: 3p3/2 at 75.1 eV, 3p1/2 at 77.3 eV
    alone = CL.guess_elements([75.1], window=(60.0, 90.0))
    whole = CL.guess_elements([75.1, 77.3], window=(60.0, 90.0))
    cu_alone = next(g for g in alone.elements if g.element == "Cu")
    cu_whole = next(g for g in whole.elements if g.element == "Cu")
    assert cu_alone.missing and "77.3 eV, not marked" in cu_alone.summary()
    assert cu_whole.doublets and not cu_whole.missing
    assert cu_whole.score > cu_alone.score + 2
    assert whole.peaks[0].partner == 1
    # outside the window, a missing partner is not held against it
    edge = CL.guess_elements([75.1], window=(70.0, 76.0))
    assert not next(g for g in edge.elements if g.element == "Cu").missing


def test_a_peak_no_level_explains_is_called_so():
    report = CL.guess_elements([3000.0], tolerance=0.2)
    assert report.peaks[0].role == "unexplained" and report.peaks[0].best is None


def test_overlapping_peaks_are_fitted_together():
    be, counts = _strong_and_weak()
    fit = CL.fit_multiplet(be, counts, [202.0, 205.3, 207.0], window=(199, 211))
    assert np.allclose([p.binding for p in fit.peaks], [202.3, 205.0, 207.6],
                       atol=0.05)
    assert all(abs(p.fwhm - f) < 0.1 for p, f in zip(fit.peaks, (0.8, 0.8, 1.0)))
    assert fit.areas[0] > fit.areas[1] > fit.areas[2] > 0
    x = np.linspace(199, 211, 50)
    assert np.allclose(fit.model(x), fit.background(x) + sum(fit.components(x)))
    with pytest.raises(ValueError):
        CL.fit_multiplet(be, counts, [])


# -- the window ---------------------------------------------------------------
@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PyQt5")
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _strong_and_weak_window():
    from arpes_viewer.ui.panels import corelevel as UC

    be, counts = _strong_and_weak()
    return UC.CoreLevelWindow(
        be, counts, "Binding energy (eV)",
        UC.CL.EnergyReference("binding", 0.0, HV, W), "strong and weak")


def _cut_data():
    from arpes_viewer.ui.viewers.widgets import MemoryData
    angles, ekin, frame = _spectrum()
    return MemoryData("cut", (angles, ekin), frame,
                      {"x": "Angle (deg)", "y": "Kinetic energy (eV)"},
                      source_label="NbSCl",
                      source_info={"photon_energy_eV": HV,
                                   "work_function_eV": W})


def test_the_fermi_level_is_asked_then_the_raw_edc_is_shown(app):
    from arpes_viewer.ui.panels import corelevel as UC

    data = _cut_data()
    energy, intensity, label = UC.cut_edc(data)
    # the dialog asked on opening comes with E_F fitted on the edge ...
    dialog = UC.EnergyReferenceDialog(energy, intensity, label, data.scan.info)
    assert dialog.scale() == "kinetic" and dialog.estimate.found
    assert abs(dialog.ef_box.value() - (HV - W)) < 0.02
    # ... and what is set there is what the window uses
    dialog.ef_box.setValue(HV - W - 0.5)
    window = UC.start(data, "NbSCl", reference_dialog=dialog)
    assert window.reference.fermi_level == pytest.approx(HV - W - 0.5)
    assert "as checked on opening" in window.hint.text()
    window.close()

    window = UC.start(data, "NbSCl", ask=False)    # scripts: no question
    assert abs(window.reference.fermi_level - (HV - W)) < 0.02
    assert "Fermi edge fitted" in window.hint.text()
    energy, intensity, _ = UC.cut_edc(data)
    x, y = window.curve.getData()
    assert np.allclose(np.sort(y), np.sort(intensity))  # raw counts, no fit
    assert window.table.rowCount() == 0 and window.peak_energies() == []
    assert window.click_add.isChecked()
    window.show()
    assert window.elements.isVisible()          # the element window beside
    assert window.elements.x() > window.x()
    window.close()
    assert not window.elements.isVisible()


def test_the_window_narrows(app):
    window = _strong_and_weak_window()
    window.show()
    window.resize(380, 700)
    app.processEvents()
    assert window.width() <= 560
    assert window.elements.minimumSizeHint().width() <= 420
    window.close()


def test_peaks_are_clicked_in_dragged_and_removed(app):
    window = _strong_and_weak_window()
    assert window.add_peak(202.0) == 0          # refined onto the maximum
    assert abs(window.peak_energies()[0] - 202.3) < 0.1
    assert window.add_peak(202.3) is None       # the second click of two
    assert window.add_peak(999.0) is None       # outside the window
    window.add_peak(205.0)
    assert window.table.rowCount() == 2
    assert "Nb 3d5/2" in window.table.item(0, 3).text()

    # dragging a line moves the peak (no refinement: it goes where put)
    line = window._lines[1]
    line.setValue(207.6)
    line.sigPositionChangeFinished.emit(line)
    assert abs(window.peak_energies()[1] - 207.6) < 1e-6
    window.move_peak(1, 205.0)
    assert window.guess.peaks[1].partner == 0   # the 3d doublet whole

    # each line runs from the bottom of the plot up to the spectrum only
    window.show()
    app.processEvents()
    lo, hi = window.plot.getPlotItem().vb.viewRange()[1]
    tall, short = window._lines[0], window._lines[1]
    assert tall.span[1] < 1.0 and 0 < short.span[1] < tall.span[1]
    assert tall.span[1] == pytest.approx(
        (window._y(np.array([np.interp(tall.value(), np.sort(window.binding()),
                                       window.intensity[np.argsort(window.binding())])]))[0]
         - lo) / (hi - lo), abs=1e-6)

    window.log_scale.setChecked(True)
    assert np.nanmax(window.curve.getData()[1]) < 7
    assert 0 < window._lines[0].span[1] < 1.0
    window.log_scale.setChecked(False)

    window.table.selectRow(1)
    window.remove_selected()
    assert len(window.peak_energies()) == 1
    window.reset_peaks()
    assert window.peak_energies() == []
    window.close()


def test_the_element_window_tells_sample_from_contamination(app):
    from arpes_viewer.ui.panels import corelevel as UC

    window = UC.start(_cut_data(), "NbSCl", ask=False)
    for energy in (202.3, 205.0, 162.5, 163.6, 284.8):
        window.add_peak(energy)
    elements = window.elements
    roles = {elements.element_table.item(r, 0).text():
             elements.element_table.item(r, 1).text()
             for r in range(elements.element_table.rowCount())}
    assert roles["Nb"] == roles["S"] == "candidate"
    elements.set_sample("NbSCl")
    roles = {elements.element_table.item(r, 0).text():
             elements.element_table.item(r, 1).text()
             for r in range(elements.element_table.rowCount())}
    assert roles["Nb"] == roles["S"] == roles["Cl"] == "sample"
    assert roles["C"].startswith("contamination")
    row = [p.binding for p in window.guess.peaks].index(window.peak_energies()[-1])
    assert "C 1s" in elements.peak_table.item(row, 2).text()
    assert "Sample: NbSCl" in window.report_text() or "Nb, S, Cl" in window.report_text()

    created = []
    window.datasetsCreated.connect(created.extend)
    data_edc = window.edc_to_list()
    assert created == [data_edc] and data_edc.kind == "edc"
    assert data_edc.scan.labels["x"] == "Binding energy (eV)"
    window.close()


def test_the_peak_table_previews_and_adds(app):
    window = _strong_and_weak_window()
    window.elements.set_sample("NbS")
    table = window.open_peak_table()
    assert window.open_peak_table() is table            # one per window
    lo, hi = window.window_range()
    assert all(lo <= line.energy <= hi for line in table.lines)
    table.elements_box.setText("Nb Qq")
    assert "not an element" in table.count.text()
    table.elements_box.setText("")
    table.set_range(160, 165)
    assert table.lines and all(160 <= l.energy <= 165 for l in table.lines)

    s2p = next(l for l in table.lines
               if l.name == "S 2p3/2" and l.source == "table")
    assert table.select_line(s2p)
    assert window.preview.isVisible() and window.preview.value() == s2p.energy
    assert table.add_selected() == s2p
    assert window.peak_energies() == [s2p.energy]
    table.close()
    assert not window.preview.isVisible()
    window.close()


def test_a_zoom_window_fits_several_peaks_together(app):
    window = _strong_and_weak_window()
    window.range_button.setChecked(True)
    window.region.setRegion((199.0, 211.0))
    zoom = window.open_zoom()
    assert zoom.range() == (199.0, 211.0) and zoom in window.zooms

    # the shoulder at 207.6 eV is a maximum of -d2I/dE2
    grid, smooth, d2 = zoom.smoothed()
    near = (grid > 206.8) & (grid < 208.4)
    assert abs(grid[near][np.argmax(d2[near])] - 207.6) < 0.2

    # with nothing marked, the fit starts from the second derivative
    fit = zoom.fit_peaks()
    centres = [p.binding for p in fit.peaks]
    assert len(centres) == 3
    assert np.allclose(centres, [202.3, 205.0, 207.6], atol=0.1)
    assert zoom.fit_table.rowCount() == 3
    assert len(zoom._component_curves) == 3
    assert zoom.use_fit() == pytest.approx(centres)   # marked from the fit
    assert len(window.peak_energies()) == 3

    # marked peaks are the starts; a fit moves them
    window.move_peak(2, 207.2)
    fit = zoom.fit_peaks()
    assert abs(fit.peaks[2].binding - 207.6) < 0.1
    zoom.use_fit()
    assert abs(window.peak_energies()[2] - 207.6) < 0.1

    # the range and its fit go to the list and the figure composer
    created = []
    window.datasetsCreated.connect(created.extend)
    data = zoom.to_list()
    assert created == [data] and data.kind == "edc"
    assert data.scan.value.shape[1] == 3 + 3      # data, fit, bg, 3 peaks
    assert "207.6" in data.parameters["peaks"]
    figure = zoom.to_figure(ask=False)
    panels = figure.figure.panels
    assert len(panels) == 1 and len(panels[0].overlays) == 6
    figure.close()

    zoom.set_range(150, 170)
    assert zoom.lo_box.value() == 150 and zoom.fit is None
    window.close()
    assert not window.zooms


def test_the_list_menu_offers_the_check_for_one_cut():
    from arpes_viewer.ui.launcher.list_actions import availability
    assert availability("corelevel", [("c", "Cut")])[0]
    assert not availability("corelevel", [("m", "Map")])[0]
    assert not availability("corelevel", [("c", "Cut"), ("d", "Cut")])[0]
