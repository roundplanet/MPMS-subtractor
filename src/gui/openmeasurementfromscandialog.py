# -*- coding: utf-8 -*-
"""
Dialog to recover missing datapoints from a .scans.rw.dat file.

Created on Thu May 15 15:57:22 2025

@author: kaisjuli
"""
import os
import numpy as np

from PyQt6 import uic
from PyQt6.QtWidgets import QDialog, QFileDialog, QDialogButtonBox

from .convert_he3_raw_data_dialog import count_header_lines

class ConvertMeasurementFromScanDialog(QDialog):
    '''
    The .scans.rw.dat file also contains the scans for which MultiVu did not write a
    datapoint, but no temperature, field and SQUID range. The dialog takes them from the log
    file of MultiVu and writes a complete raw file.

    Attributes
    ----------
    sample_filename : str | None
        The .scans.rw.dat file.
    logfile_filename : str | None
        The log file which covers the time of the measurement.
    save_filename : str | None
        The new raw file.

    '''
    
    def __init__(self) -> None:
        '''
        Loads the layout. OK is only enabled after all three files are chosen.
        '''
        super().__init__()
        uic.loadUi(os.path.dirname(os.path.abspath(__file__)) + "/ui_files/open_measurement_from_scan_dialog.ui", self)
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        
        self.sample_filename : None | str = None
        self.logfile_filename : None | str = None
        self.save_filename : None | str = None
        self.sample_pb.clicked.connect(self.browse_sample_filename)
        self.logfile_pb.clicked.connect(self.browse_logfile_filename)
        self.save_filename_pb.clicked.connect(self.browse_save_filename)
        
    def browse_sample_filename(self, event):
        '''
        Asks for the scan file. Cancelling keeps the previous choice.
        '''
        filename : str = QFileDialog.getOpenFileName(self, "Open sample file", 'C:', "*scans.rw.dat")[0]
        if filename == "":
            return
        self.sample_filename : str = filename
        self.sample_le.setText(self.sample_filename.split("/")[-1])
        if self.logfile_filename is not None and self.save_filename is not None:
            self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
        
    def browse_logfile_filename(self, event):
        '''
        Asks for the log file. Cancelling keeps the previous choice.
        '''
        filename : str = QFileDialog.getOpenFileName(self, "Open logfile", 'C:', "*.dat")[0]
        if filename == "":
            return
        self.logfile_filename : str = filename
        self.logfile_le.setText(self.logfile_filename.split("/")[-1])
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
        if self.sample_filename is not None and self.logfile_filename is not None:
            self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
            
    def convert(self):
        '''
        Adds an information line to every scan and saves the new raw file. Drift, slope and
        amplitudes are unknown and set to zero, the center is taken from the dialog.

        '''
        scan_data = np.loadtxt(self.sample_filename, skiprows=count_header_lines(self.sample_filename), delimiter=",", usecols=(1,2,3))
        # time, temperature, field and SQUID range
        logdata = np.loadtxt(self.logfile_filename, skiprows=count_header_lines(self.logfile_filename), usecols=(1,2,3,24), delimiter=",")
        indizes = []
        
        for i in range(scan_data.shape[0] - 1):
            # all points of a scan have the same timestamp
            if scan_data[i, 0] != scan_data[i+1, 0]:
                indizes.append(i+1)
                
        data_chunks = np.split(scan_data, indizes)

        lines = []
        with open(self.sample_filename, 'r') as file:
            for line in file:
                lines.append(line)
                if "Comment," in line:
                    break

        for data_chunk in data_chunks:
            timestamp = data_chunk[0, 0]
            # log entry closest in time
            _, temp, field, range_ = logdata[np.argmin(np.abs(logdata[:, 0] - timestamp)), :]
            s = ";low temp = {} K;high temp = {} K;avg. temp = {} K;low field = {} Oe;high field = {} Oe;drift = 0 V/s;slope = 0 V/mm;squid range = {};given center = {} mm;calculated center = {} mm;amp fixed = 0 V;amp free = 0 V\n"
            lines.append(s.format(temp,
                                  temp,
                                  temp,
                                  field,
                                  field,
                                  range_,
                                  self.center_dsb.value(),
                                  self.center_dsb.value()))
            for d in data_chunk:
                lines.append(",{},{},{},0\n".format(*d))
                
        with open(self.save_filename, 'w') as file:
            file.writelines(lines)