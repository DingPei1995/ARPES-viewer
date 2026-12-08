"""No mouse drag moves the data in the viewers (owner, 2026-12-08): a drag
slid the picture to odd axis ranges that only "View all" brought back. The
wheel still zooms.

Needs Qt; run headless with QT_QPA_PLATFORM=offscreen.
"""
import os
import time

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt5")
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt              # noqa: E402
from PyQt5.QtGui import QMouseEvent, QWheelEvent                  # noqa: E402
from PyQt5.QtWidgets import QApplication                          # noqa: E402

from arpes_viewer.ui.viewers.widgets import MemoryData            # noqa: E402
from arpes_viewer.ui.viewers import windows as W                  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _drag(app, widget, button, start, end):
    viewport = widget.viewport()
    time.sleep(QApplication.doubleClickInterval() / 1000 + 0.1)

    def send(kind, point, buttons):
        QApplication.sendEvent(viewport, QMouseEvent(
            kind, QPointF(point), button, buttons, Qt.NoModifier))
        app.processEvents()

    send(QEvent.MouseButtonPress, start, button)
    for step in range(1, 6):
        send(QEvent.MouseMove, start + (end - start) * step / 5, button)
    send(QEvent.MouseButtonRelease, end, Qt.NoButton)


def test_a_drag_does_not_move_a_cut_but_the_wheel_zooms(app):
    x, e = np.linspace(-10, 10, 40), np.linspace(-1, 0.2, 30)
    data = MemoryData("cut", (x, e), np.random.default_rng(1).random((40, 30)),
                      {"x": "angle", "y": "E"}, source_label="c")
    window = W.CutWindow(data, "cut", "gray", False)
    window.resize(700, 700)
    window.show()
    try:
        for _ in range(10):
            app.processEvents()
        view = window.view
        graphics = view.ui.graphicsView
        centre = graphics.mapFromScene(view.view_box.sceneBoundingRect().center())
        start, end = centre + QPoint(-80, -60), centre + QPoint(60, 50)
        before = view.view_box.viewRange()
        for button in (Qt.LeftButton, Qt.RightButton, Qt.MiddleButton):
            _drag(app, graphics, button, start, end)
            assert view.view_box.viewRange() == before, button
        # the curves under it neither
        plot = window.panel.edc_plot if hasattr(window.panel, "edc_plot") else None
        if plot is not None:
            curve_box = plot.getPlotItem().vb
            assert curve_box.mouseDragEvent.__name__ == "_no_data_drag"
        # the wheel zooms
        wheel = QWheelEvent(QPointF(centre), QPointF(graphics.mapToGlobal(centre)),
                            QPoint(0, 0), QPoint(0, 120), Qt.NoButton,
                            Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(graphics.viewport(), wheel)
        app.processEvents()
        assert view.view_box.viewRange() != before
    finally:
        window.close()


def _wheel(app, graphics, point, steps):
    for _ in range(abs(steps)):
        wheel = QWheelEvent(QPointF(point), QPointF(graphics.mapToGlobal(point)),
                            QPoint(0, 0), QPoint(0, 120 if steps > 0 else -120),
                            Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
        QApplication.sendEvent(graphics.viewport(), wheel)
        app.processEvents()


def test_the_wheel_zooms_out_no_further_than_the_whole_picture(app):
    x, e = np.linspace(-10, 10, 40), np.linspace(-1, 0.2, 30)
    data = MemoryData("cut", (x, e), np.random.default_rng(1).random((40, 30)),
                      {"x": "angle", "y": "E"}, source_label="c")
    window = W.CutWindow(data, "cut", "gray", False)
    window.resize(700, 700)
    window.show()
    try:
        for _ in range(10):
            app.processEvents()
        view = window.view
        box = view.view_box
        graphics = view.ui.graphicsView
        rect = box.sceneBoundingRect()
        centre = graphics.mapFromScene(rect.center())
        opened = np.array(box.viewRange())
        # out, far: it stops at the picture as it opened
        _wheel(app, graphics, centre, -15)
        np.testing.assert_allclose(box.viewRange(), opened, rtol=0, atol=1e-6)
        # in near a corner, then out: no blank beyond the picture's edges
        corner = graphics.mapFromScene(rect.topLeft()) + QPoint(15, 15)
        _wheel(app, graphics, corner, 6)
        zoomed = np.array(box.viewRange())
        assert (zoomed[:, 1] - zoomed[:, 0] < opened[:, 1] - opened[:, 0]).all()
        _wheel(app, graphics, centre, -2)
        out = np.array(box.viewRange())
        assert (out[:, 0] >= opened[:, 0] - 1e-6).all()
        assert (out[:, 1] <= opened[:, 1] + 1e-6).all()
        _wheel(app, graphics, centre, -20)
        np.testing.assert_allclose(box.viewRange(), opened, rtol=0, atol=1e-6)
    finally:
        window.close()
