"""Tests of the correction of voltage jumps inside of a scan."""
import numpy as np
import pytest

from conftest import CONSTANTS, POINTS, write_mpms3
from src.calculation.jump_correction import correct_jumps, find_jumps
from src.calculation.signal_fit import dipole_response
from src.data import Measurement
from src.parameters import current

POSITION = np.linspace(21, 51, 200)


def scan(amplitude=15.0, noise=1e-4, second=0.3):
    """A scan of two dipoles at different heights, which is not described perfectly by the fit."""
    voltage = amplitude * (dipole_response(POSITION - 36, 8.3654, 7.96) + second * dipole_response(POSITION - 41, 8.3654, 7.96))
    voltage = voltage + 0.002 * POSITION + np.random.default_rng(3).normal(0, noise, len(POSITION))
    return np.column_stack([4e9 + 0.04 * np.arange(200), POSITION, voltage, voltage])


def moment(data):
    functions = np.column_stack([np.ones(len(data)), data[:, 1], dipole_response(data[:, 1] - 36, 8.3654, 7.96)])
    return np.linalg.lstsq(functions, data[:, 2], rcond=None)[0][2]


def test_scan_without_a_jump_is_not_changed():
    for data in (scan(), scan(amplitude=0.0), scan(noise=0.0), scan()[:12]):
        result, nr_jumps = correct_jumps(data)
        assert nr_jumps == 0 and result is data


@pytest.mark.parametrize("height", [-4.5, 0.7])
@pytest.mark.parametrize("index", [0, 2, 15, 80, 120, 190, 196])
@pytest.mark.parametrize("kind", ["one step", "point inside", "shifted neighbor", "missing points"])
def test_moment_after_the_correction(height, index, kind):
    if kind == "missing points" and index == 0:
        pytest.skip("no point before the jump is left")
    clean = scan()
    data = clean.copy()
    data[index + 1:, 2] += height
    if kind == "point inside":
        data[index, 2] += 0.6 * height
    elif kind == "shifted neighbor":
        data[index, 2] += 0.02 * height
    elif kind == "missing points":
        data = np.delete(data, [index, index + 1], axis=0)
    result, nr_jumps = correct_jumps(data)
    assert nr_jumps == 1
    assert np.all(np.diff(result[:, 1]) > 0)
    assert len(result) >= len(clean) - 2
    if 15 <= index <= 180:
        assert len(result) == len(clean)
        np.testing.assert_allclose(result[:, 1], clean[:, 1], atol=1e-6)
        assert np.ptp(result[:, 2] - clean[:, 2]) < 0.01
    # the error at the ends is larger, because there are few points on one side
    assert moment(result) == pytest.approx(moment(clean), rel=0.001 if 15 <= index <= 180 else 0.01)


def test_several_jumps():
    clean = scan()
    data = clean.copy()
    data[50:, 2] += 4.5
    data[57:, 2] -= 2.0
    data[140:, 2] -= 4.5
    result, nr_jumps = correct_jumps(data)
    assert nr_jumps == 3 and moment(result) == pytest.approx(moment(clean), rel=0.005)
    # steps which are very close to each other are one jump
    data[51:, 2] += 1.0
    assert len(find_jumps(data[:, 2])) == 3


def test_noise_is_not_a_jump():
    generator = np.random.default_rng(1)
    for _ in range(300):
        assert find_jumps(generator.normal(0, 1e-3, 200)) == []


def test_a_scan_with_many_steps_is_not_changed():
    data = scan()
    data[:, 2] += np.repeat(np.random.default_rng(2).normal(0, 5, 20), 10)
    result, _ = correct_jumps(data)
    assert len(result) == len(data)


def test_setting_switches_the_correction_off(tmp_path):
    filename = write_mpms3(tmp_path / "a.rw.dat", POINTS, jump_after=60)
    clean = Measurement(write_mpms3(tmp_path / "b.rw.dat", POINTS), None, CONSTANTS["MPMS3"], device="MPMS3")
    m = Measurement(filename, None, CONSTANTS["MPMS3"], device="MPMS3")
    np.testing.assert_allclose(m.moment_fixed_ctr, clean.moment_fixed_ctr, rtol=0.01)
    assert m.nr_jump_corrected_datapoints == len(POINTS)
    current.step_size = 1e6
    assert Measurement(filename, None, CONSTANTS["MPMS3"], device="MPMS3").nr_jump_corrected_datapoints == 0
