"""Tests of the recognition of M(T) and M(H) curves."""
import numpy as np
import pytest

from src.data.curves import find_curves


def join(*parts):
    """Joins (temperatures, fields) of several sweeps, one of both can be a number."""
    T = [np.broadcast_to(T, np.broadcast(T, H).shape) for T, H in parts]
    H = [np.broadcast_to(H, np.broadcast(T, H).shape) for T, H in parts]
    return np.concatenate(T).astype(float), np.concatenate(H).astype(float)


def summary(T, H):
    curves = find_curves(T, H)
    # every datapoint belongs to exactly one curve
    assert sorted(np.concatenate([curve.indices for curve in curves])) == list(range(len(T)))
    return [(curve.kind, round(curve.constant), curve.direction, len(curve.indices)) for curve in curves]


UP, DOWN = np.arange(2, 8.05, 0.1), np.arange(2, 8.05, 0.1)[::-1]
FIELD = np.arange(0, 20001, 1000)


def test_field_and_temperature_sweeps_in_one_file():
    # like a real file: M(H) at 2 K, then warming at 100 Oe twice and at 10 kOe
    T, H = join((2, FIELD), (UP, 100), (UP, 100), (np.arange(2, 301, 2), 10000))
    assert summary(T, H) == [("H", 2, "increasing field", 21), ("T", 100, "warming", 61), ("T", 100, "warming", 61),
                             ("T", 10000, "warming", 150)]


@pytest.mark.parametrize("repeats", (1, 2, 3))
def test_repeated_scans_and_unstable_values(repeats):
    T, H = join((2, FIELD), (UP, 100), (DOWN, 100))
    T, H = np.repeat(T, repeats), np.repeat(H, repeats)
    rng = np.random.default_rng(0)
    T, H = T + rng.uniform(-0.004, 0.004, len(T)), H + rng.uniform(-0.4, 0.4, len(H))
    assert summary(T, H) == [("H", 2, "increasing field", 21 * repeats), ("T", 100, "warming", 61 * repeats),
                             ("T", 100, "cooling", 61 * repeats)]


def test_overshoot_does_not_split_a_temperature_sweep():
    T = np.arange(15, 2, -0.1)
    T[40:42] += 0.25
    assert summary(*join((T, 1000))) == [("T", 1000, "cooling", 130)]


def test_field_sweeps_at_several_temperatures():
    loop = np.concatenate([FIELD[::-1], -FIELD[1:], -FIELD[::-1][1:], FIELD[1:]])
    T, H = join((2, FIELD), (4, FIELD), (6, loop), (10, loop), (300, FIELD[::-1]))
    assert summary(T, H) == [("H", 2, "increasing field", 21), ("H", 4, "increasing field", 21), ("H", 6, "loop", 81),
                             ("H", 10, "loop", 81), ("H", 300, "decreasing field", 21)]


def test_helium_refill_does_not_split_a_field_sweep():
    field = np.concatenate([np.arange(0, 50001, 200), np.arange(50000, -1, -200)])
    T = np.full(len(field), 2.0)
    T[45:70] = 4.1
    T[320:326] = (4.15, 1.9, 1.89, 1.88, 1.9, 1.95)
    assert summary(T, field) == [("H", 2, "up and down", 502)]


def test_narrow_temperature_sweeps():
    # small steps around a transition
    assert summary(*join((np.arange(6.9, 7.3, 0.01), 5), (np.arange(6.9, 7.3, 0.01), -5))) == \
        [("T", 5, "warming", 40), ("T", -5, "warming", 40)]


def test_points_without_a_curve():
    assert summary(*join((20, [100]))) == [("", 0, "", 1)]
    assert summary(*join((20, [100] * 5))) == [("", 0, "", 5)]
    assert summary(*join(([5, 9], 100), (2, FIELD)))[0] == ("H", 2, "increasing field", 21)
    assert find_curves([], []) == []
