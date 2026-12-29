# -*- coding: utf-8 -*-
"""
Table with all datapoints of a measurement.
"""
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import QAbstractItemView, QHeaderView, QTableWidget, QTableWidgetItem

COLUMNS : list[str] = ["T [K]", "H [Oe]", "M free [emu]", "M fixed [emu]", "Ampl. [V]",
                       "Center", "Drift", "Jump corr."]

class DatapointTable(QTableWidget):
    '''
    The rows are numbered like the datapoints, so the first one is 0.

    Attributes
    ----------
    datapoint_clicked : pyqtSignal
        The user selected the row of the datapoint with this number.

    '''
    datapoint_clicked = pyqtSignal(int)

    def __init__(self) -> None:
        '''
        Creates an empty table.
        '''
        super().__init__(0, len(COLUMNS))
        self.setHorizontalHeaderLabels(COLUMNS)
        self.setAlternatingRowColors(True)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.verticalHeader().setDefaultSectionSize(self.fontMetrics().height() + 8)
        self.currentCellChanged.connect(self.__row_changed__)

    def __row_changed__(self, row : int, column : int, old_row : int, old_column : int) -> None:
        '''
        Reports a new row, but not a new column in the same row.
        '''
        if row >= 0 and row != old_row:
            self.datapoint_clicked.emit(row)

    def show_measurement(self, measurement) -> None:
        '''
        Lists all datapoints of a measurement, None clears the table.
        '''
        self.blockSignals(True)
        self.clearSelection()
        self.setRowCount(0 if measurement is None else len(measurement))
        self.setVerticalHeaderLabels([str(i) for i in range(self.rowCount())])
        for i in range(self.rowCount()):
            datapoint = measurement[i]
            sample, background, result = datapoint.sample_rdp, datapoint.background_rdp, datapoint.datapoint_result
            jump = sample.jump_corrected or (background is not None and background.jump_corrected)
            amplitude, _, drift, center = result["fit_coeff"]
            for j, text in enumerate(("{:.3f}".format(sample.temperature), "{:.1f}".format(sample.field),
                                      "{:.4e}".format(result["moment"]), "{:.4e}".format(result["moment_fixed_ctr"]),
                                      "{:.3f}".format(amplitude), "{:.2f}".format(center), "{:.2e}".format(drift),
                                      "yes" if jump else "")):
                item = QTableWidgetItem(text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.setItem(i, j, item)
        self.blockSignals(False)

    def select_datapoint(self, index : int) -> None:
        '''
        Selects the row of a datapoint without reporting it.
        '''
        self.blockSignals(True)
        self.setCurrentCell(index, 0)
        self.blockSignals(False)
        self.scrollToItem(self.item(index, 0))
