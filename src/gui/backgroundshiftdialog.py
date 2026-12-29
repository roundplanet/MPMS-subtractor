# -*- coding: utf-8 -*-
"""
Dialog to enter the shift of the background of a measurement.
"""
from PyQt6.QtWidgets import QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout, QPushButton, QVBoxLayout

from ..calculation import estimate_background_shift
from .theme import text_label

class BackgroundShiftDialog(QDialog):
    '''
    Asks for the shift and suggests a value. The measurement itself is not changed.

    Attributes
    ----------
    measurement : Measurement
        The measurement whose background is shifted.
    shift_sb : QDoubleSpinBox
        The shift in mm.
    result_lb : QLabel
        Explains the suggested value.

    '''

    def __init__(self, measurement, parent=None) -> None:
        '''
        Shows the current shift.

        Parameters
        ----------
        measurement : Measurement
            The measurement whose background is shifted.

        '''
        super().__init__(parent)
        self.measurement = measurement
        self.setWindowTitle("Background shift")
        self.setMinimumWidth(440)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 16, 14)
        layout.setSpacing(8)
        description = text_label("Moves the background along the scan before it is subtracted, e.g. if a pressure cell was "
                                 "mounted at a different height. The shift is used for all scans of this measurement. "
                                 "The raw data files are not changed.", "muted")
        description.setWordWrap(True)
        layout.addWidget(description)
        row = QHBoxLayout()
        row.addWidget(text_label("Shift", bold=True))
        self.shift_sb = QDoubleSpinBox()
        self.shift_sb.setDecimals(2)
        self.shift_sb.setSingleStep(0.01)
        self.shift_sb.setRange(-10, 10)
        self.shift_sb.setSuffix(" mm")
        self.shift_sb.setValue(measurement.background_shift)
        row.addWidget(self.shift_sb, 1)
        self.suggest_pb = QPushButton("Suggest")
        self.suggest_pb.setAutoDefault(False)
        self.suggest_pb.clicked.connect(self.__suggest__)
        row.addWidget(self.suggest_pb)
        layout.addLayout(row)
        self.result_lb = text_label("")
        self.result_lb.setWordWrap(True)
        self.result_lb.setMinimumHeight(4 * self.result_lb.fontMetrics().lineSpacing())
        layout.addWidget(self.result_lb, 1)
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        button_box.button(QDialogButtonBox.StandardButton.Ok).setText("Apply")
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def __suggest__(self) -> None:
        '''
        Estimates the shift. The value is only filled in if it clearly improves the fit.
        '''
        result = estimate_background_shift(self.measurement, self.measurement.constants)
        if result is None:
            self.result_lb.setText("No suggestion: there are no suitable scans with a background above 50 K. A value "
                                   "from another measurement with the same mounting can be entered.")
            return
        text = "Best shift: {:+.2f} \u00b1 {:.2f} mm, from {} scans above 50 K.\nMisfit of the dipole fit: {:.1f} % \u2192 {:.1f} % of the signal.\n".format(
            result.shift, result.spread, result.nr_scans, 100 * result.misfit_before, 100 * result.misfit_after)
        if result.recommended:
            self.shift_sb.setValue(result.shift)
            text += "The value was filled in. Press Apply to use it."
        elif result.at_limit:
            text += "Not filled in: the best value is at the limit of the tested range."
        else:
            text += "Not filled in: a shift is not needed or not well defined."
        self.result_lb.setText(text)
