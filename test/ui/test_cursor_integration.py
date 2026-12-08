"""Right-click -> "Integrate around the cursor" (owner, 2026-12-08): a
tick-box under "Readout cursor" on a cut, opening the EDC and MDC windows as
bands whose edges are dragged; greyed while the cursor is off; not on a
map's picture. The
spatial map of a SPEM scan is in test_spem_windows.py.

Needs Qt; run headless with QT_QPA_PLATFORM=offscreen.
"""
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication                          # noqa: E402

from arpes_viewer.ui.viewers.widgets import MemoryData            # noqa: E402
from arpes_viewer.ui.viewers import windows as W                  # noqa: E402

ANGLE = np.linspace(-10, 10, 41)
ENERGY = np.linspace(-1.0, 0.2, 25)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _texts(view):
    return [a.text() for a in view.view_box.menu.actions()]


def test_a_cut_sums_its_edc_and_mdc_around_the_cursor(app):
    values = np.random.default_rng(2).random((ANGLE.size, ENERGY.size))
    data = MemoryData("cut", (ANGLE, ENERGY), values,
                      {"x": "Angle (deg)", "y": "E - E_F (eV)"}, source_label="c")
    window = W.CutWindow(data, "cut", "gray", False)
    try:
        view, curves = window.view, window.panel.curves
        action = view.action_integrate
        texts = _texts(view)
        assert texts.index("Integrate around the cursor") == texts.index("Readout cursor") + 1
        # greyed without the cursor
        view.set_readout_cursor_visible(False)
        assert action.isVisible() and not action.isEnabled()
        view.set_readout_cursor_visible(True)
        assert action.isEnabled() and not action.isChecked()

        view.set_readout_index(20, 12)
        # ticked: bands two points either way, as the +/- boxes
        action.setChecked(True)
        assert curves.edc_width.value() == pytest.approx(1.0)      # 2 x 0.5 deg
        assert curves.mdc_width.value() == pytest.approx(0.1)      # 2 x 0.05 eV
        vband, hband = view.readout_vband, view.readout_hband
        assert vband.isVisible() and hband.isVisible()
        assert all(line.movable for line in vband.lines + hband.lines)

        # an edge of the EDC band dragged out: the window widens, the other
        # edge follows, centred on the cursor
        x, y = view.readout_position()
        vband.lines[1].setValue(x + 1.5)
        assert curves.edc_width.value() == pytest.approx(1.5)
        lo, hi = vband.getRegion()
        assert lo == pytest.approx(x - 1.5) and hi == pytest.approx(x + 1.5)
        columns = np.flatnonzero(np.abs(ANGLE - ANGLE[20]) <= 1.5 + 1e-9)
        assert columns.size == 7
        np.testing.assert_allclose(curves.edc_curve.getData()[0],
                                   values[columns].sum(axis=0), rtol=1e-6)
        # the MDC band's lower edge dragged in
        hband.lines[0].setValue(y - 0.05)
        assert curves.mdc_width.value() == pytest.approx(0.05)
        # typing in the +/- boxes moves the bands too
        curves.edc_width.setValue(0.5)
        assert vband.getRegion()[1] == pytest.approx(x + 0.5)
        # unticked: the single line again
        action.setChecked(False)
        assert curves.edc_width.value() == 0.0 and curves.mdc_width.value() == 0.0
        assert not vband.isVisible() and not hband.isVisible()
        # a +/- typed ticks it
        curves.mdc_width.setValue(0.1)
        assert action.isChecked()
    finally:
        window.close()


def test_not_on_a_map(app):
    defl = np.linspace(-5, 5, 6)
    cube = np.random.default_rng(1).random((defl.size, ANGLE.size, ENERGY.size))
    data = MemoryData("map", (defl, ANGLE, ENERGY), cube,
                      {"x": "Angle, deflector (deg)", "k": "Angle, slit (deg)",
                       "z": "E - E_F (eV)"}, source_label="m")
    window = W.ContourWindow(data, "map", "gray", False)
    try:
        for panel in window.image_panels():
            view = panel.view
            view.set_readout_cursor_visible(True)
            assert not view.action_integrate.isVisible()
            assert "Integrate around the cursor" not in [
                a.text() for a in view.view_box.menu.actions() if a.isVisible()]
    finally:
        window.close()
