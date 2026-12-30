# -*- coding: utf-8 -*-
"""
Derivative of a measured curve with unevenly spaced and repeated points.
"""
import numpy as np

from ..parameters import current

def __group_repeated_points__(x : np.ndarray, tolerance : np.ndarray) -> np.ndarray:
    '''
    Numbers the groups of points which were measured at the same temperature or field.

    Parameters
    ----------
    x : np.ndarray
        The increasing temperatures or fields.
    tolerance : np.ndarray
        The largest distance between repeated points.

    Returns
    -------
    np.ndarray
        The number of the group for each point, starting at 0.

    '''
    gaps = np.diff(x)
    groups = np.zeros(len(x), dtype=int)
    start = 0
    for i in range(1, len(x)):
        # The setpoints of slow measurements can be closer than the tolerance of others. So
        # points are also repeated if they are much closer than the steps around them.
        usual = np.max(gaps[max(0, i - 3):i + 2])
        repeated = x[i] - x[start] <= tolerance[i] or gaps[i - 1] < current.repeat_step_percent / 100 * usual
        groups[i] = groups[i - 1] + (0 if repeated else 1)
        if not repeated:
            start = i
    return groups

def derivative(x : np.ndarray, y : np.ndarray, points : int = 3, tolerance : float | np.ndarray = 0.0) -> np.ndarray:
    '''
    Calculates dy/dx by a parabola through each point and its neighbours. Points which were
    measured repeatedly at the same x are averaged first.

    Parameters
    ----------
    x : np.ndarray
        The temperatures or fields of one curve in any order.
    y : np.ndarray
        The values of the curve. Values which are not finite are left out.
    points : int
        The odd number of different x for each parabola. With 3 it passes exactly through the
        points; more points reduce the noise, but also broaden sharp features.
    tolerance : float | np.ndarray
        The largest distance between repeated points, one number or one for each point.

    Returns
    -------
    np.ndarray
        The derivative for each point, nan where it is not defined.

    '''
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    result = np.full(len(x), np.nan)
    valid = np.flatnonzero(np.isfinite(x) & np.isfinite(y))
    if len(valid) < 3:
        return result
    order = valid[np.argsort(x[valid], kind="stable")]
    groups = __group_repeated_points__(x[order], np.broadcast_to(tolerance, x.shape)[order])
    numbers = np.bincount(groups)
    if len(numbers) < 3:
        return result
    x_mean, y_mean = np.bincount(groups, x[order]) / numbers, np.bincount(groups, y[order]) / numbers
    points = min(points, len(x_mean))
    slopes = np.zeros(len(x_mean))
    for i in range(len(x_mean)):
        # at the ends the window can not be centered
        first = min(max(0, i - points // 2), len(x_mean) - points)
        window = slice(first, first + points)
        distance = x_mean[window] - x_mean[i]
        scale = np.max(np.abs(distance))
        design = np.vander(distance / scale, 3)
        slopes[i] = np.linalg.lstsq(design, y_mean[window], rcond=None)[0][1] / scale
    result[order] = slopes[groups]
    return result
