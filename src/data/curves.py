# -*- coding: utf-8 -*-
"""
Recognition of the single curves inside of a measurement, e.g. M(T) at 100 Oe or M(H) at 2 K.
"""
from dataclasses import dataclass

import numpy as np

from ..calculation.derivative import derivative
from ..parameters import current

@dataclass
class Curve:
    '''
    A part of a measurement which was measured in one go.

    Attributes
    ----------
    kind : str
        "T" for M(T) at a constant field, "H" for M(H) at a constant temperature and "" for
        single points or a range which was selected by hand.
    indices : np.ndarray
        The numbers of the datapoints.
    constant : float
        The field of M(T) in Oe or the temperature of M(H) in K, otherwise 0.
    direction : str
        "warming", "cooling", "increasing field", "decreasing field", "loop" or "up and down".
    '''
    kind : str
    indices : np.ndarray
    constant : float = 0
    direction : str = ""

def __temperature_tolerance__(T : float) -> float:
    '''
    Temperatures with a smaller difference belong to the same setpoint.
    '''
    return max(current.curve_temperature_tolerance, current.curve_temperature_tolerance_percent / 100 * abs(T))

def __split_temperature_sweep__(T : np.ndarray) -> list[tuple[int, int]]:
    '''
    Splits at the points where the temperature turns around. Small steps backwards, e.g.
    because the temperature was not stable yet, are ignored.

    Parameters
    ----------
    T : np.ndarray
        The temperatures at a constant field.

    Returns
    -------
    list[tuple[int, int]]
        The first index and the index after the last one of each part.

    '''
    threshold = max(current.curve_turn, current.curve_turn_percent / 100 * np.ptp(T))
    turns, direction = [], 0
    low = high = 0
    # The later one of equal temperatures belongs to the turning point, because scans are often
    # repeated. The temperature is only stable within this tolerance.
    stability = current.curve_stability + current.curve_stability_percent / 100 * np.max(np.abs(T))

    def end_of_part(turn : int) -> int:
        '''
        The index after the turning point. If the temperature turns around slowly, both parts
        get one half of the scans at the turning point.
        '''
        first = turn
        while first > 0 and abs(T[first - 1] - T[turn]) <= stability:
            first -= 1
        if abs(T[turn + 1] - T[turn]) > threshold:
            return turn + 1
        return (first + turn + 2) // 2

    for i in range(len(T)):
        if T[i] >= np.max(T[high:i + 1]) - stability:
            high = i
        if T[i] <= np.min(T[low:i + 1]) + stability:
            low = i
        if direction <= 0 and T[i] - T[low] > threshold:
            if direction < 0:
                turns.append(end_of_part(low))
            direction, high = 1, i
        elif direction >= 0 and T[high] - T[i] > threshold:
            if direction > 0:
                turns.append(end_of_part(high))
            direction, low = -1, i
    parts = []
    start = 0
    for end in turns + [len(T)]:
        # A few points are only the way back to the start of the next part.
        if end - start >= current.curve_min_points:
            parts.append((start, end))
            start = end
    if len(parts) == 0:
        return [(0, len(T))]
    # the remaining points at the end
    parts[-1] = (parts[-1][0], len(T))
    return parts

def __split_field_sweeps__(T : np.ndarray, H : np.ndarray) -> list[tuple[int, int]]:
    '''
    Splits where the temperature changes permanently and a new field sweep starts. If only
    the temperature changes and the field continues, e.g. while helium is refilled, it is
    still the same sweep.

    Parameters
    ----------
    T : np.ndarray
        The temperatures.
    H : np.ndarray
        The fields.

    Returns
    -------
    list[tuple[int, int]]
        The first index and the index after the last one of each part.

    '''
    parts = []
    start = 0
    steps, points = np.diff(H), current.curve_median_points
    moving = np.abs(steps) > current.curve_field_tolerance
    for i in range(1, len(T)):
        before, after = np.median(T[max(start, i - points):i]), np.median(T[i:i + points])
        tolerance = __temperature_tolerance__(before)
        if abs(T[i] - T[i - 1]) <= tolerance or abs(after - before) <= tolerance:
            continue
        # the last step before and the first step after the change of the temperature
        previous = steps[start:i - 1][moving[start:i - 1]][-1:]
        following = steps[i:][moving[i:]][:1]
        usual = max([abs(step) for step in (*previous, *following)], default=0)
        # points before the first change of the field are not a part of the sweep
        continues = len(previous) > 0 and (len(following) == 0 or \
            (previous[0] * following[0] > 0 and previous[0] * steps[i - 1] > 0 and abs(steps[i - 1]) <= current.curve_field_step * usual))
        if not continues:
            parts.append((start, i))
            start = i
    return parts + [(start, len(T))]

def __field_direction__(H : np.ndarray) -> str:
    '''
    Describes the course of a field sweep.
    '''
    steps, tolerance = np.diff(H), current.curve_field_tolerance
    steps = steps[np.abs(steps) > tolerance]
    if np.all(steps > 0):
        return "increasing field"
    if np.all(steps < 0):
        return "decreasing field"
    return "loop" if np.min(H) < -tolerance and np.max(H) > tolerance else "up and down"

def find_curves(T : np.ndarray, H : np.ndarray) -> list[Curve]:
    '''
    Splits the datapoints of a measurement into its M(T) and M(H) curves.

    Parameters
    ----------
    T : np.ndarray
        The temperatures of all datapoints in K, in the order of the measurement.
    H : np.ndarray
        The fields of all datapoints in Oe.

    Returns
    -------
    list[Curve]
        The curves in the order of the measurement. Every datapoint belongs to exactly one of
        them. Points which do not belong to a curve are together in the last one.

    '''
    T, H = np.asarray(T, dtype=float), np.asarray(H, dtype=float)
    curves, single, waiting = [], [], []

    def add_field_sweeps() -> None:
        '''
        Splits the points since the last M(T) curve.
        '''
        if len(waiting) == 0:
            return
        indices = np.array(waiting)
        waiting.clear()
        for start, end in __split_field_sweeps__(T[indices], H[indices]):
            part = indices[start:end]
            if len(part) >= current.curve_min_points and np.ptp(H[part]) > current.curve_field_tolerance:
                curves.append(Curve("H", part, float(np.median(T[part])), __field_direction__(H[part])))
            else:
                single.extend(part)

    start = 0
    for end in range(1, len(T) + 1):
        # the field is constant during M(T), but it changes after a few points during M(H)
        if end < len(T) and abs(H[end] - H[start]) <= max(current.curve_field_tolerance, current.curve_field_tolerance_percent / 100 * abs(H[start])):
            continue
        if end - start >= current.curve_min_points and np.ptp(T[start:end]) > __temperature_tolerance__(np.median(T[start:end])):
            add_field_sweeps()
            for first, last in __split_temperature_sweep__(T[start:end]):
                part = np.arange(start + first, start + last)
                direction = "warming" if np.polyfit(np.arange(len(part)), T[part], 1)[0] > 0 else "cooling"
                curves.append(Curve("T", part, float(np.median(H[part])), direction))
        else:
            waiting.extend(range(start, end))
        start = end
    add_field_sweeps()
    if len(single) > 0:
        curves.append(Curve("", np.array(single)))
    return curves

def __field_branches__(H : np.ndarray) -> list[np.ndarray]:
    '''
    Splits a field sweep at its turning points, because the moment of both directions can be
    different.

    Parameters
    ----------
    H : np.ndarray
        The fields of the sweep.

    Returns
    -------
    list[np.ndarray]
        The positions of the points of each branch. A turning point belongs to both.

    '''
    branches, start, turn, direction = [], 0, 0, 0
    for i in range(1, len(H)):
        step = H[i] - H[turn]
        if abs(step) <= current.curve_field_tolerance:
            continue
        if direction * step < 0:
            branches.append(np.arange(start, turn + 1))
            start = turn
        direction, turn = np.sign(step), i
    return branches + [np.arange(start, len(H))]

def curve_derivative(T : np.ndarray, H : np.ndarray, y : np.ndarray, kind : str = "T", points : int = 3) -> np.ndarray:
    '''
    Calculates the derivative of a quantity against the temperature or the field. The curves of
    the measurement are treated separately, so that there is no derivative between them.

    Parameters
    ----------
    T : np.ndarray
        The temperatures of all datapoints in K, in the order of the measurement.
    H : np.ndarray
        The fields of all datapoints in Oe.
    y : np.ndarray
        The quantity, e.g. the moment of all datapoints.
    kind : str
        "T" for the derivative against the temperature, "H" for the field.
    points : int
        See derivative.

    Returns
    -------
    np.ndarray
        The derivative of each datapoint, nan outside of the curves of this kind.

    '''
    T, H, y = (np.asarray(values, dtype=float) for values in (T, H, y))
    result = np.full(len(y), np.nan)
    for curve in find_curves(T, H):
        if curve.kind != kind:
            continue
        if kind == "T":
            x = T[curve.indices]
            tolerance = current.repeat_temperature + current.repeat_temperature_percent / 100 * np.abs(x)
            result[curve.indices] = derivative(x, y[curve.indices], points, tolerance)
            continue
        for branch in __field_branches__(H[curve.indices]):
            part = curve.indices[branch]
            tolerance = current.repeat_field + current.repeat_field_percent / 100 * np.abs(H[part])
            values = derivative(H[part], y[part], points, tolerance)
            # the turning point keeps the value of the first branch
            new = np.isnan(result[part])
            result[part[new]] = values[new]
    return result
