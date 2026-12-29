"""
Colours, fonts and plot styles of the designs A to H.
"""
import matplotlib as mpl

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont, QPalette

# name and description, shown in the switcher
DESIGNS : dict[str, tuple[str, str]] = {
    "A": ("Clean light", "today's layout with a new look"),
    "B": ("Dark", "today's layout with dark plots"),
    "C": ("Toolbar and tabs", "large buttons, measurements as cards, plots as tabs"),
    "D": ("Journal", "plot options always visible, plots like in a paper"),
    "E": ("Split view", "scans of the selected datapoint beside the plot"),
    "F": ("Workbench", "compact, with a table of all datapoints"),
    "G": ("Slim icon bar", "dark frame, light plots"),
    "H": ("Presentation", "large and high contrast, for a projector"),
}

# window, panel, border, text, muted text, accent and hover colour, plot background,
# one colour per curve, scans (sample, background, subtracted) and the fits of them
THEMES : dict[str, dict] = {
    "A": dict(win="#f3f5f8", panel="#ffffff", line="#dde3ea", text="#1c2733", mute="#5c6b7f", acc="#1f5fae", hov="#e8f0fa",
              plot="#ffffff", curves=["#1f5fae", "#e07a1f", "#2a9d6f", "#8e4bb8"],
              scans=["#7fb0e6", "#f3b98a", "#9aa7b5"], fits=["#1f5fae", "#c4600f", "#1c2733"]),
    "B": dict(win="#171b22", panel="#1f252e", line="#343d4a", text="#e3e8ef", mute="#93a1b3", acc="#4cc2e0", hov="#2a333f",
              plot="#1f252e", curves=["#4cc2e0", "#f5b041", "#7ddc8a", "#e58ac0"],
              scans=["#4cc2e0", "#f5b041", "#8d9bb0"], fits=["#b5eaf7", "#ffe0a3", "#ffffff"]),
    "C": dict(win="#eef2f2", panel="#ffffff", line="#d5dfdf", text="#18302f", mute="#536b6a", acc="#0f7c78", hov="#e0f1f0",
              plot="#ffffff", curves=["#0f7c78", "#d9572b", "#3f6fb5", "#a0438a"],
              scans=["#6fc2bd", "#f0a68a", "#a3b5b4"], fits=["#0f7c78", "#c2451a", "#18302f"]),
    "D": dict(win="#f7f6f3", panel="#fffefb", line="#d8d4cb", text="#22201c", mute="#6b655b", acc="#a3262a", hov="#f1e7e2",
              plot="#ffffff", curves=["#22201c", "#a3262a", "#2b5c94", "#6b8e23"],
              scans=["#8a857b", "#d99a97", "#b9c3cf"], fits=["#22201c", "#a3262a", "#2b4a73"]),
    "E": dict(win="#eef0f6", panel="#ffffff", line="#d9dcea", text="#1f2140", mute="#5f6384", acc="#4a45b5", hov="#ebeafa",
              plot="#ffffff", curves=["#4a45b5", "#e0662f", "#1f9a8a", "#b8408c"],
              scans=["#8f8be0", "#f0a883", "#a4a8c0"], fits=["#4a45b5", "#c24d18", "#1f2140"]),
    "F": dict(win="#e9eae8", panel="#fbfbfa", line="#c9ccc8", text="#20241f", mute="#565d54", acc="#2f7d32", hov="#e2efe1",
              plot="#ffffff", curves=["#2f7d32", "#7b4fa3", "#d0782a", "#2f6fa8"],
              scans=["#82b884", "#b89ad0", "#a9ada6"], fits=["#2f7d32", "#6a3d94", "#20241f"]),
    "G": dict(win="#26231f", panel="#302c27", line="#48423a", text="#f1ebe1", mute="#b3a898", acc="#f0a33a", hov="#3d372f",
              plot="#fffdf8", curves=["#b5530c", "#2d6a8a", "#5d7d2a", "#8c3f6b"],
              scans=["#e39a5f", "#7fb0c8", "#b3a898"], fits=["#b5530c", "#2d6a8a", "#2b2620"]),
    "H": dict(win="#ffffff", panel="#ffffff", line="#8a8a8a", text="#000000", mute="#333333", acc="#0072b2", hov="#dceefa",
              plot="#ffffff", curves=["#0072b2", "#d55e00", "#009e73", "#cc79a7"],
              scans=["#56b4e9", "#e69f00", "#999999"], fits=["#0072b2", "#d55e00", "#000000"]),
}
DARK : str = "BG"

STYLE_SHEET : str = """
QMainWindow::separator{{background:{win};width:6px;height:6px}}
QMenuBar{{background:{panel};border-bottom:1px solid {line};padding:3px 6px}}
QMenuBar::item{{padding:5px 11px;border-radius:5px}} QMenuBar::item:selected{{background:{hov};color:{acc}}}
QMenu{{background:{panel};border:1px solid {line};padding:4px}} QMenu::item{{padding:5px 26px}}
QMenu::item:selected{{background:{hov};color:{acc}}} QMenu::separator{{height:1px;background:{line};margin:4px 8px}}
QDockWidget{{font-weight:600;color:{mute}}} QDockWidget::title{{background:{win};padding:8px 10px}}
QScrollArea,QTextEdit{{background:{panel};border:1px solid {line};border-radius:7px}}
QScrollArea>QWidget>QWidget{{background:{panel}}}
QTextEdit{{padding:5px;color:{mute}}}
QMdiArea{{background:{win}}}
QPushButton,QToolButton#measurement_tb{{background:{panel};border:1px solid {line};border-radius:6px;padding:6px 10px}}
QPushButton:hover{{background:{hov};border-color:{acc}}} QPushButton:disabled{{color:{line}}}
QToolButton#measurement_tb{{font-weight:600;text-align:left;background:{hov};border-color:{hov}}}
QPushButton#primary,QPushButton#export_pb{{background:{acc};border-color:{acc};color:{on}}}
QGroupBox{{border:none;margin:0;padding:0}}
QToolBar{{background:{win};border:none;spacing:2px}}
QToolBar QToolButton{{border-radius:5px;padding:4px}} QToolBar QToolButton:hover{{background:{hov}}}
QToolBar QToolButton:checked{{background:{hov};border:1px solid {acc}}}
QToolBar#main{{background:{panel};border-bottom:1px solid {line};padding:5px 8px;spacing:4px}}
QToolBar#main QToolButton{{padding:5px 12px}}
QToolBar#icons{{background:{panel};border-right:1px solid {line};padding:8px 3px;spacing:8px}}
QTabBar::tab{{background:transparent;color:{mute};padding:9px 16px;border-bottom:2px solid transparent}}
QTabBar::tab:selected{{color:{text};border-bottom:2px solid {acc};font-weight:600;background:{panel}}}
QFrame#card{{background:{panel};border:1px solid {line};border-radius:8px}} QFrame#card:hover{{border-color:{acc}}}
QFrame#cardsel{{background:{hov};border:1px solid {acc};border-radius:8px}}
QLabel#mute{{color:{mute}}} QLabel#head{{color:{acc};font-weight:600}}
QSpinBox{{background:{panel};border:1px solid {line};border-radius:5px;padding:4px 2px}}
QTableWidget{{border:1px solid {line};gridline-color:{line}}}
QStatusBar{{background:{panel};border-top:1px solid {line};color:{mute}}}
"""

def __set_plot_style__(key : str) -> None:
    '''
    Sets the matplotlib defaults. They only affect plots which are created afterwards.
    '''
    t = THEMES[key]
    mpl.rcdefaults()
    # G has light plots in a dark frame, so the plots need their own dark text
    text, mute, grid = ("#2b2620", "#6a5f50", "#e9e2d4") if key == "G" else (t["text"], t["mute"], t["line"])
    rc = {"figure.facecolor": t["plot"], "axes.facecolor": t["plot"], "legend.facecolor": t["plot"],
          "axes.edgecolor": mute, "axes.labelcolor": text, "text.color": text, "xtick.color": mute, "ytick.color": mute,
          "axes.prop_cycle": mpl.cycler(color=t["curves"]), "font.family": "Segoe UI", "font.size": 10.5,
          "axes.grid": True, "grid.color": grid, "grid.linewidth": 0.7, "axes.axisbelow": True,
          "legend.edgecolor": grid, "scatter.edgecolors": "face", "lines.markersize": 5}
    if key in "ACEF":
        rc.update({"axes.spines.top": False, "axes.spines.right": False})
    if key == "D":
        rc.update({"font.family": "serif", "font.serif": ["Cambria", "DejaVu Serif"], "mathtext.fontset": "stix", "font.size": 13,
                   "axes.grid": False, "axes.edgecolor": text, "xtick.color": text, "ytick.color": text,
                   "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
                   "xtick.minor.visible": True, "ytick.minor.visible": True})
    if key == "F":
        rc.update({"font.size": 9.5})
    if key == "H":
        rc.update({"font.size": 17, "axes.linewidth": 2, "axes.grid": False, "lines.markersize": 9,
                   "axes.edgecolor": text, "xtick.color": text, "ytick.color": text,
                   "xtick.major.width": 2, "ytick.major.width": 2, "xtick.major.size": 7, "ytick.major.size": 7})
    mpl.rcParams.update(rc)

def apply_theme(app, key : str) -> None:
    '''
    Applies colours, fonts and plot style to the whole application.

    Parameters
    ----------
    app : QApplication
        The running application.
    key : str
        The letter of the design.

    '''
    t = THEMES[key]
    dark = key in DARK
    on_accent = "#10151b" if dark else "#ffffff"
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", {"F": 9, "H": 13}.get(key, 10)))
    palette = QPalette()
    role = QPalette.ColorRole
    for r, name in ((role.Window, "win"), (role.Base, "panel"), (role.AlternateBase, "win"), (role.Button, "panel"),
                    (role.Text, "text"), (role.WindowText, "text"), (role.ButtonText, "text"), (role.Highlight, "acc"),
                    (role.Mid, "line"), (role.Dark, "line"), (role.Light, "panel"), (role.PlaceholderText, "mute"),
                    (role.ToolTipBase, "panel"), (role.ToolTipText, "text")):
        palette.setColor(r, QColor(t[name]))
    palette.setColor(role.HighlightedText, QColor(on_accent))
    for r in (role.Text, role.WindowText, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, r, QColor(t["mute"]))
    app.setPalette(palette)
    app.setStyleSheet(STYLE_SHEET.format(on=on_accent, **t))
    __set_plot_style__(key)
