# -*- coding: utf-8 -*-
"""
Panel with the scans and the fit of the selected datapoint.
"""
import numpy as np

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure

from ..calculation import gradiometer_function, gradiometer_function_fixed_center, subtract_background
from .theme import text_label, theme

class ScansPanel(QWidget):
    '''
    Shows the raw scans above and the subtracted signal with its fit below.

    Attributes
    ----------
    step_clicked : pyqtSignal
        The previous (-1) or the next (1) datapoint is wanted.
    compare_clicked : pyqtSignal
        The window with four datapoints is wanted.

    '''
    step_clicked = pyqtSignal(int)
    compare_clicked = pyqtSignal()

    def __init__(self) -> None:
        '''
        Creates an empty panel.
        '''
        super().__init__()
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
        self.figure = Figure(layout="tight")
        self.figure_canvas = FigureCanvas(self.figure)
        layout.addWidget(self.figure_canvas, 1)
        row = QHBoxLayout()
        self.previous_pb = QPushButton("\u2039 Previous")
        self.previous_pb.clicked.connect(lambda: self.step_clicked.emit(-1))
        self.next_pb = QPushButton("Next \u203a")
        self.next_pb.clicked.connect(lambda: self.step_clicked.emit(1))
        self.compare_pb = QPushButton("Compare four\u2026")
        self.compare_pb.clicked.connect(self.compare_clicked)
        for button in (self.previous_pb, self.next_pb, self.compare_pb):
            row.addWidget(button)
        layout.addLayout(row)
        self.show_datapoint(None)

    def show_datapoint(self, measurement, index : int = 0, center_mode : str = "free") -> None:
        '''
        Draws a datapoint in the colours of the current theme.

        Parameters
        ----------
        measurement : Measurement | None
            The measurement, None clears the panel.
        index : int
            The number of the datapoint.
        center_mode : str
            If the fit with a "free" or a "fixed" center is shown.

        '''
        self.figure.clear()
        self.figure.set_facecolor(theme()["plot"])
        for button in (self.previous_pb, self.next_pb, self.compare_pb):
            button.setEnabled(measurement is not None)
        if measurement is None:
            for label in self.values.values():
                label.setText("\u2013")
            self.figure_canvas.draw_idle()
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
