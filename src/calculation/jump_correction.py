# -*- coding: utf-8 -*-
"""
Correction of voltage jumps inside of a scan. The electronics of the SQUID can lose the reference
of the voltage or reset itself, then all following points are shifted by a constant voltage. Points
which are measured during the jump have a wrong voltage or are missing in the file.
"""
import numpy as np

from ..parameters import current

# number of steps for the usual step around a point
WINDOW : int = 9
# fewer points beside a jump don't define its height
MIN_POINTS : int = 2

def find_jumps(voltage : np.ndarray) -> list[tuple[int, int]]:
    '''
    Finds steps of the voltage which don't fit to the steps around them. Neighboring steps belong
    to the same jump.

    Parameters
    ----------
    voltage : np.ndarray
        The voltage of the scan.

    Returns
    -------
    list[tuple[int, int]]
        The first and the last step of each jump. The step i is between the points i and i + 1.

    '''
    if len(voltage) < 2 * WINDOW:
        return []
    steps = np.diff(voltage)
    padded = np.pad(steps, WINDOW // 2, "reflect")
    usual = np.median(np.lib.stride_tricks.sliding_window_view(padded, WINDOW), axis=1)
    deviation = np.abs(steps - usual)
    limit = max(current.step_size * np.mean(np.abs(steps)), current.step_noise * 1.4826 * np.median(deviation))
    jumps = []
    for index in np.flatnonzero(deviation > limit).tolist():
        # too few points between two jumps can't be used to correct them separately
        if len(jumps) > 0 and index - jumps[-1][1] - 2 * current.step_neighbors < 4:
            jumps[-1] = (jumps[-1][0], index)
        else:
            jumps.append((index, index))
    return jumps

def correct_jumps(data : np.ndarray, voltage_column : int = 2) -> tuple[np.ndarray, int]:
    '''
    Removes the jumps of a scan. The height of a jump is fitted together with a polynomial through
    the points on both sides. The points of the jump and points which are missing there get the
    value of this polynomial, because a gap would change the fitted moment.

    Parameters
    ----------
    data : np.ndarray
        The time, the position and the voltages of the scan, sorted by the position.
    voltage_column : int
        The column of the voltage.

    Returns
    -------
    tuple[np.ndarray, int]
        The corrected data and the number of jumps. Without a jump the data is not changed.

    '''
    jumps = find_jumps(data[:, voltage_column])
    if len(jumps) == 0:
        return data, 0
    result = data.copy()
    time, position, voltage = result[:, 0], result[:, 1], result[:, voltage_column]
    neighbors, nr_points = current.step_neighbors, current.step_points
    if sum(last - first for first, last in jumps) > len(result) / 4:
        # this is not a scan with single jumps
        return data, 0
    # the points beside a jump can already be slightly shifted
    usable = np.ones(len(result), dtype=bool)
    for first, last in jumps:
        usable[max(0, first - neighbors + 1):last + 1 + neighbors] = False
    time_step = np.median(np.abs(np.diff(time)))
    missing = []
    for number, (first, last) in enumerate(jumps):
        next_jump = jumps[number + 1][0] + 1 if number + 1 < len(jumps) else len(result)
        before = np.flatnonzero(usable[:first + 1])[-nr_points:]
        after = last + 1 + np.flatnonzero(usable[last + 1:next_jump])[:nr_points]
        if len(before) < MIN_POINTS or len(after) < MIN_POINTS:
            # the jump is at the end of the scan: the few points behind it are extrapolated
            side, replaced = (after, slice(0, last + 1 + neighbors)) if len(before) < MIN_POINTS else (before, slice(first + 1 - neighbors, None))
            if len(side) < 4 or len(position[replaced]) > nr_points + 2 * neighbors:
                return data, 0
            voltage[replaced] = np.polynomial.Polynomial.fit(position[side], voltage[side], min(2, current.step_degree))(position[replaced])
            continue
        fit_position = position[np.r_[before, after]]
        center, width = np.mean(fit_position), np.ptp(fit_position)
        degree = min(current.step_degree, len(fit_position) - 2)
        functions = np.column_stack([np.vander((fit_position - center) / width, degree + 1),
                                     np.repeat([0.0, 1.0], [len(before), len(after)])])
        coefficients = np.linalg.lstsq(functions, voltage[np.r_[before, after]], rcond=None)[0]

        def curve(z : np.ndarray) -> np.ndarray:
            return np.vander((z - center) / width, degree + 1) @ coefficients[:-1]

        # the shorter part of the scan is moved
        offset = 0.0
        if last + 1 >= len(result) / 2:
            voltage[last + 1:] -= coefficients[-1]
        else:
            offset = coefficients[-1]
            voltage[:first + 1] += offset
        inside = np.arange(before[-1] + 1, after[0])
        voltage[inside] = curve(position[inside]) + offset
        for index in range(before[-1], after[0]):
            nr_missing = round(abs(time[index + 1] - time[index]) / time_step) - 1 if time_step > 0 else 0
            # a longer pause is not a jump of the electronics
            if 0 < nr_missing <= nr_points:
                part = np.linspace(0, 1, nr_missing + 2)[1:-1, None]
                rows = result[index] * (1 - part) + result[index + 1] * part
                rows[:, voltage_column] = curve(rows[:, 1]) + offset
                missing.append(rows)
    result = np.vstack([result, *missing])
    return result[np.argsort(result[:, 1], kind="stable")], len(jumps)
