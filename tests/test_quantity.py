"""Tests of the derivative, the quantities of the plot and the selection of the curves."""
import numpy as np
import pytest
from PyQt6.QtCore import Qt

from conftest import CONSTANTS, write_mpms3
from src.calculation.derivative import derivative
from src.data.curves import curve_derivative
from src.data.quantity import calculate_quantity, quantity_label
from test_main_window import pump, window  # noqa: F401 (window is a fixture)

TEMPERATURES = (2.0, 4.0, 6.0, 8.0, 10.0, 12.0)
# M(H) at 2 K, then a Curie law at two fields
SEQUENCE = [(2.0, H, 1e-4 + 1e-8 * H) for H in (0, 1000, 2000, 3000, 4000)] + \
    [(T, H, 1e-6 * H / T) for H in (100, 500) for T in TEMPERATURES]


@pytest.fixture
def plot(app, window, tmp_path):  # noqa: F811
    files = [write_mpms3(tmp_path / name, SEQUENCE, sample, noise=0) for name, sample in (("p1.rw.dat", True), ("bg.rw.dat", False))]
    window.add_measurement(*files, CONSTANTS["MPMS3"], "MPMS3")
    pump(app)
    return window.current_plot()


def shown(plot):
    return [(scatter.get_label(), scatter.index_map.tolist()) for scatter in plot.ax.collections]


def values(plot, position=0):
    return np.ma.filled(plot.ax.collections[position].get_offsets(), np.nan)[:, 1]


def tick(plot, *texts):
    for item, _ in plot.curve_button.entries:
        item.setCheckState(0, Qt.CheckState.Checked if item.text(0) in texts else Qt.CheckState.Unchecked)


@pytest.mark.parametrize("points", [3, 5, 9])
def test_derivative_of_a_parabola_is_exact(points):
    x = np.array([2, 2.5, 3, 4, 6, 9, 13, 20, 30, 50, 100.0])
    order = np.random.default_rng(0).permutation(len(x))
    np.testing.assert_allclose(derivative(x[order], 3 * x[order]**2 - x[order], points), 6 * x[order] - 1, rtol=1e-9)


def test_repeated_points_are_averaged():
    # up and down scan at each setpoint, with small deviations of the temperature
    x = np.repeat(np.arange(2, 12, 0.5), 2) + np.tile([0, 2e-4], 20)
    y = 5 * x + np.tile([1e-3, -1e-3], 20)
    np.testing.assert_allclose(derivative(x, y), 5, atol=0.01)
    # the steps of the lead transition are much smaller, but not repeated points
    x = np.repeat(7 + 0.006 * np.arange(20), 2) + np.tile([0, 2e-4], 20)
    slopes = derivative(x, np.where(x > 7.06, 1.0, 0.0), tolerance=0.001)
    assert len(np.unique(slopes.round(9))) > 2 and np.max(slopes) > 50


def test_derivative_without_enough_points():
    assert np.isnan(derivative([1, 1, 2], [1, 2, 3])).all()
    result = derivative([0, 1, 2, 3, 4], [np.inf, 1, 2, 3, 4])
    assert np.isnan(result[0]) and np.allclose(result[1:], 1)


def test_branches_of_a_loop_are_separate():
    H = np.concatenate([np.arange(5000, -5001, -500), np.arange(-4500, 5001, 500)]).astype(float)
    down = np.arange(len(H)) <= 20
    M = 2 * H + np.where(down, 1e4, -1e4)
    M[20] = 2 * H[20]
    slope = curve_derivative(np.full(len(H), 2.0), H, M, "H")
    np.testing.assert_allclose(slope[1:18], 2)
    np.testing.assert_allclose(slope[23:], 2)
    assert np.isnan(curve_derivative(np.full(len(H), 2.0), H, M, "T")).all()


def test_no_derivative_between_curves(plot):
    measurement = plot.measurements[0]
    T, H, y = measurement.temperature, measurement.field, measurement.moment
    slope = calculate_quantity(measurement, derivative="T")
    assert np.isnan(slope[:5]).all()
    for part in (slice(5, 11), slice(11, 17)):
        np.testing.assert_allclose(slope[part], derivative(T[part], y[part]))
    slope = calculate_quantity(measurement, derivative="H")
    np.testing.assert_allclose(slope[:5], 1e-8, rtol=1e-2)
    assert np.isnan(slope[5:]).all() and len(H) == 17


def test_labels():
    assert quantity_label() == "Magnetisation [emu]"
    assert quantity_label("molar", inverse=True) == "Inverse molar susceptibility [mol/emu]"
    assert quantity_label("molar", True) == "Molar susceptibility \u00b7 T [emu K/mol]"
    assert quantity_label("molar", derivative="T") == "d(Molar susceptibility)/dT [emu/(mol K)]"
    assert quantity_label("molar", True, derivative="T") == "d(Molar susceptibility \u00b7 T)/dT [emu/mol]"
    assert quantity_label("moment", derivative="H") == "d(Magnetisation)/dH [emu/Oe]"
    assert quantity_label("molar", True, True) == "1/(Molar susceptibility \u00b7 T) [mol/(emu K)]"
    assert quantity_label("moment", inverse=True, derivative="T") == "d(1/(Magnetisation))/dT [1/(emu K)]"


def test_times_temperature_uses_the_best_known_susceptibility(plot):
    measurement = plot.measurements[0]
    plot.times_T_action.trigger()
    assert plot.ax.get_ylabel() == "Mass susceptibility \u00b7 T [emu K/g]" and plot.mass_x_action.isChecked()
    # chi T of a Curie law is constant
    np.testing.assert_allclose(values(plot)[5:], 1e-4, rtol=1e-3)
    plot.moment_action.trigger()
    assert plot.ax.get_ylabel() == "Magnetisation \u00b7 T [emu K]"
    np.testing.assert_allclose(values(plot), measurement.moment * measurement.temperature)
    plot.times_T_action.trigger()
    assert plot.magnetisation_mode == "moment" and plot.ax.get_ylabel() == "Magnetisation [emu]"
    # the automatic selection is undone, the one of the user is not
    plot.times_T_action.trigger()
    plot.times_T_action.trigger()
    assert plot.magnetisation_mode == "moment" and plot.moment_action.isChecked()
    plot.mass_x_action.trigger()
    plot.times_T_action.trigger()
    plot.times_T_action.trigger()
    assert plot.magnetisation_mode == "mass"


def test_times_temperature_without_a_mass(window, plot):  # noqa: F811
    plot.measurements[0].sample_rdf.sample_mass = None
    plot.times_T_action.trigger()
    assert plot.ax.get_ylabel() == "Magnetisation \u00b7 T [emu K]"
    assert "Without the sample mass" in window._console.toPlainText()


def test_derivative_in_the_plot(app, window, plot):  # noqa: F811
    window.set_panel_visible("scans", True)
    window.select_datapoint(plot.measurements[0], 7)
    plot.open_datapoints(plot.measurements[0], 3)  # datapoints with and without a derivative
    plot.derivative_action.trigger()
    pump(app)
    assert plot.ax.get_ylabel() == "d(Magnetisation)/dT [emu/K]"
    assert np.isnan(values(plot)[:5]).all() and np.isfinite(values(plot)[5:]).all()
    assert plot.figure_canvas.ring_position() is not None
    window.select_datapoint(plot.measurements[0], 0)
    assert plot.figure_canvas.ring_position() is None
    before = values(plot)
    plot.points_actions[5].trigger()
    assert not np.allclose(before[5:], values(plot)[5:])
    plot.moment_H_action.trigger()
    assert plot.ax.get_ylabel() == "d(Magnetisation)/dH [emu/Oe]" and np.isfinite(values(plot)[:5]).all()
    plot.dialogs[0].close()
    plot.derivative_action.trigger()
    assert np.isfinite(values(plot)).all()


def test_derivative_without_a_curve(app, window, tmp_path):  # noqa: F811
    window.add_measurement(write_mpms3(tmp_path / "few.rw.dat", SEQUENCE[5:8]), None, CONSTANTS["MPMS3"], "MPMS3")
    window.current_plot().derivative_action.trigger()
    pump(app)
    assert "No M(T) curve" in window._console.toPlainText()


def test_curves_of_a_single_measurement(app, window, plot):  # noqa: F811
    button = plot.curve_button
    assert button.text() == "Curves: all datapoints" and plot.ax.get_legend() is None
    assert [b.text() for b in button.kind_buttons.values()] == ["M(T): 2 curves", "M(H): 1 curve"]
    tick(plot, "100 Oe")
    assert shown(plot) == [("100 Oe", list(range(5, 11)))] and button.text() == "Curves: 1 of 2"
    assert plot.color_indices == [plot.own_color]
    button.every_pb.click()
    assert [label for label, _ in shown(plot)] == ["100 Oe", "500 Oe"] and plot.color_indices == [0, 1]
    # each axis has its own ticks
    button.kind_buttons["H"].click()
    assert plot.moment_H_action.isChecked() and [len(indices) for _, indices in shown(plot)] == [17]
    tick(plot, "2 K")
    assert shown(plot)[0][0] == "2 K"
    plot.moment_T_action.trigger()
    assert button.kind == "T" and len(shown(plot)) == 1  # tick() removed the ticks of M(T)
    tick(plot, "500 Oe")
    window.set_theme("dark")
    window.set_theme("light")
    assert [label for label, _ in shown(plot)] == ["500 Oe"]
    # it is still the plot of the measurement
    number = len(window.mdiArea.subWindowList())
    window.show_measurement(plot.measurements[0])
    assert len(window.mdiArea.subWindowList()) == number
    button.none_pb.click()
    assert plot.index_maps == [None] and plot.ax.get_legend() is None


def test_selected_curves_after_a_change_of_the_background(window, plot, tmp_path, monkeypatch):  # noqa: F811
    from src.gui import filecollapsiblewidget
    tick(plot, "500 Oe")
    new = write_mpms3(tmp_path / "new.rw.dat", SEQUENCE[5:], False)
    monkeypatch.setattr(filecollapsiblewidget.QFileDialog, "getOpenFileName", lambda *args, **kwargs: (new, ""))
    window.__collapsibles__()[0].measurement.direct_mapping = False
    window.__collapsibles__()[0].__change_bg__(None)
    fields = plot.measurements[0].field_subset(plot.index_maps[0])
    assert set(fields) == {500.0} and plot.labels == ["500 Oe"]


def test_compared_plots_have_no_curve_button(plot):
    from src.gui.measurementdataplot import MeasurementDataplot
    other = MeasurementDataplot(plot.measurements * 2, [None, None], ["a", "b"])
    plot.derivative_action.trigger()
    plot.points_actions[9].trigger()
    plot.times_T_action.trigger()
    other.copy_settings(plot)
    assert other.curve_button is None and other.ax.get_ylabel() == plot.ax.get_ylabel()
    assert other.derivative_action.isChecked() and other.times_T_action.isChecked() and other.points_actions[9].isChecked()
