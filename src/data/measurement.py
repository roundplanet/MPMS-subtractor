# -*- coding: utf-8 -*-
"""
A measurement: all sample scans matched with their background scans, and the results.

Created on Wed May 14 08:08:51 2025

@author: kaisjuli
"""
from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .measurementdatapoint import MeasurementDataPoint
    from .abstractrawdatapoint import AbstractRawDataPoint
    
import numpy as np

from .mpms3rawdatafile import MPMS3RawDataFile
from .mpmsrawdatafile import MPMSRawDataFile    
from .measurementdatapointcontainer import MeasurementDataPointContainer

def squared_relative_distance(values : np.ndarray, goal : float) -> np.ndarray:
    '''
    Calculates the squared distance of all values to a goal, relative to the range of
    the values. Non finite values (e.g. a susceptibility at zero field) are infinitely
    far away, and a constant quantity is not scaled, so that no division by zero occurs.

    Parameters
    ----------
    values : np.ndarray
        The values to compare with the goal.
    goal : float
        The value which should be reached.

    Returns
    -------
    np.ndarray
        The squared relative distances.

    '''
    finite : np.ndarray = np.isfinite(values)
    distances : np.ndarray = np.full(len(values), np.inf)
    if finite.any():
        value_range : float = np.ptp(values[finite])
        distances[finite] = ((values[finite] - goal) / (value_range if value_range > 0 else 1.0))**2
    return distances

def part_of_progress(progress, start : float, end : float):
    '''
    Creates the function to report the progress of one step, e.g. of reading a file.

    Parameters
    ----------
    progress : callable | None
        The function for the whole progress.
    start : float
        The whole progress at the start of the step.
    end : float
        The whole progress at the end of the step.

    Returns
    -------
    callable | None
        None if the progress is not reported.

    '''
    if progress is None:
        return None
    return lambda text, fraction: progress(text, start + (end - start) * fraction)

class Measurement():
    """
    A class to represent a measurement and provide methods to access the fitted data.
    
    Parameters
    ----------
    sample_rdp : RawDataPoint | None
        The raw datapoint of the sample. The default is None.
    background_rdp : RawDataPoint | None
        The raw datapoint of the background. The default is None.
    direct_mapping : bool
        If the background should be directly mapped on the sample or indirectly.
        The default is True.
        
    Attributes
    ----------
    name : str
        The name of the measurement.
    sample_rdf : RawDataFile
        The raw datafile of the sample measurement.
    background_rdf : RawDataFile
        The raw datafile of the background measurement.
    datapoints : MeasurementDataPointContainer
        The container of all measurement datapoints.
    
    nr_not_matching_datapoints : int
        The number of sample datapoints which don't have a matching background datapoint.
    nr_jump_corrected_datapoints : int
        The number of datapoints which had to be corrected due to jumps in the voltage signal.
        
    timestamp : np.ndarray
        The timestamps of the measurement.
    temperature : np.ndarray
        The temperatures of the measurement.
    field : np.ndarray
        The fields of the measurement.
    moment : np.ndarray
        The moments of the measurement.
    volume_susceptibility : np.ndarray
        The volume susceptibility of the measurement.
    mass_susceptibility : np.ndarray
        The mass susceptibility of the measurement.
    molar_susceptibility : np.ndarray
        The molar susceptibility of the measurement.
    moment_fixed_ctr : np.ndarray
        The moment of the measurement with a fixed center.
    volume_susceptibility_fixed_ctr : np.ndarray
        The volume susceptibility of the measurement with a fixed center.
    mass_susceptibility_fixed_ctr : np.ndarray
        The mass susceptibility of the measurement with a fixed center.
    molar_susceptibility_fixed_ctr : np.ndarray
        The molar susceptibility of the measurement with a fixed center.
    """
    
    def __init__(self, 
                 sample_filename : str | None = None,
                 background_filename : str | None = None,
                 constants_filename : str | None = None,
                 device : str = "MPMS3",
                 direct_mapping : bool = True,
                 progress=None
        ) -> None:
        '''
        Loads all files and directly performs the subtraction and the fits.

        Parameters
        ----------
        sample_filename : str | None
            The raw datafile of the sample.
        background_filename : str | None
            The raw datafile of the background.
        constants_filename : str | None
            The file with the coil geometry and the calibration factors.
        device : str
            The device of the measurement, "MPMS3" or "MPMS".
        direct_mapping : bool
            True matches the scans by their order, False by temperature, field and scan
            direction.
        progress : callable | None
            Called with a description and the progress from 0 to 1.

        '''
        
        self.device : str = device
        self.direct_mapping : bool = direct_mapping
        self.__set_sample_rdf__(sample_filename, progress)
        self.__set_background_rdf__(background_filename, progress)
        self.__set_constants__(constants_filename)
        self.__create_measurement_datapoints__(direct_mapping, progress)
        
    def __set_sample_rdf__(self, sample_filename : str, progress=None) -> None:
        '''
        Sets the sample raw datafile.

        Parameters
        ----------
        sample_filename : str
            The filename of the raw datafile of the sample.
        progress : callable | None
            Called with a description and the progress from 0 to 1.

        Returns
        -------
        None.

        '''
        if sample_filename is not None:
            if self.device == "MPMS3":
                self.sample_rdf : MPMS3RawDataFile | None = MPMS3RawDataFile(sample_filename, part_of_progress(progress, 0, 0.1))
            elif self.device == "MPMS":
                self.sample_rdf : MPMSRawDataFile | None = MPMSRawDataFile(sample_filename, part_of_progress(progress, 0, 0.1))
            self.name : str = sample_filename.split("/")[-1]
        else:
            self.sample_rdf : MPMS3RawDataFile | MPMSRawDataFile | None = None
            self.name : str = ''
            
    def __set_background_rdf__(self, background_filename : str, progress=None) -> None:
        '''
        Sets the background raw datafile.

        Parameters
        ----------
        background_filename : str
            The filename of the raw datafile of the background.
        progress : callable | None
            Called with a description and the progress from 0 to 1.

        Returns
        -------
        None.

        '''
        if background_filename is not None:
            if self.device == "MPMS3":
                self.background_rdf : MPMS3RawDataFile | None = MPMS3RawDataFile(background_filename, part_of_progress(progress, 0.1, 0.2))
            elif self.device == "MPMS":
                self.background_rdf : MPMSRawDataFile | None = MPMSRawDataFile(background_filename, part_of_progress(progress, 0.1, 0.2))
        else:
            self.background_rdf : MPMS3RawDataFile | MPMSRawDataFile | None = None
            
    @property
    def background_shift(self) -> float:
        '''
        Returns the shift of the background scans.

        Returns
        -------
        float
            The value which is added to the positions of the background in mm.

        '''
        if self.background_rdf is None or self.device != "MPMS3":
            return 0.0
        return self.background_rdf.pos_shift
    
    def set_background_shift(self, shift : float, progress=None) -> None:
        '''
        Moves the background scans and repeats the subtraction and all fits. It corrects a
        background, e.g. a pressure cell, which was mounted at a different height. The shift
        belongs to this measurement only and is not written to the raw datafile.

        Parameters
        ----------
        shift : float
            The value which is added to the measured positions of the background in mm. It
            replaces a previous shift.
        progress : callable | None
            Called with a description and the progress from 0 to 1.

        Raises
        ------
        ValueError
            If there is no background or the device is not supported.

        '''
        if self.background_rdf is None or self.device != "MPMS3":
            raise ValueError("A shift needs a background measured with the MPMS3.")
        old_state = (self.background_rdf.pos_shift, self.datapoints, self.nr_not_matching_datapoints)
        try:
            self.background_rdf.set_pos_shift(shift)
            self.__create_measurement_datapoints__(self.direct_mapping, progress)
        except BaseException:
            # also reached if the user cancels
            old_shift, self.datapoints, self.nr_not_matching_datapoints = old_state
            self.background_rdf.set_pos_shift(old_shift)
            raise
            
    def __set_constants__(self, constants_filename : str) -> None:
        '''
        Reads the constants from a file with one "NAME,value" pair per line.

        Parameters
        ----------
        constants_filename : str
            The filename of the constants file.

        '''
        self.constants = {}
        with open(constants_filename) as f:
            for line in f:
                if line.strip():
                    name, value = line.strip().split(",", 1)
                    self.constants[name] = float(value)
        
    def __create_measurement_datapoints__(self, direct_mapping : bool, progress=None) -> None:
        '''
        Creates all measurement datapoints according to the mapping option.

        Parameters
        ----------
        direct_mapping : bool
            If the mapping of the sample raw datapoints towards the background raw
            datapoints is direct or indirect.
        progress : callable | None
            Called with a description and the progress from 0 to 1.

        Raises
        ------
        err
            If a measurement datapoint can't be created.

        Returns
        -------
        None.

        '''
        def report(rdf):
            '''
            Iterates over the scans of a file and reports the progress. Most of the time is
            needed for the fits.
            '''
            for index, scan in enumerate(rdf):
                if progress is not None:
                    progress("Fitting datapoint {} of {}".format(index + 1, len(rdf)), 0.2 + 0.8 * index / len(rdf))
                yield scan
                
        self.datapoints : MeasurementDataPointContainer = MeasurementDataPointContainer()
        self.nr_not_matching_datapoints : int = 0
        if direct_mapping:
            if (self.sample_rdf is not None) and (self.background_rdf is not None):
                # zip stops at the shorter file, the remaining sample scans have no partner
                self.nr_not_matching_datapoints += max(0, len(self.sample_rdf) - len(self.background_rdf))
                for s, b in zip(report(self.sample_rdf), self.background_rdf):
                    try:
                        # tolerances: 0.25 K and 2 Oe
                        if abs(s.temperature - b.temperature) > 0.25 or abs(s.field - b.field) > 2:
                            #print(abs(s.temperature - b.temperature), abs(s.field - b.field))
                            self.nr_not_matching_datapoints += 1
                        else:
                            self.datapoints.add(s, b, self.constants)
                    except ValueError as err:
                        raise err
            elif self.sample_rdf is not None:
                for s in report(self.sample_rdf):
                    self.datapoints.add(s, None, self.constants)
            else:
                for b in report(self.background_rdf):
                    self.datapoints.add(None, b, self.constants)
        else:
            if (self.sample_rdf is not None) and (self.background_rdf is not None):
                # maximal allowed deviations in K and Oe
                max_temp_diff = 0.25
                max_field_diff = 2
                for s in report(self.sample_rdf):
                    bg = None
                    for b in self.background_rdf:
                        if abs(b.temperature - s.temperature) < max_temp_diff and abs(b.field - s.field) < max_field_diff and b.scan_direction == s.scan_direction:
                            if bg is None:
                                bg = b
                            else:
                                # compare the previous best candidate (sum_1) with the new one (sum_2) by the sum of
                                # the relative deviations; around zero field the absolute deviation is used
                                diff_1 = abs(bg.temperature - s.temperature) / s.temperature
                                diff_2 = abs(bg.field - s.field) / abs(s.field) if abs(s.field) > 1 else abs(bg.field - s.field)
                                sum_1 = diff_1 + diff_2
                                diff_1 = abs(b.temperature - s.temperature) / s.temperature
                                diff_2 = abs(b.field - s.field) / abs(s.field) if abs(s.field) > 1 else abs(b.field - s.field)
                                sum_2 = diff_1 + diff_2
                                if sum_2 < sum_1:
                                    bg = b
                    if bg is None:
                        #print(s.temperature, s.field)
                        self.nr_not_matching_datapoints += 1
                    else:
                        self.datapoints.add(s, bg, self.constants)
            else:
                for s in report(self.sample_rdf):
                    self.datapoints.add(s, None, self.constants)
                    
    def datapoint_subset(self, index_map : np.ndarray) -> list[MeasurementDataPoint]:
        '''
        According to the index_map, all measurement datapoints at the given indices in the container
        will be returned.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be returned.

        Returns
        -------
        list[MeasurementDataPoint]
            The list of measurement datapoints of the given indices.

        '''
        datapoint_subset : list[MeasurementDataPoint] = []
        for index in index_map:
            datapoint_subset.append(self.datapoints[index])
        return datapoint_subset
        
    @property        
    def temperature(self) -> np.ndarray:
        '''
        Gets the temperatures of the measurement.

        Returns
        -------
        temperatures : np.ndarray
            The temperatures of the measurement.

        '''
        temperatures : np.ndarray = np.zeros(len(self.datapoints))
        for index, dp in enumerate(self.datapoints):
            temperatures[index] : float = dp.sample_rdp.temperature
        return temperatures
    
    def temperature_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the temperatures of the subset measurement.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        temperatures : np.ndarray
            The temperatures of the subset measurement.

        '''
        temperatures : np.ndarray = np.zeros(len(index_map))
        for index, index_dp in enumerate(index_map):
            temperatures[index] : float = self.datapoints[index_dp].sample_rdp.temperature
        return temperatures
    
    @property
    def field(self) -> np.ndarray:
        '''
        Gets the fields of the measurement.

        Returns
        -------
        fields : np.ndarray
            The fields of the measurement.

        '''
        fields : np.ndarray = np.zeros(len(self.datapoints))
        for index, dp in enumerate(self.datapoints):
            fields[index] : float = dp.sample_rdp.field
        return fields
    
    def field_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the fields of the subset measurement.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        fields : np.ndarray
            The fields of the subset measurement.

        '''
        fields : np.ndarray = np.zeros(len(index_map))
        for index, index_dp in enumerate(index_map):
            fields[index] : float = self.datapoints[index_dp].sample_rdp.field
        return fields
            
    @property        
    def moment(self) -> np.ndarray:
        '''
        Gets the moments of the measurement.

        Returns
        -------
        moments : np.ndarray
            The moments of the measurement.

        '''
        moments : np.ndarray = np.zeros(len(self.datapoints))
        for index, dp in enumerate(self.datapoints):
            moments[index] : float = dp.datapoint_result["moment"]
        return moments
    
    def moment_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the moments of the subset measurement.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        moments : np.ndarray
            The moments of the subset measurement.

        '''
        moments : np.ndarray = np.zeros(len(index_map))
        for index, index_dp in enumerate(index_map):
            moments[index] : float = self.datapoints[index_dp].datapoint_result["moment"]
        return moments
    
    @property        
    def volume_susceptibility(self) -> np.ndarray:
        '''
        Gets the volume susceptibility of the measurement.

        Returns
        -------
        volume_susceptibility : np.ndarray
            The volume susceptibility of the measurement.

        '''
        volume = float(self.sample_rdf.sample_mass) / (1000 * float(self.sample_rdf.sample_density))
        return self.moment / (volume * self.field)
    
    def volume_susceptibility_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the volume susceptibility of the subset measurement.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        volume_susceptibility_subset : np.ndarray
            The volume susceptibility of the subset measurement.

        '''
        volume = float(self.sample_rdf.sample_mass) / (1000 * float(self.sample_rdf.sample_density))
        return self.moment_subset(index_map) / (volume * self.field_subset(index_map))
    
    @property        
    def mass_susceptibility(self) -> np.ndarray:
        '''
        Gets the mass susceptibility of the measurement.

        Returns
        -------
        mass_susceptibility : np.ndarray
            The mass susceptibility of the measurement.

        '''
        return 1000 * self.moment / (float(self.sample_rdf.sample_mass) * self.field)
    
    def mass_susceptibility_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the mass susceptibility of the subset measurement.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        mass_susceptibility_subset : np.ndarray
            The mass susceptibility of the subset measurement.

        '''
        return 1000 * self.moment_subset(index_map) / (float(self.sample_rdf.sample_mass) * self.field_subset(index_map))
    
    @property        
    def molar_susceptibility(self) -> np.ndarray:
        '''
        Gets the molar susceptibility of the measurement.

        Returns
        -------
        molar_susceptibility : np.ndarray
            The molar susceptibility of the measurement.

        '''
        return float(self.sample_rdf.sample_molar_mass) * self.mass_susceptibility
    
    def molar_susceptibility_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the molar susceptibility of the subset measurement.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        molar_susceptibility_subset : np.ndarray
            The molar susceptibility of the subset measurement.

        '''
        return float(self.sample_rdf.sample_molar_mass) * self.mass_susceptibility_subset(index_map)
    
    @property        
    def moment_fixed_ctr(self) -> np.ndarray:
        '''
        Gets the moments of the measurement with a fixed center.

        Returns
        -------
        moments : np.ndarray
            The moments of the measurement with a fixed center.

        '''
        moments : np.ndarray = np.zeros(len(self.datapoints))
        for index, dp in enumerate(self.datapoints):
            moments[index] : float = dp.datapoint_result["moment_fixed_ctr"]
        return moments
    
    def moment_fixed_ctr_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the moments of the subset measurement with a fixed center.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        moments : np.ndarray
            The moments of the subset measurement with a fixed center.

        '''
        moments : np.ndarray = np.zeros(len(index_map))
        for index, index_dp in enumerate(index_map):
            moments[index] : float = self.datapoints[index_dp].datapoint_result["moment_fixed_ctr"]
        return moments
    
    @property        
    def volume_susceptibility_fixed_ctr(self) -> np.ndarray:
        '''
        Gets the volume susceptibility of the measurement with a fixed center.

        Returns
        -------
        volume_susceptibility : np.ndarray
            The volume susceptibility of the measurement with a fixed center.

        '''
        volume = float(self.sample_rdf.sample_mass) / (1000 * float(self.sample_rdf.sample_density))
        return self.moment_fixed_ctr / (volume * self.field)
    
    def volume_susceptibility_fixed_ctr_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the volume susceptibility of the subset measurement with a fixed center.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        volume_susceptibility_subset : np.ndarray
            The volume susceptibility of the subset measurement with a fixed center.

        '''
        volume = float(self.sample_rdf.sample_mass) / (1000 * float(self.sample_rdf.sample_density))
        return self.moment_fixed_ctr_subset(index_map) / (volume * self.field_subset(index_map))
    
    @property        
    def mass_susceptibility_fixed_ctr(self) -> np.ndarray:
        '''
        Gets the mass susceptibility of the measurement with a fixed center.

        Returns
        -------
        mass_susceptibility : np.ndarray
            The mass susceptibility of the measurement with a fixed center.

        '''
        return 1000 * self.moment_fixed_ctr / (float(self.sample_rdf.sample_mass) * self.field)
    
    def mass_susceptibility_fixed_ctr_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the mass susceptibility of the subset measurement with a fixed center.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        mass_susceptibility_subset : np.ndarray
            The mass susceptibility of the subset measurement with a fixed center.

        '''
        return 1000 * self.moment_fixed_ctr_subset(index_map) / (float(self.sample_rdf.sample_mass) * self.field_subset(index_map))
    
    @property        
    def molar_susceptibility_fixed_ctr(self) -> np.ndarray:
        '''
        Gets the molar susceptibility of the measurement with a fixed center.

        Returns
        -------
        molar_susceptibility : np.ndarray
            The molar susceptibility of the measurement with a fixed center.

        '''
        return float(self.sample_rdf.sample_molar_mass) * self.mass_susceptibility_fixed_ctr
    
    def molar_susceptibility_fixed_ctr_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the molar susceptibility of the subset measurement with a fixed center.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        molar_susceptibility_subset : np.ndarray
            The molar susceptibility of the subset measurement with a fixed center.

        '''
        return float(self.sample_rdf.sample_molar_mass) * self.mass_susceptibility_fixed_ctr_subset(index_map)
    
    @property
    def timestamp(self) -> np.ndarray:
        '''
        Gets the timestamps of the measurement.

        Returns
        -------
        moments : np.ndarray
            The timestamps of the measurement.

        '''
        timestamps : np.ndarray = np.zeros(len(self.datapoints))
        for index, dp in enumerate(self.datapoints):
            # a datapoint is finished with the last point of its scan
            timestamps[index] : float = dp.sample_rdp.timestamp[-1]
        return timestamps
    
    def timestamp_subset(self, index_map : np.ndarray) -> np.ndarray:
        '''
        Gets the timestamps of the subset measurement.

        Parameters
        ----------
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.

        Returns
        -------
        timestamps : np.ndarray
            The timestamps of the subset measurement.

        '''
        timestamps : np.ndarray = np.zeros(len(index_map))
        for index, index_dp in enumerate(index_map):
            timestamps[index] : float = self.datapoints[index_dp].sample_rdp.timestamp[-1]
        return timestamps
    
    @property
    def nr_jump_corrected_datapoints(self) -> int:
        '''
        Gets the number of points, for which a correction of the voltage was necessary due
        to a jump in the signal.

        Returns
        -------
        nr_jump_corrected_datapoints : int
            The number of points, for which a correction was neccessary.

        '''
        i : int = 0
        for dp in self.datapoints:
            if dp.sample_rdp.jump_corrected:
                i += 1
            if dp.background_rdp is not None and dp.background_rdp.jump_corrected:
                i += 1
        return i
    
    def get_closest_datapoint(self,
                              goal_temp : float,
                              goal_moment : float,
                              return_index : bool = False) -> MeasurementDataPoint | int:
        '''
        Gets the closest datapoint to the given pair of temperature and field.

        Parameters
        ----------
        goal_temp : float
            The temperature which should be reached.
        goal_moment : float
            The moment which should be reached.
        return_index : bool, optional
            If the index is also returned. The default is False.

        Returns
        -------
        closest_datapoint : MeasurementDataPoint 
            The closest datapoint to the given tuple.
        
        or
        
        closest_datapoint : MeasurementDataPoint, index : int
            The closest datapoint to the given tuple and the corresponding index.
        

        '''
        temp = self.temperature
        temp_diff = squared_relative_distance(temp, goal_temp)
        moment = self.moment
        moment_diff = squared_relative_distance(moment, goal_moment)
        if return_index:
            return np.argmin(np.sqrt(temp_diff + moment_diff))
        else:
            return self.datapoints[np.argmin(np.sqrt(temp_diff + moment_diff))]
        
    def get_closest_datapoint_subset(self,
                                     goal_x : float,
                                     goal_moment : float,
                                     index_map : np.ndarray,
                                     temperature_dependent : bool = True,
                                     magnetisation_mode : str = "moment", 
                                     center_mode : str = "free",
                                     inverse : bool = False,
                                     return_index : bool = False) -> MeasurementDataPoint | int:
        '''
        Gets the closest datapoint in the subset to the given pair of temperature and field.

        Parameters
        ----------
        goal_x : float
            The temperature or field which should be reached.
        goal_moment : float
            The moment which should be reached.
        index_map : np.ndarray
            A list of indices, which measurement datapoints should be considered.
        temperature_dependent : bool, optional
            If the x coordinate is temperature or field. The default is True.
        magnetisation_mode : str, optional
            In what mode the magnetic moment is displayed. The default is "moment".
        center_mode : str, optional
            If the center is free or fixed. The default is "free".
        inverse : bool, optional
            If the given field is the inverse field. The default is False.
        return_index : bool, optional
            If the index is also returned. The default is False.

        Returns
        -------
        TYPE
            DESCRIPTION.

        '''
        if temperature_dependent:
            x_comp = self.temperature_subset(index_map)
        else:
            x_comp = self.field_subset(index_map)
        x_diff = squared_relative_distance(x_comp, goal_x)
        
        if magnetisation_mode == "moment":
            if center_mode == "free":
                M_comp = self.moment_subset(index_map)
            elif center_mode == "fixed":
                M_comp = self.moment_fixed_ctr_subset(index_map)
        elif magnetisation_mode == "moment mu bohr":
            if center_mode == "free":
                M_comp = self.moment_subset(index_map)
            elif center_mode == "fixed":
                M_comp = self.moment_fixed_ctr_subset(index_map)
            M_comp = 1000 * M_comp * float(self.sample_rdf.sample_molar_mass) / (float(self.sample_rdf.sample_mass) * 5585)
        elif magnetisation_mode == "mass magnetisation":
            if center_mode == "free":
                M_comp = self.moment_subset(index_map)
            elif center_mode == "fixed":
                M_comp = self.moment_fixed_ctr_subset(index_map)
            M_comp = 1000 * M_comp / float(self.sample_rdf.sample_mass)
        elif magnetisation_mode == "molar magnetisation":
            if center_mode == "free":
                M_comp = self.moment_subset(index_map)
            elif center_mode == "fixed":
                M_comp = self.moment_fixed_ctr_subset(index_map)
            M_comp = M_comp / (float(self.sample_rdf.sample_mass) / (1000 * float(self.sample_rdf.sample_molar_mass)))
        elif magnetisation_mode == "volume":
            if center_mode == "free":
                M_comp = self.volume_susceptibility_subset(index_map)
            elif center_mode == "fixed":
                M_comp = self.volume_susceptibility_fixed_ctr_subset(index_map)
        elif magnetisation_mode == "mass":
            if center_mode == "free":
                M_comp = self.mass_susceptibility_subset(index_map)
            elif center_mode == "fixed":
                M_comp = self.mass_susceptibility_fixed_ctr_subset(index_map)
        elif magnetisation_mode == "molar":
            if center_mode == "free":
                M_comp = self.molar_susceptibility_subset(index_map)
            elif center_mode == "fixed":
                M_comp = self.molar_susceptibility_fixed_ctr_subset(index_map)
        
        if inverse:
            M_comp = 1 / M_comp
            
        M_diff = squared_relative_distance(M_comp, goal_moment)
        if return_index:
            return np.argmin(np.sqrt(x_diff + M_diff))
        else:
            return self.datapoint_subset(index_map)[np.argmin(np.sqrt(x_diff + M_diff))]
    
    def get_closest_bg_datapoint(self, temp : float, field : float) -> AbstractRawDataPoint:
        '''
        Gets the closest datapoint to the given temperature and field.

        Parameters
        ----------
        temp : float
            The temperature which should be reached.
        field : float
            The field which should be reached.

        Returns
        -------
        AbstractRawDataPoint
            The closest datapoint to the given tuple.

        '''
        temp_diff = []
        field_diff = []
        for rdp in self.background_rdf:
            temp_diff.append(abs(temp - rdp.temperature))
            field_diff.append(abs(field - rdp.field))
        temp_diff = np.array(temp_diff)
        temp_diff = (temp_diff - np.min(temp_diff)) / (np.max(temp_diff) - np.min(temp_diff))
        field_diff = np.array(field_diff)
        field_diff = (field_diff - np.min(field_diff)) / (np.max(field_diff) - np.min(field_diff))
        return self.background_rdf[np.argmin(temp_diff + field_diff)]
        
    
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
        return self.datapoints[index]
    
    def __len__(self) -> int:
        '''
        Returns the amount of raw datapoints inside the container.

        Returns
        -------
        int
            The amount of raw datapoints inside the container.

        '''
        return len(self.datapoints)