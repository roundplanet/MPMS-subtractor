"""
Shared test setup: runs Qt without a display and generates small synthetic raw files.

No measured data is stored in the repository. All scans are created from the dipole
function used by the software itself, so the expected magnetic moments are known.
"""
import os
import sys
from pathlib import Path

# has to be set before the first Qt import
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.calculation import gradiometer_function  # noqa: E402

CONSTANTS = {"MPMS3": str(ROOT / "src/constants/MPMS3_constants.txt"),
             "MPMS": str(ROOT / "src/constants/MPMS_constants.txt")}
# moment per fitted amplitude (emu/V), taken from the constants files
MOMENT_FACTOR = {"MPMS3": 0.00285897 * 14.7029 / 1000, "MPMS": 2.4335 / 1000}


def background_voltage(position):
    """A smooth, sample independent signal of the holder."""
    return 0.01 * position + 0.2 * np.sin(position / 6)


def write_mpms3(path, points, with_sample=True, mass="10", noise=1e-4, seed=0, jump_after=None,
                cell=0.0, shift=0.0):
    """
    Writes a MPMS3 raw file. points is a list of (temperature, field, moment). If
    jump_after is given, the voltage of all points up to this index is shifted by 5 V.
    cell is the amplitude of a pressure cell, which is mounted with the sample at a height changed by shift.
    Successive scans alternate between both directions if there is a cell.
    """
    rng = np.random.default_rng(seed)
    position = np.linspace(20, 54, 120)
    dipole = gradiometer_function(8.3654, 7.96)
    lines = ["[Header]", "TITLE,synthetic", "INFO,MPMS3 test,APPNAME", "INFO,Test,SAMPLE_MATERIAL",
             "INFO,{},SAMPLE_MASS".format(mass), "INFO,Quartz,SAMPLE_HOLDER",
             "INFO,Standard,SAMPLE_HOLDER_DETAIL", "[Data]",
             "Comment,Time Stamp (sec),Raw Position (mm),Raw Voltage (V),Processed Voltage (V)"]
    for i, (T, H, moment) in enumerate(points):
        lines.append(";low temp = {0} K;high temp = {0} K;avg. temp = {0} K;low field = {1} Oe;high field = {1} Oe;"
                     "drift = 0 V/s;slope = 0 V/mm;squid range = 1;given center = 37 mm;calculated center = 37 mm;"
                     "amp fixed = 0 V;amp free = 0 V".format(T, H))
        voltage = background_voltage(position - shift) + rng.normal(0, noise, position.size)
        voltage += dipole(position, cell, 0, 0, 37 + shift)
        if with_sample:
            voltage += dipole(position, -moment / MOMENT_FACTOR["MPMS3"], 0, 0, 37 + shift)
        if jump_after is not None:
            voltage[:jump_after + 1] += 5
        lines += [",{},{},{},{}".format(100 * i + j, z, v, v) for j, (z, v) in
                  enumerate(list(zip(position, voltage))[::-1 if cell and i % 2 else 1])]
    path.write_text("\n".join(lines) + "\n")
    return path.as_posix()


def write_mpms5(path, points, jump_after=None):
    """Writes a MPMS5 .dc.raw file and the .dc.diag file belonging to it."""
    position = np.linspace(0, 6, 64)
    dipole = gradiometer_function(0.96, 1.55)
    header = ["[Header]", "TITLE,MPMS DC Measurement", "INFO, APPNAME, MPMS MultiVu Application, Revision 1.61",
              "INFO, NAME, Test", "INFO, WEIGHT, 4.000", "INFO, COMMENT, H perp c"]
    raw = header + ["[Data]", "Time,Comment,Field (Oe),Start Temperature (K),End Temperature (K),..."]
    diag = header + [""] * (25 - len(header)) + ["[Data]", "Time,Comment,..."]
    for i, (T, H, moment) in enumerate(points):
        voltage = dipole(position, -moment / MOMENT_FACTOR["MPMS"], 0, 0, 3)
        if jump_after is not None:
            voltage[jump_after + 1:] += 2
        raw += ["{},,{},{},{},1,0,{},0,{},0,0,{}".format(i, H, T, T, z, v, v) for z, v in zip(position, voltage)]
        diag.append("{},,{},{},{},{},2,1,0,7".format(i, H, T, T, moment))
    path.write_text("\n".join(raw) + "\n")
    path.with_name(path.name[:-3] + "diag").write_text("\n".join(diag) + "\n")
    return path.as_posix()


POINTS = [(10.0 * (i + 1), 1000.0, 1e-4 * (i + 1)) for i in range(6)]


@pytest.fixture
def mpms3_files(tmp_path):
    """A sample and a background file with six temperatures at a constant field."""
    return (write_mpms3(tmp_path / "sample.rw.dat", POINTS),
            write_mpms3(tmp_path / "background.rw.dat", POINTS, with_sample=False, seed=1))


@pytest.fixture(scope="session")
def app(tmp_path_factory):
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import QSettings
    # the tests must not change the settings of the user
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path_factory.mktemp("settings")))
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def raise_slot_errors(monkeypatch):
    """Exceptions inside of Qt slots do not reach pytest on their own."""
    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda *args: errors.append(args[1]))
    yield
    assert errors == []


@pytest.fixture(autouse=True)
def close_without_question(request, monkeypatch):
    """Nobody can answer the question when a test closes the main window."""
    if "app" in request.fixturenames:
        from src.gui.main_window import MainWindow
        monkeypatch.setattr(MainWindow, "confirm_close", lambda self: True)


@pytest.fixture(autouse=True)
def default_parameters():
    """Every test starts with the default values of the calculation."""
    from src.parameters import reset_parameters
    reset_parameters()
    yield
    reset_parameters()
