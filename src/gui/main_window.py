# -*- coding: utf-8 -*-
"""
Main window of the program.

Created on Tue May 13 09:21:06 2025

@author: kaisjuli
"""
from PyQt6.QtCore import QDateTime, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QDockWidget, QFrame, QHBoxLayout, QMainWindow, QMdiArea, QMenu, QMessageBox, QScrollArea, QSizePolicy,
                             QTabWidget, QTextEdit, QToolBar, QToolButton, QVBoxLayout, QWidget)

import numpy as np

from .openmeasurementdialog import OpenMeasurementDialog
from .openmeasurementfromscandialog import ConvertMeasurementFromScanDialog
from .convert_he3_raw_data_dialog import ConvertHe3RawDataDialog
from .filecollapsiblewidget import FileCollapsibleWidget
from .loadingdialog import LoadingCancelled, LoadingDialog
from .myqmdisubwindow import MyQMdiSubWindow
from .comparedialog import CompareDialog
from .datapointtable import DatapointTable
from .scanspanel import ScansPanel
from .settings import get_setting, load_parameters, set_setting
from .settingsdialog import SettingsDialog
from .theme import apply_theme, glyph, panel_icon, text_label, theme
from ..data import MeasurementContainer

# side, description and shortcut of the panels which can be hidden
PANELS : dict[str, tuple[str, str, str]] = {
    "measurements": ("left", "measurements", "Ctrl+1"),
    "table": ("bottom", "table of datapoints", "Ctrl+2"),
    "scans": ("right", "scans of the datapoint", "Ctrl+3"),
}

class MainWindow(QMainWindow):
    '''
    The main window with the toolbar and the plots as tabs. The measurements (left), the scans
    of the selected datapoint (right) and the table of datapoints (bottom) are panels, which
    can be hidden.

    Attributes
    ----------
    measurements : MeasurementContainer
        All opened measurements.
    current_measurement : Measurement | None
        The measurement shown in the table and in the scans.
    selected_datapoints : dict[int, int]
        The number of the selected datapoint of each measurement, by the id of the measurement.
    panels : dict[str, QDockWidget]
        The panels with the names of PANELS.
    starting_dir : str
        The folder in which the next open dialog starts.

    '''
    
    def __init__(self) -> None:
        '''
        Applies the stored settings and creates the toolbar, the plot area and the panels.
        '''
        super().__init__()
        self.setWindowTitle("MPMS Subtractor")
        self.resize(1400, 860)
        apply_theme(QApplication.instance(), get_setting("appearance/theme"))
        load_parameters()
        
        self.starting_dir : str = "C:"
        self.measurements : MeasurementContainer = MeasurementContainer()
        self.current_measurement = None
        self.selected_datapoints = {}
        self.table_measurement = None
        
        self.mdiArea = QMdiArea()
        self.mdiArea.setViewMode(QMdiArea.ViewMode.TabbedView)
        self.mdiArea.setDocumentMode(True)
        self.mdiArea.setTabsClosable(True)
        self.mdiArea.setTabsMovable(True)
        self.mdiArea.setFrameShape(QFrame.Shape.NoFrame)
        self.setCentralWidget(self.mdiArea)
        
        self.__create_panels__()
        self.__create_toolbar__()
        self.__update_icons__()
        self.__create_arrow_keys__()
        self.mdiArea.subWindowActivated.connect(self.__plot_activated__)
        self.statusBar().showMessage("Open a measurement to start")
        
        self.showMaximized()
        
    # ---- layout ----
        
    def __create_panels__(self):
        '''
        Creates the three panels with the stored sizes.
        '''
        # setting up console
        self._console = QTextEdit()
        self._console.setReadOnly(True)
        date = QDateTime.currentDateTime()
        self._console.append("<b>Starting log console, {0}</b><br />".format(date.toString()))
        self._console.textChanged.connect(self.__show_last_message__)
        
        file_list_layout = QVBoxLayout()
        file_list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        file_list_layout.setSpacing(9)
        self._file_list = QWidget()
        self._file_list.setLayout(file_list_layout)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(self._file_list)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        # narrower entries would cut off their buttons
        scroll_area.setMinimumWidth(260)
        
        self.scans_panel = ScansPanel()
        self.scans_panel.step_clicked.connect(self.step_datapoint)
        self.scans_panel.compare_clicked.connect(self.open_datapoints)
        self.scans_panel.shift_changed.connect(self.set_background_shift)
        self.scans_panel.shift_toggled.connect(
            lambda applied: self.show_background_shift([self.current_measurement], applied))
        
        self.datapoint_table = DatapointTable()
        self.datapoint_table.datapoint_clicked.connect(lambda index: self.select_datapoint(self.current_measurement, index))
        self.table_tabs = QTabWidget()
        self.table_tabs.setDocumentMode(True)
        self.table_tabs.addTab(self.datapoint_table, "Datapoints")
        self.table_tabs.addTab(self._console, "Log")
        
        self.panels = {}
        self.panel_titles = {}
        self.panel_sizes = {name: get_setting("panels/{}_size".format(name)) for name in PANELS}
        for name, title, widget, area in (("measurements", "Measurements", scroll_area, Qt.DockWidgetArea.LeftDockWidgetArea),
                                          ("scans", "Datapoint", self.scans_panel, Qt.DockWidgetArea.RightDockWidgetArea),
                                          ("table", "", self.table_tabs, Qt.DockWidgetArea.BottomDockWidgetArea)):
            title_bar = QWidget()
            # the tabs of the table are already a title
            if title != "":
                self.panel_titles[name] = text_label(title, "panel_title")
                title_layout = QHBoxLayout(title_bar)
                title_layout.setContentsMargins(10, 9, 8, 9)
                title_layout.addWidget(self.panel_titles[name])
            if name == "scans":
                title_bar.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
                title_bar.setFocusProxy(self.scans_panel)
            panel = QDockWidget(self)
            panel.setTitleBarWidget(title_bar)
            panel.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
            panel.setWidget(widget)
            self.addDockWidget(area, panel)
            self.panels[name] = panel
        self.setCorner(Qt.Corner.BottomLeftCorner, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, Qt.DockWidgetArea.RightDockWidgetArea)
        for name, panel in self.panels.items():
            panel.setVisible(get_setting("panels/{}_visible".format(name)))
        
    def __create_toolbar__(self):
        '''
        Creates the toolbar. The buttons to hide the panels are at the side of their panel.
        '''
        self.toolbar = QToolBar("Functions")
        self.toolbar.setObjectName("main")
        self.toolbar.setMovable(False)
        self.toolbar.setIconSize(QSize(22, 22))
        self.toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        self.toolbar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(self.toolbar)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.panel_buttons = {}
        self.toolbar_actions = {}
        
        self.__add_panel_button__("measurements")
        self.toolbar.addSeparator()
        self.__add_action__("Open", 0xE8E5, self.open_measurement, "Open sample and background files", "Ctrl+O")
        self.__add_action__("Compare", 0xE9D2, self.plot_multiple_measurement, "Show curves of one or several measurements in one plot")
        self.toolbar.addSeparator()
        self.__add_action__("Recover scans", 0xE777, self.convert_measurement_from_scan, "Recover datapoints: .scans.rw.dat to .rw.dat")
        self.__add_action__("Convert He3", 0xE9CA, self.convert_he3_raw_data, "Insert He3 temperatures into a .rw.dat file")
        self.toolbar.addSeparator()
        self.__add_action__("Export", 0xEDE1, self.export_current_measurement, "Export the current measurement")
        
        menu = QMenu(self)
        menu.addAction("Tabs").triggered.connect(self.show_plots_as_tabs)
        menu.addAction("Side by side").triggered.connect(self.tile_all_mdi_subwindows)
        menu.addSeparator()
        menu.addAction("Close all").triggered.connect(self.close_all_mdi_subwindows)
        self.__add_action__("Plots", 0xE737, None, "Arrange or close the plots")
        plots_button = self.toolbar.widgetForAction(self.toolbar_actions["Plots"][0])
        plots_button.setMenu(menu)
        plots_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        spacer.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.toolbar.addWidget(spacer)
        self.__add_action__("Settings", 0xE713, self.show_settings, "Change the appearance", "Ctrl+,")
        self.toolbar.addSeparator()
        self.__add_panel_button__("table")
        self.__add_panel_button__("scans")
        for name in ("Export", "Compare"):
            self.toolbar_actions[name][0].setEnabled(False)
        
    def __create_arrow_keys__(self):
        '''
        Changes the datapoint with the arrow keys after a click into a plot, the scans or the
        table. The table already uses up and down itself.
        '''
        previous, following = (Qt.Key.Key_Left, Qt.Key.Key_Up), (Qt.Key.Key_Right, Qt.Key.Key_Down)
        for widget, nr_keys in ((self.mdiArea, 2), (self.scans_panel, 2), (self.datapoint_table, 1)):
            for keys, difference in ((previous, -1), (following, 1)):
                for key in keys[:nr_keys]:
                    shortcut = QShortcut(QKeySequence(key), widget)
                    shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
                    shortcut.activated.connect(lambda difference=difference: self.step_datapoint(difference))
        
    def __add_action__(self, text, symbol, function, tooltip, shortcut=None):
        '''
        Adds a function to the toolbar.
        '''
        action = self.toolbar.addAction(text)
        action.setToolTip(tooltip if shortcut is None else "{} ({})".format(tooltip, shortcut))
        if function is not None:
            action.triggered.connect(lambda checked: function())
        if shortcut is not None:
            action.setShortcut(QKeySequence(shortcut))
        self.toolbar_actions[text] = (action, symbol)
        
    def __add_panel_button__(self, name):
        '''
        Adds the button to hide or show a panel.
        '''
        action = self.toolbar.addAction("")
        action.setShortcut(QKeySequence(PANELS[name][2]))
        action.triggered.connect(lambda checked: self.set_panel_visible(name, self.panels[name].isHidden()))
        button = self.toolbar.widgetForAction(action)
        button.setObjectName("panel")
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.panel_buttons[name] = action
        
    def __update_icons__(self):
        '''
        Draws all symbols and the empty plot area in the colours of the current theme.
        '''
        self.mdiArea.setBackground(QColor(theme()["window"]))
        for action, symbol in self.toolbar_actions.values():
            action.setIcon(glyph(symbol))
        for name, action in self.panel_buttons.items():
            side, description, shortcut = PANELS[name]
            visible = not self.panels[name].isHidden()
            action.setIcon(panel_icon(side, visible))
            action.setToolTip("{} the {} ({})".format("Hide" if visible else "Show", description, shortcut))
        
    def __panel_size__(self, name):
        '''
        The width of a panel at the side or the height of the panel at the bottom.
        '''
        return self.panels[name].height() if PANELS[name][0] == "bottom" else self.panels[name].width()
        
    def __restore_panel_sizes__(self):
        '''
        Gives all visible panels their last size.
        '''
        for name, panel in self.panels.items():
            if not panel.isHidden():
                orientation = Qt.Orientation.Vertical if PANELS[name][0] == "bottom" else Qt.Orientation.Horizontal
                self.resizeDocks([panel], [self.panel_sizes[name]], orientation)
        
    def set_panel_visible(self, name, visible):
        '''
        Shows or hides a panel. This is kept after a restart.

        Parameters
        ----------
        name : str
            The name of the panel in PANELS.
        visible : bool
            If the panel is shown.

        '''
        for other, panel in self.panels.items():
            if panel.isVisible():
                self.panel_sizes[other] = self.__panel_size__(other)
        self.panels[name].setVisible(visible)
        set_setting("panels/{}_visible".format(name), visible)
        self.__restore_panel_sizes__()
        self.__update_icons__()
        self.update_panels()
        
    def showEvent(self, event):
        '''
        Sets the sizes of the panels, which is not possible before the window is shown.
        '''
        super().showEvent(event)
        if not event.spontaneous():
            QTimer.singleShot(0, self.__restore_panel_sizes__)
        
    def set_theme(self, name):
        '''
        Changes to the "light" or the "dark" theme, also in all open plots. This is kept
        after a restart.

        Parameters
        ----------
        name : str
            The name of the theme.

        '''
        set_setting("appearance/theme", name)
        apply_theme(QApplication.instance(), name)
        self.__update_icons__()
        for collapsible in self.__collapsibles__():
            collapsible.update_theme()
        for sub in self.mdiArea.subWindowList():
            sub.update_theme()
            sub.measurement_dataplot.update_theme()
        self.update_panels()
        
    def show_settings(self):
        '''
        Opens the settings.
        '''
        SettingsDialog(self).exec()
        
    def recalculate_measurements(self):
        '''
        Repeats the calculation of all measurements with the current settings. After a cancellation
        the remaining ones keep their results.
        '''
        for collapsible in self.__collapsibles__():
            name = collapsible.measurement.name
            try:
                if not collapsible.recalculate():
                    self._console.append("> Cancelled, {} and the following measurements were not calculated again".format(name))
                    break
            except (OSError, ValueError) as error:
                self._console.append("> {} was not calculated again: {}".format(name, error))
                
    def update_curves(self):
        '''
        Recognises the curves and draws all plots again after a change of the settings.
        '''
        for plot in self.__plots__():
            if plot.curve_button is not None:
                plot.curve_button.update_curves()
                plot.show_selected_curves()
            else:
                plot.__replot__()
        
    # ---- measurements ----
        
    def open_measurement(self):
        '''
        Asks for sample, background and constants files and adds one measurement per sample
        file.

        '''
        open_measurement_dialog = OpenMeasurementDialog(self.starting_dir)
        if open_measurement_dialog.exec():
            self.starting_dir : str = open_measurement_dialog.starting_dir
            self.load_measurements(open_measurement_dialog.sample_filenames,
                                   open_measurement_dialog.background_filename,
                                   open_measurement_dialog.constants_filename,
                                   open_measurement_dialog.device_cb.currentText(),
                                   open_measurement_dialog.direct_mapping_cb.isChecked())
        
    def load_measurements(self, sample_filenames, background_filename, constants_filename, device, direct_mapping):
        '''
        Loads several files with the same background and shows the progress if it takes longer.
        After a cancellation the files which are already complete are kept.

        Parameters
        ----------
        sample_filenames : list[str]
            The raw datafiles of the samples.
        background_filename, constants_filename, device, direct_mapping
            See add_measurement.

        '''
        with LoadingDialog(sample_filenames, self) as progress:
            for index, sample_filename in enumerate(sample_filenames):
                try:
                    progress.start_file(index)
                    self.add_measurement(sample_filename, background_filename, constants_filename, device,
                                         direct_mapping, progress)
                except LoadingCancelled:
                    self._console.append("> Loading cancelled, {} of {} files were loaded".format(index, len(sample_filenames)))
                    break
        
    def convert_measurement_from_scan(self):
        '''
        Opens the dialog to recover datapoints from a .scans.rw.dat file.
        '''
        open_measurement_from_scan_dialog = ConvertMeasurementFromScanDialog()
        if open_measurement_from_scan_dialog.exec():
            open_measurement_from_scan_dialog.convert()
            
    def convert_he3_raw_data(self):
        '''
        Opens the dialog to insert the He3 temperatures into a raw file.
        '''
        convert_he3_raw_data_dialog = ConvertHe3RawDataDialog()
        if convert_he3_raw_data_dialog.exec():
            convert_he3_raw_data_dialog.convert()
    
    def add_measurement(self, sample_filename, background_filename, constants_filename, device, direct_mapping = True, progress = None):
        '''
        Loads a measurement, adds it to the file list and opens its plot.

        Parameters
        ----------
        sample_filename : str
            The raw datafile of the sample.
        background_filename : str | None
            The raw datafile of the background.
        constants_filename : str
            The file with the constants of the device.
        device : str
            The device, "MPMS3" or "MPMS".
        direct_mapping : bool
            If the scans are matched by their order.
        progress : LoadingDialog | None
            Shows the progress.

        '''
        measurement = self.measurements.add(sample_filename, background_filename, constants_filename, device,
                                            direct_mapping, progress)
        
        # the first colour which is not used by another measurement
        used = [collapsible.color_index for collapsible in self.__collapsibles__()]
        color_index = min(set(range(len(used) + 1)) - set(used))
        collapsible = FileCollapsibleWidget(measurement, color_index)
        collapsible.clicked.connect(lambda: self.show_measurement(measurement))
        collapsible.changed.connect(self.__measurement_changed__)
        self._file_list.layout().addWidget(collapsible)
        
        self.current_measurement = measurement
        self.__add_plot__([measurement], [collapsible], [None])
        self.update_panels()
        self._console.append("> Loaded {}: {} datapoints, {} without a matching background scan".format(
            measurement.name, len(measurement), measurement.nr_not_matching_datapoints))
        if measurement.has_shift:
            self._console.append("> The background of {} was shifted by {:+.2f} mm".format(measurement.name, measurement.background_shift))
        
    def __add_plot__(self, measurements, collapsibles, index_maps, labels=None, color_indices=None):
        '''
        Opens a plot window.

        Parameters
        ----------
        measurements : list[Measurement]
            The measurements to plot.
        collapsibles : list[FileCollapsibleWidget]
            The entries of the measurements.
        index_maps : list[np.ndarray | None]
            The indices of the plotted datapoints, None for all.
        labels : list[str] | None
            The legend entries.
        color_indices : list[int | float] | None
            The colours of the curves, by default the ones of the measurements.

        '''
        sub = MyQMdiSubWindow(measurements, collapsibles, index_maps, labels, color_indices)
        sub.setWindowIcon(QApplication.windowIcon())
        sub.measurement_dataplot.datapoint_clicked.connect(self.select_datapoint)
        sub.measurement_dataplot.settings_changed.connect(self.update_panels)
        sub.measurement_dataplot.shift_toggled.connect(
            lambda applied, plot=sub.measurement_dataplot: self.show_background_shift(plot.measurements, applied))
        for collapsible in collapsibles:
            if sub not in collapsible.plot_windows:
                collapsible.plot_windows.append(sub)
        self.mdiArea.addSubWindow(sub).show()
        
    def __collapsibles__(self):
        '''
        The entries of all measurements.
        '''
        layout = self._file_list.layout()
        return [layout.itemAt(index).widget() for index in range(layout.count())]
        
    def __plots__(self):
        '''
        All open plots.
        '''
        return [sub.measurement_dataplot for sub in self.mdiArea.subWindowList()]
        
    def current_plot(self):
        '''
        The plot in front, None if all are closed.
        '''
        sub = self.mdiArea.currentSubWindow()
        return None if sub is None else sub.measurement_dataplot
        
    def show_measurement(self, measurement):
        '''
        Brings the plot of a measurement to the front, or opens it again if it was closed.

        Parameters
        ----------
        measurement : Measurement
            The measurement to show.

        '''
        self.current_measurement = measurement
        for sub in self.mdiArea.subWindowList():
            plot = sub.measurement_dataplot
            # not a comparison with only a part of the datapoints
            if plot.shows_measurement(measurement):
                self.mdiArea.setActiveSubWindow(sub)
                break
        else:
            collapsible = [c for c in self.__collapsibles__() if c.measurement is measurement]
            self.__add_plot__([measurement], collapsible, [None])
        # the arrow keys change the datapoint
        self.current_plot().setFocus()
        self.update_panels()
        
    def export_current_measurement(self):
        '''
        Exports the highlighted measurement.
        '''
        for collapsible in self.__collapsibles__():
            if collapsible.measurement is self.current_measurement:
                collapsible.export_pb.click()
                
    def set_background_shift(self, shift):
        '''
        Moves the background of the current measurement.

        Parameters
        ----------
        shift : float
            The shift in mm.

        '''
        for collapsible in self.__collapsibles__():
            if collapsible.measurement is self.current_measurement:
                collapsible.set_background_shift(shift)
                
    def show_background_shift(self, measurements, applied):
        '''
        Shows the corrected or the original results in all plots and panels.

        Parameters
        ----------
        measurements : list[Measurement]
            The measurements to change. Those without a shift stay the same.
        applied : bool
            False for the original results.

        '''
        for collapsible in self.__collapsibles__():
            measurement = collapsible.measurement
            if any(measurement is other for other in measurements) and measurement.has_shift:
                collapsible.show_background_shift(applied)
                
    def __measurement_changed__(self):
        '''
        Updates the table and the scans after a new background was selected.
        '''
        self.table_measurement = None
        if self.current_measurement is not None and len(self.current_measurement) > 0:
            # also updates the moment in the status bar
            self.select_datapoint(self.current_measurement, self.selected_datapoint())
        else:
            self.update_panels()
        
    # ---- datapoints ----
        
    def selected_datapoint(self):
        '''
        The number of the selected datapoint of the current measurement.
        '''
        # the number of datapoints can be smaller after a change of the background
        return min(self.selected_datapoints.get(id(self.current_measurement), 0), len(self.current_measurement) - 1)
        
    def select_datapoint(self, measurement, index):
        '''
        Shows a datapoint in the plots, the table and the scans.

        Parameters
        ----------
        measurement : Measurement
            The measurement of the datapoint.
        index : int
            The number of the datapoint.

        '''
        self.current_measurement = measurement
        self.selected_datapoints[id(measurement)] = index
        self.update_panels()
        datapoint = measurement[index]
        self.statusBar().showMessage("{}   datapoint #{}   {:.2f} K   {:.1f} Oe   {:.3e} emu".format(
            measurement.name, index, datapoint.sample_rdp.temperature, datapoint.sample_rdp.field,
            datapoint.datapoint_result["moment"]))
        
    def step_datapoint(self, difference):
        '''
        Selects a neighbouring datapoint and continues at the other end. If the plot in front
        shows only a part of the measurement, the other datapoints are skipped.

        Parameters
        ----------
        difference : int
            1 for the next and -1 for the previous datapoint.

        '''
        if self.current_measurement is None or len(self.current_measurement) == 0:
            return
        # the change would not be visible
        if self.panels["scans"].isHidden() and self.panels["table"].isHidden():
            return
        plot = self.current_plot()
        shown = np.array([], dtype=int) if plot is None else plot.shown_datapoints(self.current_measurement)
        if len(shown) == 0:
            shown = np.arange(len(self.current_measurement))
        # the selected datapoint itself does not have to be shown
        if difference > 0:
            position = np.searchsorted(shown, self.selected_datapoint(), side="right") + difference - 1
        else:
            position = np.searchsorted(shown, self.selected_datapoint()) + difference
        self.select_datapoint(self.current_measurement, int(shown[position % len(shown)]))
        
    def open_datapoints(self):
        '''
        Opens the dialog with four datapoints, starting at the selected one.
        '''
        plot = self.current_plot()
        index = self.selected_datapoint()
        # the plot in front may show another measurement or only a part of the datapoints
        if plot is None or plot.marked[0] is not self.current_measurement or plot.figure_canvas.marked_scatter is None:
            self.show_measurement(self.current_measurement)
            plot = self.current_plot()
        plot.open_datapoints(self.current_measurement, index)
        
    def __plot_activated__(self, sub):
        '''
        Shows the measurement of the plot which came to the front.
        '''
        if sub is None:
            return
        measurements = sub.measurement_dataplot.measurements
        if not any(measurement is self.current_measurement for measurement in measurements):
            self.current_measurement = measurements[0]
        self.update_panels()
        
    def update_panels(self):
        '''
        Shows the current measurement and its selected datapoint in the plots and in all
        visible panels.
        '''
        measurement = self.current_measurement
        for collapsible in self.__collapsibles__():
            collapsible.set_selected(collapsible.measurement is measurement)
        for name in ("Export", "Compare"):
            self.toolbar_actions[name][0].setEnabled(measurement is not None)
        # without any matching background scan there are no datapoints
        if measurement is not None and len(measurement) == 0:
            measurement = None
        index = 0 if measurement is None else self.selected_datapoint()
        for plot in self.__plots__():
            # the ring belongs to the scans, without them it would only cover the curves
            plot.figure_canvas.set_ring_visible(not self.panels["scans"].isHidden())
            if plot.marked[0] is not measurement or plot.marked[1] != index:
                plot.mark_datapoint(measurement, index)
        if not self.panels["scans"].isHidden():
            plot = self.current_plot()
            self.panel_titles["scans"].setText("Datapoint" if measurement is None else "Datapoint #{}".format(index))
            self.scans_panel.show_datapoint(measurement, index, "free" if plot is None else plot.center_mode)
        if not self.panels["table"].isHidden():
            if self.table_measurement is not measurement or measurement is None:
                self.datapoint_table.show_measurement(measurement)
                self.table_measurement = measurement
                self.table_tabs.setTabText(0, "Datapoints" if measurement is None else "Datapoints of " + measurement.name)
            if measurement is not None:
                self.datapoint_table.select_datapoint(index)
        
    def __show_last_message__(self):
        '''
        Shows new messages also in the status bar, because the log can be hidden.
        '''
        self.statusBar().showMessage(self._console.toPlainText().strip().split("\n")[-1].lstrip("> "))
        
    # ---- dialogs ----
        
    def delete_measurement(self, measurement):         
        '''
        Removes a measurement from the container and the file list.

        Parameters
        ----------
        measurement : Measurement
            The measurement to remove.

        '''
        self.measurements.remove(measurement)
        for index in range(self._file_list.layout().count()):
            if measurement == self._file_list.layout().itemAt(index).widget().measurement:
                item = self._file_list.layout().takeAt(index)
                item.widget().close()
                item.widget().deleteLater()
                break
        self.selected_datapoints.pop(id(measurement), None)
        if measurement is self.current_measurement:
            plot = self.current_plot()
            remaining = [collapsible.measurement for collapsible in self.__collapsibles__()]
            if plot is not None:
                self.current_measurement = plot.measurements[0]
            else:
                self.current_measurement = remaining[0] if len(remaining) > 0 else None
        self.update_panels()
               
    """
    deprecated
    
    def plot_measurement(self):
        open_plot_dialog = OpenPlotDialog(self.measurements)
        if open_plot_dialog.exec() and open_plot_dialog.measurement is not None:
            collapsible = None
            for index in range(self._file_list.layout().count()):
                if open_plot_dialog.measurement == self._file_list.layout().itemAt(index).widget().measurement:
                    collapsible = self._file_list.layout().itemAt(index).widget()
            sub = MyQMdiSubWindow([open_plot_dialog.measurement],
                                  [collapsible],
                                  [np.arange(open_plot_dialog.index_start_sb.value(),
                                            open_plot_dialog.index_end_sb.value() + 1)])
            self.mdiArea.addSubWindow(sub).show()
            collapsible.plot_windows.append(sub)
    """
        
    def plot_multiple_measurement(self):
        '''
        Asks for the curves to compare and shows them in a common plot.
        '''
        collapsibles = {id(collapsible.measurement): collapsible for collapsible in self.__collapsibles__()}
        dialog = CompareDialog(self.measurements, self.current_measurement,
                               {key: collapsible.color_index for key, collapsible in collapsibles.items()}, self)
        if dialog.exec():
            entries = dialog.selected_entries()
            measurements = [entry.measurement for entry in entries]
            self.__add_plot__(measurements, [collapsibles[id(measurement)] for measurement in measurements],
                              [entry.curve.indices for entry in entries], dialog.labels(), dialog.color_indices())
            self.current_plot().copy_settings(dialog.preview)
            self.current_plot().setFocus()
        dialog.deleteLater()
                
    def confirm_close(self):
        '''
        Asks if the program should really be closed.

        Returns
        -------
        bool
            False if the program has to stay open.

        '''
        msg = QMessageBox(self)
        msg.setIcon(QMessageBox.Icon.Question)
        msg.setWindowTitle("Close MPMS Subtractor")
        msg.setText("Do you really want to close the program?")
        number = len(self.measurements)
        if number > 0:
            msg.setInformativeText("{} open. Results which were not exported have to be calculated again.".format(
                "1 measurement is" if number == 1 else "{} measurements are".format(number)))
        close_pb = msg.addButton("Close program", QMessageBox.ButtonRole.AcceptRole)
        # Enter and Escape keep the program open
        cancel_pb = msg.addButton("Cancel", QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(cancel_pb)
        msg.setEscapeButton(cancel_pb)
        msg.exec()
        return msg.clickedButton() is close_pb
        
    def closeEvent(self, event):
        '''
        Asks for a confirmation. Then it stores the sizes of the panels and closes all datapoint dialogs, which are independent
        windows, with the main window.
        '''
        if not self.confirm_close():
            event.ignore()
            return
        for name, panel in self.panels.items():
            if panel.isVisible():
                self.panel_sizes[name] = self.__panel_size__(name)
            set_setting("panels/{}_size".format(name), self.panel_sizes[name])
        for subwindow in self.mdiArea.subWindowList():
            for dialog in reversed(subwindow.measurement_dataplot.dialogs):
                dialog.close()
        super().closeEvent(event)
                          
        
    def close_all_mdi_subwindows(self):
        '''
        Closes all plot windows.
        '''
        self.mdiArea.closeAllSubWindows()
        
    def show_plots_as_tabs(self):
        '''
        Shows one plot at a time.
        '''
        self.mdiArea.setViewMode(QMdiArea.ViewMode.TabbedView)
        
    def tile_all_mdi_subwindows(self):
        '''
        Arranges all plot windows next to each other.
        '''
        self.mdiArea.setViewMode(QMdiArea.ViewMode.SubWindowView)
        for sub in self.mdiArea.subWindowList():
            sub.showNormal()
        self.mdiArea.tileSubWindows()
        
if __name__ == "__main__":
    import sys
    from PyQt6.QtWidgets import QApplication
    
    app = QApplication(sys.argv)
    Window = MainWindow()
    Window.show()
    sys.exit(app.exec())