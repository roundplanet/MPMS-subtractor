# -*- coding: utf-8 -*-
"""
Window inside of the main window which contains a plot.

Created on Tue May 20 08:31:41 2025

@author: kaisjuli
"""
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication, QMdiSubWindow

from .measurementdataplot import MeasurementDataplot
from .theme import theme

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
    
    def __init__(self, measurements, collapsibles, index_maps, labels=None, color_indices=None):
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
        color_indices : list[int | float] | None
            The colours of the curves, by default the ones of the measurements.

        '''
        super().__init__()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if color_indices is None:
            # every measurement keeps its colour, unless one is shown several times
            colors = [collapsible.color_index for collapsible in collapsibles]
            color_indices = colors if len(set(colors)) == len(colors) else None
        self.measurement_dataplot = MeasurementDataplot(measurements, index_maps, labels, color_indices)
        if len(measurements) == 1 and index_maps[0] is None:
            self.setWindowTitle(measurements[0].sample_rdf.filename.split("/")[-1])
        else:
            self.setWindowTitle("Comparison")
        self.setWidget(self.measurement_dataplot)
        self.collapsibles = collapsibles
        self.update_theme()
        
    def update_theme(self):
        '''
        Sets the colours of the title bar and the frame, which are only visible if the plots
        are side by side. The active window is coloured by the ProgramStyle.
        '''
        palette = QApplication.palette()
        self.measurement_dataplot.setPalette(palette)
        self.measurement_dataplot.setAutoFillBackground(True)
        palette.setColor(QPalette.ColorRole.Window, QColor(theme()["title"]))
        self.setPalette(palette)
        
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