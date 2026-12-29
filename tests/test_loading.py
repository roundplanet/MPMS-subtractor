"""Tests of the progress while files are loaded."""
import pytest

from conftest import CONSTANTS, POINTS, write_mpms3, write_mpms5
from test_main_window import window  # noqa: F401 (window is a fixture)


@pytest.fixture
def dialogs(monkeypatch):
    """Shows the window immediately and collects all texts and values."""
    from src.gui import loadingdialog
    monkeypatch.setattr(loadingdialog, "MINIMUM_DURATION", 0)
    monkeypatch.setattr(loadingdialog, "UPDATE_INTERVAL", 0)
    steps = []
    original = loadingdialog.LoadingDialog.setValue

    def set_value(self, value):
        steps.append((self, self.labelText(), value))
        original(self, value)
    monkeypatch.setattr(loadingdialog.LoadingDialog, "setValue", set_value)
    return steps


def cancel_at(monkeypatch, text):
    """Presses Cancel as soon as the text is shown."""
    from src.gui import loadingdialog
    original = loadingdialog.LoadingDialog.setValue

    def set_value(self, value):
        original(self, value)
        if text in self.labelText():
            self.cancel()
    monkeypatch.setattr(loadingdialog.LoadingDialog, "setValue", set_value)


@pytest.mark.parametrize("direct_mapping", (True, False))
def test_progress_of_a_measurement(tmp_path, mpms3_files, direct_mapping):
    from src.data import Measurement
    mpms5 = write_mpms5(tmp_path / "a.dc.raw", POINTS)
    for sample, background, device in ((*mpms3_files, "MPMS3"), (mpms3_files[0], None, "MPMS3"), (mpms5, None, "MPMS")):
        steps = []
        Measurement(sample, background, CONSTANTS[device], device, direct_mapping, lambda *step: steps.append(step))
        fractions = [fraction for _, fraction in steps]
        assert fractions == sorted(fractions) and 0 <= fractions[0] and 0.8 < fractions[-1] < 1
        assert steps[-1][0] == "Fitting datapoint 6 of 6"
        assert sum(text.startswith("Reading scan") for text, _ in steps) == (6 if background is None else 12)


def test_progress_of_several_files(app, window, tmp_path, mpms3_files, dialogs):  # noqa: F811
    samples = [write_mpms3(tmp_path / name, POINTS) for name in ("b.rw.dat", "c.rw.dat")]
    window.load_measurements(samples, mpms3_files[1], CONSTANTS["MPMS3"], "MPMS3", True)
    assert len(window.measurements) == 2
    values = [value for _, _, value in dialogs]
    assert values == sorted(values) and values[0] == 0 and values[-1] > 900
    assert "File 1 of 2: b.rw.dat\nReading scan 1" in [text for _, text, _ in dialogs]
    assert dialogs[-1][1] == "File 2 of 2: c.rw.dat\nFitting datapoint 6 of 6"
    assert dialogs[-1][0].isHidden()


def test_quick_files_do_not_show_the_window(window, mpms3_files, monkeypatch):  # noqa: F811
    from src.gui import loadingdialog
    monkeypatch.setattr(loadingdialog, "MINIMUM_DURATION", 60000)
    shown = []
    monkeypatch.setattr(loadingdialog.LoadingDialog, "showEvent", lambda self, event: shown.append(self))
    window.load_measurements([mpms3_files[0]], mpms3_files[1], CONSTANTS["MPMS3"], "MPMS3", True)
    assert shown == [] and len(window.measurements) == 1


def test_cancel_keeps_the_complete_files(window, tmp_path, mpms3_files, dialogs, monkeypatch):  # noqa: F811
    samples = [write_mpms3(tmp_path / name, POINTS) for name in ("b.rw.dat", "c.rw.dat", "d.rw.dat")]
    cancel_at(monkeypatch, "File 2 of 3: c.rw.dat\nFitting datapoint 3")
    window.load_measurements(samples, mpms3_files[1], CONSTANTS["MPMS3"], "MPMS3", True)
    assert [measurement.name for measurement in window.measurements] == ["b.rw.dat"]
    assert len(window.__collapsibles__()) == len(window.__plots__()) == 1
    assert "Loading cancelled, 1 of 3 files were loaded" in window._console.toPlainText()
    assert dialogs[-1][0].isHidden()


def test_error_closes_the_window(window, tmp_path, mpms3_files, dialogs):  # noqa: F811
    with pytest.raises(FileNotFoundError):
        window.load_measurements([mpms3_files[0], str(tmp_path / "missing.rw.dat")], None, CONSTANTS["MPMS3"], "MPMS3", True)
    assert dialogs[-1][0].isHidden() and len(window.measurements) == 1


@pytest.mark.parametrize("problem", ("cancel", "error"))
def test_failed_change_of_the_background_keeps_the_old_one(window, tmp_path, mpms3_files, dialogs, monkeypatch, problem):  # noqa: F811
    from src.gui import filecollapsiblewidget
    window.add_measurement(*mpms3_files, CONSTANTS["MPMS3"], "MPMS3")
    card, measurement = window.__collapsibles__()[0], window.measurements[0]
    moment = measurement.moment.tolist()
    new = write_mpms3(tmp_path / "new.rw.dat", POINTS[:3], False) if problem == "cancel" else str(tmp_path / "missing.rw.dat")
    monkeypatch.setattr(filecollapsiblewidget.QFileDialog, "getOpenFileName", lambda *args: (new, ""))
    if problem == "cancel":
        cancel_at(monkeypatch, "Fitting datapoint 2")
        card.__change_bg__(None)
    else:
        with pytest.raises(FileNotFoundError):
            card.__change_bg__(None)
    assert measurement.background_rdf.filename == mpms3_files[1] and measurement.moment.tolist() == moment
    assert measurement.nr_not_matching_datapoints == 0
