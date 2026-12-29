"""Tests of the window to compare curves."""
import numpy as np
import pytest
from PyQt6.QtCore import Qt

from conftest import CONSTANTS, write_mpms3
from test_main_window import pump, window  # noqa: F401 (window is a fixture)

FIELDS = (0, 1000, 2000, 3000, 4000)
SEQUENCE = [(2.0, H, 1e-4 + 1e-8 * H) for H in FIELDS] + \
    [(T, H, 1e-3 / T) for H in (100, 500) for T in (2.0, 4.0, 6.0, 8.0, 10.0, 12.0)]


@pytest.fixture
def dialog(app, window, tmp_path):  # noqa: F811
    from src.gui.comparedialog import CompareDialog
    for name in ("p1.rw.dat", "p2.rw.dat"):
        window.add_measurement(write_mpms3(tmp_path / name, SEQUENCE), None, CONSTANTS["MPMS3"], "MPMS3")
    window.show_measurement(window.measurements[0])
    dialog = CompareDialog(window.measurements, window.current_measurement,
                           {id(c.measurement): c.color_index for c in window.__collapsibles__()}, window)
    dialog.show()
    pump(app)
    yield dialog
    dialog.close()


def shown(dialog):
    return [(scatter.get_label(), scatter.index_map.tolist()) for scatter in dialog.preview.ax.collections]


def test_curves_of_the_current_measurement_are_ticked(dialog):
    assert [button.text() for button in dialog.kind_buttons.values()] == ["M(T): 4 curves", "M(H): 2 curves"]
    assert shown(dialog) == [("100 Oe", list(range(5, 11))), ("500 Oe", list(range(11, 17)))]
    assert dialog.preview.ax.get_xlabel() == "Temperature [K]"
    dialog.kind_buttons["H"].click()
    assert shown(dialog) == [("2 K", list(range(5)))]
    assert dialog.preview.ax.get_xlabel() == "Field [Oe]"
    dialog.kind_buttons["T"].click()
    assert len(shown(dialog)) == 2  # the ticks are kept


def test_texts_of_the_list_are_not_cut_off(dialog):
    for item, _ in dialog.entries:
        if not item.isHidden():
            index = dialog.tree.indexFromItem(item)
            assert dialog.tree.visualRect(index).width() >= dialog.tree.fontMetrics().horizontalAdvance(item.text(0)) + 24


def test_search_and_tick_all(dialog):
    dialog.none_pb.click()
    assert shown(dialog) == [] and not dialog.open_pb.isEnabled()
    dialog.search_le.setText("100 Oe")
    dialog.all_pb.click()
    # the same field in both files, each in the colour of its measurement
    assert [label for label, _ in shown(dialog)] == ["p1, 100 Oe", "p2, 100 Oe"]
    assert dialog.color_indices() == [0, 1]
    dialog.search_le.setText("P2")
    assert [item.isHidden() for item, _ in dialog.entries] == [True, True, True, True, False, False]
    dialog.search_le.setText("")
    # the tick of a file changes all of its shown curves
    dialog.tree.topLevelItem(1).setCheckState(0, Qt.CheckState.Checked)
    assert [label for label, _ in shown(dialog)] == ["p1, 100 Oe", "p2, 100 Oe", "p2, 500 Oe"]
    assert dialog.entries[3][0].checkState(0) == Qt.CheckState.Unchecked  # M(H) is hidden
    states = [dialog.tree.topLevelItem(i).checkState(0) for i in range(2)]
    assert states == [Qt.CheckState.PartiallyChecked, Qt.CheckState.Checked]
    dialog.tree.topLevelItem(1).setCheckState(0, Qt.CheckState.Unchecked)
    assert [label for label, _ in shown(dialog)] == ["100 Oe"]


def test_rename_and_reorder_the_legend(app, dialog):
    dialog.legend_list.item(1).setText("My name")
    pump(app)
    assert [label for label, _ in shown(dialog)] == ["100 Oe", "My name"]
    model = dialog.legend_list.model()
    assert model.moveRow(dialog.legend_list.rootIndex(), 1, dialog.legend_list.rootIndex(), 0)
    pump(app)
    assert [label for label, _ in shown(dialog)] == ["My name", "100 Oe"]
    dialog.kind_buttons["H"].click()
    dialog.kind_buttons["T"].click()
    assert dialog.labels() == ["My name", "100 Oe"]
    dialog.legend_list.item(0).setText("")
    pump(app)
    assert dialog.labels() == ["500 Oe", "100 Oe"]


def test_own_range(app, dialog, monkeypatch):
    from src.gui import comparedialog
    ranges = comparedialog.RangeDialog(dialog.measurements, dialog.measurements[1])
    assert ranges.entry().measurement is dialog.measurements[1] and len(ranges.entry().curve.indices) == 17
    ranges.limits["Temperature"][0].setValue(5)
    ranges.limits["Field"][1].setValue(200)
    assert ranges.message_lb.text() == "4 datapoints"
    ranges.limits["Field"][1].setValue(1)
    assert not ranges.buttons.button(ranges.buttons.StandardButton.Ok).isEnabled()

    def choose(self):
        self.limits["Field"][0].setValue(400)
        self.limits["Field"][1].setValue(600)
        self.limits["Temperature"][0].setValue(7)
        return True
    monkeypatch.setattr(comparedialog.RangeDialog, "exec", choose)
    dialog.range_pb.click()
    assert shown(dialog)[-1] == ("8 to 12 K, 500 Oe", [14, 15, 16])


def test_quantity_with_missing_properties(dialog):
    dialog.preview.mass_x_action.trigger()
    assert dialog.preview.ax.get_ylabel() == "Mass susceptibility [emu/g]"
    # the second sample has no mass
    dialog.measurements[1].sample_rdf.sample_mass = None
    dialog.all_pb.click()
    assert dialog.preview.magnetisation_mode == "moment" and len(shown(dialog)) == 4
    assert "No sample mass" in dialog.message_lb.text()


def test_more_curves_than_colors(app, dialog):
    from src.data.curves import Curve
    from src.gui.comparedialog import CurveEntry
    for i in range(10):
        dialog.__add_entry__(CurveEntry(dialog.measurements[0], Curve("T", np.arange(5, 11), 10 * i, "warming")), True)
    dialog.set_kind("T")
    colors = [tuple(scatter.get_facecolor()[0]) for scatter in dialog.preview.ax.collections]
    assert len(colors) == 12 and len(set(colors)) == 12


def test_finished_plot(app, window, dialog, monkeypatch):  # noqa: F811
    from src.gui import comparedialog

    def choose(self):
        self.preview.fixed_center_action.trigger()
        self.preview.log_y_action.trigger()
        return True
    monkeypatch.setattr(comparedialog.CompareDialog, "exec", choose)
    window.toolbar_actions["Compare"][0].trigger()
    pump(app)
    plot = window.current_plot()
    assert window.mdiArea.currentSubWindow().windowTitle() == "Comparison"
    assert plot.labels == ["100 Oe", "500 Oe"] and plot.center_mode == "fixed" and plot.ax.get_yscale() == "log"
    assert plot.fixed_center_action.isChecked() and plot.log_y_action.isChecked()
    window.set_theme("dark")
    assert plot.color_indices == [0, 1] and plot.ax.get_yscale() == "log"
    # the arrow keys pass both curves and skip the other datapoints
    window.select_datapoint(window.measurements[0], 16)
    window.step_datapoint(1)
    assert window.selected_datapoint() == 5
    # the measurement itself still has its own complete plot
    window.show_measurement(window.measurements[0])
    assert window.current_plot() is not plot


def test_compare_needs_a_measurement(window):  # noqa: F811
    from src.gui.comparedialog import CompareDialog
    assert not window.toolbar_actions["Compare"][0].isEnabled()
    dialog = CompareDialog(window.measurements)
    assert not dialog.open_pb.isEnabled() and not dialog.range_pb.isEnabled()
