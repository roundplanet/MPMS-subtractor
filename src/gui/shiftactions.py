# -*- coding: utf-8 -*-
"""
Menu entries to switch between the results with and without the shift of the background.
"""
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QActionGroup

class ShiftActions(QObject):
    '''
    Adds the entries "no shift" and "shift applied" to a menu.

    Attributes
    ----------
    toggled : pyqtSignal
        The results with (True) or without (False) the shift are wanted.

    '''
    toggled = pyqtSignal(bool)

    def __init__(self, menu, get_measurements) -> None:
        '''
        Adds the entries to the end of the menu.

        Parameters
        ----------
        menu : QMenu
            The context menu of a plot.
        get_measurements : callable
            Returns the measurements which are shown when the menu is opened.

        '''
        super().__init__(menu)
        self.get_measurements = get_measurements
        self.no_shift_action = menu.addAction("no shift (original data)")
        self.shift_action = menu.addAction("shift applied (corrected data)")
        group = QActionGroup(self)
        for action, applied in ((self.no_shift_action, False), (self.shift_action, True)):
            action.setCheckable(True)
            action.triggered.connect(lambda checked, applied=applied: self.toggled.emit(applied))
            group.addAction(action)
        menu.aboutToShow.connect(self.update_state)

    def set_visible(self, visible : bool) -> None:
        '''
        Shows or hides both entries.
        '''
        self.no_shift_action.setVisible(visible)
        self.shift_action.setVisible(visible)

    def update_state(self) -> None:
        '''
        Ticks the shown results. Without a shift there is nothing to choose.
        '''
        shifted = [measurement for measurement in self.get_measurements() if measurement.has_shift]
        self.shift_action.setEnabled(len(shifted) > 0)
        applied = any(measurement.active_shift == measurement.background_shift for measurement in shifted)
        (self.shift_action if applied else self.no_shift_action).setChecked(True)
