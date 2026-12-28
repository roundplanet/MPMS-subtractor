# -*- coding: utf-8 -*-
"""
Starts the graphical user interface of the MPMS Subtractor: python gui_test.py

Created on Wed May 14 15:38:54 2025

@author: kaisjuli
"""

import ctypes
import os
import sys
import traceback

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMessageBox

from src.gui.main_window import MainWindow

# identifies the program in the Windows taskbar, has to match tools/install_shortcut.ps1
APP_ID : str = "JulianKaiser.MPMSSubtractor"

def show_error(error_type, error, trace) -> None:
    '''
    Shows unexpected errors in a dialog, because there is no console if the program is
    started by the shortcut. The program keeps running afterwards.
    '''
    text : str = "".join(traceback.format_exception(error_type, error, trace))
    if sys.stderr is not None:
        sys.stderr.write(text)
    msg = QMessageBox()
    msg.setIcon(QMessageBox.Icon.Critical)
    msg.setWindowTitle("MPMS Subtractor")
    msg.setText("An unexpected error occurred:\n{}: {}".format(error_type.__name__, error))
    msg.setDetailedText(text)
    msg.exec()

if __name__ == "__main__":
    if sys.platform == "win32":
        # without an own id the window would be grouped with other Python programs
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                         "src", "gui", "ui_files", "app_icon.ico")))
    sys.excepthook = show_error
    Window = MainWindow()
    Window.show()
    sys.exit(app.exec())
