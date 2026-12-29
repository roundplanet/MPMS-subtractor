# -*- coding: utf-8 -*-
"""
Window with the progress while measurements are loaded.
"""
import os
import time

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QProgressDialog

# the window appears if loading is expected to take longer than this time in ms
MINIMUM_DURATION : int = 700
# time in s between two updates of the window, because each one takes a little time itself
UPDATE_INTERVAL : float = 0.05

class LoadingCancelled(Exception):
    '''
    The user pressed Cancel.
    '''

class LoadingDialog(QProgressDialog):
    '''
    Shows the progress of one or several files. The dialog is passed to Measurement as the
    function which reports the progress. It is used as "with LoadingDialog(...) as progress",
    so that it is also closed after an error.

    Attributes
    ----------
    filenames : list[str]
        The files which are loaded.
    sizes : list[int]
        The sizes of the files. Large files get a larger part of the progress bar.
    index : int
        The position of the current file.

    '''

    def __init__(self, filenames : list[str], parent=None) -> None:
        '''
        Prepares the window. It stays invisible if everything is loaded quickly.

        Parameters
        ----------
        filenames : list[str]
            The files which are loaded.

        '''
        super().__init__("", "Cancel", 0, 1000, parent)
        self.filenames = filenames
        self.sizes = [max(1, os.path.getsize(filename)) if os.path.exists(filename) else 1 for filename in filenames]
        self.index = 0
        self.last_update = 0.0
        self.setWindowTitle("Loading")
        # the main window can not be used until everything is loaded
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setMinimumDuration(MINIMUM_DURATION)
        self.setMinimumWidth(460)
        self.setAutoClose(False)
        self.setAutoReset(False)
        self.start_file(0)

    def __enter__(self):
        return self

    def __exit__(self, error_type, error, trace) -> None:
        # does not count as a press of Cancel
        self.blockSignals(True)
        self.close()
        self.deleteLater()

    def start_file(self, index : int) -> None:
        '''
        Continues with another file.

        Parameters
        ----------
        index : int
            The position of the file in filenames.

        '''
        self.index = index
        self.last_update = 0.0
        self("Reading the file", 0)

    def __call__(self, text : str, fraction : float) -> None:
        '''
        Updates the window.

        Parameters
        ----------
        text : str
            What is done at the moment.
        fraction : float
            The progress of the current file from 0 to 1.

        Raises
        ------
        LoadingCancelled
            If the user pressed Cancel.

        '''
        if self.wasCanceled():
            raise LoadingCancelled()
        now = time.monotonic()
        if now - self.last_update < UPDATE_INTERVAL:
            return
        self.last_update = now
        name = os.path.basename(self.filenames[self.index])
        if len(self.filenames) > 1:
            name = "File {} of {}: {}".format(self.index + 1, len(self.filenames), name)
        name = self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, 420)
        self.setLabelText("{}\n{}".format(name, text))
        done = sum(self.sizes[:self.index]) + fraction * self.sizes[self.index]
        # also handles the click on Cancel, as soon as the window is visible
        self.setValue(int(1000 * done / sum(self.sizes)))
        if self.wasCanceled():
            raise LoadingCancelled()
