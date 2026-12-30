"""Tests of the changeable values of the calculation and their pages in the settings."""
import numpy as np
import pytest

from conftest import CONSTANTS, POINTS, write_mpms3, write_mpms5
from src import parameters
from src.data import Measurement
from src.data.curves import find_curves
from src.parameters import GROUPS, all_parameters, current, set_parameter
from test_main_window import pump, window  # noqa: F401 (window is a fixture)


@pytest.fixture
def clean_settings(app):
    """Removes the stored values of the calculation."""
    from src.gui import settings
    settings.__settings_file__().remove("calculation")
    yield settings
    settings.__settings_file__().remove("calculation")


def load(files, **options):
    return Measurement(*files, CONSTANTS["MPMS3"], device="MPMS3", **options)


def test_defaults_are_valid_and_unique():
    names = [parameter.name for group in GROUPS for parameter in group.parameters]
    assert len(names) == len(set(names)) and set(vars(current)) == set(names)
    for parameter in all_parameters().values():
        assert parameter.minimum <= parameter.default <= parameter.maximum, parameter.name
        assert round(parameter.default, parameter.decimals) == parameter.default, parameter.name


def test_values_are_limited_and_keep_their_type():
    set_parameter("jump_points", 12.0)
    set_parameter("jump_factor", -5)
    assert current.jump_points == 12 and isinstance(current.jump_points, int) and current.jump_factor == 1.5


def test_use_restores_the_values_after_an_error():
    values = parameters.snapshot()
    current.min_shift = 0.3
    with pytest.raises(KeyError), parameters.use(values):
        assert current.min_shift == 0.05
        raise KeyError
    assert current.min_shift == 0.3


@pytest.mark.parametrize("device", ["MPMS3", "MPMS"])
def test_jump_correction(tmp_path, device):
    if device == "MPMS3":
        files = write_mpms3(tmp_path / "a.rw.dat", POINTS, jump_after=60)
    else:
        files = write_mpms5(tmp_path / "a.dc.raw", POINTS, jump_after=30)
    m = Measurement(files, None, CONSTANTS[device], device=device)
    assert m.nr_jump_corrected_datapoints == len(POINTS) and m.changed_parameters() == {}
    # each device has its own correction
    name, other = ("step_size", "jump_factor") if device == "MPMS3" else ("jump_factor", "step_size")
    setattr(current, name, 1e6)
    setattr(current, other, 5.0)
    m = Measurement(files, None, CONSTANTS[device], device=device)
    assert m.nr_jump_corrected_datapoints == 0 and m.changed_parameters() == {name: 1e6}
    parameters.reset_parameters()
    current.jump_points, current.jump_degree, current.step_points, current.step_degree = 3, 5, 5, 2
    assert Measurement(files, None, CONSTANTS[device], device=device).nr_jump_corrected_datapoints == len(POINTS)
    current.voltage_limit = float(np.median(np.abs(m.sample_rdf[0].raw_voltage)) / m.sample_rdf[0].squid_range)
    assert 5 <= len(type(m.sample_rdf)(files)[0].raw_position) <= len(m.sample_rdf[0].raw_position) // 2
    current.voltage_limit = 1e-9
    with pytest.raises(ValueError, match="largest valid raw voltage"):
        type(m.sample_rdf)(files)


def test_matching_tolerance(tmp_path):
    files = (write_mpms3(tmp_path / "a.rw.dat", POINTS),
             write_mpms3(tmp_path / "b.rw.dat", [(T + 0.4, H + 5, M) for T, H, M in POINTS], False))
    for direct in (True, False):
        parameters.reset_parameters()
        assert len(load(files, direct_mapping=direct)) == 0
        current.match_temperature, current.match_field = 0.5, 6.0
        assert len(load(files, direct_mapping=direct)) == len(POINTS)


def test_curve_recognition():
    T, H = np.array([2.0, 4, 6, 8, 10]), np.full(5, 100.0)
    assert [curve.kind for curve in find_curves(T, H)] == ["T"]
    current.curve_min_points = 6
    assert [curve.kind for curve in find_curves(T, H)] == [""]


def test_shift_parameters(tmp_path):
    points = [(T, 10000.0, 1e-3) for T in np.linspace(60, 120, 8)]
    files = (write_mpms3(tmp_path / "a.rw.dat", points, cell=10.0, shift=0.2), write_mpms3(tmp_path / "b.rw.dat", points, False, cell=10.0, seed=1))
    m = load(files)
    assert m.background_shift == pytest.approx(0.2, abs=0.03)
    current.min_shift = 0.5
    # an estimate keeps its own limits
    assert m.shift_estimate.recommended
    assert load(files).background_shift == 0
    current.shift_min_temperature = 200.0
    assert load(files).shift_estimate is None


def test_device_constants(mpms3_files, tmp_path):
    before = load(mpms3_files).moment
    current.mpms3_dc_calibration_factor *= 2
    current.mpms_coil_radius = 0.9
    m = load(mpms3_files)
    np.testing.assert_allclose(m.moment, 2 * before)
    assert list(m.changed_parameters()) == ["mpms3_dc_calibration_factor"]
    # another constants file is not changed by the settings
    own = tmp_path / "own.txt"
    own.write_text(open(CONSTANTS["MPMS3"]).read())
    m = Measurement(*mpms3_files, str(own), device="MPMS3")
    np.testing.assert_allclose(m.moment, before)
    assert m.changed_parameters() == {}


def test_reload_keeps_the_choices_of_the_user(mpms3_files):
    m = load(mpms3_files)
    m.set_background_shift(0.1)
    shifted = m.moment
    m.show_background_shift(False)
    original = m.moment
    current.match_field = 3.0
    m.reload()
    assert m.background_shift == 0.1 and m.active_shift == 0 and m.changed_parameters() == {"match_field": 3.0}
    np.testing.assert_allclose(m.moment, original)
    m.show_background_shift(True)
    np.testing.assert_allclose(m.moment, shifted)

    def cancel(text, fraction):
        if fraction > 0.5:
            raise KeyboardInterrupt
    current.match_field = 4.0
    with pytest.raises(KeyboardInterrupt):
        m.reload(cancel)
    assert m.parameters.match_field == 3.0 and m.active_shift == 0.1
    np.testing.assert_allclose(m.moment, shifted)


def test_new_background_uses_the_parameters_of_the_measurement(mpms3_files):
    m = load(mpms3_files)
    current.match_temperature = 1.0
    m.change_background(mpms3_files[1])
    assert m.changed_parameters() == {} and current.match_temperature == 1.0


def test_storage(clean_settings):
    clean_settings.store_parameter("jump_factor", 20)
    clean_settings.store_parameter("jump_points", 15)
    clean_settings.store_parameter("jump_points", 10)
    file = clean_settings.__settings_file__()
    file.setValue("calculation/min_shift", "nonsense")
    file.setValue("calculation/max_shift", "nan")
    file.sync()
    assert not file.contains("calculation/jump_points")
    current.jump_factor = 5.0
    clean_settings.load_parameters()
    assert (current.jump_factor, current.jump_points, current.min_shift, current.max_shift) == (20, 10, 0.05, 1)


def test_settings_pages(app, window, clean_settings):  # noqa: F811
    from src.gui.settingsdialog import SettingsDialog
    dialog = SettingsDialog(window)
    dialog.show()
    titles = [dialog.page_list.item(i).text() for i in range(dialog.page_list.count())]
    assert titles == ["Appearance"] + [group.title for group in GROUPS]
    assert set(dialog.boxes) == set(all_parameters())
    pump(app)
    height = dialog.fontMetrics().height()
    rows = [dialog.page_list.visualItemRect(dialog.page_list.item(i)) for i in range(len(titles))]
    assert all(lower.top() - upper.top() > 1.5 * height for upper, lower in zip(rows, rows[1:]))
    for name, box in dialog.boxes.items():
        assert box.value() == getattr(current, name), name
    box = dialog.boxes["jump_factor"]
    box.setValue(25)
    assert current.jump_factor == 25
    clean_settings.load_parameters()
    assert current.jump_factor == 25
    dialog.reject()
    dialog = SettingsDialog(window)
    assert dialog.boxes["jump_factor"].value() == 25
    from PyQt6.QtWidgets import QPushButton
    page = dialog.pages.widget(titles.index("Jump correction MPMS5"))
    button = [b for b in page.findChildren(QPushButton) if b.text() == "Reset this page"][0]
    button.click()
    assert current.jump_factor == 10 and dialog.boxes["jump_factor"].value() == 10 and not button.isEnabled()
    dialog.reject()


@pytest.mark.parametrize("accepted", [True, False])
def test_opened_measurements_after_a_change(app, window, clean_settings, tmp_path, monkeypatch, accepted):  # noqa: F811
    from src.gui import filecollapsiblewidget
    from src.gui.settingsdialog import SettingsDialog
    window.add_measurement(write_mpms3(tmp_path / "a.rw.dat", POINTS, jump_after=60), None, CONSTANTS["MPMS3"], "MPMS3")
    m = window.measurements[0]
    window.__add_plot__([m, m], window.__collapsibles__() * 2, [np.array([1, 2]), np.array([4])], ["a", "b"])
    questions = []
    monkeypatch.setattr(SettingsDialog, "confirm_recalculation", lambda self: questions.append(1) or accepted)
    dialog = SettingsDialog(window)
    dialog.reject()
    assert questions == []  # nothing was changed
    dialog = SettingsDialog(window)
    dialog.boxes["step_size"].setValue(1e6)
    dialog.reject()
    pump(app)
    assert questions == [1] and m.nr_jump_corrected_datapoints == (0 if accepted else len(POINTS))
    assert [list(index_map) for index_map in window.current_plot().index_maps] == [[1, 2], [4]]
    monkeypatch.setattr(filecollapsiblewidget.QFileDialog, "getSaveFileName", lambda *args, **kwargs: ((tmp_path / "out.dat").as_posix(), ""))
    window.export_current_measurement()
    for name in ("out.dat", "out.rw.dat"):
        assert ("INFO,1000000.0,SETTING_STEP_SIZE\n" in (tmp_path / name).read_text()) == accepted


def test_curves_change_without_a_new_calculation(app, window, clean_settings, mpms3_files, monkeypatch):  # noqa: F811
    from src.gui.settingsdialog import SettingsDialog
    window.add_measurement(*mpms3_files, CONSTANTS["MPMS3"], "MPMS3")
    monkeypatch.setattr(SettingsDialog, "confirm_recalculation", lambda self: pytest.fail("not needed"))
    button = window.current_plot().curve_button
    assert [entry.curve.kind for _, entry in button.entries] == ["T"]
    dialog = SettingsDialog(window)
    dialog.boxes["curve_min_points"].setValue(50)
    dialog.reject()
    assert [entry.curve.kind for _, entry in button.entries] == [""]


def test_missing_file(app, window, mpms3_files, tmp_path):  # noqa: F811
    window.add_measurement(*mpms3_files, CONSTANTS["MPMS3"], "MPMS3")
    before = window.measurements[0].moment
    (tmp_path / "sample.rw.dat").unlink()
    window.recalculate_measurements()
    assert "was not calculated again" in window._console.toPlainText()
    np.testing.assert_array_equal(window.measurements[0].moment, before)
