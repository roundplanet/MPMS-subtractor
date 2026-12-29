# -*- coding: utf-8 -*-
"""
Panel with the scans and the fit of the selected datapoint.
"""
import numpy as np

from PyQt6.QtCore import QEvent, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QMenu, QPushButton, QVBoxLayout,
                             QWidget)
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from ..calculation import gradiometer_function, gradiometer_function_fixed_center, subtract_background
from ..calculation.background_shift import MAX_SHIFT
from .shiftactions import ShiftActions
from .theme import text_label, theme

# time in ms without a new datapoint, longer than the time between two repeats of a held key
DRAW_DELAY : int = 60

class ShiftSpinBox(QDoubleSpinBox):
    '''
    Input of the shift. The up and down keys change its value instead of the datapoint.
    '''

    def __init__(self) -> None:
        super().__init__()
        self.setDecimals(2)
        self.setSingleStep(0.01)
        self.setRange(-10, 10)
        self.setSuffix(" mm")

    def event(self, event) -> bool:
        '''
        Reserves the keys, otherwise the shortcuts of the panel would receive them.
        '''
        if event.type() == QEvent.Type.ShortcutOverride and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            event.accept()
            return True
        return super().event(event)

class ScansPanel(QWidget):
    '''
    Shows the raw scans above and the subtracted signal with its fit below.

    Attributes
    ----------
    step_clicked : pyqtSignal
        The previous (-1) or the next (1) datapoint is wanted.
    compare_clicked : pyqtSignal
        The window with four datapoints is wanted.
    shift_changed : pyqtSignal
        The background of the measurement has to be moved to the given shift in mm.
    shift_toggled : pyqtSignal
        The results with (True) or without (False) the shift of the background are wanted.

    '''
    step_clicked = pyqtSignal(int)
    compare_clicked = pyqtSignal()
    shift_changed = pyqtSignal(float)
    shift_toggled = pyqtSignal(bool)

    def __init__(self) -> None:
        '''
        Creates an empty panel.
        '''
        super().__init__()
        # a click anywhere into the panel activates the arrow keys
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 0, 6, 6)
        frame = QFrame()
        frame.setObjectName("values")
        grid = QGridLayout(frame)
        self.values = {}
        for i, name in enumerate(("Temperature", "Field", "Moment", "Center")):
            grid.addWidget(text_label(name, "muted"), i // 2 * 2, i % 2)
            self.values[name] = text_label("", bold=True)
            grid.addWidget(self.values[name], i // 2 * 2 + 1, i % 2)
        layout.addWidget(frame)
        layout.addWidget(self.__create_shift_widget__())
        self.figure = Figure(layout="tight")
        self.figure_canvas = FigureCanvas(self.figure)
        layout.addWidget(self.figure_canvas, 1)
        self.measurement = None
        self.shown_shift = None
        self.popMenu = QMenu(self)
        self.shift_actions = ShiftActions(self.popMenu, lambda: [] if self.measurement is None else [self.measurement])
        self.shift_actions.toggled.connect(self.shift_toggled)
        self.figure_canvas.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.figure_canvas.customContextMenuRequested.connect(
            lambda position: self.popMenu.popup(self.figure_canvas.mapToGlobal(position)))
        row = QHBoxLayout()
        self.previous_pb = QPushButton("\u2039 Previous")
        self.previous_pb.clicked.connect(lambda: self.step_clicked.emit(-1))
        self.next_pb = QPushButton("Next \u203a")
        self.next_pb.clicked.connect(lambda: self.step_clicked.emit(1))
        self.compare_pb = QPushButton("Compare four")
        self.compare_pb.clicked.connect(self.compare_clicked)
        self.previous_pb.setToolTip("Previous datapoint (left or up arrow key)")
        self.next_pb.setToolTip("Next datapoint (right or down arrow key)")
        for button in (self.previous_pb, self.next_pb, self.compare_pb):
            row.addWidget(button)
        layout.addLayout(row)
        # Drawing is slow. If an arrow key is held down, it waits until the key is released, so
        # that the ring and the table move smoothly.
        self.draw_timer = QTimer(self)
        self.draw_timer.setSingleShot(True)
        self.draw_timer.setInterval(DRAW_DELAY)
        self.draw_timer.timeout.connect(self.__draw__)
        self.show_datapoint(None)

    def __create_shift_widget__(self) -> QFrame:
        '''
        Creates the input of the shift of the background.
        '''
        self.shift_widget = QFrame()
        self.shift_widget.setObjectName("values")
        grid = QGridLayout(self.shift_widget)
        grid.addWidget(text_label("Background shift", "muted"), 0, 0, 1, 3)
        self.shift_sb = ShiftSpinBox()
        self.shift_sb.lineEdit().returnPressed.connect(self.__apply_shift__)
        self.apply_pb = QPushButton("Apply")
        self.apply_pb.setToolTip("Move the background of all scans of this measurement and repeat the fits")
        self.apply_pb.clicked.connect(self.__apply_shift__)
        self.suggested_pb = QPushButton("Use suggested")
        self.suggested_pb.clicked.connect(self.__apply_suggested_shift__)
        for column, widget in enumerate((self.shift_sb, self.apply_pb, self.suggested_pb)):
            grid.addWidget(widget, 1, column)
        grid.setColumnStretch(0, 1)
        self.shift_lb = text_label("", "muted")
        self.shift_lb.setWordWrap(True)
        grid.addWidget(self.shift_lb, 2, 0, 1, 3)
        return self.shift_widget

    def __apply_shift__(self) -> None:
        '''
        Reports the entered shift.
        '''
        self.shift_changed.emit(self.shift_sb.value())

    def __apply_suggested_shift__(self) -> None:
        '''
        Reports the suggested shift.
        '''
        self.shift_changed.emit(self.measurement.suggested_shift)

    def __show_shift__(self) -> None:
        '''
        Shows the shift of the measurement and how it was suggested.
        '''
        measurement = self.measurement
        self.shift_widget.setVisible(measurement is not None and measurement.can_be_shifted)
        shown_shift = None if measurement is None else (id(measurement), measurement.background_shift, measurement.active_shift)
        # another datapoint must not remove a value which was not applied yet
        if self.shift_widget.isHidden() or shown_shift == self.shown_shift:
            self.shown_shift = shown_shift
            return
        self.shown_shift = shown_shift
        self.shift_sb.setValue(measurement.background_shift)
        estimate = measurement.shift_estimate
        if estimate is None:
            text = "No suggestion, there are no suitable scans above 50 K."
        elif estimate.recommended:
            text = "Suggested: {:+.2f} \u00b1 {:.2f} mm, misfit of the fit {:.1f} % \u2192 {:.1f} %.".format(
                estimate.shift, estimate.spread, 100 * estimate.misfit_before, 100 * estimate.misfit_after)
        elif estimate.at_limit:
            text = "No suggestion, the best shift is outside of the tested range of \u00b1{:.0f} mm.".format(MAX_SHIFT)
        else:
            text = "No shift needed, it would not clearly improve the fit."
        if measurement.has_shift and measurement.active_shift != measurement.background_shift:
            text += " The original data without the shift is shown."
        self.shift_lb.setText(text)

    def show_datapoint(self, measurement, index : int = 0, center_mode : str = "free") -> None:
        '''
        Shows the values of a datapoint and draws its scans after a short delay.

        Parameters
        ----------
        measurement : Measurement | None
            The measurement, None clears the panel.
        index : int
            The number of the datapoint.
        center_mode : str
            If the fit with a "free" or a "fixed" center is shown.

        '''
        self.draw_timer.start()
        self.measurement = measurement
        self.__show_shift__()
        self.drawn_data = None
        for button in (self.previous_pb, self.next_pb, self.compare_pb):
            button.setEnabled(measurement is not None)
        if measurement is None:
            for label in self.values.values():
                label.setText("\u2013")
            return

        datapoint = measurement[index]
        sample, background, result = datapoint.sample_rdp, datapoint.background_rdp, datapoint.datapoint_result
        coils = measurement.constants["COIL_RADIUS"], measurement.constants["COIL_DISTANCE"]
        if center_mode == "free":
            moment, center = result["moment"], result["fit_coeff"][3]
            fit, coefficients = gradiometer_function(*coils), result["fit_coeff"]
        else:
            moment, center = result["moment_fixed_ctr"], result["fixed_ctr"]
            fit, coefficients = gradiometer_function_fixed_center(center, *coils), result["fit_fixed_ctr_coeff"]
        self.values["Temperature"].setText("{:.2f} K".format(sample.temperature))
        self.values["Field"].setText("{:.1f} Oe".format(sample.field))
        self.values["Moment"].setText("{:.3e} emu".format(moment))
        self.values["Center"].setText("{:.2f} ({})".format(center, center_mode))
        self.drawn_data = sample, background, fit, coefficients

    def __draw__(self) -> None:
        '''
        Draws the scans of the shown datapoint in the colours of the current theme.
        '''
        self.figure.clear()
        self.figure.set_facecolor(theme()["plot"])
        if self.drawn_data is None:
            self.figure_canvas.draw_idle()
            return
        sample, background, fit, coefficients = self.drawn_data
        scans = theme()["scans"]
        raw, subtracted = self.figure.subplots(2, 1)
        raw.scatter(sample.raw_position, sample.raw_voltage, s=9, color=scans[0], label="sample")
        x, y = sample.raw_position, sample.raw_voltage
        if background is not None:
            raw.scatter(background.raw_position, background.raw_voltage, s=9, color=scans[1], label="background")
            x, y = subtract_background(sample, background)
        subtracted.scatter(x, y, s=9, color=scans[2], label="sample" if background is None else "subtracted")
        position = np.linspace(np.min(x), np.max(x), 300)
        subtracted.plot(position, fit(position, *coefficients), color=theme()["fits"][0], lw=2, label="dipole fit")
        raw.set_title("Raw scans", loc="left")
        subtracted.set_title("Fit" if background is None else "Without background", loc="left")
        subtracted.set_xlabel("position")
        for ax in (raw, subtracted):
            ax.set_ylabel("voltage [V]")
            ax.legend(frameon=False)
        self.figure_canvas.draw_idle()
