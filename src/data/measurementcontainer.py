# -*- coding: utf-8 -*-
"""
Container for all measurements opened in the program.

Created on Thu May 15 08:38:56 2025

@author: kaisjuli
"""
from .measurement import Measurement

class MeasurementContainer():
    """
    A class to store multiple measurements.
    
    Parameters
    ----------
    
        
    Attributes
    ----------
    container : list[RawDataPoint]
        Contains all measurements.
    """
    
    def __init__(self) -> None:
        '''
        Creates an empty container.
        '''
        self.container : list[Measurement] = []
        
    def add(self, sample_filename : str, background_filename : None | str, 
            constants_filename : str, device : str, direct_mapping : bool = True, progress=None) -> Measurement:
        '''
        Creates a new measurement and adds it to the container.

        Parameters
        ----------
        sample_filename : str
            The filename to the sample measurement.
        background_filename : None | str
            The filename to the background measurement.
        direct_mapping : bool, optional
            If the mapping should be direct or indirect. The default is True.
        progress : callable | None
            Called with a description and the progress from 0 to 1.

        Returns
        -------
        Measurement
            The created measurement.

        '''
        measurement : Measurement = Measurement(sample_filename, background_filename,
                                                constants_filename, device, direct_mapping, progress)
        self.container.append(measurement)
        return measurement
        
    def remove(self, measurement : Measurement) -> None:
        '''
        Removes an existing measurement from the container.

        Parameters
        ----------
        measurement : Measurement
            The measurement to remove.

        Returns
        -------
        None.

        '''
        self.container.remove(measurement)
        
    def get_from_filename(self, filename : str) -> Measurement:
        '''
        Returns the measurement to the corresponding filename.

        Parameters
        ----------
        filename : str
            The filename to search for.

        Returns
        -------
        Measurement
            The matching measurement.

        '''
        for measurement in self.container:
            if filename == measurement.sample_rdf.filename.split("/")[-1]:
                return measurement
        
    def __getitem__(self, index) -> Measurement:
        '''
        Gets the measurement from the container at the desired position.

        Parameters
        ----------
        index : int
            The desired position in the container.

        Returns
        -------
        RawDataPoint
            The measurement at the specified position.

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