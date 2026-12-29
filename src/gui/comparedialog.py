# -*- coding: utf-8 -*-
"""
Window to combine curves of one or several measurements in a common plot.
"""
import re

import numpy as np

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtWidgets import (QAbstractItemView, QButtonGroup, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                             QHBoxLayout, QHeaderView, QLineEdit, QListWidget, QListWidgetItem, QPushButton, QSplitter,
                             QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..data.curves import Curve, find_curves
from .measurementdataplot import MeasurementDataplot
from .theme import curve_color, legend_symbol, text_label, theme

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

class RangeDialog(QDialog):
    '''
    Selects datapoints by hand, if a curve was not recognised as wanted.
    '''

    def __init__(self, measurements, current, parent=None) -> None:
        '''
        Creates the inputs.

        Parameters
        ----------
        measurements : list[Measurement]
            The measurements which can be selected.
        current : Measurement
            The measurement which is selected first.

        '''
        super().__init__(parent)
        self.setWindowTitle("Add own range")
        self.measurements = measurements
        layout = QFormLayout(self)
        self.measurement_cb = QComboBox()
        self.measurement_cb.addItems([measurement.name for measurement in measurements])
        layout.addRow("Measurement", self.measurement_cb)
        self.limits = {}
        for name, unit in (("Temperature", " K"), ("Field", " Oe")):
            row = QHBoxLayout()
            self.limits[name] = QDoubleSpinBox(), QDoubleSpinBox()
            for box in self.limits[name]:
                box.setRange(-1e6, 1e6)
                box.setSuffix(unit)
                row.addWidget(box, 1)
            row.insertWidget(1, text_label("to"))
            layout.addRow(name, row)
        self.message_lb = text_label("", "muted")
        layout.addRow(self.message_lb)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        layout.addRow(self.buttons)
        self.measurement_cb.currentIndexChanged.connect(self.__fill_limits__)
        for boxes in self.limits.values():
            for box in boxes:
                box.valueChanged.connect(self.__show_number__)
        self.measurement_cb.setCurrentIndex([m is current for m in measurements].index(True))
        self.__fill_limits__()

    def __fill_limits__(self) -> None:
        '''
        Starts with the full range of the measurement.
        '''
        measurement = self.measurements[self.measurement_cb.currentIndex()]
        for name, values in (("Temperature", measurement.temperature), ("Field", measurement.field)):
            # the margin of 0.01 keeps the outermost points inside after rounding
            self.limits[name][0].setValue(np.min(values) - 0.01)
            self.limits[name][1].setValue(np.max(values) + 0.01)
        self.__show_number__()

    def __show_number__(self) -> None:
        '''
        Shows how many datapoints are inside of the range.
        '''
        number = len(self.entry().curve.indices)
        self.message_lb.setText("{} datapoints".format(number))
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(number > 0)

    def entry(self) -> CurveEntry:
        '''
        The selected datapoints.
        '''
        measurement = self.measurements[self.measurement_cb.currentIndex()]
        T, H = measurement.temperature, measurement.field
        (T_min, T_max), (H_min, H_max) = [[box.value() for box in self.limits[name]] for name in ("Temperature", "Field")]
        indices = np.flatnonzero((T >= T_min) & (T <= T_max) & (H >= H_min) & (H <= H_max))
        value = "" if len(indices) == 0 else range_text(T[indices], "K") + ", " + range_text(H[indices], "Oe")
        return CurveEntry(measurement, Curve("", indices), value)

class CompareDialog(QDialog):
    '''
    Lists the recognised curves of all measurements. The plot of the ticked curves is always
    up to date.

    Attributes
    ----------
    kind : str
        "T" if curves against the temperature are combined, "H" for the field.
    entries : list[tuple[QTreeWidgetItem, CurveEntry]]
        All curves.
    order : list[CurveEntry]
        The ticked curves in the order of the legend, also of the other kind.
    preview : MeasurementDataplot
        The plot with the selected quantity.

    '''

    def __init__(self, measurements, current=None, colors=None, parent=None) -> None:
        '''
        Recognises the curves and ticks those of the current measurement.

        Parameters
        ----------
        measurements : MeasurementContainer
            All opened measurements.
        current : Measurement | None
            The current measurement, by default the first one.
        colors : dict[int, int] | None
            The positions of the colours of the measurements in the theme, by their id.

        '''
        super().__init__(parent)
        self.setWindowTitle("Compare curves")
        self.setWindowFlag(Qt.WindowType.WindowMaximizeButtonHint)
        self.resize(1350, 820)
        # without any matching background scan there are no datapoints
        self.measurements = [measurement for measurement in measurements if len(measurement) > 0]
        self.current = current if any(m is current for m in self.measurements) else next(iter(self.measurements), None)
        self.colors = colors or {}
        self.entries = []
        self.order = []
        self.kind = "T"
        self.__create_widgets__()

        for measurement in self.measurements:
            for curve in find_curves(measurement.temperature, measurement.field):
                self.__add_entry__(CurveEntry(measurement, curve), measurement is self.current and curve.kind != "")
        own = [entry.curve for _, entry in self.entries if entry.measurement is self.current]
        nr_points = {kind: sum(len(curve.indices) for curve in own if curve.kind == kind) for kind in "TH"}
        self.set_kind("H" if nr_points["H"] > nr_points["T"] else "T")

    # ---- layout ----

    def __create_widgets__(self) -> None:
        '''
        Creates the list of curves, the legend and the plot.
        '''
        self.kind_buttons = {}
        kinds = QHBoxLayout()
        group = QButtonGroup(self)
        for kind in "TH":
            button = QPushButton()
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked, kind=kind: self.set_kind(kind))
            group.addButton(button)
            kinds.addWidget(button)
            self.kind_buttons[kind] = button

        self.search_le = QLineEdit()
        self.search_le.setPlaceholderText("Search, e.g. 100 Oe or part of the file name")
        self.search_le.setClearButtonEnabled(True)
        self.search_le.textChanged.connect(self.__search__)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(2)
        self.tree.setHeaderHidden(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.tree.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tree.setIndentation(18)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tree.itemChanged.connect(self.__ticked__)
        self.all_pb = QPushButton("Tick all")
        self.all_pb.setToolTip("Tick all curves which are shown in the list")
        self.all_pb.clicked.connect(lambda: self.tick_all(True))
        self.none_pb = QPushButton("Untick all")
        self.none_pb.clicked.connect(lambda: self.tick_all(False))
        self.range_pb = QPushButton("Add own range")
        self.range_pb.setToolTip("Select datapoints by temperature and field")
        self.range_pb.clicked.connect(self.add_range)
        self.range_pb.setEnabled(len(self.measurements) > 0)
        row = QHBoxLayout()
        for button in (self.all_pb, self.none_pb, self.range_pb):
            button.setAutoDefault(False)
            row.addWidget(button)

        self.legend_list = QListWidget()
        self.legend_list.setObjectName("legend")
        self.legend_list.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
        self.legend_list.itemChanged.connect(self.__renamed__)
        self.legend_list.model().rowsMoved.connect(self.__reordered__)

        curves, legend = QWidget(), QWidget()
        layout = QVBoxLayout(curves)
        layout.setContentsMargins(0, 0, 0, 6)
        layout.addWidget(text_label("Curves", bold=True))
        layout.addLayout(kinds)
        layout.addWidget(self.search_le)
        layout.addWidget(self.tree, 1)
        layout.addLayout(row)
        layout = QVBoxLayout(legend)
        layout.setContentsMargins(0, 6, 0, 0)
        layout.addWidget(text_label("Legend", bold=True))
        layout.addWidget(text_label("Double click to rename, drag to change the order", "muted"))
        layout.addWidget(self.legend_list, 1)
        left = QSplitter(Qt.Orientation.Vertical)
        left.addWidget(curves)
        left.addWidget(legend)
        left.setSizes([500, 250])
        left.setChildrenCollapsible(False)

        self.preview = MeasurementDataplot([], [])
        # the datapoints can be opened in the finished plot
        self.preview.open_datapoints = lambda measurement, index: None
        # the kind of the curves already selects the axis
        self.preview.moment_T_action.setVisible(False)
        self.preview.moment_H_action.setVisible(False)
        # changes the measurement itself, which is only possible in the finished plot
        self.preview.shift_actions.set_visible(False)
        self.quantity_pb = QPushButton("Quantity and axes")
        self.quantity_pb.setAutoDefault(False)
        self.quantity_pb.setMenu(self.preview.popMenu)
        # the plot reports missing sample properties to the console of its window
        self._console = self
        self.message_lb = text_label("", "muted")
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.open_pb = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.open_pb.setText("Open as plot")
        self.open_pb.setObjectName("primary")
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancel")
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        right = QWidget()
        layout = QVBoxLayout(right)
        layout.setContentsMargins(6, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(self.quantity_pb)
        row.addWidget(self.message_lb, 1)
        layout.addLayout(row)
        layout.addWidget(self.preview, 1)
        layout.addWidget(self.buttons)

        splitter = QSplitter()
        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([450, 900])
        splitter.setStretchFactor(1, 1)
        splitter.setChildrenCollapsible(False)
        QHBoxLayout(self).addWidget(splitter)

    def append(self, text : str) -> None:
        '''
        Shows a message of the plot.
        '''
        self.message_lb.setText(text.lstrip("> "))

    # ---- list of curves ----

    def __add_entry__(self, entry : CurveEntry, ticked : bool) -> None:
        '''
        Adds a curve below its measurement.
        '''
        self.tree.blockSignals(True)
        for index in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(index)
            if parent.data(0, ITEM_DATA) is entry.measurement:
                break
        else:
            parent = QTreeWidgetItem(self.tree, [entry.measurement.name])
            parent.setData(0, ITEM_DATA, entry.measurement)
            parent.setFirstColumnSpanned(True)
            # ticks all curves of the measurement
            parent.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
            font = parent.font(0)
            font.setBold(True)
            parent.setFont(0, font)
            parent.setExpanded(True)
        text = entry.value + (", " + entry.curve.direction if entry.curve.direction != "" else "")
        item = QTreeWidgetItem(parent, [text, entry.details()])
        item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable)
        item.setForeground(1, QColor(theme()["muted"]))
        item.setToolTip(1, item.text(1))
        item.setCheckState(0, Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked)
        self.entries.append((item, entry))
        self.tree.blockSignals(False)

    def set_kind(self, kind : str) -> None:
        '''
        Changes between curves against the temperature "T" and the field "H".
        '''
        self.kind = kind
        self.kind_buttons[kind].setChecked(True)
        for other, button in self.kind_buttons.items():
            number = sum(entry.curve.kind == other for _, entry in self.entries)
            button.setText("M({}): {} curve{}".format(other, number, "" if number == 1 else "s"))
        self.preview.temperature_dependent = kind == "T"
        self.__filter__()
        self.update_selection()

    def __filter__(self) -> None:
        '''
        Shows only the curves of the current kind which fit to the search text.
        '''
        text = self.search_le.text().strip()
        # "100 Oe" must not find "4100 Oe"
        pattern = re.compile((r"(?<![\d.-])" if text[:1].isdigit() else "") + re.escape(text), re.IGNORECASE)
        self.tree.blockSignals(True)
        for index in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(index)
            parent.setHidden(True)
        for item, entry in self.entries:
            visible = entry.curve.kind in (self.kind, "") and \
                (pattern.search(item.text(0)) or pattern.search(entry.measurement.name)) is not None
            item.setHidden(not visible)
            if visible:
                item.parent().setHidden(False)
        # Qt calculates the width without the box for the tick, which would cut off the text
        widths = [self.tree.fontMetrics().horizontalAdvance(item.text(0)) for item, _ in self.entries if not item.isHidden()]
        self.tree.setColumnWidth(0, max(widths, default=0) + 2 * self.tree.indentation() + 45)
        self.tree.blockSignals(False)

    def __search__(self) -> None:
        '''
        Updates the list after the search text was changed.
        '''
        self.__filter__()
        self.__update_measurement_ticks__()

    def __ticked__(self, item : QTreeWidgetItem, column : int) -> None:
        '''
        The tick of a measurement changes all of its shown curves. Curves of the other kind and
        single points are not changed, which is why Qt can not do this on its own.
        '''
        if item.parent() is None:
            self.tick_all(item.checkState(0) == Qt.CheckState.Checked, item)
        else:
            self.update_selection()

    def __update_measurement_ticks__(self) -> None:
        '''
        Shows if all, some or none of the shown curves of a measurement are ticked.
        '''
        self.tree.blockSignals(True)
        for index in range(self.tree.topLevelItemCount()):
            parent = self.tree.topLevelItem(index)
            states = {item.checkState(0) for item, entry in self.entries
                      if item.parent() is parent and not item.isHidden() and entry.curve.kind != ""}
            state = Qt.CheckState.Unchecked if len(states) == 0 else Qt.CheckState.PartiallyChecked
            parent.setCheckState(0, states.pop() if len(states) == 1 else state)
        self.tree.blockSignals(False)

    def tick_all(self, ticked : bool, parent : QTreeWidgetItem | None = None) -> None:
        '''
        Ticks or unticks all shown curves, but does not tick single points.

        Parameters
        ----------
        ticked : bool
            The new state.
        parent : QTreeWidgetItem | None
            The entry of a measurement to change only its curves.

        '''
        self.tree.blockSignals(True)
        for item, entry in self.entries:
            if not item.isHidden() and parent in (None, item.parent()) and not (ticked and entry.curve.kind == ""):
                item.setCheckState(0, Qt.CheckState.Checked if ticked else Qt.CheckState.Unchecked)
        self.tree.blockSignals(False)
        self.update_selection()

    def add_range(self) -> None:
        '''
        Asks for a range of temperature and field and adds it as a ticked curve.
        '''
        dialog = RangeDialog(self.measurements, self.current, self)
        if dialog.exec():
            self.__add_entry__(dialog.entry(), True)
            self.__filter__()
            self.update_selection()

    # ---- legend and plot ----

    def selected_entries(self) -> list[CurveEntry]:
        '''
        The ticked curves of the current kind in the order of the legend.
        '''
        return [entry for entry in self.order if entry.curve.kind in (self.kind, "")]

    def labels(self) -> list[str]:
        '''
        The legend entries: the constant temperature or field and, only where it is needed to
        distinguish the curves, also the measurement, the direction or a number.
        '''
        entries = self.selected_entries()
        several = len({id(entry.measurement) for entry in entries}) > 1
        automatic = [(short_name(entry.measurement) + ", " if several else "") + entry.value for entry in entries]
        directions = {text: {entry.curve.direction for entry, other in zip(entries, automatic) if other == text}
                      for text in automatic}
        automatic = [text + ", " + entry.curve.direction if len(directions[text]) > 1 and entry.curve.direction != "" else text
                     for entry, text in zip(entries, automatic)]
        numbered = [text + " ({})".format(automatic[:i + 1].count(text)) if automatic.count(text) > 1 else text
                    for i, text in enumerate(automatic)]
        return [text if entry.label is None else entry.label for entry, text in zip(entries, numbered)]

    def color_indices(self) -> list[int | float]:
        '''
        The colours of the curves: the ones of the measurements if there is one curve of each,
        otherwise different colours of the theme, or a gradient if these are not enough.
        '''
        entries = self.selected_entries()
        own = [self.colors.get(id(entry.measurement)) for entry in entries]
        if None not in own and len(set(own)) == len(own):
            return own
        if len(entries) <= len(theme()["curves"]):
            return list(range(len(entries)))
        return [i / (len(entries) - 1) for i in range(len(entries))]

    def update_selection(self) -> None:
        '''
        Updates the legend and the plot after another curve was ticked.
        '''
        self.__update_measurement_ticks__()
        ticked = [entry for item, entry in self.entries if item.checkState(0) == Qt.CheckState.Checked]
        # the order of the legend is kept and new curves are added at the end
        self.order = [entry for entry in self.order if entry in ticked] + [entry for entry in ticked if entry not in self.order]
        self.__update_plot__()

    def __update_plot__(self) -> None:
        '''
        Fills the legend list and draws the plot.
        '''
        entries, labels, colors = self.selected_entries(), self.labels(), self.color_indices()
        self.legend_list.blockSignals(True)
        self.legend_list.clear()
        for entry, label, color in zip(entries, labels, colors):
            item = QListWidgetItem(QIcon(legend_symbol(curve_color(color), False)), label)
            item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEditable |
                          Qt.ItemFlag.ItemIsDragEnabled)
            item.setData(ITEM_DATA, entry)
            self.legend_list.addItem(item)
        self.legend_list.blockSignals(False)
        self.message_lb.setText("" if len(entries) > 0 else "Tick the curves in the list")
        self.open_pb.setEnabled(len(entries) > 0)
        self.preview.set_curves([entry.measurement for entry in entries], [entry.curve.indices for entry in entries],
                                labels, colors)

    def __renamed__(self, item : QListWidgetItem) -> None:
        '''
        Uses the name of the user. An empty name brings back the automatic one.
        '''
        entry = item.data(ITEM_DATA)
        entry.label = item.text().strip() or None
        self.__update_later__()

    def __reordered__(self) -> None:
        '''
        Uses the new order of the legend list.
        '''
        moved = [self.legend_list.item(row).data(ITEM_DATA) for row in range(self.legend_list.count())]
        self.order = moved + [entry for entry in self.order if entry not in moved]
        self.__update_later__()

    def __update_later__(self) -> None:
        '''
        The list must not be filled again while it still handles the change of an item.
        '''
        QTimer.singleShot(0, self.__update_plot__)
