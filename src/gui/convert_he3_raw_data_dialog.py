# -*- coding: utf-8 -*-
"""
Dialog to insert the He3 temperatures into a raw datafile.

Created on Fri Oct 31 13:39:13 2025

@author: kaisjuli
"""

import os
import numpy as np

from PyQt6 import uic
from PyQt6.QtWidgets import QDialog, QFileDialog, QDialogButtonBox

def count_header_lines(filename : str) -> int:
    '''
    Counts the lines up to and including the column titles, which follow after [Data].

    Parameters
    ----------
    filename : str
        The filename of the Quantum Design datafile.

    Returns
    -------
    int
        The number of lines to skip to reach the first data row.

    '''
    with open(filename, 'r') as file:
        for index, line in enumerate(file):
            if line.strip() == "[Data]":
                return index + 2
    raise ValueError("No [Data] section found in {}".format(filename))

class ConvertHe3RawDataDialog(QDialog):
    '''
    In He3 measurements the raw file (.rw.dat) does not contain the temperature of the He3
    insert. The dialog takes it from the .dat file and writes a corrected raw file.

    Attributes
    ----------
    sample_filename : str | None
        The .dat file with the He3 temperatures.
    sample_raw_filename : str | None
        The raw file to be corrected.
    save_filename : str | None
        The new raw file.

    '''
    
    def __init__(self) -> None:
        '''
        Loads the layout. OK is only enabled after all three files are chosen.
        '''
        super().__init__()
        uic.loadUi(os.path.dirname(os.path.abspath(__file__)) + "/ui_files/convert_he3_raw_data_dialog.ui", self)
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        
        self.sample_filename : None | str = None
        self.sample_raw_filename : None | str = None
        self.save_filename : None | str = None
        self.sample_pb.clicked.connect(self.browse_sample_filename)
        self.sample_raw_pb.clicked.connect(self.browse_sample_raw_filename)
        self.save_filename_pb.clicked.connect(self.browse_save_filename)
        
    def browse_sample_filename(self, event):
        '''
        Asks for the .dat file. Cancelling keeps the previous choice.
        '''
        filename : str = QFileDialog.getOpenFileName(self, "Open sample file", 'C:', "*.dat")[0]
        if filename == "":
            return
        self.sample_filename : str = filename
        self.sample_le.setText(self.sample_filename.split("/")[-1])
        if self.sample_raw_filename is not None and self.save_filename is not None:
            self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
        
    def browse_sample_raw_filename(self, event):
        '''
        Asks for the raw file. Cancelling keeps the previous choice.
        '''
        filename : str = QFileDialog.getOpenFileName(self, "Open sample raw file", 'C:', "*.rw.dat")[0]
        if filename == "":
            return
        self.sample_raw_filename : str = filename
        self.sample_raw_le.setText(self.sample_raw_filename.split("/")[-1])
        if self.sample_filename is not None and self.save_filename is not None:
            self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
            
    def browse_save_filename(self, event):
        '''
        Asks for the new filename. Cancelling keeps the previous choice.
        '''
        filename : str = QFileDialog.getSaveFileName(self, "Save converted file", 'C:', "*.rw.dat")[0]
        if filename == "":
            return
        self.save_filename : str = filename
        self.save_filename_le.setText(self.save_filename.split("/")[-1])
        if self.sample_filename is not None and self.sample_raw_filename is not None:
            self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
            
    def convert(self):
        '''
        Replaces the low, high and average temperature of every scan by the He3 temperature
        measured closest in time and saves the new raw file.

        '''
        # column 1 is the time and column 72 the He3 temperature
        data = np.loadtxt(self.sample_filename, skiprows=count_header_lines(self.sample_filename), delimiter=",", usecols=(1,72))
        
        lines = []
        
        with open(self.sample_raw_filename, 'r') as file:
            info_line = None
            header_over = False
            for line in file:
                if header_over:
                    if "," in line:
                        timestamp = float(line.split(",")[1])
                    # the information line has no time, so it is completed with the first data line after it
                    if info_line is not None:
                        cache_1 = info_line.split(";")
                        temp = data[np.argmin(np.abs(data[:, 0] - timestamp)), 1]
                        # elements 1 to 3 are "low temp", "high temp" and "avg. temp"
                        for i in [1, 2, 3]:
                            cache_2 = cache_1[i].split(" ")
                            cache_2[-2] = str(temp)
                            cache_1[i] = " ".join(cache_2)
                        info_line = ";".join(cache_1)
                        lines.append(info_line)
                        info_line = None
                    if "low temp" in line:
                        info_line = "" + line  
                    if "," in line:
                        lines.append(line)
                else:
                    if "Comment,Time" in line:
                        header_over = True
                    lines.append(line)

        with open(self.save_filename, 'w') as file:
            file.writelines(lines)