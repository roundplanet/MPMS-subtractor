"""
Starts the test app: python -m design_test, or a double click on design_test.bat.
"""
import os
import sys
import tempfile
import warnings

from PyQt6.QtCore import QTimer
from PyQt6.QtGui import QIcon, QKeySequence, QShortcut
from PyQt6.QtWidgets import (QApplication, QButtonGroup, QComboBox, QHBoxLayout, QLabel, QPushButton,
                             QVBoxLayout, QWidget)

from gui_test import show_error
from src.data import MeasurementContainer

from .designs import DESIGNS, apply_theme
from .example_data import CONSTANTS_FILE, write_example_files
from .window import DesignWindow

SWITCHER_STYLE : str = """
QWidget#switcher{background:#3a3f47}
QWidget#switcher *{font:9pt 'Segoe UI';color:#ffffff}
QWidget#switcher QPushButton{background:#50565f;border:none;border-radius:5px;padding:5px 0px;font-weight:600}
QWidget#switcher QPushButton:hover{background:#6a717c}
QWidget#switcher QPushButton:checked{background:#ffffff;color:#1c2027}
QWidget#switcher QComboBox{background:#50565f;border:1px solid #6a717c;border-radius:4px;padding:3px 6px}
QWidget#switcher QComboBox QAbstractItemView{background:#50565f;selection-background-color:#6a717c}
"""

class Session:
    '''
    Everything that is kept when the design is changed.

    Attributes
    ----------
    measurements : MeasurementContainer
        All opened measurements.
    current : Measurement | None
        The selected measurement.
    points : dict[int, int]
        The selected datapoint of each measurement, by the id of the measurement.
    plots : list[tuple]
        Measurements, index maps, labels and settings of the open plots.
    active_plot : int
        The position of the plot in front.

    '''

    def __init__(self, folder : str):
        '''
        Loads the example curves. The three temperature curves are also shown together.
        '''
        self.measurements = MeasurementContainer()
        for sample, background in write_example_files(folder):
            self.measurements.add(sample, background, CONSTANTS_FILE, "MPMS3", True)
        measurements = [self.measurements[i] for i in range(len(self.measurements))]
        self.current = measurements[0]
        self.points = {}
        labels = [m.name.replace(".rw.dat", "").replace("_", " ") for m in measurements]
        self.plots = [(measurements[:3], [None] * 3, labels[:3], None)]
        self.plots += [([m], [None], [None], None) for m in measurements[:3]]
        field_plot = {"temperature_dependent": False, "magnetisation_mode": "moment", "center_mode": "free",
                      "inverse": False, "log_x": False, "log_y": False}
        self.plots.append((measurements[3:], [None], [None], field_plot))
        self.active_plot = 0

class Shell(QWidget):
    '''
    Window with the design switcher on top and the main window in the chosen design below.
    '''

    def __init__(self, session : Session):
        super().__init__()
        self.session = session
        self.design = None
        self.setWindowTitle("MPMS Subtractor \u2013 design test")
        switcher = QWidget()
        switcher.setObjectName("switcher")
        switcher.setStyleSheet(SWITCHER_STYLE)
        row = QHBoxLayout(switcher)
        row.setContentsMargins(12, 7, 12, 7)
        row.addWidget(QLabel("Design"))
        self.buttons = QButtonGroup(self)
        for i, (key, (name, description)) in enumerate(DESIGNS.items()):
            button = QPushButton(key)
            button.setCheckable(True)
            button.setFixedWidth(32)
            button.setToolTip("{}: {} (Ctrl+{})".format(name, description, i + 1))
            self.buttons.addButton(button, i)
            row.addWidget(button)
            QShortcut(QKeySequence("Ctrl+{}".format(i + 1)), self, activated=lambda k=key: self.set_design(k))
        self.buttons.idClicked.connect(lambda i: self.set_design("ABCDEFGH"[i]))
        self.description = QLabel()
        row.addWidget(self.description, 1)
        row.addWidget(QLabel("Colours"))
        self.colors = QComboBox()
        for key, (name, _) in DESIGNS.items():
            self.colors.addItem("{}  {}".format(key, name), key)
        self.colors.activated.connect(lambda i: self.set_design(self.design.layout_key, self.colors.itemData(i)))
        row.addWidget(self.colors)
        row.addWidget(QLabel("  Show"))
        self.panel_boxes = {}
        for name, text in (("options", "Plot options"), ("scans", "Scans"), ("table", "Table")):
            box = QPushButton(text)
            box.setCheckable(True)
            box.setFixedWidth(88)
            box.clicked.connect(lambda checked, n=name: self.design.set_panel_visible(n, checked))
            row.addWidget(box)
            self.panel_boxes[name] = box
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        self.main_layout.addWidget(switcher)

    def set_design(self, key : str, colors : str | None = None) -> None:
        '''
        Builds the main window again in another design.

        Parameters
        ----------
        key : str
            The letter of the layout.
        colors : str | None
            The letter of the colours, None for the ones of the layout.

        '''
        colors = key if colors is None else colors
        if self.design is not None:
            old = self.design
            old.save_session()
            old.building = True  # its plots must not change the selection anymore
            old.close()  # also closes the datapoint windows
            self.main_layout.removeWidget(old)
            old.setParent(None)
            old.deleteLater()
        apply_theme(QApplication.instance(), colors)
        self.design = DesignWindow(self.session, key, colors)
        self.main_layout.addWidget(self.design, 1)
        self.design.show()
        self.design.start()
        self.buttons.button("ABCDEFGH".index(key)).setChecked(True)
        self.colors.setCurrentIndex(self.colors.findData(colors))
        self.description.setText("  {}: {}".format(*DESIGNS[key]))
        for name, box in self.panel_boxes.items():
            box.setChecked(not self.design.panels[name].isHidden())
        QTimer.singleShot(0, self.design.arrange)

    # the program looks for these names in the top level window

    @property
    def _console(self):
        return self.design._console

    def delete_measurement(self, measurement):
        self.design.delete_measurement(measurement)

    def closeEvent(self, event):
        self.design.close()
        super().closeEvent(event)

def main() -> int:
    '''
    Runs the app. The example files are deleted when it is closed.
    '''
    app = QApplication(sys.argv)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app.setWindowIcon(QIcon(os.path.join(root, "src", "gui", "ui_files", "app_icon.ico")))
    sys.excepthook = show_error
    # harmless, appears while the plots are still tiny during the layout
    warnings.filterwarnings("ignore", "Tight layout not applied")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        shell = Shell(Session(folder))
        screen = app.primaryScreen().availableGeometry()
        shell.resize(min(1500, screen.width() - 40), min(940, screen.height() - 60))
        shell.show()
        shell.set_design("A")
        return app.exec()

if __name__ == "__main__":
    sys.exit(main())
