# -*- coding: utf-8 -*-
"""
Window inside of the main window which contains a plot.

Created on Tue May 20 08:31:41 2025

@author: kaisjuli
"""
from PyQt5.QtWidgets import QMdiSubWindow

from .measurementdataplot import MeasurementDataplot

class MyQMdiSubWindow(QMdiSubWindow):
    '''
    A plot window, which is registered in the file list entries of its measurements.

    Attributes
    ----------
    measurement_dataplot : MeasurementDataplot
        The plot inside of the window.
    collapsibles : list[FileCollapsibleWidget]
        The file list entries of the plotted measurements.

    '''
    
    def __init__(self, measurements, collapsibles, index_maps, labels=None):
        '''
        Creates the plot.

        Parameters
        ----------
        measurements : list[Measurement]
            The measurements to plot.
        collapsibles : list[FileCollapsibleWidget]
            The file list entries of the measurements.
        index_maps : list[np.ndarray | None]
            The indices of the plotted datapoints.
        labels : list[str] | None
            The legend entries.

        '''
        super().__init__()
        self.measurement_dataplot = MeasurementDataplot(measurements, index_maps, labels)
        if len(measurements) == 1:
            self.setWindowTitle(measurements[0].sample_rdf.filename.split("/")[-1])
        self.setWidget(self.measurement_dataplot)
        self.collapsibles = collapsibles
        
    def closeEvent(self, event):
        '''
        Removes the window from the file list entries and closes its datapoint dialogs.
        '''
        for collapsible in self.collapsibles:
            if self in collapsible.plot_windows:
                collapsible.plot_windows.remove(self)
        for dialog in reversed(self.measurement_dataplot.dialogs):
            dialog.close()
        super().closeEvent(event)