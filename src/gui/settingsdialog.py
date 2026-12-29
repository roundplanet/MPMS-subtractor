# -*- coding: utf-8 -*-
"""
Window with the settings of the program. Changes are applied and stored immediately.
"""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QButtonGroup, QDialog, QDialogButtonBox, QHBoxLayout, QListWidget, QPushButton,
                             QStackedWidget, QVBoxLayout, QWidget)

from .settings import get_setting
from .theme import text_label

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
        self.resize(620, 380)
        self.page_list = QListWidget()
        self.page_list.setFixedWidth(170)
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
        self.page_list.setCurrentRow(0)

    def add_page(self, title : str, page : QWidget) -> None:
        '''
        Adds a page to the list.
        '''
        self.page_list.addItem(title)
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
