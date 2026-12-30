# -*- coding: utf-8 -*-
"""
Appearance of the program: colours, fonts, style sheet and plot style of the light and the
dark theme, and the symbols of the buttons.
"""
import os

import matplotlib as mpl
import matplotlib.colors

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PyQt6.QtWidgets import QLabel, QProxyStyle, QSizePolicy, QStyle

# window: background of the window, panel: background of lists and buttons, plot: background of the plots
# title, active_title: title bars of the plots side by side; their buttons are always black
# curves: one colour per measurement
# scans and fits: sample, background and sample without background
THEMES : dict[str, dict] = {
    "light": dict(window="#f3f5f8", panel="#ffffff", line="#dde3ea", text="#1c2733", muted="#5c6b7f",
                  accent="#1f5fae", on_accent="#ffffff", hover="#e8f0fa", plot="#ffffff", title="#dde3ea", active_title="#a9c8ec",
                  curves=["#1f5fae", "#e07a1f", "#2a9d6f", "#8e4bb8", "#c23b4a", "#7a6a58", "#2aa5c0", "#8a9a1f"],
                  scans=["#7fb0e6", "#f3b98a", "#9aa7b5"], fits=["#1f5fae", "#c4600f", "#1c2733"]),
    "dark": dict(window="#171b22", panel="#1f252e", line="#343d4a", text="#e3e8ef", muted="#93a1b3",
                 accent="#4cc2e0", on_accent="#10151b", hover="#2a333f", plot="#1f252e", title="#5b6879", active_title="#4cc2e0",
                 curves=["#4cc2e0", "#f5b041", "#7ddc8a", "#e58ac0", "#ff8b7b", "#c5b39a", "#8fa8ff", "#d9e06a"],
                 scans=["#4cc2e0", "#f5b041", "#8d9bb0"], fits=["#b5eaf7", "#ffe0a3", "#ffffff"]),
}
DEFAULT_THEME : str = "light"

STYLE_SHEET : str = """
QMainWindow::separator{{background:{window};width:6px;height:6px}}
QMenu{{background:{panel};border:1px solid {line};padding:4px}} QMenu::item{{padding:5px 26px}}
QMenu::item:selected{{background:{hover};color:{accent}}} QMenu::item:disabled{{color:{muted}}}
QMenu::separator{{height:1px;background:{line};margin:4px 8px}}
QScrollArea,QTextEdit{{background:{panel};border:1px solid {line};border-radius:7px}}
QScrollArea>QWidget>QWidget{{background:{panel}}}
QTextEdit{{padding:5px;color:{muted}}}
QPushButton{{background:{panel};border:1px solid {line};border-radius:6px;padding:6px 10px}}
QPushButton:hover{{background:{hover};border-color:{accent}}} QPushButton:disabled{{color:{muted};border-color:{window}}}
QPushButton:checked{{background:{hover};border-color:{accent};color:{accent};font-weight:600}}
QPushButton#primary{{background:{accent};border-color:{accent};color:{on_accent}}}
QToolBar{{background:{window};border:none;spacing:2px}}
QToolBar QToolButton{{border-radius:5px;padding:4px}} QToolBar QToolButton:hover{{background:{hover}}}
QToolBar QToolButton:checked{{background:{accent}}}
QToolBar#main{{background:{panel};border-bottom:1px solid {line}}}
QToolBar#main QToolButton{{padding:5px 12px}} QToolBar#main QToolButton#panel{{padding:5px 6px}}
QToolBar#main QToolButton::menu-indicator{{image:none}}
QTabWidget::pane{{border:none}}
QTabBar::tab{{background:transparent;color:{muted};padding:9px 16px;border-bottom:2px solid transparent}}
QTabBar::tab:selected{{color:{text};border-bottom:2px solid {accent};font-weight:600;background:{panel}}}
QFrame#card{{background:{panel};border:1px solid {line};border-radius:8px}} QFrame#card:hover{{border-color:{accent}}}
QFrame#card[selected="true"]{{background:{hover};border-color:{accent}}}
QFrame#values{{background:{hover};border:1px solid {accent};border-radius:8px}}
QLabel#muted{{color:{muted}}} QLabel#panel_title{{color:{muted};font-weight:600}}
QSpinBox{{background:{panel};border:1px solid {line};border-radius:5px;padding:4px 2px}}
QTableWidget{{border:1px solid {line};gridline-color:{line}}}
QListWidget{{background:{window};border:none;border-right:1px solid {line};padding:8px}}
QListWidget::item{{padding:8px 10px;border-radius:6px}} QListWidget::item:selected{{background:{hover};color:{accent}}}
QTreeWidget,QListWidget#legend{{background:{panel};border:1px solid {line};border-radius:7px;padding:5px}}
QTreeWidget::item{{padding:4px 0}} QListWidget#legend::item{{padding:4px 6px}}
QTreeWidget::indicator,QCheckBox::indicator{{width:14px;height:14px;border:1px solid {muted};border-radius:4px;background:{panel}}}
QTreeWidget::indicator:checked,QCheckBox::indicator:checked{{image:url("{tick}");background:{accent};border-color:{accent}}}
QTreeWidget::indicator:indeterminate{{background:{muted}}} QCheckBox::indicator:disabled{{border-color:{line}}}
QLineEdit{{background:{panel};border:1px solid {line};border-radius:5px;padding:4px 6px}} QLineEdit:focus{{border-color:{accent}}}
QSplitter::handle{{background:{window}}}
QStatusBar{{background:{panel};border-top:1px solid {line};color:{muted}}}
"""

__current__ : str = DEFAULT_THEME
__style__ = None

class ProgramStyle(QProxyStyle):
    '''
    The style "Fusion" with a sharp title of the active plot window. The original draws this
    title twice with a small shift, which looks blurred.
    '''

    def __init__(self) -> None:
        super().__init__("Fusion")

    def drawComplexControl(self, control, option, painter, widget=None) -> None:
        '''
        Draws the title bar of the active window like the others, but in its own colours.
        '''
        active = QStyle.StateFlag.State_Active.value
        if control == QStyle.ComplexControl.CC_TitleBar and option.titleBarState & active:
            option.titleBarState &= ~active
            palette = QPalette(option.palette)
            palette.setColor(QPalette.ColorRole.Window, QColor(theme()["active_title"]))
            palette.setColor(QPalette.ColorRole.Text, QColor("#10151b"))
            palette.setColor(QPalette.ColorRole.WindowText, QColor("#10151b"))
            option.palette = palette
        super().drawComplexControl(control, option, painter, widget)

class ElidedLabel(QLabel):
    '''
    A label which shortens its text in the middle if there is not enough space. The complete
    text is shown by the mouse.
    '''

    def __init__(self, text : str = "", name : str = "") -> None:
        super().__init__()
        self.setObjectName(name)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.set_full_text(text)

    def set_full_text(self, text : str) -> None:
        '''
        Changes the text.
        '''
        self.full_text = text
        self.setToolTip(text)
        self.__shorten__()

    def __shorten__(self) -> None:
        self.setText(self.fontMetrics().elidedText(self.full_text, Qt.TextElideMode.ElideMiddle, self.width()))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.__shorten__()

def theme() -> dict:
    '''
    The colours of the current theme.
    '''
    return THEMES[__current__]

def curve_color(index : int | float) -> str:
    '''
    The colour of a curve in the current theme.

    Parameters
    ----------
    index : int | float
        The position of the colour in the theme, or a number from 0 to 1 with decimals for a
        colour gradient, if there are more curves than colours.

    '''
    if isinstance(index, float):
        # without the end which is hardly visible on the background
        low, high = (0.25, 1) if __current__ == "dark" else (0, 0.85)
        return mpl.colors.to_hex(mpl.colormaps["viridis"](low + (high - low) * index))
    return theme()["curves"][index % len(theme()["curves"])]

def apply_theme(app, name : str) -> None:
    '''
    Applies a theme to the application. Existing plots have to be updated separately.

    Parameters
    ----------
    app : QApplication
        The running application.
    name : str
        "light" or "dark". Unknown names, e.g. from a damaged settings file, are replaced
        by the default.

    '''
    global __current__, __style__
    __current__ = name if name in THEMES else DEFAULT_THEME
    t = theme()
    # also changes the title bar of the window
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if __current__ == "dark" else Qt.ColorScheme.Light)
    if __style__ is None:
        __style__ = ProgramStyle()
        app.setStyle(__style__)
    app.setFont(QFont("Segoe UI", 10))
    palette = QPalette()
    role = QPalette.ColorRole
    for r, key in ((role.Window, "window"), (role.Base, "panel"), (role.AlternateBase, "window"), (role.Button, "panel"),
                   (role.Text, "text"), (role.WindowText, "text"), (role.ButtonText, "text"), (role.Highlight, "accent"),
                   (role.HighlightedText, "on_accent"), (role.Mid, "line"), (role.Dark, "line"), (role.Light, "panel"),
                   (role.PlaceholderText, "muted"), (role.ToolTipBase, "panel"), (role.ToolTipText, "text")):
        palette.setColor(r, QColor(t[key]))
    for r in (role.Text, role.WindowText, role.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, r, QColor(t["muted"]))
    app.setPalette(palette)
    folder = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
    app.setStyleSheet(STYLE_SHEET.format(tick="{}/ui_files/tick_{}.svg".format(folder, __current__), **t))
    mpl.rcParams.update({
        "figure.facecolor": t["plot"], "axes.facecolor": t["plot"], "legend.facecolor": t["plot"],
        "axes.edgecolor": t["muted"], "axes.labelcolor": t["text"], "text.color": t["text"],
        "xtick.color": t["muted"], "ytick.color": t["muted"], "legend.edgecolor": t["line"],
        "axes.prop_cycle": mpl.cycler(color=t["curves"]), "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 10.5,
        "axes.grid": True, "grid.color": t["line"], "grid.linewidth": 0.7, "axes.axisbelow": True,
        "axes.spines.top": False, "axes.spines.right": False, "scatter.edgecolors": "face", "lines.markersize": 5})

def update_toolbar_icons(toolbar) -> None:
    '''
    Draws the symbols of a matplotlib toolbar in the colours of the current theme. Active
    functions (zoom and move) have a filled button, which needs its own colour of the symbol.
    '''
    for _, _, image, method in toolbar.toolitems:
        if method in toolbar._actions:
            original = toolbar._icon(image + ".png")
            # with twice the resolution, for sharp symbols on all displays
            normal, active = original.pixmap(toolbar.iconSize(), 2.0), original.pixmap(toolbar.iconSize(), 2.0)
            painter = QPainter(active)
            painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            painter.fillRect(active.rect(), QColor(theme()["on_accent"]))
            painter.end()
            icon = QIcon(normal)
            for mode in (QIcon.Mode.Normal, QIcon.Mode.Active):
                icon.addPixmap(active, mode, QIcon.State.On)
            toolbar._actions[method].setIcon(icon)

def text_label(text : str, name : str = "", bold : bool = False) -> QLabel:
    '''
    Creates a label. The name selects its style in the style sheet.
    '''
    label = QLabel(text)
    label.setObjectName(name)
    if bold:
        font = label.font()
        font.setBold(True)
        label.setFont(font)
    return label

def __start_icon__(width : int, height : int) -> tuple[QPixmap, QPainter]:
    '''
    Creates an empty image with twice the resolution, for sharp symbols on all displays.
    '''
    pixmap = QPixmap(2 * width, 2 * height)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    return pixmap, painter

def glyph(code : int, size : int = 22) -> QIcon:
    '''
    Draws a symbol of the icon font of Windows 11 or 10.
    '''
    pixmap, painter = __start_icon__(size, size)
    font = QFont()
    font.setFamilies(["Segoe Fluent Icons", "Segoe MDL2 Assets"])
    font.setPixelSize(size - 2)
    painter.setFont(font)
    painter.setPen(QColor(theme()["accent"]))
    painter.drawText(QRectF(0, 0, size, size), Qt.AlignmentFlag.AlignCenter, chr(code))
    painter.end()
    return QIcon(pixmap)

def panel_icon(side : str, visible : bool) -> QIcon:
    '''
    Draws a window with a panel at the "left", "right" or "bottom", filled if it is visible.
    '''
    pixmap, painter = __start_icon__(22, 22)
    color = QColor(theme()["accent" if visible else "muted"])
    frame = QRectF(2, 3.5, 18, 15)
    strip = {"left": QRectF(2, 3.5, 6, 15), "right": QRectF(14, 3.5, 6, 15), "bottom": QRectF(2, 12.5, 18, 6)}[side]
    outline = QPainterPath()
    outline.addRoundedRect(frame, 3, 3)
    painter.setPen(QPen(color, 1.4))
    if visible:
        part = QPainterPath()
        part.addRect(strip)
        painter.fillPath(outline.intersected(part), color)
    painter.drawPath(outline)
    if side == "bottom":
        painter.drawLine(strip.topLeft(), strip.topRight())
    else:
        x = strip.right() if side == "left" else strip.left()
        painter.drawLine(QPointF(x, strip.top()), QPointF(x, strip.bottom()))
    painter.end()
    return QIcon(pixmap)

def legend_symbol(color : str, line : bool) -> QPixmap:
    '''
    Draws a line or a dot for the legend of the datapoint window.
    '''
    width = 40 if line else 20
    pixmap, painter = __start_icon__(width, 20)
    if line:
        painter.setPen(QPen(QColor(color), 2.4))
        painter.drawLine(QPointF(2, 10), QPointF(width - 2, 10))
    else:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(color))
        painter.drawEllipse(QPointF(10, 10), 5, 5)
    painter.end()
    return pixmap
