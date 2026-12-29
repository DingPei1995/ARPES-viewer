"""The figure composer's page: spans, pictures, the page height."""
import numpy as np
import pytest

from arpes_viewer.tools.output import figure as F


# --------------------------------------------------------------------------
# Spans, pictures in their own shape, a page that follows its panels
# --------------------------------------------------------------------------
def _data_panel():
    return F.Panel(data=F.PanelData(array=np.ones((10, 8)),
                                    x=np.linspace(0, 1, 10),
                                    y=np.linspace(0, 1, 8)))


def test_a_panel_can_span_grid_cells():
    picture = F.Panel(data=F.picture_data(np.zeros((100, 200, 4), np.uint8)),
                      span=(1, 2))
    panels = [picture] + [_data_panel() for _ in range(4)]
    figure = F.Figure(panels)
    assert F.Figure.span_cells(panels, 3) == [
        (0, 0, 1, 2), (0, 2, 1, 1), (1, 0, 1, 1), (1, 1, 1, 1), (1, 2, 1, 1)]
    figure.freeze()
    figure.arrange_grid(2, 3)
    one = panels[1].frame
    wide = picture.frame
    assert wide[2] > 1.4 * one[2]                      # more than one cell
    assert wide[3] == pytest.approx(one[3])            # as tall as the row
    assert wide[3] == pytest.approx(wide[2] * 0.5)     # its own shape
    assert panels[2].frame[1] > one[1]                 # next row


def test_the_page_follows_a_panel_moved_by_hand():
    figure = F.Figure([_data_panel(), _data_panel()], rows=1, cols=2)
    figure.freeze()
    before = figure.style.height_mm
    x, y, w, h = figure.panels[1].frame
    figure.move_panel(figure.panels[1], (x, y + 40.0, w, h))
    assert figure.style.height_mm > before + 30.0
    figure.move_panel(figure.panels[1], (x, y, w, h))
    assert figure.style.height_mm == pytest.approx(before, abs=3.0)


def test_inner_tick_numbers_keep_room_for_them():
    figure = F.Figure([_data_panel(), _data_panel()], rows=1, cols=2)
    figure.style.edge_labels_only = True
    figure.style.inner_tick_numbers = True
    assert not figure.shows_y_labels(1)                # the name: edges only
    left, *_ = figure.margins_mm()
    assert left > 0


def test_edge_labels_only_keeps_different_axis_labels():
    """Panels with different y (or x) axis labels keep their tick labels and
    axis titles even when edge_labels_only=True, in both grid and free layouts."""
    p_cut = F.Panel(data=F.PanelData(
        array=np.ones((10, 8)), x=np.linspace(-1, 1, 10), y=np.linspace(-0.5, 0.0, 8),
        x_label="k_∥ (Å^-1)", y_label="E − E_F (eV)"))
    p_cut2 = F.Panel(data=F.PanelData(
        array=np.ones((10, 8)), x=np.linspace(-1, 1, 10), y=np.linspace(-0.5, 0.0, 8),
        x_label="k_∥ (Å^-1)", y_label="E - E_F (eV)"))
    p_xy = F.Panel(data=F.PanelData(
        array=np.ones((10, 8)), x=np.linspace(15, 120, 10), y=np.linspace(0.3, 0.6, 8),
        x_label="Temperature (K)", y_label="Δk (Å^-1)"))
    fig = F.Figure([p_cut, p_cut2, p_xy], rows=1, cols=3)
    fig.style.edge_labels_only = True
    assert fig.shows_y_labels(0) is True
    assert fig.shows_y_labels(1) is False       # same E - E_F axis as panel 0
    assert fig.shows_y_labels(2) is True        # different Δk axis -> keep!
    fig.freeze()
    fig.arrange_grid(1, 3)
    assert fig.panels[0].y_labels is True
    assert fig.panels[1].y_labels is False
    assert fig.panels[2].y_labels is True


