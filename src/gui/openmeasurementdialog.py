# -*- coding: utf-8 -*-
"""
Dialog to select the files of new measurements.

Created on Thu May 15 15:57:22 2025

@author: kaisjuli
"""
import os

from PyQt6 import uic
from PyQt6.QtWidgets import QDialog, QFileDialog, QDialogButtonBox, QMessageBox

class OpenMeasurementDialog(QDialog):
    '''
    Selects one or several sample files, an optional background, the constants and the
    device.

    Attributes
    ----------
    sample_filenames : list[str] | None
        The chosen sample files.
    background_filename : str | None
        The chosen background file.
    constants_filename : str
        The constants file, by default the one of the selected device.
    custom_constants : bool
        If the user has chosen the constants file.

    '''
    
    def __init__(self, starting_dir : str = 'C:') -> None:
        '''
        Loads the layout. OK is only enabled after a sample is chosen.

        Parameters
        ----------
        starting_dir : str
            The folder in which the file dialogs start.

        '''
        super().__init__()
        uic.loadUi(os.path.dirname(os.path.abspath(__file__)) + "/ui_files/open_measurement_dialog.ui", self)
        self.buttonBox.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(False)
        self.direct_mapping_cb.setEnabled(False)
        self.custom_constants : bool = False
        self.set_default_constants(self.device_cb.currentText())
        self.device_cb.currentTextChanged.connect(self.set_default_constants)
        
        self.sample_filenames : None | list[str] = None
        self.background_filename : None | str = None
        self.sample_pb.clicked.connect(self.browse_sample_filename)
        self.background_pb.clicked.connect(self.browse_background_filename)
        self.constants_pb.clicked.connect(self.browse_constants_filename)
        self.starting_dir : str = starting_dir
        
    def set_default_constants(self, device : str) -> None:
        '''
        Selects the constants of the device, unless the user has chosen an own file.

        Parameters
        ----------
        device : str
            The device, "MPMS3" or "MPMS".

        '''
        if self.custom_constants:
            return
        self.constants_filename = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/constants/{}_constants.txt".format(device)
        self.constants_le.setText(self.constants_filename.split("/")[-1])
        
    def browse_sample_filename(self, event):
        '''
        Asks for the sample files. Cancelling keeps the previous choice.
        '''
        sample_filenames : list[str] = QFileDialog.getOpenFileNames(self, "Open sample file", self.starting_dir, "*.rw.dat *.dc.raw")[0]
        if len(sample_filenames) == 0:
            return
        self.sample_filenames : list[str] = sample_filenames
        self.starting_dir : str = os.path.dirname(sample_filenames[0])
        self.sample_le.setText(", ".join([f.split("/")[-1] for f in self.sample_filenames]))
        self.background_le.setEnabled(True)
        self.background_pb.setEnabled(True)
        self.buttonBox.button(QDialogButtonBox.StandardButton.Ok).setEnabled(True)
        
    def browse_background_filename(self, event):
        '''
        Asks for the background file. Cancelling keeps the previous choice.
        '''
        background_filename : str = QFileDialog.getOpenFileName(self, "Open background file", self.starting_dir, "*.rw.dat *.dc.raw")[0]
        if background_filename == "":
            return
        self.background_filename : str = background_filename
        self.background_le.setText(self.background_filename.split("/")[-1])
        self.direct_mapping_cb.setEnabled(True)
        
    def browse_constants_filename(self, event):
        '''
        Asks for a constants file and checks that it is complete.
        '''
        constants_filename : str = QFileDialog.getOpenFileName(self, "Open constants file", os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/constants/", "*.txt")[0]
        if constants_filename == "":
            return
        else:
            expected_constants = ["COIL_RADIUS", "COIL_DISTANCE", "SYSTEM_CALIBRATION", "DC_CALIBRATION_FACTOR"]
            constants = {}
            try:
                with open(constants_filename) as f:
                    for line in f:
                        if line.strip():
                            name, value = line.strip().split(",", 1)
                            constants[name] = float(value)
                            
            except ValueError:
                msg = QMessageBox()
                msg.setIcon(QMessageBox.Icon.Critical)
                msg.setWindowTitle("Error")
                msg.setText("The selected constants file structure is not valid!")
                msg.exec()
                return
                        
            for key in expected_constants:
                if key not in constants:
                    msg = QMessageBox()
                    msg.setIcon(QMessageBox.Icon.Critical)
                    msg.setWindowTitle("Error")
                    msg.setText("The selected constants file is not valid. {} is missing!".format(key))
                    msg.exec()
                    return
                    
        self.custom_constants : bool = True
        self.constants_filename = constants_filename
        self.constants_le.setText(self.constants_filename.split("/")[-1])
        