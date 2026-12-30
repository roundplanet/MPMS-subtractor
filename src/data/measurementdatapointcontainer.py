# -*- coding: utf-8 -*-
"""
Container for the datapoints of a measurement.

Created on Wed May 14 08:39:27 2025

@author: kaisjuli
"""

from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .abstractrawdatapoint import AbstractRawDataPoint
    
from .measurementdatapoint import MeasurementDataPoint
    
class MeasurementDataPointContainer():
    """
    A class to store all measurement datapoints of a measurement.
    
    Parameters
    ----------
    
        
    Attributes
    ----------
    container : list[MeasurementDataPoint]
        Contains all datapoints of the measurement.
    """
    
    def __init__(self) -> None:
        '''
        Creates an empty container.
        '''
        self.container : list[MeasurementDataPoint] = []
        
    def add(self, sample_rdp : AbstractRawDataPoint, background_rdp : AbstractRawDataPoint, constants : dict[str, float],
            sample_result : dict | None = None, background_result : tuple[dict, float] | None = None) -> None:
        '''
        Creates a new MeasurementDataPoint and adds it to the container, if fitting
        is possible.

        Parameters
        ----------
        sample_rdp : RawDataPoint
            The raw datapoint of the sample.
        background_rdp : RawDataPoint
            The raw datapoint of the background.
        sample_result : dict | None
            The result of a previous fit of the same sample scan.
        background_result : tuple[dict, float] | None
            The result of a previous fit of the same background scan and its shift at this time.

        Returns
        -------
        None.

        '''
        try:
            self.container.append(MeasurementDataPoint(sample_rdp, background_rdp, constants, sample_result, background_result))
        # curve_fit did not converge, the datapoint is left out
        except RuntimeError:
            print("fitting not possible")
            pass
        
    def remove(self,  measurementdatapoint : MeasurementDataPoint) -> None:
        '''
        Removes an existing MeasurementDataPoint from the container.

        Parameters
        ----------
        measurementdatapoint : MeasurementDataPoint
            The measurement datapoint to remove.

        Returns
        -------
        None.

        '''
        self.container.remove(measurementdatapoint)
        
    def __getitem__(self, index) -> MeasurementDataPoint:
        '''
        Gets the measurement datapoint from the container at the desired position.

        Parameters
        ----------
        index : int
            The desired position in the container.

        Returns
        -------
        MeasurementDataPoint
            The measurement datapoint at the specified position.

        '''
        return self.container[index]
    
    def __len__(self) -> int:
        '''
        Returns the amount of raw datapoints inside the container.

        Returns
        -------
        int
            The amount of raw datapoints inside the container.

        '''
        return len(self.container)