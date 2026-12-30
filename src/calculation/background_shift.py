# -*- coding: utf-8 -*-
"""
Estimation of the displacement between the sample and the background measurement.

A large background, e.g. of a pressure cell, does not cancel if it is mounted at a slightly
different height. The remaining signal can not be described by the dipole function, so the
best shift is the one with the smallest misfit of the dipole fit.
"""
from __future__ import annotations
from types import SimpleNamespace
from typing import NamedTuple, TYPE_CHECKING
if TYPE_CHECKING:
    from ..data import AbstractRawDataPoint

import numpy as np

from ..parameters import current, snapshot
from .signal_fit import gradiometer_function

class BackgroundShift(NamedTuple):
    '''
    Result of the estimation.

    Attributes
    ----------
    shift : float
        The median of the best shifts of the background in mm.
    spread : float
        Half of the range which contains the central 80 % of the best shifts in mm.
    misfit_before : float
        The median deviation from the dipole fit without a shift, relative to the signal.
    misfit_after : float
        The same with the best shifts.
    nr_scans : int
        The number of used scans.
    parameters : SimpleNamespace
        The parameters of the estimation.

    '''
    shift : float
    spread : float
    misfit_before : float
    misfit_after : float
    nr_scans : int
    parameters : SimpleNamespace

    @property
    def at_limit(self) -> bool:
        '''
        If the real shift is possibly outside of the tested range.
        '''
        return abs(self.shift) > self.parameters.max_shift - 2 * self.parameters.shift_step

    @property
    def recommended(self) -> bool:
        '''
        If the shift is well defined and clearly improves the fit.
        '''
        limits = self.parameters
        # a shift is only useful if it is clearly larger than its uncertainty
        return (not self.at_limit and abs(self.shift) >= limits.min_shift and self.spread <= limits.max_shift_spread
                and self.misfit_after <= limits.max_misfit_ratio / 100 * self.misfit_before)

def fit_background_shift(sample_rdp : AbstractRawDataPoint, background_rdp : AbstractRawDataPoint,
                         constants : dict[str, float]) -> tuple[float, float, float] | None:
    '''
    Finds the best shift of a single background scan. A shift already set is ignored.

    Parameters
    ----------
    sample_rdp : AbstractRawDataPoint
        The scan with the sample.
    background_rdp : AbstractRawDataPoint
        The scan without the sample.
    constants : dict[str, float]
        The coil geometry.

    Returns
    -------
    tuple[float, float, float] | None
        The shift in mm and the relative misfit without and with it. None if the scans have
        no sufficient common range.

    '''
    max_shift, shift_step = current.max_shift, current.shift_step
    sample_position = sample_rdp.raw_position
    background_position = background_rdp.raw_position - background_rdp.pos_shift
    # the same positions are used for all shifts, otherwise the misfits are not comparable
    start = max(sample_position.min(), background_position.min() + max_shift)
    end = min(sample_position.max(), background_position.max() - max_shift)
    if end - start < 2 * constants["COIL_DISTANCE"]:
        return None
    position = np.linspace(start, end, current.shift_points)
    steps = round(max_shift / shift_step)
    shifts = np.arange(-steps, steps + 1) * shift_step
    sample_voltage = np.interp(position, sample_position, sample_rdp.raw_voltage)
    voltages = np.array([sample_voltage - np.interp(position - shift, background_position, background_rdp.raw_voltage)
                         for shift in shifts])
    heights = np.ptp(voltages, axis=1)
    if heights.min() <= 0:
        return None

    # amplitude, offset and slope are linear parameters: for each center, the misfit is the part of
    # the signal which is perpendicular to the three functions
    dipole = gradiometer_function(constants["COIL_RADIUS"], constants["COIL_DISTANCE"])
    slope = position - position.mean()
    squares = np.full(len(shifts), np.inf)
    # further away, the side maximum of the signal can be mistaken for a sample with the opposite sign
    distance, center_step = current.max_center_distance, current.center_step
    for center in sample_rdp.given_center + np.arange(-distance, distance + center_step / 2, center_step):
        functions, _ = np.linalg.qr(np.stack([np.ones_like(position), slope, dipole(position, 1, 0, 0, center)], axis=1))
        residuals = voltages - (voltages @ functions) @ functions.T
        squares = np.minimum(squares, np.mean(residuals**2, axis=1))
    misfits = np.sqrt(squares)
    best = np.argmin(misfits)
    return float(shifts[best]), float(misfits[steps] / heights[steps]), float(misfits[best] / heights[best])

def estimate_background_shift(scan_pairs : list[tuple[AbstractRawDataPoint, AbstractRawDataPoint]],
                              constants : dict[str, float]) -> BackgroundShift | None:
    '''
    Estimates one common shift for a whole measurement from some warm scans.

    Parameters
    ----------
    scan_pairs : list[tuple[AbstractRawDataPoint, AbstractRawDataPoint]]
        All sample scans with their background scans.
    constants : dict[str, float]
        The coil geometry.

    Returns
    -------
    BackgroundShift | None
        None if there are no suitable scans.

    '''
    # at low temperatures the background and the sample often have additional contributions
    warm = [(sample, background) for sample, background in scan_pairs if sample.temperature > current.shift_min_temperature]
    if len(warm) == 0:
        return None
    # a weak background, e.g. close to zero field, contains no information about its position
    heights = np.array([np.ptp(background.raw_voltage) for _, background in warm])
    warm = [pair for pair, height in zip(warm, heights) if height > current.shift_weak_background / 100 * heights.max()]
    results = []
    for direction in ("up", "down"):
        scans = sorted((pair for pair in warm if pair[0].scan_direction == direction), key=lambda pair: pair[0].temperature)
        if len(scans) == 0:
            continue
        for index in np.unique(np.linspace(0, len(scans) - 1, current.shift_scans).astype(int)):
            result = fit_background_shift(*scans[index], constants)
            if result is not None:
                results.append(result)
    if len(results) == 0:
        return None
    shifts, before, after = np.array(results).T
    low, high = np.percentile(shifts, [10, 90])
    return BackgroundShift(round(float(np.median(shifts)), 2), float(high - low) / 2,
                           float(np.median(before)), float(np.median(after)), len(results), snapshot())
