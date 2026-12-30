# -*- coding: utf-8 -*-
"""
Entry of a measurement in the file list, including the export.

Created on Mon May 19 13:07:16 2025

@author: kaisjuli
"""

import os
import numpy as np

from PyQt6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QMenu, QHBoxLayout, QVBoxLayout, QGridLayout,
                             QMessageBox, QFileDialog, QInputDialog)
from PyQt6 import QtCore

from ..calculation import gradiometer_function, gradiometer_function_fixed_center, subtract_background
from .loadingdialog import LoadingCancelled, LoadingDialog
from .theme import ElidedLabel, curve_color, text_label

class FileCollapsibleWidget(QFrame):
    '''
    Entry of the measurements panel. The entry of the current measurement shows the buttons
    for the measurement and can be expanded to show the sample information.

    Attributes
    ----------
    measurement : Measurement
        The measurement belonging to the entry.
    color_index : int
        The position of the colour of the measurement in the theme.
    plot_windows : list[MyQMdiSubWindow]
        All open plot windows which show the measurement.
    clicked : pyqtSignal
        The user selected the entry.
    changed : pyqtSignal
        The background or a sample property was changed.

    '''
    clicked = QtCore.pyqtSignal()
    changed = QtCore.pyqtSignal()
    
    def __init__(self, measurement, color_index=0) -> None:
        '''
        Creates a collapsed entry.

        Parameters
        ----------
        measurement : Measurement
            The measurement belonging to the entry.
        color_index : int
            The position of the colour of the measurement in the theme.

        '''
        super().__init__()
        self.setObjectName("card")
        self.setCursor(QtCore.Qt.CursorShape.PointingHandCursor)
        self.measurement = measurement
        self.color_index = color_index
        self.plot_windows = []
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)
        title = QHBoxLayout()
        self.color_lb = QLabel("\u25cf")
        title.addWidget(self.color_lb)
        self.name_lb = ElidedLabel(measurement.name)
        font = self.name_lb.font()
        font.setBold(True)
        self.name_lb.setFont(font)
        title.addWidget(self.name_lb, 1)
        layout.addLayout(title)
        self.range_lb = text_label("", "muted")
        self.range_lb.setWordWrap(True)
        layout.addWidget(self.range_lb)
        self.corrections_lb = text_label("", "muted")
        self.corrections_lb.setWordWrap(True)
        layout.addWidget(self.corrections_lb)
        self.background_lb = ElidedLabel("", "muted")
        layout.addWidget(self.background_lb)
        
        self.button_widget = QWidget()
        buttons = QGridLayout(self.button_widget)
        buttons.setContentsMargins(0, 6, 0, 0)
        # the button has its own row, so that its text always fits
        self.change_bg_pb = QPushButton()
        self.change_bg_pb.clicked.connect(self.__change_bg__)
        buttons.addWidget(self.change_bg_pb, 0, 0, 1, 2)
        self.more_pb = QPushButton("More")
        menu = QMenu(self)
        menu.addAction("Set density").triggered.connect(self.__set_density__)
        menu.addAction("Set molar mass").triggered.connect(self.__set_molar_mass__)
        menu.addSeparator()
        self.information_action = menu.addAction("Show all information")
        self.information_action.setCheckable(True)
        self.information_action.toggled.connect(self.__hide_show_context__)
        menu.addSeparator()
        menu.addAction("Remove").triggered.connect(self.__remove_from_list__)
        self.more_pb.setMenu(menu)
        self.export_pb = QPushButton("Export")
        self.export_pb.setObjectName("primary")
        self.export_pb.clicked.connect(self.__export_measurement__)
        buttons.addWidget(self.more_pb, 1, 0)
        buttons.addWidget(self.export_pb, 1, 1)
        layout.addWidget(self.button_widget)
        
        self.context_widget = QWidget()
        context_layout = QGridLayout(self.context_widget)
        context_layout.setContentsMargins(0, 6, 0, 0)
        context_layout.setVerticalSpacing(3)
        context_layout.setColumnStretch(1, 1)
        self.context_widget.hide()
        layout.addWidget(self.context_widget)
        
        self.__fill_context_widget__()
        self.set_selected(False)
        self.update_theme()
        
    def update_theme(self):
        '''
        Shows the dot in the colour of the measurement in the current theme.
        '''
        self.color_lb.setStyleSheet("color:" + curve_color(self.color_index))
        
    def set_selected(self, selected):
        '''
        Highlights the entry of the current measurement and shows its buttons.

        Parameters
        ----------
        selected : bool
            If the measurement of the entry is the current one.

        '''
        self.button_widget.setVisible(selected)
        self.context_widget.setVisible(selected and self.information_action.isChecked())
        self.setProperty("selected", selected)
        # needed to apply the style sheet to the changed property
        self.style().unpolish(self)
        self.style().polish(self)
        
    def mousePressEvent(self, event):
        '''
        Selects the entry.
        '''
        if event.button() == QtCore.Qt.MouseButton.LeftButton:
            self.clicked.emit()
        
    def insert_one_row(self, label_str, content_str):
        '''
        Adds a line to the sample information.

        Parameters
        ----------
        label_str : str
            The name of the property.
        content_str : str
            The value of the property.

        '''
        row_count = self.context_widget.layout().rowCount()
        label = text_label(label_str, "muted")
        label.setWordWrap(True)
        self.context_widget.layout().addWidget(label, row_count, 0)
        label = QLabel(content_str)
        label.setWordWrap(True)
        self.context_widget.layout().addWidget(label, row_count, 1)    
            
    def __fill_context_widget__(self):
        '''
        Fills in all information about the measurement.
        '''
        def value_range(values, unit):
            '''
            Writes the smallest and largest value, or only one if they are the same.
            '''
            low, high = round(float(np.min(values))), round(float(np.max(values)))
            return "{} {}".format(low, unit) if low == high else "{} to {} {}".format(low, high, unit)
        
        parts = ["{} points".format(len(self.measurement))]
        if len(self.measurement) > 0:
            parts += [value_range(self.measurement.temperature, "K"), value_range(self.measurement.field, "Oe")]
        self.range_lb.setText("   ".join(parts))
        self.corrections_lb.setText("{} jump corrections   {} unmatched".format(self.measurement.nr_jump_corrected_datapoints,
                                                                               self.measurement.nr_not_matching_datapoints))
        background = self.measurement.background_rdf
        shift = self.measurement.background_shift
        shift_text = "" if shift == 0 else " ({:+.2f} mm)".format(shift)
        if self.measurement.has_shift and self.measurement.active_shift != shift:
            shift_text = " (no shift)"
        # the shift comes first, because the end of a long file name is cut off
        self.background_lb.set_full_text("Background{}: {}".format(shift_text,
                                                                    "none" if background is None else background.filename.split("/")[-1]))
        self.change_bg_pb.setText("Add background file" if background is None else "Change background file")
        self.insert_one_row("title", self.measurement.sample_rdf.title)
        self.insert_one_row("number of datapoints", str(len(self.measurement.sample_rdf)))
        self.insert_one_row("jump corrections", str(self.measurement.nr_jump_corrected_datapoints))
        self.insert_one_row("nonmatching datapoints", str(self.measurement.nr_not_matching_datapoints))
        self.insert_one_row("background selected", str(True if self.measurement.background_rdf is not None else False))
        self.insert_one_row("background shift", "{:.2f} mm".format(self.measurement.active_shift))
        self.insert_one_row("material", str(self.measurement.sample_rdf.sample_material))
        self.insert_one_row("comment", str(self.measurement.sample_rdf.sample_comment))
        self.insert_one_row("mass", str(self.measurement.sample_rdf.sample_mass) + " mg")
        self.insert_one_row("density", str(self.measurement.sample_rdf.sample_density) + " g/cm^3")
        self.insert_one_row("molar mass", str(self.measurement.sample_rdf.sample_molar_mass) + " g/mol")
        self.insert_one_row("sample holder", str(self.measurement.sample_rdf.sample_holder))
        self.insert_one_row("sample holder detail", str(self.measurement.sample_rdf.sample_holder_detail))
        self.insert_one_row("offset", str(self.measurement.sample_rdf.sample_offset) + " mm")
    
    def __refill_context_widget__(self):
        '''
        Replaces the shown information after the measurement was changed.
        '''
        while self.context_widget.layout().count() > 0:
            self.context_widget.layout().takeAt(0).widget().deleteLater()
        self.__fill_context_widget__()
        self.changed.emit()
            
    def __hide_show_context__(self, visible):
        '''
        Shows or hides the sample information.
        '''
        self.context_widget.setVisible(visible)
            
    def __remove_from_list__(self, event):
        '''
        Removes the measurement and closes its plots after a confirmation.
        '''
        msg = QMessageBox(self.window())
        msg.setWindowTitle("Remove " + self.measurement.sample_rdf.filename.split("/")[-1])
        msg.setText("Are you sure you want to remove the file from the file list and close all related windows?")
        msg.setStandardButtons(QMessageBox.StandardButton.Ok | QMessageBox.StandardButton.Cancel)
        if msg.exec() == QMessageBox.StandardButton.Ok.value:
            for plot_window in list(self.plot_windows):
                plot_window.close()
            self.window().delete_measurement(self.measurement)
            
    def __change_bg__(self, event):
        '''
        Asks for a new background file, repeats the subtraction and updates all plots.
        '''
        new_bg_filename : str = QFileDialog.getOpenFileName(self, "Select new background file", 'C:', "*.rw.dat *.dc.raw")[0]
        if new_bg_filename == "":
            return
        self.__recalculate__(self.measurement.change_background, new_bg_filename)
        
    def set_background_shift(self, shift):
        '''
        Moves the background and shows the corrected results.

        Parameters
        ----------
        shift : float
            The shift in mm.

        '''
        self.__recalculate__(self.measurement.set_background_shift, shift)
        
    def show_background_shift(self, applied):
        '''
        Shows the results with or without the shift of the background.

        Parameters
        ----------
        applied : bool
            False for the original results.

        '''
        self.__recalculate__(self.measurement.show_background_shift, applied)
        
    def __recalculate__(self, function, *values):
        '''
        Changes the datapoints of the measurement and updates everything which shows them.
        Nothing is changed after a cancellation or an error.

        Parameters
        ----------
        function : callable
            The method of the measurement, called with the values and the progress.
        values : str | float | bool
            E.g. the new background file or the shift.

        Returns
        -------
        bool
            False after a cancellation.

        '''
        # other scans may have a result afterwards, so the indices of the datapoints change
        old_scans = self.__scan_numbers__()
        try:
            with LoadingDialog([self.measurement.sample_rdf.filename], self.window()) as progress:
                function(*values, progress)
        except LoadingCancelled:
            return False
        self.__update_plots__(old_scans)
        self.__refill_context_widget__()
        return True
        
    def recalculate(self):
        '''
        Repeats the calculation with the current settings.

        Returns
        -------
        bool
            False after a cancellation.

        '''
        return self.__recalculate__(self.measurement.reload)
        
    def __scan_numbers__(self):
        '''
        The position of the sample scan in its file for each datapoint.
        '''
        numbers = {id(scan) : number for number, scan in enumerate(self.measurement.sample_rdf)}
        return [numbers[id(mdp.sample_rdp)] for mdp in self.measurement]
        
    def __write_parameters__(self, file):
        '''
        Writes the settings of the calculation which are not the default to the header of an exported file.
        '''
        for name, value in self.measurement.changed_parameters().items():
            file.write("INFO,{},SETTING_{}\n".format(value, name.upper()))
        
    def __update_plots__(self, old_scans):
        '''
        Draws all plots of the measurement again after its datapoints were calculated again.

        Parameters
        ----------
        old_scans : list[int]
            The result of __scan_numbers__ before the change.

        '''
        new_indices = {number : index for index, number in enumerate(self.__scan_numbers__())}
        for plot_window in self.plot_windows:
            dataplot = plot_window.measurement_dataplot
            for dialog in list(dataplot.dialogs):
                dialog.close()
            if dataplot.shows_measurement(self.measurement):
                dataplot.curve_button.update_curves()
                dataplot.show_selected_curves()
                continue
            for i, (measurement, index_map) in enumerate(zip(dataplot.measurements, dataplot.index_maps)):
                if measurement is self.measurement and index_map is not None:
                    # plots of a subset keep their datapoints, identified by their sample scans
                    scans = [old_scans[index] for index in index_map]
                    dataplot.index_maps[i] = np.array([new_indices[scan] for scan in scans if scan in new_indices], dtype=int)
            dataplot.__replot__()
            
    def __set_density__(self, event):
        '''
        Asks for the density of the sample. The value is also written to the header of the
        loaded raw datafile.

        '''
        answ = QInputDialog.getDouble(self, "New density", "Enter new sample density [g/cm^3]", 0, 0, 1000, 3)
        if answ[1]:
            self.measurement.sample_rdf.set_sample_density(answ[0])
            self.__refill_context_widget__()
            
    def __set_molar_mass__(self, event):
        '''
        Asks for the molar mass of the sample. The value is also written to the header of
        the loaded raw datafile.

        '''
        answ = QInputDialog.getDouble(self, "New molar mass", "Enter new molar mass [g/mol]", 0, 0, 1000, 3)
        if answ[1]:
            self.measurement.sample_rdf.set_sample_molar_mass(answ[0])
            self.__refill_context_widget__()
            
    def __confirm_export_targets__(self, targets):
        '''
        Protects existing files from being overwritten by the export.

        Parameters
        ----------
        targets : list[str]
            The files which will be written.

        Returns
        ----------
        bool
            False if the export has to be cancelled. Loaded raw data is never
            overwritten.

        '''
        rdfs = [self.measurement.sample_rdf, self.measurement.background_rdf]
        loaded = [os.path.normcase(os.path.abspath(rdf.filename)) for rdf in rdfs if rdf is not None]
        for target in targets:
            if os.path.normcase(os.path.abspath(target)) in loaded:
                QMessageBox.critical(self, "Export not possible",
                                     "The export would overwrite the loaded raw data file\n{}\nPlease choose another name.".format(target))
                return False
        existing = [target for target in targets if os.path.exists(target)]
        if len(existing) > 0:
            answer = QMessageBox.question(self, "Overwrite files",
                                          "The following files already exist and will be overwritten:\n{}\nContinue?".format("\n".join(existing)),
                                          QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No, QMessageBox.StandardButton.No)
            return answer == QMessageBox.StandardButton.Yes
        return True
            
    def __export_measurement__(self, event):
        '''
        Exports the results. The .dat file contains the moments, the .rw.dat file all scans
        and fits. Both are always written, independent of the chosen extension.

        '''
        export_filename : str = QFileDialog.getSaveFileName(self, "Export measurement", 'C:', "*.rw.dat *.dat")[0]
        if export_filename == "":
            return
        for suffix in [".rw.dat", ".dat"]:
            if export_filename.endswith(suffix):
                export_filename = export_filename[:-len(suffix)]
                break
        if not self.__confirm_export_targets__([export_filename + ".dat", export_filename + ".rw.dat"]):
            return
        
        with open(export_filename + ".dat", "w") as file:
            file.write("[Header]\n")
            file.write("TITLE,{}\n".format(self.measurement.sample_rdf.title))
            file.write("INFO,{},APPNAME\n".format(str(self.measurement.sample_rdf.appname)))
            file.write("INFO,{},SAMPLE_MATERIAL\n".format(str(self.measurement.sample_rdf.sample_material)))
            file.write("INFO,{},SAMPLE_COMMENT\n".format(str(self.measurement.sample_rdf.sample_comment)))
            file.write("INFO,{},SAMPLE_MASS\n".format(str(self.measurement.sample_rdf.sample_mass)))
            file.write("INFO,{},SAMPLE_VOLUME\n".format(str(self.measurement.sample_rdf.sample_volume)))
            file.write("INFO,{},SAMPLE_DENSITY\n".format(str(self.measurement.sample_rdf.sample_density)))
            file.write("INFO,{},SAMPLE_MOLECULAR_WEIGHT\n".format(str(self.measurement.sample_rdf.sample_molecular_weight)))
            file.write("INFO,{},SAMPLE_SIZE\n".format(str(self.measurement.sample_rdf.sample_size)))
            file.write("INFO,{},SAMPLE_SHAPE\n".format(str(self.measurement.sample_rdf.sample_shape)))
            file.write("INFO,{},SAMPLE_HOLDER\n".format(str(self.measurement.sample_rdf.sample_holder)))
            file.write("INFO,{},SAMPLE_HOLDER_DETAIL\n".format(str(self.measurement.sample_rdf.sample_holder_detail)))
            file.write("INFO,{},SAMPLE_OFFSET\n".format(str(self.measurement.sample_rdf.sample_offset)))
            file.write("INFO,{},BACKGROUND_SHIFT\n".format(self.measurement.active_shift))
            self.__write_parameters__(file)
            file.write("[Data]\n")
            file.write("Time Stamp (sec),Temperature (K),Magnetic Field (Oe)," \
                       "DC Moment Fixed Ctr (emu),DC Moment Err Fixed Ctr (emu),DC Moment Fixed Ctr avg (emu),DC Moment Err Fixed Ctr avg (emu)," \
                       "DC Moment Free Ctr (emu), DC Moment Err Free Ctr (emu),DC Moment Free Ctr avg (emu), DC Moment Err Free Ctr avg (emu)\n")
            # two successive scans at exactly the same temperature and field (up and down) are
            # additionally averaged; the average is written in the line of the first scan
            for mdp1, mdp2 in zip(self.measurement, self.measurement[1:] + [None]):
                if mdp2 is not None and mdp1.sample_rdp.temperature == mdp2.sample_rdp.temperature and mdp1.sample_rdp.field == mdp2.sample_rdp.field:
                    file.write(",".join([str(np.mean(mdp1.sample_rdp.timestamp)),
                                         str(mdp1.sample_rdp.temperature),
                                         str(mdp1.sample_rdp.field),
                                         str(mdp1.datapoint_result["moment_fixed_ctr"]),
                                         str(mdp1.datapoint_result["moment_fixed_ctr_err"]),
                                         str(np.mean([mdp1.datapoint_result["moment_fixed_ctr"], mdp2.datapoint_result["moment_fixed_ctr"]])),
                                         str(0.5*np.sqrt(mdp1.datapoint_result["moment_fixed_ctr_err"]**2 + mdp2.datapoint_result["moment_fixed_ctr_err"]**2)),
                                         str(mdp1.datapoint_result["moment"]),
                                         str(mdp1.datapoint_result["moment_err"]),
                                         str(np.mean([mdp1.datapoint_result["moment"], mdp2.datapoint_result["moment"]])),
                                         str(0.5*np.sqrt(mdp1.datapoint_result["moment_err"]**2 + mdp2.datapoint_result["moment_err"]**2))]) + "\n")
                else:
                    file.write(",".join([str(np.mean(mdp1.sample_rdp.timestamp)),
                                         str(mdp1.sample_rdp.temperature),
                                         str(mdp1.sample_rdp.field),
                                         str(mdp1.datapoint_result["moment_fixed_ctr"]),
                                         str(mdp1.datapoint_result["moment_fixed_ctr_err"]),
                                         str(""),
                                         str(""),
                                         str(mdp1.datapoint_result["moment"]),
                                         str(mdp1.datapoint_result["moment_err"]),
                                         str(""),
                                         str("")]) + "\n")
                
        with open(export_filename + ".rw.dat", "w") as file:
            file.write("[Header]\n")
            file.write("TITLE,{}\n".format(self.measurement.sample_rdf.title))
            file.write("INFO,{},APPNAME\n".format(str(self.measurement.sample_rdf.appname)))
            file.write("INFO,{},SAMPLE_MATERIAL\n".format(str(self.measurement.sample_rdf.sample_material)))
            file.write("INFO,{},SAMPLE_COMMENT\n".format(str(self.measurement.sample_rdf.sample_comment)))
            file.write("INFO,{},SAMPLE_MASS\n".format(str(self.measurement.sample_rdf.sample_mass)))
            file.write("INFO,{},SAMPLE_VOLUME\n".format(str(self.measurement.sample_rdf.sample_volume)))
            file.write("INFO,{},SAMPLE_DENSITY\n".format(str(self.measurement.sample_rdf.sample_density)))
            file.write("INFO,{},SAMPLE_MOLECULAR_WEIGHT\n".format(str(self.measurement.sample_rdf.sample_molecular_weight)))
            file.write("INFO,{},SAMPLE_SIZE\n".format(str(self.measurement.sample_rdf.sample_size)))
            file.write("INFO,{},SAMPLE_SHAPE\n".format(str(self.measurement.sample_rdf.sample_shape)))
            file.write("INFO,{},SAMPLE_HOLDER\n".format(str(self.measurement.sample_rdf.sample_holder)))
            file.write("INFO,{},SAMPLE_HOLDER_DETAIL\n".format(str(self.measurement.sample_rdf.sample_holder_detail)))
            file.write("INFO,{},SAMPLE_OFFSET\n".format(str(self.measurement.sample_rdf.sample_offset)))
            file.write("INFO,{},BACKGROUND_SHIFT\n".format(self.measurement.active_shift))
            self.__write_parameters__(file)
            file.write("[Data]\n")
            file.write("Comment," \
                       "Sample Time Stamp (sec),Sample Raw Position (mm),Sample Raw Voltage (V),Sample Processed Voltage (V),Sample Fixed C Fitted (V),Sample Free C Fitted (V)," \
                       "Background Time Stamp (sec),Background Raw Position (mm),Background Raw Voltage (V),Background Processed Voltage (V),Background Fixed C Fitted (V),Background Free C Fitted (V)," \
                       "Subtracted Raw Position (mm),Subtracted Raw Voltage (V),Subtracted Fixed C Fitted (V),Subtracted Free C Fitted (V)\n")
            bg = True if self.measurement.background_rdf is not None else False
            for mdp in self.measurement:
                file.write(";".join(["",
                                     "low temp sample = {} K".format(mdp.sample_rdp.low_temp),
                                     "low temp background = {} K".format(mdp.background_rdp.low_temp if bg else ''),
                                     "high temp sample = {} K".format(mdp.sample_rdp.high_temp),
                                     "high temp background = {} K".format(mdp.background_rdp.high_temp if bg else ''),
                                     "avg. temp sample = {} K".format(mdp.sample_rdp.avg_temp),
                                     "avg. temp background = {} K".format(mdp.background_rdp.avg_temp if bg else ''),
                                     "low field sample = {} Oe".format(mdp.sample_rdp.low_field),
                                     "low field background = {} Oe".format(mdp.background_rdp.low_field if bg else ''),
                                     "high field sample = {} Oe".format(mdp.sample_rdp.high_field),
                                     "high field background = {} Oe".format(mdp.background_rdp.high_field if bg else ''),
                                     "drift sample = {} V/s".format(mdp.sample_rdp.drift),
                                     "drift background = {} V/s".format(mdp.background_rdp.drift if bg else ''),
                                     "slope sample = {} V/mm".format(mdp.sample_rdp.slope),
                                     "slope background = {} V/mm".format(mdp.background_rdp.slope if bg else ''),
                                     "squid range sample = {}".format(mdp.sample_rdp.squid_range),
                                     "squid range background = {}".format(mdp.background_rdp.squid_range if bg else ''),
                                     "given center sample = {} mm".format(mdp.sample_rdp.given_center),
                                     "given center background = {} mm".format(mdp.background_rdp.given_center if bg else ''),
                                     "calculated center sample = {} mm".format(mdp.sample_result["fit_coeff"][-1]),
                                     "calculated center background = {} mm".format(mdp.background_result["fit_coeff"][-1] if bg else ''),
                                     "calculated center subtracted = {} mm".format(mdp.datapoint_result["fit_coeff"][-1] if bg else ''),
                                     "amp fixed sample = {} V".format(mdp.sample_result["fit_fixed_ctr_coeff"][0]),
                                     "amp fixed background = {} V".format(mdp.background_result["fit_fixed_ctr_coeff"][0] if bg else ''),
                                     "amp fixed subtracted = {} V".format(mdp.datapoint_result["fit_fixed_ctr_coeff"][0] if bg else ''),
                                     "amp free sample = {} V".format(mdp.sample_result["fit_coeff"][0]),
                                     "amp free background = {} V".format(mdp.background_result["fit_coeff"][0] if bg else ''),
                                     "amp free subtracted = {} V".format(mdp.datapoint_result["fit_coeff"][0] if bg else '')]) + "\n")
                sample_fixed_c_fitted = gradiometer_function_fixed_center(
                    mdp.sample_result["fixed_ctr"],
                    self.measurement.constants["COIL_RADIUS"],
                    self.measurement.constants["COIL_DISTANCE"])(
                        mdp.sample_rdp.raw_position,                                                      
                        *mdp.sample_result["fit_fixed_ctr_coeff"]
                    )
                sample_free_c_fitted = gradiometer_function(
                    self.measurement.constants["COIL_RADIUS"],
                    self.measurement.constants["COIL_DISTANCE"])(
                        mdp.sample_rdp.raw_position,
                        *mdp.sample_result["fit_coeff"]
                    )
                for index in range(len(mdp.sample_rdp.timestamp)):
                    file.write(",".join([str(''),
                                         str(mdp.sample_rdp.timestamp[index]),
                                         str(mdp.sample_rdp.raw_position[index]),
                                         str(mdp.sample_rdp.raw_voltage[index]),
                                         str(mdp.sample_rdp.processed_voltage[index]),
                                         str(sample_fixed_c_fitted[index]),
                                         str(sample_free_c_fitted[index])]) + ','*10 + '\n')
                if bg:
                    background_fixed_c_fitted = gradiometer_function_fixed_center(
                        mdp.background_result["fixed_ctr"],
                        self.measurement.constants["COIL_RADIUS"],
                        self.measurement.constants["COIL_DISTANCE"])(
                            mdp.background_rdp.raw_position,                                                      
                            *mdp.background_result["fit_fixed_ctr_coeff"]
                        )
                    background_free_c_fitted = gradiometer_function(
                        self.measurement.constants["COIL_RADIUS"],
                        self.measurement.constants["COIL_DISTANCE"])(
                            mdp.background_rdp.raw_position,
                            *mdp.background_result["fit_coeff"]
                        )
                    for index in range(len(mdp.background_rdp.timestamp)):
                        file.write(","*7 + ",".join([str(mdp.background_rdp.timestamp[index]),
                                                     str(mdp.background_rdp.raw_position[index]),
                                                     str(mdp.background_rdp.raw_voltage[index]),
                                                     str(mdp.background_rdp.processed_voltage[index]),
                                                     str(background_fixed_c_fitted[index]),
                                                     str(background_free_c_fitted[index])]) + ','*4 + "\n")
                    
                    pos_wo_bg, voltage_wo_bg = subtract_background(mdp.sample_rdp, mdp.background_rdp)
                    subtracted_fixed_c_fitted = gradiometer_function_fixed_center(
                        mdp.datapoint_result["fixed_ctr"],
                        self.measurement.constants["COIL_RADIUS"],
                        self.measurement.constants["COIL_DISTANCE"])(
                            pos_wo_bg,                                                      
                            *mdp.datapoint_result["fit_fixed_ctr_coeff"]
                        )   
                    subtracted_free_c_fitted = gradiometer_function(
                        self.measurement.constants["COIL_RADIUS"],
                        self.measurement.constants["COIL_DISTANCE"])(
                            pos_wo_bg,
                            *mdp.datapoint_result["fit_coeff"]
                        )
                    for index in range(len(pos_wo_bg)):
                        file.write(","*13 + ",".join([str(pos_wo_bg[index]),
                                                      str(voltage_wo_bg[index]),
                                                      str(subtracted_fixed_c_fitted[index]),
                                                      str(subtracted_free_c_fitted[index])]) + "\n")