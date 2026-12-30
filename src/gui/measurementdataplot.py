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
from PyQt6.QtWidgets import QHBoxLayout, QMenu, QVBoxLayout, QWidget
from PyQt6.QtGui import QActionGroup, QColor, QCursor, QPainter, QPen

from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.backends.backend_qtagg import NavigationToolbar2QT as NavigationToolbar

from ..data.quantity import calculate_quantity, missing_property, quantity_label
from .curveselection import CurveButton, curve_labels, distinct_colors
from .datapointplotdialog import DatapointPlotDialog
from .shiftactions import ShiftActions
from .theme import curve_color, theme, update_toolbar_icons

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
        # the derivative does not exist for each datapoint
        offset = np.ma.filled(scatter.get_offsets()[self.marked_position], np.nan)
        if not np.all(np.isfinite(offset)):
            return None
        x, y = scatter.axes.transData.transform(offset)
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
    times_temperature : bool
        If the quantity is multiplied by the temperature.
    derivative : bool
        If the derivative against the temperature or the field is shown.
    derivative_points : int
        The number of neighbouring points for the derivative.
    curve_button : CurveButton | None
        Selects the curves, if this is the plot of one complete measurement.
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
        self.times_temperature = False
        self.derivative = False
        self.derivative_points = 3
        # the susceptibility was selected by the program for the product with the temperature
        self.automatic_quantity = False
        self.values = {}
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
        self.curve_button = None
        if len(measurements) == 1 and index_maps[0] is None:
            self.own_color = self.color_indices[0]
            self.curve_button = CurveButton(measurements[0])
            self.curve_button.selection_changed.connect(self.show_selected_curves)
            self.curve_button.kind_clicked.connect(
                lambda kind: (self.moment_T_action if kind == "T" else self.moment_H_action).trigger())
            self.toolbar_layout.addWidget(self.curve_button)
        self.__replot__()
        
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
        
        update_toolbar_icons(self.toolbar)
        layout = QVBoxLayout()
        self.toolbar_layout = QHBoxLayout()
        self.toolbar_layout.addWidget(self.toolbar, 1)
        layout.addLayout(self.toolbar_layout)
        layout.addWidget(self.figure_canvas)
        self.setLayout(layout)
        
        self.ax = self.figure.add_subplot(111)
        self.figure.set_layout_engine("tight")
        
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
        
        
    def __values__(self, measurement):
        '''
        The coordinates of all datapoints of a measurement in the current quantity. They are
        kept until the plot is drawn again, because several curves can belong to a measurement.

        Returns
        -------
        tuple[np.ndarray, np.ndarray]
            The temperatures or fields and the values.

        '''
        if id(measurement) not in self.values:
            x = measurement.temperature if self.temperature_dependent else measurement.field
            y = calculate_quantity(measurement, self.magnetisation_mode, self.center_mode, self.times_temperature,
                                   self.inverse, self.__derivative_axis__(), self.derivative_points)
            self.values[id(measurement)] = x, y
        return self.values[id(measurement)]
    
    def __derivative_axis__(self):
        '''
        "T" or "H" for the derivative, None if it is not shown.
        '''
        return ("T" if self.temperature_dependent else "H") if self.derivative else None
    
    def position(self, measurement, index):
        '''
        The coordinates of a datapoint in the current quantity.

        Parameters
        ----------
        measurement : Measurement
            The measurement of the datapoint.
        index : int
            The number of the datapoint.

        Returns
        -------
        tuple[float, float]
            The coordinates, nan if the derivative is not defined.

        '''
        x, y = self.__values__(measurement)
        return x[index], y[index]
    
    def shows_measurement(self, measurement):
        '''
        If this is the plot of the complete measurement, also if only some curves are ticked.
        '''
        return self.curve_button is not None and self.curve_button.measurement is measurement
    
    def show_selected_curves(self):
        '''
        Shows the ticked curves of the measurement, or all datapoints without a tick.
        '''
        entries = self.curve_button.selected_entries()
        number = max(1, len(entries))
        self.measurements = [self.curve_button.measurement] * number
        self.index_maps = [entry.curve.indices for entry in entries] or [None]
        self.labels = curve_labels(entries) or [None]
        self.color_indices = distinct_colors(number) if number > 1 else [self.own_color]
        self.__replot__()
    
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
        
        x, y = self.__values__(measurement)
        artist = self.ax.scatter(x[index_map],
                                 y[index_map],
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
        automatic = self.automatic_quantity
        self.magnetisation_mode = "moment"
        self.moment_action.setChecked(True)
        if mode != "moment":
            # checks the sample properties
            self.action_dic[mode].trigger()
            self.automatic_quantity = automatic and self.magnetisation_mode == mode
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
        for name in ("temperature_dependent", "center_mode", "magnetisation_mode", "inverse", "log_x", "log_y",
                     "times_temperature", "derivative", "derivative_points", "automatic_quantity"):
            setattr(self, name, getattr(other, name))
        (self.moment_T_action if self.temperature_dependent else self.moment_H_action).setChecked(True)
        (self.free_center_action if self.center_mode == "free" else self.fixed_center_action).setChecked(True)
        self.action_dic[self.magnetisation_mode].setChecked(True)
        for action, checked in ((self.inverse_action, self.inverse), (self.log_x_action, self.log_x),
                                (self.log_y_action, self.log_y), (self.times_T_action, self.times_temperature),
                                (self.derivative_action, self.derivative),
                                (self.points_actions[self.derivative_points], True)):
            action.setChecked(checked)
        self.__replot__()
    
    def __replot__(self):
        '''
        Clears the axes and draws everything again after a setting was changed.
        '''
        self.values = {}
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
        self.ax.set_ylabel(quantity_label(self.magnetisation_mode, self.times_temperature, self.inverse,
                                          self.__derivative_axis__()))
        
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
        if self.curve_button is not None:
            self.curve_button.update_theme()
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
        self.moment_action.triggered.connect(lambda: self.set_quantity("moment"))
        self.moment_mu_bohr_action = self.popMenu.addAction("magnetisation [\u03BC_B/f.u.]")
        self.moment_mu_bohr_action.setCheckable(True)
        self.moment_mu_bohr_action.triggered.connect(lambda: self.set_quantity("moment mu bohr"))
        self.mass_magnetisation_action = self.popMenu.addAction("mass magnetisation")
        self.mass_magnetisation_action.setCheckable(True)
        self.mass_magnetisation_action.triggered.connect(lambda: self.set_quantity("mass magnetisation"))
        self.molar_magnetisation_action = self.popMenu.addAction("molar magnetisation")
        self.molar_magnetisation_action.setCheckable(True)
        self.molar_magnetisation_action.triggered.connect(lambda: self.set_quantity("molar magnetisation"))
        self.volume_x_action = self.popMenu.addAction("volume susceptibility")
        self.volume_x_action.triggered.connect(lambda: self.set_quantity("volume"))
        self.volume_x_action.setCheckable(True)
        self.mass_x_action = self.popMenu.addAction("mass susceptibility")
        self.mass_x_action.triggered.connect(lambda: self.set_quantity("mass"))
        self.mass_x_action.setCheckable(True)
        self.molar_x_action = self.popMenu.addAction("molar susceptibility")
        self.molar_x_action.triggered.connect(lambda: self.set_quantity("molar"))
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
        
        self.times_T_action = self.popMenu.addAction("multiply by T (\u03C7T or MT)")
        self.times_T_action.setCheckable(True)
        self.times_T_action.triggered.connect(self.plot_times_temperature)
        self.derivative_action = self.popMenu.addAction("derivative (d/dT or d/dH)")
        self.derivative_action.setCheckable(True)
        self.derivative_action.triggered.connect(self.plot_derivative)
        self.points_menu = self.popMenu.addMenu("smooth the derivative")
        self.points_actions = {}
        action_group = QActionGroup(self)
        for points in (3, 5, 9, 15):
            action = self.points_menu.addAction("off" if points == 3 else "over {} points".format(points))
            action.setCheckable(True)
            action.setChecked(points == self.derivative_points)
            action.triggered.connect(lambda checked, points=points: self.set_derivative_points(points))
            action_group.addAction(action)
            self.points_actions[points] = action
        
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
        self.__axis_changed__()
        
    def plot_m_H(self, event):
        '''
        Plots against the field.
        '''
        self.temperature_dependent = False
        self.__axis_changed__()
        
    def __axis_changed__(self):
        '''
        Shows the curves which belong to the new axis.
        '''
        if self.curve_button is not None:
            self.curve_button.set_kind("T" if self.temperature_dependent else "H")
            self.show_selected_curves()
        else:
            self.__replot__()
        self.__check_derivative__()
        
    def __report__(self, text):
        '''
        Writes a message to the log.
        '''
        self.window()._console.append("> " + text)
        
    def set_quantity(self, quantity):
        '''
        Shows another quantity, if the needed properties of all samples are known.

        Parameters
        ----------
        quantity : str
            A name in QUANTITIES, e.g. "moment" or "molar".

        '''
        for measurement in self.measurements:
            missing = missing_property(measurement, quantity)
            if missing is not None:
                self.__report__("No {} is specified in measurement '{}'".format(missing, measurement.name))
                self.action_dic[self.magnetisation_mode].setChecked(True)
                return
        self.automatic_quantity = False
        self.magnetisation_mode = quantity
        self.__replot__()
        
    def plot_times_temperature(self, checked):
        '''
        Multiplies the quantity by the temperature. Instead of the moment, the susceptibility is
        used if the needed properties of all samples are known.

        Parameters
        ----------
        checked : bool
            False to show the quantity itself again.

        '''
        self.times_temperature = checked
        if checked and self.magnetisation_mode == "moment":
            known = [quantity for quantity in ("molar", "mass", "volume")
                     if all(missing_property(measurement, quantity) is None for measurement in self.measurements)]
            if len(known) > 0:
                self.magnetisation_mode = known[0]
                self.automatic_quantity = True
            else:
                self.__report__("Without the sample mass, the moment instead of the susceptibility is multiplied by T")
        elif not checked and self.automatic_quantity:
            self.magnetisation_mode = "moment"
            self.automatic_quantity = False
        self.action_dic[self.magnetisation_mode].setChecked(True)
        self.__replot__()
        
    def plot_derivative(self, checked):
        '''
        Shows the derivative of the quantity against the temperature or the field.

        Parameters
        ----------
        checked : bool
            False to show the quantity itself again.

        '''
        self.derivative = checked
        self.__replot__()
        self.__check_derivative__()
        
    def __check_derivative__(self):
        '''
        Explains an empty plot if there are no curves for the derivative.
        '''
        if self.derivative and len(self.measurements) > 0 and \
                not any(np.isfinite(self.__values__(measurement)[1]).any() for measurement in self.measurements):
            self.__report__("No M({}) curve was recognised for the derivative".format(self.__derivative_axis__()))
        
    def set_derivative_points(self, points):
        '''
        Changes the number of neighbouring points for the derivative.
        '''
        self.derivative_points = points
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
            