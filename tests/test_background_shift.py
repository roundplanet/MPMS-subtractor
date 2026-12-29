"""Tests for the shift of a background which was mounted at a different height."""
from pathlib import Path

import numpy as np
import pytest

from conftest import CONSTANTS, write_mpms3
from src.calculation import estimate_background_shift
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
def test_suggested_shift_recovers_the_moment(tmp_path, shift):
    m = load(files(tmp_path, shift), False)
    assert [d.sample_rdp.scan_direction for d in m][:2] == ["up", "down"]
    error = np.abs(m.moment / 1e-4 - 1).max()
    result = estimate_background_shift(m, m.constants)
    assert result.recommended and result.shift == pytest.approx(shift, abs=0.02) and result.nr_scans == 8
    m.set_background_shift(result.shift)
    np.testing.assert_allclose(m.moment, 1e-4, rtol=5e-3)
    assert np.abs(m.moment / 1e-4 - 1).max() < error
    # a shift already set does not change the suggestion
    assert estimate_background_shift(m, m.constants) == result


def test_no_shift_is_recommended_without_a_displacement(tmp_path):
    m = load(files(tmp_path, 0.0))
    result = estimate_background_shift(m, m.constants)
    assert abs(result.shift) <= 0.01 and not result.recommended


def test_no_shift_is_recommended_outside_of_the_range(tmp_path):
    m = load(files(tmp_path, 1.6))
    result = estimate_background_shift(m, m.constants)
    assert result.at_limit and not result.recommended


def test_no_suggestion_without_warm_scans_or_background(tmp_path):
    cold = [(T - 50, H, moment) for T, H, moment in WARM_POINTS[:4]]
    sample, background = files(tmp_path, 0.4, cold)
    assert estimate_background_shift(load((sample, background)), load((sample, background)).constants) is None
    m = load((sample, None))
    assert estimate_background_shift(m, m.constants) is None
    with pytest.raises(ValueError):
        m.set_background_shift(0.1)


def test_shift_belongs_to_one_measurement_and_not_to_the_file(tmp_path):
    first, second = files(tmp_path, 0.4), files(tmp_path, -0.15)
    before = [Path(f).read_bytes() for f in first + second]
    a, b = load(first), load(second)
    moment = b.moment.tolist()
    a.set_background_shift(0.4)
    assert (a.background_shift, b.background_shift, b.moment.tolist()) == (0.4, 0.0, moment)
    assert [Path(f).read_bytes() for f in first + second] == before


def test_shift_replaces_the_value_of_the_file(tmp_path):
    sample, background = files(tmp_path, 0.4)
    text = Path(background).read_text().replace("[Data]", "INFO,0.1,POS_SHIFT\n[Data]")
    Path(background).write_text(text)
    m = load((sample, background))
    assert m.background_shift == 0.1
    assert m[0].background_result["fixed_ctr"] == pytest.approx(37.1)
    assert estimate_background_shift(m, m.constants).shift == pytest.approx(0.4, abs=0.02)
    m.set_background_shift(0.4)
    positions = m[0].background_rdp.raw_position
    assert positions.min() == pytest.approx(20.4) and positions.max() == pytest.approx(54.4)


def test_error_keeps_the_old_shift(tmp_path):
    m = load(files(tmp_path, 0.4))
    m.set_background_shift(0.1)
    moment, points = m.moment.tolist(), list(m)

    def fail(text, fraction):
        if "datapoint 3" in text:
            raise RuntimeError
    with pytest.raises(RuntimeError):
        m.set_background_shift(0.4, fail)
    assert m.background_shift == m[0].background_rdp.pos_shift == 0.1
    assert m.moment.tolist() == moment and all(a is b for a, b in zip(m, points))


@pytest.fixture
def answer(monkeypatch):
    """Answers the dialog: presses Suggest or enters a value, then Apply or Cancel."""
    from src.gui import filecollapsiblewidget as module
    texts = []

    def prepare(value=None, accept=True):
        def run(dialog):
            if value is None:
                dialog.suggest_pb.click()
            else:
                dialog.shift_sb.setValue(value)
            texts.append(dialog.result_lb.text())
            return int(accept)
        monkeypatch.setattr(module.BackgroundShiftDialog, "exec", run)
        return texts
    return prepare


def test_set_shift_in_the_window(window, tmp_path, answer, monkeypatch):  # noqa: F811
    from src.gui import filecollapsiblewidget
    card, plot = add(window, *files(tmp_path, 0.4))
    texts = answer(accept=False)
    card.shift_action.trigger()
    assert card.measurement.background_shift == 0 and "filled in" in texts[0]
    answer()
    card.shift_action.trigger()
    shift = card.measurement.background_shift
    assert shift == pytest.approx(0.4, abs=0.02)
    assert card.background_lb.full_text == "Background ({:+.2f} mm): cell.rw.dat".format(shift)
    np.testing.assert_allclose(plot.ax.collections[0].get_offsets()[:, 1], card.measurement.moment)

    patch_file_dialog(monkeypatch, filecollapsiblewidget, "getSaveFileName", (tmp_path / "result.dat").as_posix())
    card.__export_measurement__(None)
    for name in ("result.dat", "result.rw.dat"):
        assert "INFO,{},BACKGROUND_SHIFT\n".format(shift) in (tmp_path / name).read_text()

    # a new background is not shifted
    new = write_mpms3(tmp_path / "new.rw.dat", WARM_POINTS, False, cell=CELL)
    patch_file_dialog(monkeypatch, filecollapsiblewidget, "getOpenFileName", new)
    card.__change_bg__(None)
    assert card.measurement.background_shift == 0 and card.background_lb.full_text == "Background: new.rw.dat"


def test_cancel_in_the_window_keeps_the_old_shift(window, tmp_path, answer, monkeypatch):  # noqa: F811
    from src.gui import filecollapsiblewidget
    card, _ = add(window, *files(tmp_path, 0.4))
    moment = card.measurement.moment.tolist()

    def cancel(measurement, shift, progress=None):
        def stop(text, fraction):
            raise filecollapsiblewidget.LoadingCancelled()
        original(measurement, shift, stop)
    original = Measurement.set_background_shift
    monkeypatch.setattr(Measurement, "set_background_shift", cancel)
    answer(0.3)
    card.shift_action.trigger()
    assert card.measurement.background_shift == 0 and card.measurement.moment.tolist() == moment


def test_shift_needs_a_background(window, tmp_path):  # noqa: F811
    sample, background = files(tmp_path, 0.4)
    assert not add(window, sample)[0].shift_action.isEnabled()
    assert add(window, sample, background)[0].shift_action.isEnabled()
