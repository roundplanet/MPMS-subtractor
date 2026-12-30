"""Tests for the calculation as a package for other programs."""
import subprocess
import sys
import tomllib
from pathlib import Path

import numpy as np

import src
from conftest import CONSTANTS, write_mpms3, write_mpms5

ROOT = Path(__file__).resolve().parents[1]


def test_calculation_needs_no_windows():
    # a new process, because the other tests load the windows
    code = "import sys, src; print([m for m in sys.modules if m.startswith(('PyQt', 'PySide', 'matplotlib'))])"
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "[]"


def test_all_calculation_folders_are_installed():
    settings = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["setuptools"]
    folders = {path.parent.name for path in (ROOT / "src").glob("*/__init__.py")}
    assert set(settings["packages"]) == {"mpms_subtractor"} | {"mpms_subtractor." + name for name in folders}


def test_constants_of_the_device_are_the_default(tmp_path):
    points = [(100.0 + 10 * i, 1000.0, 1e-4) for i in range(4)]
    mpms3 = write_mpms3(tmp_path / "sample.rw.dat", points), write_mpms3(tmp_path / "background.rw.dat", points, False)
    for device, files in (("MPMS3", mpms3), ("MPMS", (write_mpms5(tmp_path / "sample.dc.raw", points),))):
        m = src.Measurement(*files, device=device)
        assert m.constants == src.read_constants(CONSTANTS[device])
        np.testing.assert_allclose(m.moment_fixed_ctr, 1e-4, rtol=0.05)
