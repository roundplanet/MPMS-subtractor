"""
The plots and the datapoint window of the program in the colours of a design.
"""
import numpy as np
from matplotlib.colors import to_hex

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QLabel, QMdiSubWindow

from src.gui.datapointplotdialog import DatapointPlotDialog
from src.gui.measurementdataplot import MeasurementDataplot
from src.gui.myqmdisubwindow import MyQMdiSubWindow

from .designs import THEMES

# settings of a plot which are kept if the design is changed
PLOT_SETTINGS : tuple[str, ...] = ("temperature_dependent", "magnetisation_mode", "center_mode", "inverse", "log_x", "log_y")

class DesignDatapointDialog(DatapointPlotDialog):
    '''
    The window with four datapoints. The colours of the original are replaced after drawing.
    '''

    def __init__(self, parent, measurement, index_map, index):
        self.theme = THEMES[parent.theme_key]
        scans, fits = self.theme["scans"], self.theme["fits"]
        self.new_colors = {to_hex(old): new for old, new in zip(
            ("limegreen", "lightsalmon", "lightsteelblue", "darkgreen", "crimson", "navy"), scans + fits)}
        super().__init__(parent, measurement, index_map, index)
        self.setWindowTitle(measurement.name)
        self.resize(*((1360, 940) if parent.theme_key == "H" else (1180, 820)))
        for name, scan, fit in zip(("sample", "background", "sample_wo_background"), scans, fits):
            self.__draw_legend_symbol__(getattr(self, name + "_img_lb"), scan, False)
            self.__draw_legend_symbol__(getattr(self, name + "_fit_img_lb"), fit, True)
        # with larger fonts the fixed sizes of the layout would cut off numbers and names
        for spinbox in self.nr_spinboxes.values():
            spinbox.setMaximumWidth(120)
            spinbox.setMinimumWidth(spinbox.fontMetrics().horizontalAdvance("0000") + 30)
        for label in self.findChildren(QLabel):
            if label.text().endswith(":"):
                label.setMinimumWidth(label.sizeHint().width() + 4)

    def __draw_legend_symbol__(self, label, color, line):
        '''
        Draws a dot or a line on the background colour of the plots.
        '''
        width, height = label.maximumWidth(), label.maximumHeight()
        pixmap = QPixmap(2 * width, 2 * height)
        pixmap.setDevicePixelRatio(2)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(self.theme["plot"]))
        painter.drawRoundedRect(QRectF(0, 0, width, height), 4, 4)
        if line:
            painter.setPen(QPen(QColor(color), 2.4))
            painter.drawLine(QPointF(4, height / 2), QPointF(width - 4, height / 2))
        else:
            painter.setBrush(QColor(color))
            painter.drawEllipse(QPointF(width / 2, height / 2), 5, 5)
        painter.end()
        label.setPixmap(pixmap)

    def __plot_datapoint__(self, index, direction):
        super().__plot_datapoint__(index, direction)
        for scatter in self.axes[direction].collections:
            old = to_hex(scatter.get_facecolor()[0])
            scatter.set_color(self.new_colors.get(old, old))
        for line in self.axes[direction].lines:
            line.set_color(self.new_colors.get(to_hex(line.get_color()), line.get_color()))
            line.set_linewidth(1.7)
        self.figure_canvas[direction].draw_idle()

class DesignPlot(MeasurementDataplot):
    '''
    The plot of the program. A single click selects a datapoint, a double click still opens
    the window with four datapoints.
    '''
    clicked = pyqtSignal(object, int)  # measurement and number of the datapoint
    changed = pyqtSignal()             # another quantity, axis or fit center

    def __init__(self, measurements, index_maps, labels, theme_key, colors):
        self.theme_key = theme_key
        self.colors = colors
        self.candidates = []  # datapoints below the last click
        self.marked = (None, 0)
        self.marker = None
        super().__init__(measurements, index_maps, labels)
        self.__resume_drawing__()

    def __init_widget__(self):
        super().__init_widget__()
        self.__pause_drawing__()

    def __pause_drawing__(self):
        '''
        The original draws after every step, which makes changing the design slow.
        '''
        self.figure_canvas.draw = lambda *args: None

    def __resume_drawing__(self):
        '''
        Draws once, as soon as the plot is visible.
        '''
        del self.figure_canvas.draw
        self.figure_canvas.draw_idle()

    def plot_measurement_data(self, measurement, index_map, label=None):
        # single plots use the colour of the measurement, comparisons one colour per line
        position = sum(hasattr(c, "index_map") for c in self.ax.collections)
        self.ax.set_prop_cycle(color=[self.colors[position % len(self.colors)]])
        super().plot_measurement_data(measurement, index_map, label)

    def __replot__(self):
        super().__replot__()
        self.marker = None
        self.mark(*self.marked)
        self.changed.emit()

    def plot_log_x(self, event):
        super().plot_log_x(event)
        self.changed.emit()

    def plot_log_y(self, event):
        super().plot_log_y(event)
        self.changed.emit()

    def settings(self) -> dict:
        '''
        The current quantity, axes and fit center.
        '''
        return {name: getattr(self, name) for name in PLOT_SETTINGS}

    def restore(self, settings : dict) -> None:
        '''
        Applies settings of the same plot in another design.
        '''
        if settings == self.settings():
            return
        for name, value in settings.items():
            setattr(self, name, value)
        (self.moment_T_action if self.temperature_dependent else self.moment_H_action).setChecked(True)
        (self.free_center_action if self.center_mode == "free" else self.fixed_center_action).setChecked(True)
        self.action_dic[self.magnetisation_mode].setChecked(True)
        self.inverse_action.setChecked(self.inverse)
        self.log_x_action.setChecked(self.log_x)
        self.log_y_action.setChecked(self.log_y)
        self.__pause_drawing__()
        self.__replot__()
        self.__resume_drawing__()

    def mark(self, measurement, index : int) -> None:
        '''
        Draws a ring around a datapoint, if it is shown in this plot.
        '''
        self.marked = (measurement, index)
        if self.marker is not None:
            self.marker.remove()
            self.marker = None
        for scatter in self.ax.collections:
            if getattr(scatter, "measurement", None) is measurement and measurement is not None:
                position = (scatter.index_map == index).nonzero()[0]
                if len(position) > 0:
                    x, y = scatter.get_offsets()[position[0]]
                    ring = THEMES[self.theme_key]["fits"][2]
                    self.marker = self.ax.scatter([x], [y], s=150, facecolors="none", edgecolors=ring, linewidths=2, zorder=5)
                    # needed by actionClick, the ring itself can not be clicked
                    self.marker.in_legend = False
                    break
        self.figure_canvas.draw_idle()

    def open_datapoints(self, measurement, index : int) -> None:
        '''
        Opens the window with four datapoints, starting at the given one.
        '''
        for shown, scatter in zip(self.measurements, [c for c in self.ax.collections if hasattr(c, "index_map")]):
            position = (scatter.index_map == index).nonzero()[0]
            if shown is measurement and len(position) > 0:
                dialog = DesignDatapointDialog(self, measurement, scatter.index_map, int(position[0]))
                self.dialogs.append(dialog)
                dialog.show()
                return

    def actionClick(self, event):
        if event.artist.in_legend:
            super().actionClick(event)
        elif event.mouseevent.button == 1:
            # several datapoints can be below the mouse, the closest one is meant
            pixels = self.ax.transData.transform(event.artist.get_offsets()[event.ind])
            distance = np.hypot(pixels[:, 0] - event.mouseevent.x, pixels[:, 1] - event.mouseevent.y)
            closest = np.argmin(distance)
            self.candidates.append((distance[closest], len(self.candidates), event.artist.measurement,
                                    int(event.artist.index_map[event.ind[closest]])))
            # overlapping curves send one event each, so the choice has to wait for all of them
            if len(self.candidates) == 1:
                QTimer.singleShot(0, lambda double=event.mouseevent.dblclick: self.__choose_candidate__(double))

    def __choose_candidate__(self, double_click):
        _, _, measurement, index = min(self.candidates)
        self.candidates = []
        if double_click:
            self.open_datapoints(measurement, index)
        else:
            self.clicked.emit(measurement, index)

class DesignSubWindow(MyQMdiSubWindow):
    '''
    Plot window which contains a DesignPlot.
    '''

    def __init__(self, measurements, collapsibles, index_maps, labels, theme_key, colors):
        QMdiSubWindow.__init__(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.measurement_dataplot = DesignPlot(measurements, index_maps, labels, theme_key, colors)
        self.setWidget(self.measurement_dataplot)
        self.setWindowTitle(measurements[0].name if len(measurements) == 1 else "Comparison")
        self.collapsibles = collapsibles
