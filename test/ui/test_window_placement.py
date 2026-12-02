"""Viewer windows open where their kind was last moved to
(ui/common/placement.py); the first time, where the system (or the opener)
puts them, kept on the screen.

Needs Qt; run headless with QT_QPA_PLATFORM=offscreen.
"""
import json
import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt5")
from PyQt5.QtCore import QPoint                                    # noqa: E402
from PyQt5.QtGui import QGuiApplication                            # noqa: E402
from PyQt5.QtWidgets import QApplication                           # noqa: E402

from arpes_viewer.ui.common import placement                      # noqa: E402
from arpes_viewer.ui.viewers import windows as W                  # noqa: E402
from arpes_viewer.ui.viewers.widgets import MemoryData            # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _cut():
    data = MemoryData("cut", (np.linspace(-10, 10, 41), np.linspace(-1, 0.2, 61)),
                      np.random.default_rng(0).random((41, 61)),
                      {"x": "Angle (deg)", "y": "E - E_F (eV)"}, source_label="c")
    window = W.CutWindow(data, "c", "gray", False)
    window.resize(400, 300)
    return window


def _spem():
    x, y = np.linspace(0, 5, 6), np.linspace(10, 14, 5)
    k, e = np.linspace(-1, 1, 7), np.linspace(-0.5, 0.1, 8)
    values = np.random.default_rng(3).random((5, 6, 7, 8))
    return MemoryData("spem_4d", (x, y, k, e), values,
                      {"x": "X (mm)", "y": "Y (mm)", "k": "k", "z": "E"},
                      source_label="s")


def _corner(window):
    point = window.frameGeometry().topLeft()
    return point.x(), point.y()


def test_a_viewer_opens_where_its_kind_was_last_moved(app):
    first = _cut()
    first.show()
    app.processEvents()
    assert placement.remembered("CutWindow") is None    # not moved: nothing kept
    first.move(120, 90)                                 # the person drags it
    app.processEvents()
    assert placement.remembered("CutWindow") == _corner(first)
    first.close()
    placement._save()
    with open(placement.path(), encoding="utf-8") as f:
        assert json.load(f)["CutWindow"] == list(_corner(first))

    second = _cut()
    second.show()
    app.processEvents()
    assert _corner(second) == placement.remembered("CutWindow")
    # a third while the second is still there is shifted, not hidden under it
    third = _cut()
    third.show()
    app.processEvents()
    x, y = placement.remembered("CutWindow")
    assert _corner(third) == (x + placement.CASCADE, y + placement.CASCADE)
    second.close()
    third.close()


def test_a_position_off_every_screen_is_ignored(app):
    placement.remember("CutWindow", -50000, -50000)
    window = _cut()
    window.show()
    app.processEvents()
    assert _corner(window) != (-50000, -50000)
    window.close()


def test_the_spem_spectrum_stays_on_the_screen_then_follows_the_person(app):
    area = QGuiApplication.primaryScreen().availableGeometry()
    window = W.SpatialScanWindow(_spem(), "spem", "gray", False)
    window.resize(600, 400)
    window.move(area.right() - 650, area.top())         # near the right edge
    window.show()
    app.processEvents()
    cut = window.cut_window
    frame = cut.frameGeometry()
    assert area.contains(frame.topLeft())
    assert frame.right() <= area.right() + 1             # not off the screen
    cut.move(area.left() + 10, area.top() + 40)
    app.processEvents()
    moved = _corner(cut)
    window.close()

    again = W.SpatialScanWindow(_spem(), "spem", "gray", False)
    again.show()
    app.processEvents()
    assert _corner(again.cut_window) == moved
    again.close()


def test_keep_on_screen_pulls_a_window_back(app):
    window = _cut()
    area = QGuiApplication.primaryScreen().availableGeometry()
    x, y = placement.keep_on_screen(window, area.right() - 10, area.top(),
                                    near=QPoint(area.right() - 10, area.top()))
    assert x + window.frameGeometry().width() <= area.right() + 1
    window.close()
