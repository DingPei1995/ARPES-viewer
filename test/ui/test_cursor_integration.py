"""Right-click -> "Integrate around the cursor..." (owner, 2026-12-08): under
"Readout cursor" on a cut, where it sets the windows the EDC and MDC are
summed over; greyed while the cursor is off; not on a map's picture. The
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
        texts = _texts(view)
        assert texts.index("Integrate around the cursor...") == texts.index("Readout cursor") + 1
        # greyed without the cursor
        view.set_readout_cursor_visible(False)
        assert view.action_integrate.isVisible()
        assert not view.action_integrate.isEnabled()
        assert view.open_cursor_integration() is None
        view.set_readout_cursor_visible(True)
        assert view.action_integrate.isEnabled()

        dialog = view.open_cursor_integration()
        assert view.open_cursor_integration() is dialog        # one at a time
        form = dialog.layout().itemAt(1).layout()
        labels = [form.itemAt(r, form.LabelRole).widget().text() for r in range(2)]
        assert "EDC" in labels[0] and "Angle" in labels[0]
        assert "MDC" in labels[1] and "E - E_F" in labels[1]

        view.set_readout_index(20, 12)
        dialog.set_widths(1.0, 0.1)
        # the same as the boxes under the picture, both ways
        assert curves.edc_width.value() == 1.0 and curves.mdc_width.value() == 0.1
        curves.mdc_width.setValue(0.05)
        assert dialog.boxes[1][0].value() == 0.05
        # the EDC sums the columns within 1 deg of the cursor
        columns = np.flatnonzero(np.abs(ANGLE - ANGLE[20]) <= 1.0 + 1e-9)
        assert columns.size == 5
        np.testing.assert_allclose(curves.edc_curve.getData()[0],
                                   values[columns].sum(axis=0), rtol=1e-6)
        # and the bands on the picture show it
        assert view.band_half_width(view.readout_vband) == 1.0
        dialog.single_point()
        assert curves.edc_width.value() == 0.0 and curves.mdc_width.value() == 0.0

        # the cursor switched off closes it; the boxes keep working
        view.set_readout_cursor_visible(False)
        assert view.integration_dialog is None
        curves.edc_width.setValue(0.5)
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
            assert "Integrate around the cursor..." not in [
                a.text() for a in view.view_box.menu.actions() if a.isVisible()]
            assert view.open_cursor_integration() is None
    finally:
        window.close()
