# -*- coding: utf-8 -*-
"""
Reader for the raw datafiles (.rw.dat) of the MPMS3.

Created on Mon May 12 12:14:16 2025

@author: kaisjuli
"""
import os

from .mpms3rawdatapoint import MPMS3RawDataPoint
from .rawdatapointcontainer import RawDataPointContainer

class MPMS3RawDataFile():
    """
    A class to represent a raw datafile.
    
    Parameters
    ----------
    filename : str
        The filename of the raw datafile.
        
    Attributes
    ----------
    datapoints : RawDataPointContainer
        The container which stores all raw datapoints from the file.
    filename : str
        The filename of the raw datafile.
        
    appname : str
        The appname in the datafile.
    coil_serial_number : str
        The serial_number of the used coils.
    moment_units : str
        The used units for the moment.
    sample_material : str
        The material of the sample.
    sample_mass : str
        The mass of the sample.
    sample_volume : str
        The volume of the sample.
    sample_molecular_weight : str
        The molecular weight of the sample.
    sample_size : str
        The size of the sample.
    sample_shape : str
        The shape of the sample.
    sample_holder : str
        The used sample holder.
    sample_holder_detail : str
        Details to the used sample holder.
    sample_offset : str
        The offset in the scan to the sample.
    sample_density : str
        The density of the sample.
    sample_molar_mass : str
        The molar mass of the sample.
    """
    
    def __init__(self, filename : str, progress=None) -> None:
        '''
        Reads the header and all scans of the file.

        Parameters
        ----------
        filename : str
            The filename of the raw datafile, with "/" as separator.
        progress : callable | None
            Called with a description and the progress from 0 to 1.

        '''
        self.datapoints : RawDataPointContainer = RawDataPointContainer()
        self.filename : str = filename
        
        size : int = max(1, os.path.getsize(filename))
        position : int = 0
        with open(filename) as file:
            info_buffer : list[str] = []
            data_flag : bool = False
            data_info_buffer : str = ""
            data_buffer : list[list[str]] = []
            for index, line in enumerate(file):
                position += len(line)
                if not data_flag:
                    if line[:5] == "TITLE":
                        self.title : str = line[6:-1]
                    if line[:4] == "INFO":
                        info_buffer.append(line)
                    if line == "[Data]\n":
                        data_flag : bool = True
                else:
                    # every scan starts with a line of secondary information, followed by its data; the
                    # previous scan is complete as soon as the next information line appears
                    if line[0] == ";":
                        if progress is not None:
                            progress("Reading scan {}".format(len(self.datapoints) + 1), min(1, position / size))
                        if data_info_buffer != "":
                            self.datapoints.add(data_info_buffer, data_buffer, "MPMS3")
                            data_buffer : list[list[str]] = []
                        data_info_buffer : str = line
                    elif line[0] == ",":
                        # only lines with exactly comment, time, position, raw voltage and processed voltage
                        # are used; the lines with the fits of MultiVu have more columns and are ignored
                        if line.count(",") == 4:
                            res : list[str] = line[:-1].split(",")[1:]
                            if res[1] != '':
                                data_buffer.append(res)
            # the last scan is not followed by another information line
            self.datapoints.add(data_info_buffer, data_buffer, "MPMS3")
            self.__convert_info_buffer__(info_buffer)
            
    def __convert_info_buffer__(self, info_buffer : list[str]) -> None:
        '''
        Extracts all information from the info buffer.

        Parameters
        ----------
        info_buffer : list[str]
            Contains all information from the header of the raw datafile.

        Returns
        -------
        None.

        '''
        def get_info_element(info_list : list[str], key : str) -> str | None:
            '''
            Gets the information about the specific key.

            Parameters
            ----------
            info_list : list[str]
                A list of encoded secundary information about the datapoint.
            key : str
                The key to be search after.

            Returns
            -------
            float
                The specific information from the key.

            '''
            for sub in info_list:
                # INFO,<value>,<key>; the value itself can contain commas
                parts : list[str] = sub.strip().split(",")
                if parts[-1] == key:
                    return ",".join(parts[1:-1])
            return None
        
        self.appname : str = get_info_element(info_buffer, "APPNAME")
        self.coil_serial_number : str = get_info_element(info_buffer, "COIL_SERIAL_NUMBER")
        self.moment_units : str = get_info_element(info_buffer, "MOMENT_UNITS")
        self.sample_material : str = get_info_element(info_buffer, "SAMPLE_MATERIAL")
        self.sample_comment : str = get_info_element(info_buffer, "SAMPLE_COMMENT")
        self.sample_mass : str = get_info_element(info_buffer, "SAMPLE_MASS")
        self.sample_volume : str = get_info_element(info_buffer, "SAMPLE_VOLUME")
        self.sample_molecular_weight : str = get_info_element(info_buffer, "SAMPLE_MOLECULAR_WEIGHT")
        self.sample_size : str = get_info_element(info_buffer, "SAMPLE_SIZE")
        self.sample_shape : str = get_info_element(info_buffer, "SAMPLE_SHAPE")
        self.sample_holder : str = get_info_element(info_buffer, "SAMPLE_HOLDER")
        self.sample_holder_detail : str = get_info_element(info_buffer, "SAMPLE_HOLDER_DETAIL")
        self.sample_offset : str = get_info_element(info_buffer, "SAMPLE_OFFSET")
        self.sample_density : float | None = get_info_element(info_buffer, "SAMPLE_DENSITY")
        self.sample_molar_mass : float | None = get_info_element(info_buffer, "SAMPLE_MOLAR_MASS")
        
        # optional entry in the header, which is added to all positions of the file (in mm)
        pos_shift_cache : float | None = get_info_element(info_buffer, "POS_SHIFT")
        self.file_pos_shift : float = float(pos_shift_cache) if pos_shift_cache is not None else 0.0
        self.set_pos_shift(self.file_pos_shift)
        
    def set_pos_shift(self, new_pos_shift : float) -> None:
        '''
        Moves all scans. The raw datafile is not changed, because a background file is often
        used for several measurements with different shifts.

        Parameters
        ----------
        new_pos_shift : float
            The value which is added to all measured positions in mm.

        Returns
        -------
        None.

        '''
        self.pos_shift : float = new_pos_shift
        for d in self.datapoints:
            d.pos_shift = new_pos_shift
        
    def print_sample_info(self) -> None:
        '''
        Prints all information about the sample, meant for debugging.
        '''
        s : str = "Sample infos:\n"
        s += "material = {}\n".format(self.sample_material)
        s += "comment = {}\n".format(self.sample_comment)
        s += "mass = {}\n".format(self.sample_mass)
        s += "volume = {}\n".format(self.sample_volume)
        s += "molecular weight = {}\n".format(self.sample_molecular_weight)
        s += "size = {}\n".format(self.sample_size)
        s += "shape = {}\n".format(self.sample_shape)
        s += "holder = {}\n".format(self.sample_holder)
        s += "holder detail = {}\n".format(self.sample_holder_detail)
        s += "offset = {}\n".format(self.sample_offset)
        s += "density = {}\n".format(self.sample_density)
        s += "molar mass = {}\n".format(self.sample_molar_mass)
        print(s)
            
    def modify_line_in_file(self, search_text : str, replace_text : str) -> None:
        '''
        Modifies the line in a raw datafile which contains the search_text by the
        replace_text.

        Parameters
        ----------
        search_text : str
            The text to search for.
        replace_text : str
            The text to replace the searched text.

        Returns
        -------
        None.

        '''
        with open(self.filename, 'r') as file:
            lines : list[str] = file.readlines()
    
        modified = False
        for i, line in enumerate(lines):
            if line.startswith("INFO") and search_text in line:
                lines[i] : str = replace_text
                modified : bool = True
                break
            if "[Data]" in line:
                break
    
        # the key does not exist yet, so it is inserted after the mass
        if not modified:
            for i, line in enumerate(lines):
                if "SAMPLE_MASS" in line:
                    lines[i] : str = line + replace_text
                    break
        with open(self.filename, 'w') as file:
            file.writelines(lines)
        
    def set_sample_density(self, new_sample_density : float) -> None:
        '''
        Sets the new sample density in the raw datafile.

        Parameters
        ----------
        new_sample_density : float
            The new sample density.

        Returns
        -------
        None.

        '''
        self.sample_density : float = new_sample_density
        self.modify_line_in_file("SAMPLE_DENSITY", "INFO,{:.3f},SAMPLE_DENSITY\n".format(new_sample_density))
    
    def set_sample_molar_mass(self, new_sample_molar_mass : float) -> None:
        '''
        Sets the new sample molar mass in the raw datafile.

        Parameters
        ----------
        new_sample_molar_mass : float
            The new sample molar mass.

        Returns
        -------
        None.

        '''
        self.sample_molar_mass : float = new_sample_molar_mass
        self.modify_line_in_file("SAMPLE_MOLAR_MASS", "INFO,{:.3f},SAMPLE_MOLAR_MASS\n".format(new_sample_molar_mass))
        
    def __getitem__(self, index : int) -> MPMS3RawDataPoint:
        '''
        Gets the datapoint from the container at the desired position.

        Parameters
        ----------
        index : int
            The desired position in the container.

        Returns
        -------
        MPMS3RawDataPoint
            The raw datapoint at the specified position.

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