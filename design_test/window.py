"""
The main window of the program in the layout of a design.
"""
import numpy as np

from PyQt6.QtCore import QRectF, QSize, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QDockWidget, QFrame, QGridLayout,
                             QHBoxLayout, QHeaderView, QLabel, QMdiArea, QMenu, QMessageBox, QPushButton,
                             QRadioButton, QScrollArea, QTableWidget, QTableWidgetItem, QToolBar, QVBoxLayout, QWidget)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure

from src.calculation import gradiometer_function, gradiometer_function_fixed_center, subtract_background
from src.gui.filecollapsiblewidget import FileCollapsibleWidget
from src.gui.main_window import MainWindow
from src.gui.multipleplotdialog import MultiplePlotDialog

from .designs import THEMES
from .plots import DesignSubWindow

QUANTITIES : list[tuple[str, str]] = [
    ("moment", "Moment [emu]"), ("moment mu bohr", "Moment [\u03bcB/f.u.]"),
    ("mass magnetisation", "Magnetisation per mass"), ("molar magnetisation", "Magnetisation per mol"),
    ("volume", "Volume susceptibility"), ("mass", "Mass susceptibility"), ("molar", "Molar susceptibility")]
COLUMNS : list[str] = ["T [K]", "H [Oe]", "Moment free [emu]", "Moment fixed [emu]", "Amplitude [V]",
                       "Center [mm]", "Drift [V/mm]", "Jump corrected"]

def text_label(text : str, name : str = "", bold : bool = False) -> QLabel:
    '''
    Creates a label. The name selects its style in the style sheet.
    '''
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(bold)
    if bold:
        font = label.font()
        font.setBold(True)
        label.setFont(font)
    return label

def value_range(values : np.ndarray, unit : str) -> str:
    '''
    Writes the smallest and largest value, or only one if the values are constant.
    '''
    low, high = "{:.0f}".format(values.min()), "{:.0f}".format(values.max())
    return "{} {}".format(low, unit) if low == high else "{} to {} {}".format(low, high, unit)

def glyph(code : int, color : str, size : int) -> QIcon:
    '''
    Draws a symbol of the icon font of Windows.
    '''
    pixmap = QPixmap(2 * size, 2 * size)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    font = QFont()
    font.setFamilies(["Segoe Fluent Icons", "Segoe MDL2 Assets"])
    font.setPixelSize(size - 2)
    painter = QPainter(pixmap)
    painter.setFont(font)
    painter.setPen(QColor(color))
    painter.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, chr(code))
    painter.end()
    return QIcon(pixmap)

class PlotOptions:
    '''
    Dropdowns or buttons for the settings of the plot in front. They use the actions of its
    right click menu, so both always show the same state.
    '''

    def __init__(self, window, as_panel : bool):
        self.window = window
        self.updating = False
        self.groups = {}
        self.checks = {}
        if as_panel:
            content = QWidget()
            layout = QVBoxLayout(content)
            layout.setContentsMargins(14, 12, 14, 12)
            layout.setAlignment(Qt.AlignmentFlag.AlignTop)
            self.widget = QDockWidget("Plot options", window)
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setWidget(content)
            self.widget.setWidget(area)
            self.widget.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        else:
            self.widget = layout = QToolBar("Plot options")
            layout.setObjectName("main")
            layout.setMovable(False)
        for title, name, entries in (("Plot", "axis", [(True, "M(T)"), (False, "M(H)")]),
                                     ("Quantity", "quantity", QUANTITIES),
                                     ("Fit center", "center", [("free", "Free"), ("fixed", "Fixed")])):
            if as_panel:
                layout.addWidget(text_label(title, "head"))
                group = QWidget()  # radio buttons of one parent exclude each other
                group_layout = QVBoxLayout(group)
                group_layout.setContentsMargins(4, 0, 0, 8)
                self.groups[name] = {}
                for key, text in entries:
                    button = QRadioButton(text)
                    button.clicked.connect(lambda checked, n=name, k=key: self.choose(n, k))
                    group_layout.addWidget(button)
                    self.groups[name][key] = button
                layout.addWidget(group)
            else:
                layout.addWidget(text_label("  " + title + "  ", "mute"))
                box = QComboBox()
                for key, text in entries:
                    box.addItem(text, key)
                box.activated.connect(lambda i, n=name, b=box: self.choose(n, b.itemData(i)))
                layout.addWidget(box)
                self.groups[name] = box
        if as_panel:
            layout.addWidget(text_label("Axes", "head"))
        for name, text in (("inverse", "Inverse"), ("log_x", "log x"), ("log_y", "log y")):
            if not as_panel:
                layout.addWidget(QLabel("  "))
            check = QCheckBox(text)
            check.clicked.connect(lambda checked, n=name: self.choose(n, None))
            layout.addWidget(check)
            self.checks[name] = check

    def choose(self, name : str, key) -> None:
        '''
        Triggers the belonging action of the plot in front.
        '''
        plot = self.window.current_plot()
        if plot is not None:
            if name == "axis":
                action = plot.moment_T_action if key else plot.moment_H_action
            elif name == "quantity":
                action = plot.action_dic[key]
            elif name == "center":
                action = plot.free_center_action if key == "free" else plot.fixed_center_action
            else:
                action = getattr(plot, name + "_action")
            action.trigger()
        # also needed if the plot refused the quantity because of a missing mass
        self.update()

    def update(self) -> None:
        '''
        Shows the settings of the plot in front.
        '''
        plot = self.window.current_plot()
        self.widget.setEnabled(plot is not None)
        if plot is None:
            return
        for name, key in (("axis", plot.temperature_dependent), ("quantity", plot.magnetisation_mode), ("center", plot.center_mode)):
            group = self.groups[name]
            if isinstance(group, dict):
                group[key].setChecked(True)
            else:
                group.setCurrentIndex(group.findData(key))
        for name, check in self.checks.items():
            check.setChecked(getattr(plot, name))

class ScansPanel(QWidget):
    '''
    Raw scans, subtracted signal and fit of the selected datapoint.
    '''

    def __init__(self, window):
        super().__init__()
        self.window_ = window
        self.theme = THEMES[window.colors_key]
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        frame = QFrame()
        frame.setObjectName("cardsel")
        grid = QGridLayout(frame)
        self.values = {}
        for i, name in enumerate(("Temperature", "Field", "Moment", "Center")):
            grid.addWidget(text_label(name, "mute"), i // 2 * 2, i % 2)
            self.values[name] = text_label("", bold=True)
            grid.addWidget(self.values[name], i // 2 * 2 + 1, i % 2)
        layout.addWidget(frame)
        self.figure = Figure(layout="tight")
        self.axes = self.figure.subplots(2, 1)
        self.canvas = FigureCanvasQTAgg(self.figure)
        layout.addWidget(self.canvas, 1)
        buttons = QHBoxLayout()
        self.buttons = []
        for text, function in (("\u2039 Previous", lambda: window.step(-1)), ("Next \u203a", lambda: window.step(1)),
                               ("Compare four\u2026", window.open_datapoints)):
            button = QPushButton(text)
            button.clicked.connect(lambda checked, f=function: f())
            buttons.addWidget(button)
            self.buttons.append(button)
        layout.addLayout(buttons)

    def show_datapoint(self, measurement, index : int, center_mode : str) -> None:
        '''
        Draws a datapoint, or clears the panel if there is no measurement.
        '''
        raw, subtracted = self.axes
        raw.cla()
        subtracted.cla()
        for button in self.buttons:
            button.setEnabled(measurement is not None)
        if measurement is None:
            for label in self.values.values():
                label.setText("")
            self.canvas.draw_idle()
            return
        datapoint = measurement[index]
        sample, background, result = datapoint.sample_rdp, datapoint.background_rdp, datapoint.datapoint_result
        radius, distance = measurement.constants["COIL_RADIUS"], measurement.constants["COIL_DISTANCE"]
        if center_mode == "free":
            moment, center = result["moment"], result["fit_coeff"][3]
            fit, coefficients = gradiometer_function(radius, distance), result["fit_coeff"]
        else:
            moment, center = result["moment_fixed_ctr"], result["fixed_ctr"]
            fit, coefficients = gradiometer_function_fixed_center(center, radius, distance), result["fit_fixed_ctr_coeff"]
        self.values["Temperature"].setText("{:.2f} K".format(sample.temperature))
        self.values["Field"].setText("{:.0f} Oe".format(sample.field))
        self.values["Moment"].setText("{:.3e} emu".format(moment))
        self.values["Center"].setText("{:.2f} mm ({})".format(center, center_mode))
        scans = self.theme["scans"]
        raw.scatter(sample.raw_position, sample.raw_voltage, s=9, color=scans[0], label="sample")
        x, y = sample.raw_position, sample.raw_voltage
        if background is not None:
            raw.scatter(background.raw_position, background.raw_voltage, s=9, color=scans[1], label="background")
            x, y = subtract_background(sample, background)
        subtracted.scatter(x, y, s=9, color=scans[2], label="subtracted" if background is not None else "sample")
        position = np.linspace(np.min(x), np.max(x), 300)
        subtracted.plot(position, fit(position, *coefficients), color=self.theme["fits"][0], lw=2, label="dipole fit")
        raw.set_title("Raw scans", loc="left")
        subtracted.set_title("Without background" if background is not None else "Fit", loc="left")
        subtracted.set_xlabel("position [mm]")
        for ax in self.axes:
            ax.set_ylabel("voltage [V]")
            ax.legend(frameon=False)
        self.canvas.draw_idle()

class Card(QFrame):
    '''
    Entry of a measurement in the designs C to H. It replaces the expandable entry, but
    uses its functions.
    '''

    def __init__(self, window, collapsible, color : str, selected : bool):
        super().__init__()
        self.window_ = window
        self.measurement = m = collapsible.measurement
        self.setObjectName("cardsel" if selected else "card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)
        title = QHBoxLayout()
        dot = QLabel("\u25cf")
        dot.setStyleSheet("color:" + color)
        title.addWidget(dot)
        title.addWidget(text_label(m.name, bold=True), 1)
        layout.addLayout(title)
        if len(m) > 0:
            layout.addWidget(text_label("   ".join(["{} points".format(len(m)), value_range(m.temperature, "K"),
                                                    value_range(m.field, "Oe")]), "mute"))
        layout.addWidget(text_label("{} jump corrections   {} unmatched".format(
            m.nr_jump_corrected_datapoints, m.nr_not_matching_datapoints), "mute"))
        if selected:
            buttons = QHBoxLayout()
            buttons.setContentsMargins(0, 6, 0, 0)
            menu = QMenu(self)
            for text, function in (("Set density\u2026", collapsible.set_density_pb.click),
                                   ("Set molar mass\u2026", collapsible.set_molar_mass_pb.click),
                                   ("Show all information\u2026", lambda: self.show_information(collapsible)),
                                   ("Remove\u2026", collapsible.remove_pb.click)):
                menu.addAction(text).triggered.connect(lambda checked, f=function: self.run(f))
            for text, name, function in (("Background\u2026", "", collapsible.change_bg_pb.click), ("More", "", None),
                                         ("Export", "primary", collapsible.export_pb.click)):
                button = QPushButton(text)
                button.setObjectName(name)
                if function is None:
                    button.setMenu(menu)
                else:
                    button.clicked.connect(lambda checked, f=function: self.run(f))
                buttons.addWidget(button)
            layout.addLayout(buttons)

    def run(self, function) -> None:
        '''
        Runs a function of the expandable entry, which may change the measurement.
        '''
        function()
        QTimer.singleShot(0, self.window_.measurements_changed)

    def show_information(self, collapsible) -> None:
        '''
        Shows all lines of the expandable entry.
        '''
        labels = [w.text() for w in collapsible.context_widget.findChildren(QLabel)]
        rows = "".join("<tr><td>{}&nbsp;&nbsp;&nbsp;</td><td>{}</td></tr>".format(*pair) for pair in zip(labels[::2], labels[1::2]))
        QMessageBox.information(self.window(), self.measurement.name, "<table>" + rows + "</table>")

    def mousePressEvent(self, event):
        self.window_.show_measurement(self.measurement)

class DesignWindow(MainWindow):
    '''
    The main window in one of the layouts A to H.

    Attributes
    ----------
    session : Session
        The measurements, selected datapoints and plots, which are kept between designs.
    layout_key : str
        The letter of the layout.
    colors_key : str
        The letter of the colours and fonts.
    panels : dict[str, QWidget]
        The plot options, scans and datapoint table, which can be shown in each layout.

    '''

    def __init__(self, session, layout_key : str, colors_key : str):
        self.session = session
        self.layout_key = layout_key
        self.colors_key = colors_key
        self.theme = THEMES[colors_key]
        self.cards_layout = None
        self.table_measurement = None
        self.building = True
        super().__init__()
        self.measurements = session.measurements
        self.setWindowFlags(Qt.WindowType.Widget)
        self._console.textChanged.connect(self.__show_last_message__)
        self.__build_layout__()
        self.__build_panels__()
        for measurement in self.measurements:
            self._file_list.layout().addWidget(FileCollapsibleWidget(measurement))
        for plot in session.plots:
            self.add_plot(*plot)
        self.mdiArea.subWindowActivated.connect(self.__plot_activated__)

    def start(self) -> None:
        '''
        Restores plot in front and selection. Has to be called after the window is shown,
        because showing it activates all plots one after another.
        '''
        subwindows = self.mdiArea.subWindowList()
        if len(subwindows) > 0:
            self.mdiArea.setActiveSubWindow(subwindows[min(self.session.active_plot, len(subwindows) - 1)])
        self.building = False
        self.measurements_changed()

    def showMaximized(self):
        '''
        Not used, because the window is placed below the design switcher.
        '''

    # ---- layout ----

    def __build_layout__(self):
        '''
        Replaces the menu, the file list and the plot windows, depending on the design.
        '''
        key = self.layout_key
        if key in "AB":
            return
        self._console_pane.hide()
        entries = [("Open", 0xE8E5, self.open_measurement), ("Compare", 0xE9D2, self.plot_multiple_measurement), None,
                   ("Recover scans", 0xE777, self.convert_measurement_from_scan),
                   ("Convert He3", 0xE9CA, self.convert_he3_raw_data), None,
                   ("Export", 0xEDE1, self.export_current), ("Constants", 0xE8EF, self.show_constants)]
        area, style = Qt.ToolBarArea, Qt.ToolButtonStyle
        if key in "CEH":
            style = style.ToolButtonTextUnderIcon if key == "C" else style.ToolButtonTextBesideIcon
            self.__add_toolbar__(area.TopToolBarArea, entries, style, {"C": 22, "E": 18, "H": 26}[key])
        elif key == "F":
            self.__add_toolbar__(area.TopToolBarArea, entries, style.ToolButtonIconOnly, 18)
        elif key == "G":
            self.__add_toolbar__(area.LeftToolBarArea, entries, style.ToolButtonIconOnly, 26)
        if key in "CEGH":
            self.menuBar().hide()
        # the original list stays as a hidden child, because the cards use its entries
        original = self._files_pane.widget()
        content = QWidget()
        self.cards_layout = QVBoxLayout(content)
        self.cards_layout.setContentsMargins(10, 10, 10, 10)
        self.cards_layout.setSpacing(9)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setWidget(content)
        self._files_pane.setWidget(scroll_area)
        original.setParent(self)
        original.hide()
        self._files_pane.setWindowTitle("Measurements")
        self._files_pane.setVisible(key != "H")
        self.mdiArea.setViewMode(QMdiArea.ViewMode.TabbedView)
        self.mdiArea.setDocumentMode(True)
        self.mdiArea.setTabsClosable(True)

    def __add_toolbar__(self, area, entries, style, size):
        '''
        Adds the functions of the menu as buttons.
        '''
        toolbar = QToolBar("Functions")
        toolbar.setObjectName("icons" if area == Qt.ToolBarArea.LeftToolBarArea else "main")
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(size, size))
        toolbar.setToolButtonStyle(style)
        if self.layout_key == "H":
            action = toolbar.addAction(glyph(0xE8FD, self.theme["acc"], size), "Files")
            action.setCheckable(True)
            action.toggled.connect(self._files_pane.setVisible)
            entries = [entry for entry in entries if entry is not None and entry[0] in ("Open", "Compare", "Export", "Constants")]
        for entry in entries:
            if entry is None:
                toolbar.addSeparator()
            else:
                toolbar.addAction(glyph(entry[1], self.theme["acc"], size), entry[0]).triggered.connect(lambda checked, f=entry[2]: f())
        self.addToolBar(area, toolbar)

    def __build_panels__(self):
        '''
        Creates the panels and hides the ones which do not belong to the design.
        '''
        def dock(title, widget, area):
            pane = QDockWidget(title, self)
            pane.setWidget(widget)
            pane.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
            self.addDockWidget(area, pane)
            return pane
        area = Qt.DockWidgetArea
        self.setCorner(Qt.Corner.BottomLeftCorner, area.LeftDockWidgetArea)
        self.setCorner(Qt.Corner.BottomRightCorner, area.RightDockWidgetArea)
        self.options = PlotOptions(self, self.layout_key == "D")
        if self.layout_key == "D":
            self.addDockWidget(area.RightDockWidgetArea, self.options.widget)
        else:
            if self.layout_key in "CE":
                self.addToolBarBreak()
            self.addToolBar(Qt.ToolBarArea.TopToolBarArea, self.options.widget)
        self.scans = ScansPanel(self)
        self.table = QTableWidget(0, len(COLUMNS))
        self.table.setHorizontalHeaderLabels(COLUMNS)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setDefaultSectionSize(self.table.fontMetrics().height() + 8)
        self.table.currentCellChanged.connect(self.__table_row_changed__)
        self.panels = {"options": self.options.widget,
                       "scans": dock("Datapoint", self.scans, area.RightDockWidgetArea),
                       "table": dock("Datapoints", self.table, area.BottomDockWidgetArea)}
        visible = {"D": ["options"], "E": ["scans"], "F": ["options", "table"], "H": ["options"]}.get(self.layout_key, [])
        for name, panel in self.panels.items():
            panel.setVisible(name in visible)

    def set_panel_visible(self, name : str, visible : bool) -> None:
        '''
        Shows or hides the plot options, the scans or the table.
        '''
        self.panels[name].setVisible(visible)
        self.refresh()
        self.arrange()

    def arrange(self) -> None:
        '''
        Sets the sizes of the panels. This only works after the window is shown.
        '''
        horizontal, vertical = Qt.Orientation.Horizontal, Qt.Orientation.Vertical
        self.resizeDocks([self._files_pane], [{"F": 310, "H": 400}.get(self.layout_key, 340)], horizontal)
        if self.layout_key in "AB":
            self.resizeDocks([self._files_pane, self._console_pane], [600, 180], vertical)
            self.mdiArea.tileSubWindows()
        self.resizeDocks([self.panels["scans"]], [430], horizontal)
        self.resizeDocks([self.panels["table"]], [250], vertical)
        if self.layout_key == "D":
            self.resizeDocks([self.options.widget], [240], horizontal)

    # ---- plots ----

    def add_plot(self, measurements, index_maps, labels, settings=None) -> None:
        '''
        Opens a plot window for one or several measurements.
        '''
        collapsibles = [self.collapsible(m) for m in measurements]
        colors = self.theme["curves"]
        if len(measurements) == 1:
            colors = [self.color(measurements[0])]
        subwindow = DesignSubWindow(measurements, collapsibles, index_maps, labels, self.colors_key, colors)
        subwindow.setWindowIcon(QApplication.windowIcon())
        self.mdiArea.addSubWindow(subwindow).show()
        for collapsible in collapsibles:
            if subwindow not in collapsible.plot_windows:
                collapsible.plot_windows.append(subwindow)
        plot = subwindow.measurement_dataplot
        if settings is not None:
            plot.restore(settings)
        plot.clicked.connect(self.select)
        plot.changed.connect(self.refresh)

    def add_measurement(self, sample_filename, background_filename, constants_filename, device, direct_mapping=True):
        '''
        Loads a file, like the original, but with the plot of the design.
        '''
        measurement = self.measurements.add(sample_filename, background_filename, constants_filename, device, direct_mapping)
        self._file_list.layout().addWidget(FileCollapsibleWidget(measurement))
        self.session.current = measurement
        self.add_plot([measurement], [None], [None])
        self.measurements_changed()

    def plot_multiple_measurement(self):
        '''
        Asks for several measurements, like the original, but with the plot of the design.
        '''
        dialog = MultiplePlotDialog(self.measurements)
        if dialog.exec() and dialog.scroll_layout.count() > 0:
            measurements, index_maps, labels = [], [], []
            for i in range(dialog.scroll_layout.count()):
                line = dialog.scroll_layout.itemAt(i).widget()
                measurement = line.measurements[line.measurement_cb.currentIndex()]
                T, H = measurement.temperature, measurement.field
                measurements.append(measurement)
                labels.append(line.label_le.text())
                index_maps.append(np.flatnonzero((T >= line.T_min_sb.value()) & (T <= line.T_max_sb.value()) &
                                                 (H >= line.H_min_sb.value()) & (H <= line.H_max_sb.value())))
            self.add_plot(measurements, index_maps, labels)

    def plots(self) -> list:
        '''
        All open plots in the order in which they were opened.
        '''
        return [subwindow.measurement_dataplot for subwindow in self.mdiArea.subWindowList()]

    def current_plot(self):
        '''
        The plot in front, None if all are closed.
        '''
        subwindow = self.mdiArea.currentSubWindow()
        return None if subwindow is None else subwindow.measurement_dataplot

    def save_session(self) -> None:
        '''
        Stores the open plots for the next design.
        '''
        plots = self.plots()
        self.session.plots = [(p.measurements, p.index_maps, p.labels, p.settings()) for p in plots]
        self.session.active_plot = plots.index(self.current_plot()) if self.current_plot() in plots else 0

    # ---- selection ----

    def collapsible(self, measurement):
        '''
        The expandable entry of a measurement.
        '''
        layout = self._file_list.layout()
        for i in range(layout.count()):
            if layout.itemAt(i).widget().measurement is measurement:
                return layout.itemAt(i).widget()

    def color(self, measurement) -> str:
        '''
        The colour of a measurement in its own plot.
        '''
        position = [m is measurement for m in self.measurements].index(True)
        return self.theme["curves"][position % len(self.theme["curves"])]

    def selected_index(self) -> int:
        '''
        The number of the selected datapoint in the current measurement.
        '''
        measurement = self.session.current
        # the number of datapoints can change with a new background
        return min(self.session.points.get(id(measurement), len(measurement) // 3), len(measurement) - 1)

    def select(self, measurement, index : int) -> None:
        '''
        Selects a datapoint in the plots, the table and the scans.
        '''
        changed = measurement is not self.session.current
        self.session.current = measurement
        self.session.points[id(measurement)] = index
        if changed:
            self.__rebuild_cards__()
        self.refresh()
        datapoint = measurement[index]
        self.statusBar().showMessage("{}   datapoint #{}   {:.2f} K   {:.0f} Oe   {:.3e} emu   (double click: compare four datapoints)".format(
            measurement.name, index, datapoint.sample_rdp.temperature, datapoint.sample_rdp.field, datapoint.datapoint_result["moment"]))

    def step(self, difference : int) -> None:
        '''
        Selects the next or previous datapoint and continues at the other end.
        '''
        self.select(self.session.current, (self.selected_index() + difference) % len(self.session.current))

    def show_measurement(self, measurement) -> None:
        '''
        Brings the plot of a measurement to the front, or opens it again.
        '''
        self.session.current = measurement
        for subwindow in self.mdiArea.subWindowList():
            if subwindow.measurement_dataplot.measurements == [measurement]:
                self.mdiArea.setActiveSubWindow(subwindow)
                break
        else:
            self.add_plot([measurement], [None], [None])
        # the clicked card is replaced, so its mouse event has to be finished first
        QTimer.singleShot(0, self.measurements_changed)

    def open_datapoints(self) -> None:
        '''
        Opens the window with four datapoints, starting at the selected one.
        '''
        plot = self.current_plot()
        if plot is None or not any(m is self.session.current for m in plot.measurements):
            self.show_measurement(self.session.current)
            plot = self.current_plot()
        plot.open_datapoints(self.session.current, self.selected_index())

    def export_current(self) -> None:
        '''
        Exports the current measurement.
        '''
        if self.session.current is not None:
            self.collapsible(self.session.current).export_pb.click()

    def delete_measurement(self, measurement):
        super().delete_measurement(measurement)
        self.session.points.pop(id(measurement), None)
        self.measurements_changed()

    # ---- updates ----

    def __plot_activated__(self, subwindow):
        '''
        Shows the measurement of the plot which came to the front.
        '''
        if subwindow is None or self.building:
            return
        measurements = subwindow.measurement_dataplot.measurements
        if not any(m is self.session.current for m in measurements):
            self.session.current = measurements[0]
            self.__rebuild_cards__()
        self.refresh()

    def __table_row_changed__(self, row, column, old_row, old_column):
        if not self.building and row >= 0:
            self.select(self.table_measurement, row)

    def __show_last_message__(self):
        '''
        Shows new console messages also in the status bar, because most designs have no console.
        '''
        self.statusBar().showMessage(self._console.toPlainText().strip().split("\n")[-1].lstrip("> "))

    def __rebuild_cards__(self):
        '''
        Creates the cards of all measurements again.
        '''
        if self.cards_layout is None:
            return
        while self.cards_layout.count() > 0:
            card = self.cards_layout.takeAt(0).widget()
            card.hide()
            card.deleteLater()
        for measurement in self.measurements:
            self.cards_layout.addWidget(Card(self, self.collapsible(measurement), self.color(measurement),
                                             measurement is self.session.current))

    def measurements_changed(self) -> None:
        '''
        Updates everything after a measurement was added, removed or changed.
        '''
        if not any(m is self.session.current for m in self.measurements):
            self.session.current = self.measurements[0] if len(self.measurements) > 0 else None
        self.table_measurement = None
        self.__rebuild_cards__()
        self.refresh()

    def __fill_table__(self, measurement):
        '''
        Lists all datapoints of a measurement. The rows are numbered like the datapoints.
        '''
        self.table_measurement = measurement
        self.table.setRowCount(0 if measurement is None else len(measurement))
        if measurement is None:
            return
        self.table.setVerticalHeaderLabels([str(i) for i in range(len(measurement))])
        for i in range(len(measurement)):
            datapoint = measurement[i]
            result, sample, background = datapoint.datapoint_result, datapoint.sample_rdp, datapoint.background_rdp
            jump = sample.jump_corrected or (background is not None and background.jump_corrected)
            values = ("{:.3f}".format(sample.temperature), "{:.1f}".format(sample.field), "{:.4e}".format(result["moment"]),
                      "{:.4e}".format(result["moment_fixed_ctr"]), "{:.3f}".format(result["fit_coeff"][0]),
                      "{:.2f}".format(result["fit_coeff"][3]), "{:.2e}".format(result["fit_coeff"][2]), "yes" if jump else "")
            for j, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.table.setItem(i, j, item)

    def refresh(self) -> None:
        '''
        Updates markers, plot options and the visible panels.
        '''
        if self.building:
            return
        measurement = self.session.current
        if measurement is not None and len(measurement) == 0:
            measurement = None
        index = 0 if measurement is None else self.selected_index()
        for plot in self.plots():
            if plot.marked[0] is not measurement or plot.marked[1] != index:
                plot.mark(measurement, index)
        self.options.update()
        plot = self.current_plot()
        # isHidden is also correct before the window itself is shown
        if not self.panels["scans"].isHidden():
            self.panels["scans"].setWindowTitle("Datapoint" if measurement is None else "Datapoint #{}   {}".format(index, measurement.name))
            self.scans.show_datapoint(measurement, index, "free" if plot is None else plot.center_mode)
        if not self.panels["table"].isHidden():
            self.building = True
            if self.table_measurement is not measurement or measurement is None:
                self.__fill_table__(measurement)
            if measurement is not None:
                self.panels["table"].setWindowTitle("Datapoints   " + measurement.name)
                self.table.selectRow(index)
            self.building = False
