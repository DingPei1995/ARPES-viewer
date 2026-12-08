"""The SPEM viewer as two windows: the spatial map and its spectrum (the
cut viewer), the boxes dragged out on them that integrate from the
right-click menu only,
the spectra against position beside and under the map, and the two closing
together.

Needs Qt; run headless with QT_QPA_PLATFORM=offscreen.
"""
import gc
import os
import weakref

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PyQt5")
from PyQt5.QtWidgets import QApplication                          # noqa: E402

from arpes_viewer.ui.viewers.widgets import MemoryData, spatial_profile  # noqa: E402
from arpes_viewer.ui.viewers import windows as W  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def _cube():
    x, y = np.linspace(0, 5, 6), np.linspace(10, 14, 5)
    k, e = np.linspace(-1, 1, 7), np.linspace(-0.5, 0.1, 8)
    values = np.random.default_rng(3).random((y.size, x.size, k.size, e.size))
    return (x, y, k, e), values


def _spem(kind="spem_4d"):
    axes, values = _cube()
    if kind == "spem_1d":
        x, _y, k, e = axes
        return MemoryData("spem_1d", (x, k, e), values[0],
                          {"x": "X (mm)", "y": "k", "z": "E"}, source_label="line")
    return MemoryData("spem_4d", axes, values,
                      {"x": "X (mm)", "y": "Y (mm)", "k": "k", "z": "E"},
                      source_label="s")


@pytest.fixture
def window(app):
    window = W.SpatialScanWindow(_spem(), "spem", "gray", False)
    yield window
    window.close()


def test_the_spectrum_is_a_cut_window_of_its_own(window):
    cut = window.cut_window
    assert isinstance(cut, W.CutWindow)
    assert cut is not window
    # the map window keeps only the map
    assert window.image_panels() == (window.spatial_panel,)
    yi, xi = window._pixel
    np.testing.assert_allclose(cut.view.last_frame,
                               window.data.scan.value4d[yi, xi])
    # the cut window's tools read the spectrum on screen
    np.testing.assert_allclose(cut.data.cut_frame, cut.view.last_frame)


def test_moving_the_cursor_moves_the_spectrum(window):
    scan = window.data.scan
    window._on_cursor_moved(1, 4)
    np.testing.assert_allclose(window.cut_window.view.last_frame, scan.value4d[1, 4])
    assert "4" in window.cut_window.slice_label()


def _menu_texts(view):
    return [a.text() for a in view.view_box.menu.actions()]


def test_the_box_entries_in_the_right_click_menu(window):
    spatial, spectrum = window.spatial_view, window.cut_window.view
    assert "Update the spectrum with this box" in _menu_texts(spatial)
    assert "Update the map with this box" in _menu_texts(spectrum)
    for view in (spatial, spectrum):
        texts = _menu_texts(view)
        # a click dismisses the box; moving the cursor leaves an integration;
        # Export is in Functions; axes are swapped in the Datasets box; the
        # view's Reset does what View All did
        for gone in ("Remove the box", "Spectrum at the cursor again",
                     "Full map again", "Export", "Swap X and Y", "View All"):
            assert gone not in texts, texts
        assert not any("Selection" in t or "profile" in t.lower() or "Stack" in t
                       for t in texts), texts
    # no box yet: nothing to apply
    box = window.selection_box
    box._sync_menu()
    assert not box.action_apply.isEnabled()
    assert not hasattr(box, "action_reset")
    # the old row of checkbox, corners and Refresh is gone
    assert not hasattr(window, "selection_bar")
    assert not window.spatial_panel.selection_row_enabled


def test_spatial_box_integrates_only_from_the_menu(window):
    scan = window.data.scan
    box = window.selection_box
    before = np.array(window.cut_window.view.last_frame)
    box.set_corners(1, 11, 3, 12, apply=False)
    # drawn, not applied: nothing computed yet
    np.testing.assert_allclose(window.cut_window.view.last_frame, before)
    box._sync_menu()
    assert box.action_apply.isEnabled()
    box.action_apply.trigger()
    expected = scan.value4d[1:3, 1:4].sum(axis=(0, 1))
    np.testing.assert_allclose(window.cut_window.view.last_frame, expected)
    # used, the box goes, as a desktop selection does
    assert window.spatial_view.selection_roi is None
    box._sync_menu()
    assert not box.action_apply.isEnabled()
    assert box.result_shown
    # the cursor reported on the pixel it is on is not a move: the sum stays
    window._on_cursor_moved(*window._pixel)
    np.testing.assert_allclose(window.cut_window.view.last_frame, expected)
    # moved, the sum is let go and the spectrum follows the cursor again
    window._on_cursor_moved(0, 1)
    assert not box.result_shown
    np.testing.assert_allclose(window.cut_window.view.last_frame, scan.value4d[0, 1])
    window._on_cursor_moved(2, 2)
    np.testing.assert_allclose(window.cut_window.view.last_frame, scan.value4d[2, 2])


def test_spectrum_box_integrates_the_map_from_the_menu(window):
    scan = window.data.scan
    overview = np.array(window._spatial_map)
    box = window.cut_window.selection_box
    box.set_corners(-0.4, -0.4, 0.4, -0.2, apply=False)
    np.testing.assert_allclose(window._spatial_map, overview)
    box.action_apply.trigger()
    ik = np.nonzero((scan.k >= -0.4) & (scan.k <= 0.4))[0]
    ie = np.nonzero((scan.z >= -0.4) & (scan.z <= -0.2))[0]
    expected = scan.value4d[:, :, ik][:, :, :, ie].sum(axis=(2, 3))
    np.testing.assert_allclose(window._spatial_map, expected)
    # the box is gone, the integrated map stays
    assert window.cut_window.view.selection_roi is None
    np.testing.assert_allclose(window._spatial_map, expected)
    # a box drawn and removed unused changes nothing
    box.set_corners(-0.4, -0.4, 0.4, -0.2, apply=False)
    box.remove()
    assert window.cut_window.view.selection_roi is None
    np.testing.assert_allclose(window._spatial_map, expected)
    # the spectrum's cursor switched on is not a move; moved, the full map
    # comes back
    cut = window.cut_window
    cut.view.set_readout_cursor_visible(True)
    np.testing.assert_allclose(window._spatial_map, expected)
    ix, iy = cut.view.readout_indices()
    cut.view.set_readout_index(ix=ix + 1)
    assert not box.result_shown
    np.testing.assert_allclose(window._spatial_map, overview)


def _drag(app, view, start, end, modifiers=None, button=None):
    """A left-button drag on the picture, in widget pixels."""
    from PyQt5.QtCore import QEvent, QPointF, Qt
    from PyQt5.QtGui import QMouseEvent
    modifiers = Qt.NoModifier if modifiers is None else modifiers
    button = Qt.LeftButton if button is None else button
    viewport = view.ui.graphicsView.viewport()
    # not a double click with the drag before
    import time
    time.sleep(QApplication.doubleClickInterval() / 1000 + 0.1)

    def send(kind, point, buttons):
        event = QMouseEvent(kind, QPointF(point), button, buttons, modifiers)
        QApplication.sendEvent(viewport, event)
        app.processEvents()

    send(QEvent.MouseButtonPress, start, button)
    for step in range(1, 6):
        send(QEvent.MouseMove, start + (end - start) * step / 5, button)
    send(QEvent.MouseButtonRelease, end, Qt.NoButton)


def _click(app, view, point):
    from PyQt5.QtCore import QEvent, QPointF, Qt
    from PyQt5.QtGui import QMouseEvent
    import time
    time.sleep(QApplication.doubleClickInterval() / 1000 + 0.1)
    viewport = view.ui.graphicsView.viewport()
    for kind, buttons in ((QEvent.MouseButtonPress, Qt.LeftButton),
                          (QEvent.MouseButtonRelease, Qt.NoButton)):
        QApplication.sendEvent(viewport, QMouseEvent(
            kind, QPointF(point), Qt.LeftButton, buttons, Qt.NoModifier))
        app.processEvents()


def _pixel(view, x, y):
    from PyQt5.QtCore import QPointF
    scene = view.view_box.mapViewToScene(QPointF(x, y))
    return view.ui.graphicsView.mapFromScene(scene)


@pytest.mark.parametrize("which", ["map", "spectrum"])
def test_dragging_draws_the_box(app, window, which):
    from PyQt5.QtCore import Qt
    """A plain left drag on the picture draws the box, from where the
    button went down to where it was released -- as on a desktop."""
    target = window if which == "map" else window.cut_window
    view = window.spatial_view if which == "map" else window.cut_window.view
    box = window.selection_box if which == "map" else window.cut_window.selection_box
    target.resize(700, 700)
    target.show()
    try:
        for _ in range(10):
            app.processEvents()
        x, y = view._xarray, view._yarray
        if which == "map":
            # away from the readout cursor in the middle
            corners = (float(x[0]) + 0.2, float(y[0]) + 0.2,
                       float(x[2]) - 0.2, float(y[1]) + 0.2)
        else:
            corners = (-0.8, -0.45, -0.3, -0.3)
        drawn = []
        box.drawn.connect(lambda: drawn.append(True))
        before = view.readout_position()
        _drag(app, view, _pixel(view, corners[0], corners[3]),
              _pixel(view, corners[2], corners[1]))
        assert drawn == [True]
        np.testing.assert_allclose(box.corners(), corners, atol=0.05)
        # the readout cursor stayed where it was
        if before is not None:
            np.testing.assert_allclose(view.readout_position(), before)
        # a desktop-style box: dashed, no grips, not draggable
        roi = view.selection_roi
        assert roi.getHandles() == [] and not roi.translatable
        assert roi.acceptedMouseButtons() == Qt.NoButton
        # a new drag, away from the cursor, replaces the box
        other = ((4.5, 13.5), (3.8, 13.0)) if which == "map" else ((0.8, 0.05), (0.5, -0.05))
        _drag(app, view, _pixel(view, *other[0]), _pixel(view, *other[1]))
        (xa, ya), (xb, yb) = other
        np.testing.assert_allclose(box.corners(), (xb, yb, xa, ya), atol=0.05)
        corners = box.corners()
        # a drag starting on the box draws a new one too
        xa, ya, xb, yb = corners
        mid = ((xa + xb) / 2, (ya + yb) / 2)
        _drag(app, view, _pixel(view, *mid), _pixel(view, xb + 0.05, yb + 0.05))
        np.testing.assert_allclose(box.corners(), (mid[0], mid[1], xb + 0.05, yb + 0.05),
                                   atol=0.05)
        corners = box.corners()
        # no drag moves the data: right-drag (stretch) and middle-drag
        # (pan) leave the view where it was
        range_before = view.view_box.viewRange()
        for button in (Qt.RightButton, Qt.MiddleButton):
            _drag(app, view, _pixel(view, 4.0 if which == "map" else 0.6, 13.8 if which == "map" else 0.0),
                  _pixel(view, 1.0 if which == "map" else -0.6, 10.5 if which == "map" else -0.4),
                  button=button)
            assert view.view_box.viewRange() == range_before
            assert box.corners() == pytest.approx(corners)
        # a single click on the picture dismisses the box, as on a desktop
        dismissed = []
        box.view.selectionDismissed.connect(lambda: dismissed.append(True))
        _click(app, view, _pixel(view, *other[0]))
        assert box.corners() is None and dismissed == [True]
    finally:
        target.hide()


@pytest.mark.parametrize("mode", ["E", "k"])
def test_spectra_against_position(window, mode):
    scan = window.data.scan
    window.set_profile_mode(mode)
    cut = window.cut_window
    assert cut.range_region is not None
    assert cut.range_region.orientation == ("vertical" if mode == "E" else "horizontal")
    lo, hi = (-0.5, 0.2) if mode == "E" else (-0.3, 0.0)
    cut.set_range(lo, hi)
    window._on_cursor_moved(2, 3)
    arrays = window.refresh_profiles()
    axis = scan.k if mode == "E" else scan.z
    band = np.nonzero((axis >= lo) & (axis <= hi))[0]
    cube = scan.value4d
    if mode == "E":
        row = cube[2, :, band.min():band.max() + 1, :].sum(axis=1)     # (x, E)
        col = cube[:, 3, band.min():band.max() + 1, :].sum(axis=1)     # (y, E)
    else:
        row = cube[2, :, :, band.min():band.max() + 1].sum(axis=2)     # (x, k)
        col = cube[:, 3, :, band.min():band.max() + 1].sum(axis=2)     # (y, k)
    bottom, bx, by = arrays["bottom"]
    right, rx, ry = arrays["right"]
    np.testing.assert_allclose(bottom, row.T)
    np.testing.assert_allclose(bx, scan.x)
    np.testing.assert_allclose(right, col)
    np.testing.assert_allclose(ry, scan.y)
    assert window.right_profile.isVisibleTo(window)
    assert window.bottom_profile.isVisibleTo(window)


def test_profile_boxes_are_exclusive(window):
    boxes = window.profile_boxes
    boxes["E"].setChecked(True)
    assert window.profile_mode == "E"
    boxes["k"].setChecked(True)
    assert window.profile_mode == "k"
    assert not boxes["E"].isChecked()
    assert window.cut_window.range_region.orientation == "horizontal"
    boxes["k"].setChecked(False)
    assert window.profile_mode is None
    assert window.cut_window.range_region is None
    assert not window.right_profile.isVisibleTo(window)


def test_profiles_follow_a_swapped_map(window):
    scan = window.data.scan
    window.set_swap_xy(True)
    window.set_profile_mode("E")
    arrays = window.profile_arrays()
    np.testing.assert_allclose(arrays["bottom"][1], scan.y)
    np.testing.assert_allclose(arrays["right"][2], scan.x)


def test_spatial_profile_reader():
    (_x, _y, _k, _e), values = _cube()
    out = spatial_profile(values, "y", 2, slice(1, 3), slice(None), "E")
    np.testing.assert_allclose(out, values[:, 2, 1:3, :].sum(axis=1))
    with pytest.raises(ValueError):
        spatial_profile(values, "z", 0, slice(None), slice(None), "E")


@pytest.mark.parametrize("close_first", ["map", "spectrum"])
def test_closing_one_closes_both_and_lets_go(app, close_first):
    window = W.SpatialScanWindow(_spem(), "spem", "gray", False)
    window.show()
    cut = window.cut_window
    assert cut.isVisible()
    closed = []
    window.closed.connect(lambda w: closed.append("map"))
    cut.closed.connect(lambda w: closed.append("spectrum"))
    (window if close_first == "map" else cut).close()
    app.processEvents()
    assert not window.isVisible() and not cut.isVisible()
    assert sorted(closed) == ["map", "spectrum"]
    assert window.cut_window is None
    assert cut.data.scan.value is None
    refs = (weakref.ref(window), weakref.ref(cut))
    del window, cut
    gc.collect()
    app.processEvents()
    gc.collect()
    assert all(ref() is None for ref in refs)


def test_a_line_scan_has_no_boxes(app):
    window = W.SpatialScanWindow(_spem("spem_1d"), "line", "gray", False)
    try:
        assert window.selection_box is None
        assert window.profile_boxes == {}
        assert window.cut_window.selection_box is None
        window._on_cursor_moved(0, 2)
        np.testing.assert_allclose(window.cut_window.view.last_frame,
                                   window.data.scan.value[2])
    finally:
        window.close()


def test_snapshot_of_the_spectrum(window):
    popout = window.open_popout()
    try:
        np.testing.assert_allclose(popout.view.last_frame,
                                   window.cut_window.view.last_frame)
    finally:
        popout.close()


def test_the_readout_cursor_picks_the_pixel(window):
    import pyqtgraph as pg
    view = window.spatial_view
    # on from the start, and no second (red target) cursor on the map
    assert view.readout_cursor is not None
    assert view.action_readout.isChecked()
    targets = [item for item in view.plot.items
               if isinstance(item, pg.TargetItem)]
    assert targets == [view.readout_cursor]
    scan = window.data.scan
    assert view.move_readout_to(x=scan.x[4], y=scan.y[1]) is None
    np.testing.assert_allclose(window.cut_window.view.last_frame, scan.value4d[1, 4])
    assert window.spatial_panel.cursor_widget.isVisibleTo(window.spatial_panel)
    # off and on again: back where it was, not in the middle
    view.set_readout_cursor_visible(False)
    view.set_readout_cursor_visible(True)
    np.testing.assert_allclose(view.readout_position(), (scan.x[4], scan.y[1]))


def test_export_is_in_the_functions_menu(window):
    texts = [a.text() for a in window.function_actions("Export")]
    assert texts == ["Export data (.nxs, Igor)...", "Export image...",
                     "Export axes (.eps)..."]
    dialog = window.export_panel(1)
    try:
        assert dialog is not None and dialog.isVisible()
    finally:
        dialog.close()


def test_a_spatial_scan_can_have_x_and_y_swapped(window):
    data = window.data
    result = W.swapped_dataset(data, "s", 0, 1)     # array order: y, x
    np.testing.assert_allclose(result.scan.value4d,
                               np.swapaxes(data.scan.value4d, 0, 1))
    np.testing.assert_allclose(result.scan.x, data.scan.y)
    assert result.scan.labels["x"] == "Y (mm)"
    assert "swap" in result.source_label


def test_swapping_carries_the_box(window):
    box = window.selection_box
    box.set_corners(1, 11, 3, 12, apply=False)
    window.set_swap_xy(True)
    np.testing.assert_allclose(box.corners(), (11, 1, 12, 3))


def test_the_band_row_shows_only_with_a_band(window):
    cut = window.cut_window
    assert not cut.range_strip.isVisibleTo(cut)
    window.set_profile_mode("E")
    assert cut.range_strip.isVisibleTo(cut)
    window.set_profile_mode(None)
    assert not cut.range_strip.isVisibleTo(cut)


@pytest.mark.parametrize("mode", ["E", "k"])
def test_line_cursors_on_the_side_pictures(window, mode):
    scan = window.data.scan
    window.set_profile_mode(mode)
    window._on_cursor_moved(2, 3)
    arrays = window.refresh_profiles()
    spectral = scan.z if mode == "E" else scan.k
    at = float(spectral[2])
    # the menu entries are there
    assert set(window.line_cursor_actions) == {"right", "bottom"}
    window.set_line_cursor("right", True, value=at)
    window.set_line_cursor("bottom", True, value=at)
    assert window.line_cursor_actions["right"].isChecked()
    positions, intensity, where = window.line_curve("right")
    np.testing.assert_allclose(positions, scan.y)
    np.testing.assert_allclose(intensity, arrays["right"][0][:, 2])
    assert where == pytest.approx(at)
    positions, intensity, _ = window.line_curve("bottom")
    np.testing.assert_allclose(positions, scan.x)
    np.testing.assert_allclose(intensity, arrays["bottom"][0][2, :])
    assert window.far_right_curve.isVisibleTo(window)
    assert window.far_bottom_curve.isVisibleTo(window)
    # the curve follows the profiles when the cursor moves on the map
    window._on_cursor_moved(0, 1)
    window.refresh_profiles()
    np.testing.assert_allclose(window.line_curve("right")[1],
                               window.profile_arrays()["right"][0][:, 2])
    # off: the far plot goes, the other stays
    window.line_cursor_actions["right"].setChecked(False)
    assert window.line_cursors["right"] is None
    assert not window.far_right_curve.isVisibleTo(window)
    assert window.far_bottom_curve.isVisibleTo(window)
    # switching the spectral axis keeps the cursor, inside the new axis
    other = "k" if mode == "E" else "E"
    window.set_profile_mode(other)
    axis = scan.k if other == "k" else scan.z
    value = window.line_cursors["bottom"].value()
    assert axis.min() <= value <= axis.max()
    assert window.line_curve("bottom") is not None
    # no profile: nothing beside the map
    window.set_profile_mode(None)
    assert not window.far_bottom_curve.isVisibleTo(window)


def test_a_box_can_be_drawn_inside_the_band(app, window):
    """A drag inside the E-vs-position band draws the box: only the band's
    two lines take the mouse, not the shaded area between."""
    cut = window.cut_window
    cut.resize(700, 700)
    cut.show()
    try:
        window.set_profile_mode("E")
        cut.set_range(-0.6, 0.6)
        region = cut.range_region
        assert not region.movable
        assert all(line.movable for line in region.lines)
        for _ in range(10):
            app.processEvents()
        view = cut.view
        _drag(app, view, _pixel(view, -0.2, -0.1), _pixel(view, 0.3, -0.4))
        np.testing.assert_allclose(cut.selection_box.corners(),
                                   (-0.2, -0.4, 0.3, -0.1), atol=0.05)
        # the band did not move
        assert cut.range_values() == pytest.approx((-0.6, 0.6))
    finally:
        cut.hide()


def test_a_line_cursor_does_not_squeeze_the_map(app, window):
    from arpes_viewer.ui.common import screen
    screen.LIMIT_TO_SCREEN, saved = False, screen.LIMIT_TO_SCREEN
    try:
        window.resize(900, 900)
        window.show()

        def map_size():
            for _ in range(30):
                app.processEvents()
            box = window.spatial_view.view_box
            return box.width(), box.height()

        start = map_size()
        window.set_profile_mode("E")
        assert map_size() == pytest.approx(start, abs=3)
        window.set_line_cursor("bottom", True)
        assert map_size() == pytest.approx(start, abs=3)
        window.set_line_cursor("right", True)
        assert map_size() == pytest.approx(start, abs=3)
        window.set_line_cursor("bottom", False)
        window.set_line_cursor("right", False)
        window.set_profile_mode(None)
        assert map_size() == pytest.approx(start, abs=3)
        assert (window.width(), window.height()) == (900, 900)
    finally:
        screen.LIMIT_TO_SCREEN = saved
        window.hide()


def test_the_spectrum_is_summed_around_the_cursor(window, app):
    scan = window.data.scan                  # x, y steps are both 1
    spatial = window.spatial_view
    action = spatial.action_integrate
    menu = _menu_texts(spatial)
    # just under the readout cursor in the menu, a tick-box
    assert menu.index("Integrate around the cursor") == menu.index("Readout cursor") + 1
    assert action.isVisible() and action.isEnabled() and action.isCheckable()
    window._on_cursor_moved(2, 3)                    # y index 2, x index 3
    # ticked: a box two pixels either way around the cursor (clipped at
    # the map's edges: 5 rows x 5 columns here)
    action.setChecked(True)
    assert window.cursor_window() == (2.0, 2.0)
    np.testing.assert_allclose(window.cut_window.view.last_frame,
                               scan.value4d[0:5, 1:6].sum(axis=(0, 1)))
    assert "25 pixels" in window.cut_window.slice_label()
    box = spatial.readout_box
    assert box is not None and len(box.handles) == 8
    np.testing.assert_allclose(box.size(), (5.0, 5.0))   # over whole pixels
    # a handle dragged: the box resized about the cursor and snapped to the
    # pixels whose centres it holds -- one either way in x, none in y
    box.setSize((3.4, 1.2))
    assert window.cursor_window() == (1.0, 0.0)
    np.testing.assert_allclose(box.size(), (3.0, 1.0))
    np.testing.assert_allclose(window.cut_window.view.last_frame,
                               scan.value4d[2:3, 2:5].sum(axis=(0, 1)))
    centre = box.pos() + box.size() / 2
    np.testing.assert_allclose((centre[0], centre[1]), spatial.readout_position())
    # it follows the cursor, clipped at the edges of the map
    window.spatial_view.set_cursor_position(scan.x[0], scan.y[0])
    app.processEvents()
    np.testing.assert_allclose(window.cut_window.view.last_frame,
                               scan.value4d[0:1, 0:2].sum(axis=(0, 1)))
    centre = box.pos() + box.size() / 2
    np.testing.assert_allclose((centre[0], centre[1]), (scan.x[0], scan.y[0]))
    # unticked: the single pixel again, no box
    action.setChecked(False)
    assert window.cursor_window() == (0.0, 0.0)
    np.testing.assert_allclose(window.cut_window.view.last_frame, scan.value4d[0, 0])
    assert spatial.readout_box is None
    # greyed while the cursor is off
    spatial.set_readout_cursor_visible(False)
    assert not action.isEnabled()
    spatial.set_readout_cursor_visible(True)
    assert action.isEnabled() and not action.isChecked()


def test_a_box_sum_gives_way_to_the_cursor_window_too(window):
    scan = window.data.scan
    box = window.selection_box
    box.set_corners(1, 11, 3, 12)
    assert box.result_shown
    window.set_cursor_window(1.0, 0.0)               # a new window: the cursor's
    assert not box.result_shown
    row, col = window._pixel
    np.testing.assert_allclose(
        window.cut_window.view.last_frame,
        scan.value4d[row:row + 1, max(col - 1, 0):col + 2].sum(axis=(0, 1)))


@pytest.mark.parametrize("fill", [np.nan, 0.0])
def test_an_untrimmed_stopped_scan_sums_only_what_was_measured(app, fill):
    """A scan stopped part-way and opened untrimmed (the trim off, or a
    pattern it does not recognise): sums over a region reaching the pixels
    never measured are the sums of the measured ones, not NaN, and nothing
    raises."""
    axes, values = _cube()
    values[3, 2:] = fill
    values[4:] = fill
    data = MemoryData("spem_4d", axes, values,
                      {"x": "X (mm)", "y": "Y (mm)", "k": "k", "z": "E"},
                      source_label="stopped")
    window = W.SpatialScanWindow(data, "spem", "gray", False)
    try:
        window._on_cursor_moved(3, 2)
        window.spatial_view.action_integrate.setChecked(True)     # 2 either way
        expected = np.nansum(values[1:5, 0:5], axis=(0, 1))
        np.testing.assert_allclose(window.cut_window.view.last_frame, expected)
        assert np.isfinite(window.cut_window.view.last_frame).all()
        # a pixel never measured, on its own: NaN (drawn blank), no error
        window.spatial_view.action_integrate.setChecked(False)
        window._on_cursor_moved(4, 4)
        frame = window.cut_window.view.last_frame
        assert np.isnan(frame).all() if np.isnan(fill) else (frame == 0).all()
    finally:
        window.close()
