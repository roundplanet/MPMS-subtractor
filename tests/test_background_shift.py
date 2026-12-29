"""Tests for the shift of a background which was mounted at a different height."""
from pathlib import Path

import numpy as np
import pytest

from conftest import CONSTANTS, write_mpms3, write_mpms5
from src.data import Measurement
from test_gui import add, patch_file_dialog, window  # noqa: F401

WARM_POINTS = [(60.0 + 10 * i, 10000.0, 1e-4) for i in range(8)]
CELL = 10.0


def files(folder, shift, points=WARM_POINTS, **options):
    """A sample in a cell with a larger signal, and the empty cell at another height."""
    return (write_mpms3(folder / "sample{}.rw.dat".format(shift), points, cell=CELL, shift=shift),
            write_mpms3(folder / "cell.rw.dat", points, False, seed=1, cell=CELL, **options))


def load(filenames, direct=True):
    return Measurement(*filenames, CONSTANTS["MPMS3"], "MPMS3", direct)


@pytest.mark.parametrize("shift", (0.4, -0.15))
def test_suggested_shift_is_applied_and_recovers_the_moment(tmp_path, shift):
    m = load(files(tmp_path, shift), False)
    assert [d.sample_rdp.scan_direction for d in m][:2] == ["up", "down"]
    assert m.shift_estimate.recommended and m.shift_estimate.nr_scans == 8
    assert m.active_shift == m.background_shift == m.suggested_shift == pytest.approx(shift, abs=0.02)
    np.testing.assert_allclose(m.moment, 1e-4, rtol=5e-3)
    corrected = m.moment.tolist()
    m.show_background_shift(False)
    assert (m.active_shift, m.has_shift) == (0, True)
    assert np.abs(m.moment / 1e-4 - 1).max() > np.abs(np.array(corrected) / 1e-4 - 1).max()
    m.show_background_shift(True)
    assert m.moment.tolist() == corrected


def test_original_data_is_the_same_as_without_the_correction(tmp_path, monkeypatch):
    from src.data import measurement as module
    filenames = files(tmp_path, 0.4)
    m = load(filenames)
    m.show_background_shift(False)
    monkeypatch.setattr(module, "estimate_background_shift", lambda pairs, constants: None)
    plain = load(filenames)
    assert not plain.has_shift
    for name in ("moment", "moment_fixed_ctr"):
        np.testing.assert_allclose(getattr(m, name), getattr(plain, name), rtol=1e-9)
    # the reused fits of the sample are the ones of the same scan
    for a, b in zip(m, plain):
        np.testing.assert_allclose(a.sample_result["fit_coeff"], b.sample_result["fit_coeff"])
        np.testing.assert_allclose(a.background_result["fit_coeff"], b.background_result["fit_coeff"])


def test_results_are_calculated_once(tmp_path, monkeypatch):
    m = load(files(tmp_path, 0.4))
    steps = []
    m.show_background_shift(False, lambda *step: steps.append(step))
    assert len(steps) == 8
    for applied in (True, False, True):
        m.show_background_shift(applied, lambda *step: steps.append(step))
    assert len(steps) == 8


@pytest.mark.parametrize("shift", (0.0, 1.6))
def test_no_shift_without_a_clear_displacement(tmp_path, shift):
    m = load(files(tmp_path, shift))
    assert not m.shift_estimate.recommended and not m.has_shift and m.active_shift == 0
    assert m.shift_estimate.at_limit == (shift == 1.6)


def test_no_suggestion_without_warm_scans_or_background(tmp_path):
    cold = [(T - 50, H, moment) for T, H, moment in WARM_POINTS[:4]]
    sample, background = files(tmp_path, 0.4, cold)
    m = load((sample, background))
    assert m.shift_estimate is None and m.active_shift == 0
    m.set_background_shift(0.4)
    assert m.active_shift == 0.4
    mpms5 = Measurement(write_mpms5(tmp_path / "a.dc.raw", cold), None, CONSTANTS["MPMS"], "MPMS")
    for m in (load((sample, None)), mpms5):
        assert m.shift_estimate is None and not m.can_be_shifted
        with pytest.raises(ValueError):
            m.set_background_shift(0.1)


def test_shift_belongs_to_one_measurement_and_not_to_the_file(tmp_path):
    first, second = files(tmp_path, 0.4), files(tmp_path, -0.15)
    before = [Path(f).read_bytes() for f in first + second]
    a, b = load(first), load(second)
    shift, moment = b.active_shift, b.moment.tolist()
    a.set_background_shift(0.3)
    assert (a.active_shift, b.active_shift, b.moment.tolist()) == (0.3, shift, moment)
    assert [Path(f).read_bytes() for f in first + second] == before


def test_value_of_the_file_is_the_original_shift(tmp_path):
    sample, background = files(tmp_path, 0.4)
    text = Path(background).read_text().replace("[Data]", "INFO,0.1,POS_SHIFT\n[Data]")
    Path(background).write_text(text)
    m = load((sample, background))
    assert m.original_shift == 0.1 and m.active_shift == pytest.approx(0.4, abs=0.02)
    m.show_background_shift(False)
    assert m.active_shift == 0.1 and m[0].background_result["fixed_ctr"] == pytest.approx(37.1)
    m.set_background_shift(0.4)
    positions = m[0].background_rdp.raw_position
    assert positions.min() == pytest.approx(20.4) and positions.max() == pytest.approx(54.4)


@pytest.mark.parametrize("change", ("shift", "original", "background"))
def test_error_keeps_the_old_results(tmp_path, change):
    filenames = files(tmp_path, 0.4)
    m = load(filenames)
    state = m.background_shift, m.active_shift, m.moment.tolist(), list(m)

    def fail(text, fraction):
        if "datapoint 3" in text:
            raise KeyError
    with pytest.raises(KeyError):
        if change == "shift":
            m.set_background_shift(0.2, fail)
        elif change == "original":
            m.show_background_shift(False, fail)
        else:
            m.change_background(write_mpms3(tmp_path / "new.rw.dat", WARM_POINTS, False, cell=CELL), fail)
    assert (m.background_shift, m.active_shift, m.moment.tolist()) == state[:3]
    assert all(a is b for a, b in zip(m, state[3])) and m[0].background_rdp.pos_shift == state[1]
    assert m.background_rdf.filename == filenames[1]


def shown_moments(plot):
    return plot.ax.collections[0].get_offsets()[:, 1]


def open_menu(menu):
    menu.aboutToShow.emit()


def test_menu_of_the_plot(window, tmp_path, monkeypatch):  # noqa: F811
    from src.gui import filecollapsiblewidget
    card, plot = add(window, *files(tmp_path, 0.4))
    m, shift = card.measurement, card.measurement.background_shift
    corrected = m.moment.tolist()
    label = "Background ({:+.2f} mm): cell.rw.dat".format(shift)
    assert "shifted by {:+.2f} mm".format(shift) in window._console.toPlainText()
    assert card.background_lb.full_text == label
    actions = plot.shift_actions
    open_menu(plot.popMenu)
    assert actions.shift_action.isChecked() and actions.shift_action.isEnabled()

    actions.no_shift_action.trigger()
    assert m.active_shift == 0 and m.moment.tolist() != corrected
    np.testing.assert_allclose(shown_moments(plot), m.moment)
    # the other panels show the same results
    assert window.scans_panel.values["Moment"].text() == "{:.3e} emu".format(m.moment[0])
    assert window.datapoint_table.item(0, 2).text() == "{:.4e}".format(m.moment[0])
    assert "{:.3e} emu".format(m.moment[0]) in window.statusBar().currentMessage()
    assert "original data" in window.scans_panel.shift_lb.text()
    assert card.background_lb.full_text == "Background (no shift): cell.rw.dat"

    for name, applied in (("original", False), ("corrected", True)):
        # the menu of the scans has the same entries
        menu = window.scans_panel.shift_actions
        open_menu(window.scans_panel.popMenu)
        assert menu.no_shift_action.isChecked() == (name == "original" or m.active_shift == 0)
        (menu.shift_action if applied else menu.no_shift_action).trigger()
        patch_file_dialog(monkeypatch, filecollapsiblewidget, "getSaveFileName", (tmp_path / name).as_posix())
        card.__export_measurement__(None)
        for suffix in (".dat", ".rw.dat"):
            assert "INFO,{},BACKGROUND_SHIFT\n".format(m.active_shift) in (tmp_path / (name + suffix)).read_text()
        data = np.loadtxt(tmp_path / (name + ".dat"), delimiter=",", skiprows=17, usecols=7)
        np.testing.assert_allclose(data, m.moment)
    assert m.moment.tolist() == corrected
    np.testing.assert_allclose(shown_moments(plot), corrected)


def test_menu_without_a_shift(window, tmp_path):  # noqa: F811
    card, plot = add(window, *files(tmp_path, 0.0))
    open_menu(plot.popMenu)
    assert plot.shift_actions.no_shift_action.isChecked() and not plot.shift_actions.shift_action.isEnabled()
    assert card.background_lb.full_text == "Background: cell.rw.dat"
    assert "No shift needed" in window.scans_panel.shift_lb.text()


def test_common_plot_changes_all_its_measurements(window, tmp_path):  # noqa: F811
    first, _ = add(window, *files(tmp_path, 0.4))
    second, _ = add(window, *files(tmp_path, -0.15))
    third, _ = add(window, *files(tmp_path, 0.0))
    window.__add_plot__([first.measurement, third.measurement], [first, third], [np.array([1, 2]), None], ["a", "b"])
    plot = window.current_plot()
    plot.shift_actions.no_shift_action.trigger()
    assert (first.measurement.active_shift, third.measurement.active_shift) == (0, 0)
    assert second.measurement.active_shift == second.measurement.background_shift != 0
    np.testing.assert_allclose(shown_moments(plot), first.measurement.moment[1:3])


def test_shift_in_the_right_panel(window, tmp_path, monkeypatch):  # noqa: F811
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    from src.gui import filecollapsiblewidget
    window.show()
    card, plot = add(window, *files(tmp_path, 0.4))
    m, panel = card.measurement, window.scans_panel
    suggested = m.background_shift
    assert panel.shift_sb.value() == suggested and "Suggested: +0.4" in panel.shift_lb.text()
    panel.shift_sb.setValue(0.2)
    # a value which is not applied yet survives another datapoint, and the arrow keys change it
    window.step_datapoint(1)
    index = window.selected_datapoint()
    window.activateWindow()
    panel.shift_sb.setFocus()
    QTest.keyClick(panel.shift_sb, Qt.Key.Key_Up)
    assert panel.shift_sb.value() == 0.21 and window.selected_datapoint() == index
    assert m.active_shift == suggested
    panel.apply_pb.click()
    assert m.active_shift == m.background_shift == 0.21
    np.testing.assert_allclose(shown_moments(plot), m.moment)
    panel.suggested_pb.click()
    assert m.active_shift == panel.shift_sb.value() == suggested

    # a new background gets its own suggestion
    new = write_mpms3(tmp_path / "new.rw.dat", WARM_POINTS, False, cell=CELL, shift=0.4)
    patch_file_dialog(monkeypatch, filecollapsiblewidget, "getOpenFileName", new)
    card.__change_bg__(None)
    assert m.active_shift == panel.shift_sb.value() == 0 and card.background_lb.full_text == "Background: new.rw.dat"


def test_cancel_in_the_window_keeps_the_results(window, tmp_path, monkeypatch):  # noqa: F811
    from src.gui import loadingdialog
    card, plot = add(window, *files(tmp_path, 0.4))
    m = card.measurement
    state = m.background_shift, m.active_shift, m.moment.tolist()
    monkeypatch.setattr(loadingdialog.LoadingDialog, "wasCanceled", lambda self: True)
    monkeypatch.setattr(loadingdialog.LoadingDialog, "start_file", lambda self, index: None)
    monkeypatch.setattr(loadingdialog.LoadingDialog, "index", 0, raising=False)
    plot.shift_actions.no_shift_action.trigger()
    card.set_background_shift(0.1)
    assert (m.background_shift, m.active_shift, m.moment.tolist()) == state
    open_menu(plot.popMenu)
    assert plot.shift_actions.shift_action.isChecked()


def test_input_is_only_shown_with_a_background(window, tmp_path):  # noqa: F811
    sample, background = files(tmp_path, 0.4)
    add(window, sample)
    assert window.scans_panel.shift_widget.isHidden()
    add(window, sample, background)
    assert not window.scans_panel.shift_widget.isHidden()
