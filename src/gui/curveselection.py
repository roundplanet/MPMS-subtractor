# -*- coding: utf-8 -*-
"""
The recognised curves of the measurements with their names, and the menu to select which
curves of a single measurement are shown in its plot.
"""
import re

import numpy as np

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QAbstractItemView, QButtonGroup, QHBoxLayout, QHeaderView, QMenu, QPushButton, QTreeWidget,
                             QTreeWidgetItem, QVBoxLayout, QWidget, QWidgetAction)

from ..data.curves import Curve, find_curves
from .theme import text_label, theme

ITEM_DATA = Qt.ItemDataRole.UserRole

def number_text(value : float) -> str:
    '''
    Writes a temperature or a field without the small deviations from its setpoint.
    '''
    if abs(value) >= 10000:
        value = round(value, -1)
    elif abs(value) >= 20:
        value = round(value)
    text = "{:.2f}".format(value) if abs(value) < 20 else "{:.0f}".format(value)
    # 2.00 and 1.99 are both 2
    if abs(value) < 20 and abs(value - round(value)) < 0.015:
        text = "{:.0f}".format(value)
    return "0" if text in ("-0", "-0.00") else text.rstrip("0") if "." in text else text

def range_text(values : np.ndarray, unit : str) -> str:
    '''
    Writes the smallest and largest value, or only one if they are the same.
    '''
    low, high = number_text(np.min(values)), number_text(np.max(values))
    return "{} {}".format(low, unit) if low == high else "{} to {} {}".format(low, high, unit)

def short_name(measurement) -> str:
    '''
    The name of a measurement without the file extension.
    '''
    return re.sub(r"(\.rw)?\.dat$|(\.dc)?\.raw$", "", measurement.name)

class CurveEntry:
    '''
    A curve in the list.

    Attributes
    ----------
    measurement : Measurement
        The measurement of the curve.
    curve : Curve
        The datapoints of the curve.
    value : str
        The constant temperature or field, or the description of a range selected by hand.
    label : str | None
        The legend entry written by the user, None for the automatic one.

    '''
    def __init__(self, measurement, curve : Curve, value : str = "") -> None:
        self.measurement = measurement
        self.curve = curve
        self.value = value or {"T": number_text(curve.constant) + " Oe", "H": number_text(curve.constant) + " K",
                               "": "Single points"}[curve.kind]
        self.label = None

    def details(self) -> str:
        '''
        The range and the number of datapoints.
        '''
        T = self.measurement.temperature_subset(self.curve.indices)
        H = self.measurement.field_subset(self.curve.indices)
        parts = [range_text(H, "Oe")] if self.curve.kind == "H" else [range_text(T, "K")]
        # the temperature was not stable, e.g. while helium was refilled
        if self.curve.kind == "H" and np.ptp(T) > max(0.2, 0.04 * self.curve.constant):
            parts.append("at " + range_text(T, "K"))
        return ", ".join(parts + ["{} points".format(len(self.curve.indices))])

def curve_labels(entries : list[CurveEntry]) -> list[str]:
    '''
    The legend entries: the constant temperature or field and, only where it is needed to
    distinguish the curves, also the measurement, the direction or a number.
    '''
    several = len({id(entry.measurement) for entry in entries}) > 1
    automatic = [(short_name(entry.measurement) + ", " if several else "") + entry.value for entry in entries]
    directions = {text: {entry.curve.direction for entry, other in zip(entries, automatic) if other == text}
                  for text in automatic}
    automatic = [text + ", " + entry.curve.direction if len(directions[text]) > 1 and entry.curve.direction != "" else text
                 for entry, text in zip(entries, automatic)]
    numbered = [text + " ({})".format(automatic[:i + 1].count(text)) if automatic.count(text) > 1 else text
                for i, text in enumerate(automatic)]
    return [text if entry.label is None else entry.label for entry, text in zip(entries, numbered)]

def distinct_colors(number : int) -> list[int | float]:
    '''
    Different colours of the theme, or a gradient if these are not enough. See curve_color.
    '''
    if number <= len(theme()["curves"]):
        return list(range(number))
    return [i / (number - 1) for i in range(number)]

class CurveButton(QPushButton):
    '''
    Opens the list of the curves of a measurement, which stays open while curves are ticked.
    Without any tick all datapoints are shown.

    Attributes
    ----------
    measurement : Measurement
        The measurement with the curves.
    kind : str
        "T" if curves against the temperature are listed, "H" for the field.
    entries : list[tuple[QTreeWidgetItem, CurveEntry]]
        All curves, also of the other kind.
    selection_changed : pyqtSignal
        Other curves have to be shown.
    kind_clicked : pyqtSignal
        The user wants to plot against the temperature "T" or the field "H".

    '''
    selection_changed = pyqtSignal()
    kind_clicked = pyqtSignal(str)

    def __init__(self, measurement) -> None:
        '''
        Creates the list.
        '''
        super().__init__()
        self.measurement = measurement
        self.kind = "T"
        self.entries = []
        self.setToolTip("Select the curves which are shown")
        # the arrow keys belong to the datapoints
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(8, 6, 8, 8)
        self.kind_buttons = {}
        row, group = QHBoxLayout(), QButtonGroup(self)
        for kind in "TH":
            button = QPushButton()
            button.setCheckable(True)
            button.clicked.connect(lambda checked, kind=kind: self.kind_clicked.emit(kind))
            group.addButton(button)
            row.addWidget(button)
            self.kind_buttons[kind] = button
        layout.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(False)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tree.setMinimumSize(430, 260)
        self.tree.itemChanged.connect(self.__ticked__)
        layout.addWidget(self.tree)
        row = QHBoxLayout()
        self.every_pb = QPushButton("Tick all curves")
        self.every_pb.clicked.connect(lambda: self.tick_all(True))
        self.none_pb = QPushButton("Show all datapoints")
        self.none_pb.clicked.connect(lambda: self.tick_all(False))
        row.addWidget(self.every_pb)
        row.addWidget(self.none_pb)
        layout.addLayout(row)
        layout.addWidget(text_label("Without a tick, all datapoints are shown", "muted"))
        menu = QMenu(self)
        action = QWidgetAction(menu)
        action.setDefaultWidget(content)
        menu.addAction(action)
        self.setMenu(menu)
        self.update_curves()

    def update_curves(self) -> None:
        '''
        Recognises the curves again, e.g. after another background was selected. The ticks are
        kept for curves with the same name.
        '''
        ticked = {(entry.curve.kind, item.text(0)) for item, entry in self.entries
                  if item.checkState(0) == Qt.CheckState.Checked}
        self.tree.blockSignals(True)
        self.tree.clear()
        self.entries = []
        curves = find_curves(self.measurement.temperature, self.measurement.field) if len(self.measurement) > 0 else []
        entries = [CurveEntry(self.measurement, curve) for curve in curves]
        names = {}
        for kind in ("T", "H", ""):
            same = [entry for entry in entries if entry.curve.kind == kind]
            names.update({id(entry): name for entry, name in zip(same, curve_labels(same))})
        for entry in entries:
            item = QTreeWidgetItem(self.tree, [names[id(entry)], entry.details()])
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            item.setToolTip(1, item.text(1))
            checked = (entry.curve.kind, item.text(0)) in ticked
            item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
            self.entries.append((item, entry))
        self.tree.blockSignals(False)
        self.set_kind(self.kind)
        self.update_theme()

    def set_kind(self, kind : str) -> None:
        '''
        Lists the curves against the temperature "T" or the field "H".
        '''
        self.kind = kind
        self.kind_buttons[kind].setChecked(True)
        for other, button in self.kind_buttons.items():
            number = sum(entry.curve.kind == other for _, entry in self.entries)
            button.setText("M({}): {} curve{}".format(other, number, "" if number == 1 else "s"))
        for item, entry in self.entries:
            item.setHidden(entry.curve.kind not in (kind, ""))
        # Qt calculates the width without the box for the tick, which would cut off the text
        widths = [self.tree.fontMetrics().horizontalAdvance(item.text(0)) for item, _ in self.entries if not item.isHidden()]
        self.tree.setColumnWidth(0, max(widths, default=0) + 50)
        self.__update_text__()

    def selected_entries(self) -> list[CurveEntry]:
        '''
        The ticked curves of the current kind.
        '''
        return [entry for item, entry in self.entries
                if entry.curve.kind in (self.kind, "") and item.checkState(0) == Qt.CheckState.Checked]

    def tick_all(self, ticked : bool) -> None:
        '''
        Ticks or unticks all listed curves, but does not tick single points.
        '''
        self.tree.blockSignals(True)
        for item, entry in self.entries:
            if not item.isHidden() and not (ticked and entry.curve.kind == ""):
                item.setCheckState(0, Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked)
        self.tree.blockSignals(False)
        self.__ticked__()

    def __ticked__(self, *args) -> None:
        '''
        Shows the new selection.
        '''
        self.__update_text__()
        self.selection_changed.emit()

    def __update_text__(self) -> None:
        '''
        Writes the number of shown curves on the button.
        '''
        number = len(self.selected_entries())
        total = sum(entry.curve.kind in (self.kind, "") for _, entry in self.entries)
        self.setText("Curves: all datapoints" if number == 0 else "Curves: {} of {}".format(number, total))

    def update_theme(self) -> None:
        '''
        Uses the colours of the current theme.
        '''
        self.tree.blockSignals(True)
        for item, _ in self.entries:
            item.setForeground(1, QColor(theme()["muted"]))
        self.tree.blockSignals(False)
