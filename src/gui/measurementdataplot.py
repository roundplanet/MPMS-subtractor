# -*- coding: utf-8 -*-
"""
Plot of the magnetic moment (or a derived quantity) against temperature or field.

Created on Wed May 14 14:44:37 2025

@author: kaisjuli
"""
from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from ..data import Measurement
    
import numpy as np
    
from PyQt6.QtCore import QPointF, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QMenu
from PyQt6.QtGui import QActionGroup, QColor, QCursor, QPainter, QPen

from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar

from .datapointplotdialog import DatapointPlotDialog
from .shiftactions import ShiftActions
from .theme import curve_color, theme, update_toolbar_icons

def is_missing(value : str | float | None) -> bool:
    '''
    Checks if a sample property from the file header is unusable for a conversion.

    Parameters
    ----------
    value : str | float | None
        The property, e.g. the mass, the density or the molar mass of the sample.

    Returns
    -------
    bool
        True if the value is not given, is not a number or is not positive.

    '''
    try:
        return not float(value) > 0
    except (TypeError, ValueError):
        return True

class MarkedCanvas(FigureCanvas):
    '''
    A plot with a ring around the selected datapoint. The ring is painted on top of the
    finished plot. So it can be moved without drawing the plot again, which would be too slow
    for the arrow keys, and it is not part of saved images.
    '''

    def __init__(self, figure) -> None:
        super().__init__(figure)
        self.marked_scatter = None
        self.marked_position = 0
        self.ring_visible = True

    def set_ring_visible(self, visible : bool) -> None:
        '''
        Shows or hides the ring. The datapoint stays selected.
        '''
        if visible != self.ring_visible:
            self.ring_visible = visible
            self.update()

    def ring_position(self) -> QPointF | None:
        '''
        The center of the ring in the widget, None if the datapoint is not visible.
        '''
        scatter = self.marked_scatter
        if not self.ring_visible or scatter is None or scatter.axes is None or not scatter.get_visible():
            return None
        x, y = scatter.axes.transData.transform(scatter.get_offsets()[self.marked_position])
        if not scatter.axes.bbox.contains(x, y):
            return None
        return QPointF(x / self.device_pixel_ratio, self.height() - y / self.device_pixel_ratio)

    def paintEvent(self, event) -> None:
        '''
        Shows the plot and the ring.
        '''
        super().paintEvent(event)
        position = self.ring_position()
        if position is not None:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor(theme()["text"]), 2.5))
            painter.drawEllipse(position, 9, 9)
            painter.end()

class MeasurementDataplot(QWidget):
    '''
    Plots one or several measurements. A right click opens the menu to change the shown
    quantity, a click selects a datapoint, a double click shows its scans and a click on a
    legend entry hides the measurement.

    Attributes
    ----------
    measurements : list[Measurement]
        The plotted measurements.
    index_maps : list[np.ndarray | None]
        The indices of the plotted datapoints of each measurement, None for all.
    labels : list[str] | None
        The legend entries.
    magnetisation_mode : str
        The shown quantity: "moment", "moment mu bohr", "mass magnetisation", "molar
        magnetisation", or the susceptibilities "volume", "mass" and "molar".
    center_mode : str
        If the fits with a "free" or a "fixed" center are shown.
    color_indices : list[int] | None
        The positions of the colours of the measurements in the theme, None for one colour
        after the other.
    datapoint_clicked : pyqtSignal
        The user selected a datapoint, given by its measurement and its number.
    settings_changed : pyqtSignal
        Another quantity, axis or fit center is shown.
    shift_toggled : pyqtSignal
        The results with (True) or without (False) the shift of the background are wanted.

    '''
    datapoint_clicked = pyqtSignal(object, int)
    settings_changed = pyqtSignal()
    shift_toggled = pyqtSignal(bool)
    
    def __init__(self, measurements : list[Measurement], index_maps : list[np.ndarray | None],
                 labels : list[str] = None, color_indices : list[int] | None = None):
        '''
        Creates the plot and draws all measurements.
        '''
        super().__init__()
        
        self.dialogs = []
        self.temperature_dependent = True
        self.magnetisation_mode = "moment"
        self.center_mode = "free"
        self.inverse = False
        self.log_x = False
        self.log_y = False
        
        self.__init_widget__()
        self.__init_popup_menu__()
        
        if labels is None:
            labels = [None] * len(measurements)
        
        self.measurements = measurements
        self.index_maps = index_maps
        self.labels = labels
        self.color_indices = color_indices if color_indices is not None else list(range(len(measurements)))
        self.marked = (None, 0)
        self.clicked_candidates = []
        for measurement, index_map, label, color_index in zip(measurements, index_maps, labels, self.color_indices):
            self.plot_measurement_data(measurement, index_map, label, color_index)
        if any(labels):
            self.__init_legend__()
        
        self.figure_canvas.mpl_connect("pick_event", self.actionClick)
        self.figure_canvas.mpl_connect("button_press_event", self.actionClick2)
    
    def __init_widget__(self):
        '''
        Creates the figure and the toolbar.
        '''
        self.figure = Figure()
        self.figure_canvas = MarkedCanvas(self.figure)
        self.toolbar = NavigationToolbar(self.figure_canvas, self)
        # a click into the plot activates the arrow keys
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        
        layout = QVBoxLayout()
        layout.addWidget(self.toolbar)
        layout.addWidget(self.figure_canvas)
        self.setLayout(layout)
        
        self.ax = self.figure.add_subplot(111)
        self.ax.yaxis.set_major_formatter('{x:.2e}')
        self.ax.set_xlabel("Temperature [K]")
        self.ax.set_ylabel("Magnetisation [emu]")
        self.figure.set_layout_engine("tight")
        #self.figure_canvas.draw()
        
    def __init_legend__(self):
        '''
        Creates a legend with clickable entries.
        '''
        self.legend = self.ax.legend()
        for handler in self.legend.legend_handles:
            handler.set_picker(True)
            handler.in_legend = True
        self.map_legend_to_scatter = {}
        for handler, scatter in zip(self.legend.legend_handles, self.ax.get_legend_handles_labels()[0]):
            handler.set_alpha(1.0)
            self.map_legend_to_scatter[handler] = scatter
        
        
    def plot_measurement_data(self, measurement, index_map, label=None, color_index=0):
        '''
        Draws a measurement in the currently selected quantity.

        Parameters
        ----------
        measurement : Measurement
            The measurement to draw.
        index_map : np.ndarray | None
            The indices of the datapoints, None for all.
        label : str | None
            The legend entry.
        color_index : int
            The position of the colour in the theme.

        '''
        index_map : np.ndarray = index_map if index_map is not None else np.arange(len(measurement))
        
        if self.temperature_dependent:
            x = measurement.temperature_subset(index_map)
        else:
            x = measurement.field_subset(index_map)
            
        if self.magnetisation_mode == "moment":
            if self.center_mode == "free":
                y = measurement.moment_subset(index_map)
            elif self.center_mode == "fixed":
                y = measurement.moment_fixed_ctr_subset(index_map)
        elif self.magnetisation_mode == "moment mu bohr":
            if self.center_mode == "free":
                y = measurement.moment_subset(index_map)
            elif self.center_mode == "fixed":
                y = measurement.moment_fixed_ctr_subset(index_map)
            # 1 mu_B per formula unit corresponds to 5585 emu/mol; the mass is given in mg
            y = 1000 * y * float(measurement.sample_rdf.sample_molar_mass) / (float(measurement.sample_rdf.sample_mass) * 5585)
        elif self.magnetisation_mode == "mass magnetisation":
            if self.center_mode == "free":
                y = measurement.moment_subset(index_map)
            elif self.center_mode == "fixed":
                y = measurement.moment_fixed_ctr_subset(index_map)
            y = 1000 * y / float(measurement.sample_rdf.sample_mass)
        elif self.magnetisation_mode == "molar magnetisation":
            if self.center_mode == "free":
                y = measurement.moment_subset(index_map)
            elif self.center_mode == "fixed":
                y = measurement.moment_fixed_ctr_subset(index_map)
            y = y / (float(measurement.sample_rdf.sample_mass) / (1000 * float(measurement.sample_rdf.sample_molar_mass)))
        elif self.magnetisation_mode == "volume":
            if self.center_mode == "free":
                y = measurement.volume_susceptibility_subset(index_map)
            elif self.center_mode == "fixed":
                y = measurement.volume_susceptibility_fixed_ctr_subset(index_map)
        elif self.magnetisation_mode == "mass":
            if self.center_mode == "free":
                y = measurement.mass_susceptibility_subset(index_map)
            elif self.center_mode == "fixed":
                y = measurement.mass_susceptibility_fixed_ctr_subset(index_map)
        elif self.magnetisation_mode == "molar":
            if self.center_mode == "free":
                y = measurement.molar_susceptibility_subset(index_map)
            elif self.center_mode == "fixed":
                y = measurement.molar_susceptibility_fixed_ctr_subset(index_map)
            
        artist = self.ax.scatter(x,
                                 1/y if self.inverse else y,
                                 label = label,
                                 color = curve_color(color_index),
                                 picker = True)
        # needed to identify the datapoint after a click
        artist.measurement = measurement
        artist.in_legend = False
        artist.index_map = index_map
        self.figure_canvas.draw_idle()
    
    def set_curves(self, measurements, index_maps, labels, color_indices):
        '''
        Shows other curves in the same quantity. If a sample property is missing for it, the
        moment is shown.

        Parameters
        ----------
        measurements : list[Measurement]
            The measurements to plot.
        index_maps : list[np.ndarray | None]
            The indices of the plotted datapoints.
        labels : list[str]
            The legend entries.
        color_indices : list[int | float]
            The colours for curve_color.

        '''
        mode = self.magnetisation_mode
        self.measurements, self.index_maps = measurements, index_maps
        self.labels, self.color_indices = labels, color_indices
        self.magnetisation_mode = "moment"
        self.moment_action.setChecked(True)
        if mode != "moment":
            # checks the sample properties
            self.action_dic[mode].trigger()
        if self.magnetisation_mode == "moment":
            self.__replot__()
    
    def copy_settings(self, other):
        '''
        Shows the same quantity and axes as another plot.

        Parameters
        ----------
        other : MeasurementDataplot
            The plot with the wanted settings.

        '''
        for name in ("temperature_dependent", "center_mode", "magnetisation_mode", "inverse", "log_x", "log_y"):
            setattr(self, name, getattr(other, name))
        (self.moment_T_action if self.temperature_dependent else self.moment_H_action).setChecked(True)
        (self.free_center_action if self.center_mode == "free" else self.fixed_center_action).setChecked(True)
        self.action_dic[self.magnetisation_mode].setChecked(True)
        for action, checked in ((self.inverse_action, self.inverse), (self.log_x_action, self.log_x),
                                (self.log_y_action, self.log_y)):
            action.setChecked(checked)
        self.__replot__()
    
    def __replot__(self):
        '''
        Clears the axes and draws everything again after a setting was changed.
        '''
        self.ax.cla()
        if self.log_x:
            self.ax.set_xscale('log')
        else:
            self.ax.set_xscale('linear')
        if self.log_y:
            self.ax.set_yscale('log')
        else:
            self.ax.set_yscale('linear')
            # has to follow set_yscale, which resets the format of the numbers
            self.ax.yaxis.set_major_formatter('{x:.2e}')
            
        if self.temperature_dependent:
            self.ax.set_xlabel("Temperature [K]")
        else:
            self.ax.set_xlabel("Field [Oe]")
        if self.magnetisation_mode == "moment":
            if self.inverse:
                self.ax.set_ylabel("Inverse magnetisation [1/emu]")
            else:
                self.ax.set_ylabel("Magnetisation [emu]")
        elif self.magnetisation_mode == "moment mu bohr":
            if self.inverse:
                self.ax.set_ylabel(r"Inverse magnetisation [f.u./$\mu_B$]")
            else:
                self.ax.set_ylabel(r"Magnetisation [$\mu_B$/f.u.]")
        elif self.magnetisation_mode == "mass magnetisation":
            if self.inverse:
                self.ax.set_ylabel("Inverse magnetisation [g/emu]")
            else:
                self.ax.set_ylabel("Magnetisation [emu/g]")
        elif self.magnetisation_mode == "molar magnetisation":
            if self.inverse:
                self.ax.set_ylabel("Inverse magnetisation [mol/emu]")
            else:
                self.ax.set_ylabel("Magnetisation [emu/mol]")
        elif self.magnetisation_mode == "volume":
            if self.inverse:
                self.ax.set_ylabel("Inverse susceptibility [cm^3/emu]")
            else:
                self.ax.set_ylabel("Susceptibility [emu/cm^3]")
        elif self.magnetisation_mode == "mass":
            if self.inverse:
                self.ax.set_ylabel("Inverse mass susceptibility [g/emu]")
            else:
                self.ax.set_ylabel("Mass susceptibility [emu/g]")
        elif self.magnetisation_mode == "molar":
            if self.inverse:
                self.ax.set_ylabel("Inverse molar susceptibility [mol/emu]")
            else:
                self.ax.set_ylabel("Molar susceptibility [emu/mol]")
        
        for measurement, index_map, label, color_index in zip(self.measurements, self.index_maps, self.labels, self.color_indices):
            self.plot_measurement_data(measurement, index_map, label, color_index)
        self.mark_datapoint(*self.marked)
        
        if any(self.labels):
            self.__init_legend__()
            self.figure_canvas.draw_idle()
            
        for dialog in self.dialogs:
            for direction in ["tl", "tr", "bl", "br"]:
                # the old markers were already deleted together with the axes
                dialog.draw_datapoint_on_parent(dialog.datapoints[direction],
                                                direction,
                                                dialog.indexes[direction],
                                                False)
                dialog.__plot_datapoint__(dialog.indexes[direction],
                                          direction)
        
        self.settings_changed.emit()

    def update_theme(self):
        '''
        Draws the plot and its datapoint dialogs again in the colours of the current theme.
        '''
        # keeps the visible region if the user has zoomed in
        zoomed = not (self.ax.get_autoscalex_on() and self.ax.get_autoscaley_on())
        limits = self.ax.get_xlim(), self.ax.get_ylim()
        update_toolbar_icons(self.toolbar)
        self.figure.clear()
        self.figure.set_facecolor(theme()["plot"])
        self.ax = self.figure.add_subplot(111)
        for dialog in self.dialogs:
            dialog.update_theme()
        self.__replot__()
        if zoomed:
            self.ax.set_xlim(limits[0])
            self.ax.set_ylim(limits[1])

    def mark_datapoint(self, measurement, index):
        '''
        Draws a ring around the selected datapoint, if it is shown in this plot.

        Parameters
        ----------
        measurement : Measurement | None
            The measurement of the datapoint, None removes the ring.
        index : int
            The number of the datapoint.

        '''
        self.marked = (measurement, index)
        self.figure_canvas.marked_scatter = None
        for scatter in self.ax.collections:
            if measurement is not None and getattr(scatter, "measurement", None) is measurement:
                position = np.flatnonzero(scatter.index_map == index)
                if len(position) > 0:
                    self.figure_canvas.marked_scatter = scatter
                    self.figure_canvas.marked_position = position[0]
                    break
        self.figure_canvas.update()

    def shown_datapoints(self, measurement):
        '''
        The numbers of all datapoints of a measurement in this plot, in increasing order.

        Parameters
        ----------
        measurement : Measurement
            The measurement of the datapoints.

        Returns
        -------
        np.ndarray
            Empty if the measurement is not shown or was hidden by its legend entry.

        '''
        index_maps = [scatter.index_map for scatter in self.ax.collections
                      if getattr(scatter, "measurement", None) is measurement and scatter.get_visible()]
        return np.unique(np.concatenate(index_maps)) if len(index_maps) > 0 else np.array([], dtype=int)

    def open_datapoints(self, measurement, index):
        '''
        Opens the dialog with four datapoints, starting at the given one.

        Parameters
        ----------
        measurement : Measurement
            The measurement of the datapoint, which has to be shown in this plot.
        index : int
            The number of the datapoint.

        '''
        for scatter in self.ax.collections:
            if getattr(scatter, "measurement", None) is measurement:
                position = np.flatnonzero(scatter.index_map == index)
                if len(position) > 0:
                    dialog = DatapointPlotDialog(self, measurement, scatter.index_map, int(position[0]))
                    self.dialogs.append(dialog)
                    dialog.show()
                    return

    def actionClick(self, event):
        '''
        Hides or shows a measurement by its legend entry, selects the datapoint below the
        mouse, or opens the datapoint dialog after a double click.

        Parameters
        ----------
        event : PickEvent
            The event with the clicked element.

        '''
        if event.artist.in_legend:
            handler = event.artist
            scatter = self.map_legend_to_scatter[handler]
            vis = not scatter.get_visible()
            scatter.set_visible(vis)
            handler.set_alpha(1.0 if vis else 0.2)
            self.figure_canvas.draw_idle()
        elif event.mouseevent.button == 1:
            # several datapoints can be below the mouse, the closest one is meant
            pixels = self.ax.transData.transform(event.artist.get_offsets()[event.ind])
            distance = np.hypot(pixels[:, 0] - event.mouseevent.x, pixels[:, 1] - event.mouseevent.y)
            closest = np.argmin(distance)
            self.clicked_candidates.append((distance[closest], len(self.clicked_candidates), event.artist.measurement,
                                            int(event.artist.index_map[event.ind[closest]])))
            # overlapping measurements send one event each, so the choice has to wait for all
            if len(self.clicked_candidates) == 1:
                QTimer.singleShot(0, lambda double_click=event.mouseevent.dblclick: self.__choose_candidate__(double_click))

    def __choose_candidate__(self, double_click):
        '''
        Selects or opens the closest datapoint after a click.
        '''
        _, _, measurement, index = min(self.clicked_candidates)
        self.clicked_candidates = []
        if double_click:
            self.open_datapoints(measurement, index)
        else:
            self.datapoint_clicked.emit(measurement, index)
        
    def __init_popup_menu__(self):
        '''
        Creates the context menu. Options which exclude each other form a group.
        '''
        self.popMenu = QMenu(self)
        
        self.moment_T_action = self.popMenu.addAction("M(T)")
        self.moment_T_action.setCheckable(True)
        self.moment_T_action.setChecked(True)
        self.moment_T_action.triggered.connect(self.plot_m_T)
        self.moment_H_action = self.popMenu.addAction("M(H)")
        self.moment_H_action.setCheckable(True)
        self.moment_H_action.triggered.connect(self.plot_m_H)
        action_group = QActionGroup(self)
        action_group.addAction(self.moment_T_action)
        action_group.addAction(self.moment_H_action)
        
        self.popMenu.addSeparator()
        
        self.free_center_action = self.popMenu.addAction("free center")
        self.free_center_action.setCheckable(True)
        self.free_center_action.setChecked(True)
        self.free_center_action.triggered.connect(self.plot_free_center)
        self.fixed_center_action = self.popMenu.addAction("fixed center")
        self.fixed_center_action.setCheckable(True)
        self.fixed_center_action.triggered.connect(self.plot_fixed_center)
        action_group = QActionGroup(self)
        action_group.addAction(self.free_center_action)
        action_group.addAction(self.fixed_center_action)
        
        self.popMenu.addSeparator()
        
        self.shift_actions = ShiftActions(self.popMenu, lambda: self.measurements)
        self.shift_actions.toggled.connect(self.shift_toggled)
        
        self.popMenu.addSeparator()
        
        self.moment_action = self.popMenu.addAction("magnetisation")
        self.moment_action.setCheckable(True)
        self.moment_action.setChecked(True)
        self.moment_action.triggered.connect(self.plot_magnetic_moment)
        self.moment_mu_bohr_action = self.popMenu.addAction("magnetisation [\u03BC_B/f.u.]")
        self.moment_mu_bohr_action.setCheckable(True)
        self.moment_mu_bohr_action.triggered.connect(self.plot_moment_mu_bohr)
        #self.moment_action.setChecked(True)
        #self.moment_action.triggered.connect(self.plot_magnetic_moment)
        self.mass_magnetisation_action = self.popMenu.addAction("mass magnetisation")
        self.mass_magnetisation_action.setCheckable(True)
        self.mass_magnetisation_action.triggered.connect(self.plot_mass_magnetisation)
        self.molar_magnetisation_action = self.popMenu.addAction("molar magnetisation")
        self.molar_magnetisation_action.setCheckable(True)
        self.molar_magnetisation_action.triggered.connect(self.plot_molar_magnetisation)
        self.volume_x_action = self.popMenu.addAction("volume susceptibility")
        self.volume_x_action.triggered.connect(self.plot_volume_susceptibility)
        self.volume_x_action.setCheckable(True)
        self.mass_x_action = self.popMenu.addAction("mass susceptibility")
        self.mass_x_action.triggered.connect(self.plot_mass_susceptibility)
        self.mass_x_action.setCheckable(True)
        self.molar_x_action = self.popMenu.addAction("molar susceptibility")
        self.molar_x_action.triggered.connect(self.plot_molar_susceptibility)
        self.molar_x_action.setCheckable(True)
        self.action_dic = {"moment" : self.moment_action,
                           "moment mu bohr" : self.moment_mu_bohr_action,
                           "mass magnetisation" : self.mass_magnetisation_action,
                           "molar magnetisation" : self.molar_magnetisation_action,
                           "volume" : self.volume_x_action,
                           "mass" : self.mass_x_action,
                           "molar" : self.molar_x_action}
        action_group = QActionGroup(self)
        action_group.addAction(self.moment_action)
        action_group.addAction(self.moment_mu_bohr_action)
        action_group.addAction(self.mass_magnetisation_action)
        action_group.addAction(self.molar_magnetisation_action)
        action_group.addAction(self.volume_x_action)
        action_group.addAction(self.mass_x_action)
        action_group.addAction(self.molar_x_action)
        
        self.popMenu.addSeparator()
        
        self.inverse_action = self.popMenu.addAction("inverse")
        self.inverse_action.setCheckable(True)
        self.inverse_action.triggered.connect(self.plot_inverse)
        action_group = QActionGroup(self)
        action_group.addAction(self.inverse_action)
        
        self.log_x_action = self.popMenu.addAction("log x-axis")
        self.log_x_action.setCheckable(True)
        self.log_x_action.triggered.connect(self.plot_log_x)
        action_group = QActionGroup(self)
        action_group.addAction(self.log_x_action)
        
        self.log_y_action = self.popMenu.addAction("log y-axis")
        self.log_y_action.setCheckable(True)
        self.log_y_action.triggered.connect(self.plot_log_y)
        action_group = QActionGroup(self)
        action_group.addAction(self.log_y_action)
        
        
        
    def plot_m_T(self, event):
        '''
        Plots against the temperature.
        '''
        self.temperature_dependent = True
        self.__replot__()
        
    def plot_m_H(self, event):
        '''
        Plots against the field.
        '''
        self.temperature_dependent = False
        self.__replot__()
        
    def plot_magnetic_moment(self, event):
        '''
        Shows the magnetic moment in emu.
        '''
        self.magnetisation_mode = "moment"
        self.__replot__()
        
    def plot_moment_mu_bohr(self, event):
        '''
        Shows the moment in Bohr magnetons per formula unit, if mass and molar mass are
        known.

        '''
        for measurement in self.measurements:
            if is_missing(measurement.sample_rdf.sample_molar_mass):
                self.window()._console.append("> No molar mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
            if is_missing(measurement.sample_rdf.sample_mass):
                self.window()._console.append("> No sample mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
        self.magnetisation_mode = "moment mu bohr"
        self.__replot__()
        
    def plot_mass_magnetisation(self, event):
        '''
        Shows the moment per mass, if the mass is known.
        '''
        for measurement in self.measurements:
            if is_missing(measurement.sample_rdf.sample_mass):
                self.window()._console.append("> No sample mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
        self.magnetisation_mode = "mass magnetisation"
        self.__replot__()
        
    def plot_molar_magnetisation(self, event):
        '''
        Shows the moment per mol, if mass and molar mass are known.
        '''
        for measurement in self.measurements:
            if is_missing(measurement.sample_rdf.sample_molar_mass):
                self.window()._console.append("> No molar mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
            if is_missing(measurement.sample_rdf.sample_mass):
                self.window()._console.append("> No sample mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
        self.magnetisation_mode = "molar magnetisation"
        self.__replot__()
        
    def plot_volume_susceptibility(self, event):
        '''
        Shows the volume susceptibility M/H, if mass and density are known.
        '''
        for measurement in self.measurements:
            if is_missing(measurement.sample_rdf.sample_density):
                self.window()._console.append("> No density is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
            if is_missing(measurement.sample_rdf.sample_mass):
                self.window()._console.append("> No sample mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
        self.magnetisation_mode = "volume"
        self.__replot__()
        
    def plot_mass_susceptibility(self, event):
        '''
        Shows the mass susceptibility M/H, if the mass is known.
        '''
        for measurement in self.measurements:
            if is_missing(measurement.sample_rdf.sample_mass):
                self.window()._console.append("> No sample mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
        self.magnetisation_mode = "mass"
        self.__replot__()
        
    def plot_molar_susceptibility(self, event):
        '''
        Shows the molar susceptibility M/H, if mass and molar mass are known.
        '''
        for measurement in self.measurements:
            if is_missing(measurement.sample_rdf.sample_molar_mass):
                self.window()._console.append("> No molar mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
            if is_missing(measurement.sample_rdf.sample_mass):
                self.window()._console.append("> No sample mass is specified in measurement '{}'".format(measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
        self.magnetisation_mode = "molar"
        self.__replot__()
        
    def plot_free_center(self, event):
        '''
        Uses the fits with a free center.
        '''
        self.center_mode = "free"
        self.__replot__()
        
    def plot_fixed_center(self, event):
        '''
        Uses the fits with a fixed center.
        '''
        self.center_mode = "fixed"
        self.__replot__()
        
    def plot_inverse(self, event):
        '''
        Switches between a quantity and its inverse.
        '''
        self.inverse = not self.inverse
        self.inverse_action.setChecked(self.inverse)
        self.__replot__()
    
    def plot_log_x(self, event):
        '''
        Switches the logarithmic x-axis on or off.
        '''
        self.log_x = not self.log_x
        self.log_x_action.setChecked(self.log_x)
        if self.log_x:
            self.ax.set_xscale('log')
        else:
            self.ax.set_xscale('linear')
        self.figure_canvas.draw_idle()
        
    def plot_log_y(self, event):
        '''
        Switches the logarithmic y-axis on or off.
        '''
        self.log_y = not self.log_y
        self.log_y_action.setChecked(self.log_y)
        if self.log_y:
            self.ax.set_yscale('log')
        else:
            self.ax.set_yscale('linear')
            self.ax.yaxis.set_major_formatter('{x:.2e}')
        self.figure_canvas.draw_idle()
    
    def actionClick2(self, event):
        '''
        Opens the context menu on a right click.
        '''
        if event.button == 3:
            cursor = QCursor()
            self.popMenu.popup(cursor.pos())
            