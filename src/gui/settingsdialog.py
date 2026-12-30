# -*- coding: utf-8 -*-
"""
Window with the settings of the program. Changes are stored immediately. Changed values of the
calculation are applied to the opened measurements when the window is closed.
"""
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtWidgets import (QButtonGroup, QDialog, QDialogButtonBox, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QListWidget,
                             QMessageBox, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from ..parameters import GROUPS, Group, Parameter, current, snapshot
from .settings import get_setting, store_parameter
from .theme import text_label

class ParameterBox(QDoubleSpinBox):
    '''
    The input of a parameter. The mouse wheel scrolls the page and does not change the value.
    '''

    def __init__(self, parameter : Parameter) -> None:
        '''
        Shows the current value.
        '''
        super().__init__()
        self.parameter = parameter
        self.setDecimals(parameter.decimals)
        self.setRange(parameter.minimum, parameter.maximum)
        self.setStepType(QDoubleSpinBox.StepType.AdaptiveDecimalStepType if parameter.decimals > 0
                         else QDoubleSpinBox.StepType.DefaultStepType)
        self.setSuffix(" " + parameter.unit if parameter.unit != "" else "")
        # the value is complete after Enter or after leaving the input
        self.setKeyboardTracking(False)
        self.setGroupSeparatorShown(False)
        self.setMinimumWidth(190)
        self.setToolTip(parameter.explanation)
        self.setValue(getattr(current, parameter.name))

    def textFromValue(self, value : float) -> str:
        '''
        Leaves out zeros at the end.
        '''
        text, point = super().textFromValue(value), self.locale().decimalPoint()
        return text.rstrip("0").rstrip(point) if point in text else text

    def wheelEvent(self, event) -> None:
        event.ignore()

class SettingsDialog(QDialog):
    '''
    Shows a list of pages on the left and the selected page on the right. To add a page,
    write a method which returns its widget and call add_page with it.

    Attributes
    ----------
    main_window : MainWindow
        The window which applies the settings.

    '''

    def __init__(self, main_window) -> None:
        '''
        Creates all pages.
        '''
        super().__init__(main_window)
        self.main_window = main_window
        self.setWindowTitle("Settings")
        self.resize(860, 620)
        self.old_parameters = snapshot()
        self.boxes = {}
        self.page_list = QListWidget()
        self.page_list.setFixedWidth(190)
        self.pages = QStackedWidget()
        self.page_list.currentRowChanged.connect(self.pages.setCurrentIndex)
        button_box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        button_box.rejected.connect(self.reject)
        right = QVBoxLayout()
        right.setContentsMargins(20, 16, 16, 14)
        right.addWidget(self.pages, 1)
        right.addWidget(button_box)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.page_list)
        layout.addLayout(right, 1)

        self.add_page("Appearance", self.__create_appearance_page__())
        for group in GROUPS:
            self.add_page(group.title, self.__create_parameter_page__(group))
        self.page_list.setCurrentRow(0)

    def add_page(self, title : str, page : QWidget) -> None:
        '''
        Adds a page to the list.
        '''
        self.page_list.addItem(title)
        # Qt calculates the height without the padding of the style sheet, the entries would overlap
        self.page_list.item(self.page_list.count() - 1).setSizeHint(QSize(0, self.fontMetrics().height() + 18))
        self.pages.addWidget(page)

    def __create_appearance_page__(self) -> QWidget:
        '''
        Page to choose between the light and the dark theme.
        '''
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        layout.addWidget(text_label("Theme", bold=True))
        layout.addWidget(text_label("Colours of the windows and the plots", "muted"))
        row = QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 0)
        self.theme_buttons = {}
        group = QButtonGroup(page)
        for name, text in (("light", "Light"), ("dark", "Dark")):
            button = QPushButton(text)
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setMinimumSize(110, 36)
            button.setChecked(get_setting("appearance/theme") == name)
            button.clicked.connect(lambda checked, n=name: self.main_window.set_theme(n))
            group.addButton(button)
            row.addWidget(button)
            self.theme_buttons[name] = button
        row.addStretch()
        layout.addLayout(row)
        return page

    def __create_parameter_page__(self, group : Group) -> QWidget:
        '''
        Page with the parameters of one group. Changed values are bold.
        '''
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(text_label(group.title, bold=True))
        explanation = text_label(group.explanation, "muted")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)
        content = QWidget()
        grid = QGridLayout(content)
        grid.setContentsMargins(12, 10, 12, 10)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        reset_pb = QPushButton("Reset this page")
        boxes = []

        def update_page() -> None:
            '''
            Highlights the changed values.
            '''
            for box, label in boxes:
                font = label.font()
                font.setBold(getattr(current, box.parameter.name) != box.parameter.default)
                label.setFont(font)
            reset_pb.setEnabled(any(getattr(current, box.parameter.name) != box.parameter.default for box, _ in boxes))

        def change(box : ParameterBox) -> None:
            '''
            Stores a new value.
            '''
            store_parameter(box.parameter.name, box.value())
            update_page()

        def reset() -> None:
            '''
            Uses the defaults of this page again.
            '''
            for box, _ in boxes:
                # the default can have more decimals than the input
                box.blockSignals(True)
                box.setValue(box.parameter.default)
                box.blockSignals(False)
                store_parameter(box.parameter.name, box.parameter.default)
            update_page()

        for row, parameter in enumerate(group.parameters):
            box = ParameterBox(parameter)
            label = text_label(parameter.label)
            label.setToolTip(parameter.explanation)
            grid.addWidget(label, row, 0)
            grid.addWidget(box, row, 1)
            default = text_label("default: " + box.textFromValue(parameter.default), "muted")
            grid.addWidget(default, row, 2)
            box.valueChanged.connect(lambda value, box=box: change(box))
            boxes.append((box, label))
            self.boxes[parameter.name] = box
        grid.setRowStretch(len(group.parameters), 1)
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setWidget(content)
        layout.addWidget(scroll_area, 1)
        reset_pb.setAutoDefault(False)
        reset_pb.clicked.connect(reset)
        row = QHBoxLayout()
        row.addWidget(text_label("The mouse shows an explanation of each value", "muted"), 1)
        row.addWidget(reset_pb)
        layout.addLayout(row)
        update_page()
        return page

    def confirm_recalculation(self) -> bool:
        '''
        Asks if the opened measurements should be calculated again.
        '''
        answer = QMessageBox.question(self, "Settings", "Calculate the opened measurements again with the changed settings?\n\n"
                                      "Otherwise the settings are used for files which are opened from now on.")
        return answer == QMessageBox.StandardButton.Yes

    def done(self, result : int) -> None:
        '''
        Applies changed values of the calculation to the opened measurements.
        '''
        for box in self.boxes.values():
            # finishes an input which is still edited
            box.interpretText()
        changed = {needs_calculation: any(getattr(current, parameter.name) != getattr(self.old_parameters, parameter.name)
                                          for group in GROUPS if group.needs_calculation == needs_calculation
                                          for parameter in group.parameters) for needs_calculation in (True, False)}
        super().done(result)
        if changed[False]:
            self.main_window.update_curves()
        if changed[True] and len(self.main_window.measurements) > 0 and self.confirm_recalculation():
            self.main_window.recalculate_measurements()
