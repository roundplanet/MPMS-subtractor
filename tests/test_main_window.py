"""Tests of the main window: panels, themes, settings and the selection of datapoints."""
import numpy as np
import pytest
from matplotlib.backend_bases import MouseEvent
from matplotlib.colors import to_hex

from conftest import CONSTANTS, POINTS, write_mpms3
from src.gui.main_window import MainWindow

# the tests replace it, because nobody can answer the question
CONFIRM_CLOSE = MainWindow.confirm_close


@pytest.fixture
def window(app):
    from src.gui.settings import DEFAULTS, set_setting
    for name, value in DEFAULTS.items():
        set_setting(name, value)
    w = MainWindow()
    pump(app)
    yield w
    w.close()


@pytest.fixture
def two_measurements(app, window, tmp_path, mpms3_files):
    second = write_mpms3(tmp_path / "second.rw.dat", [(T, H, 2 * M) for T, H, M in POINTS])
    for sample in (mpms3_files[0], second):
        window.add_measurement(sample, mpms3_files[1], CONSTANTS["MPMS3"], "MPMS3")
    pump(app)
    return [collapsible.measurement for collapsible in window.__collapsibles__()]


def pump(app):
    for _ in range(5):
        app.processEvents()


def click(app, plot, scatter, index, dblclick=False):
    """Clicks on the drawn position of a datapoint, like the mouse."""
    canvas = plot.figure_canvas
    canvas.draw()
    x, y = plot.ax.transData.transform(scatter.get_offsets()[index])
    canvas.callbacks.process("button_press_event", MouseEvent("button_press_event", canvas, x, y, 1, dblclick=dblclick))
    pump(app)


def test_click_selects_the_datapoint_everywhere(app, window, two_measurements):
    first, second = two_measurements
    collapsibles = window.__collapsibles__()
    window.__add_plot__([first, second], collapsibles, [None, np.array([1, 3, 5])], ["a", "b"])
    pump(app)
    plot = window.current_plot()
    click(app, plot, plot.ax.collections[1], 1)
    assert window.current_measurement is second and window.selected_datapoint() == 3
    assert window.datapoint_table.currentRow() == 3
    assert window.scans_panel.values["Temperature"].text() == "40.00 K"
    assert window.panel_titles["scans"].text() == "Datapoint #3"
    assert [c.property("selected") for c in collapsibles] == [False, True]
    # the double click opens the dialog once and at the same datapoint of the subset
    click(app, plot, plot.ax.collections[1], 1, dblclick=True)
    assert [dialog.indexes["tl"] for dialog in plot.dialogs] == [1]


def test_table_and_steps_change_the_selection(app, window, two_measurements):
    window.datapoint_table.selectRow(4)
    assert window.selected_datapoint() == 4
    window.scans_panel.next_pb.click()
    window.scans_panel.next_pb.click()
    assert window.selected_datapoint() == 0  # continues at the other end
    window.show_measurement(two_measurements[0])
    assert window.current_plot().measurements == [two_measurements[0]]
    window.close_all_mdi_subwindows()
    pump(app)
    assert window.current_plot() is None
    window.scans_panel.compare_pb.click()  # opens the closed plot again
    assert len(window.current_plot().dialogs) == 1


def test_panels_are_hidden_and_remembered(app, window, two_measurements):
    from src.gui.main_window import PANELS
    for name in PANELS:
        size = window.__panel_size__(name)
        window.panel_buttons[name].trigger()
        assert window.panels[name].isHidden()
        window.select_datapoint(two_measurements[0], 2)
        window.panel_buttons[name].trigger()
        pump(app)
        assert not window.panels[name].isHidden() and abs(window.__panel_size__(name) - size) <= 2
    # the panels were updated although the selection changed while they were hidden
    assert window.datapoint_table.currentRow() == 2
    window.set_panel_visible("table", False)
    window.close()
    other = MainWindow()
    assert [name for name in PANELS if other.panels[name].isHidden()] == ["table"]
    other.close()


def test_theme_changes_open_plots_and_is_remembered(app, window, two_measurements):
    from src.gui.settings import get_setting
    from src.gui.settingsdialog import SettingsDialog
    from src.gui.theme import THEMES
    window.open_datapoints()
    plot = window.current_plot()
    plot.fixed_center_action.trigger()
    plot.ax.set_xlim(20, 40)
    settings = SettingsDialog(window)
    for name in ("dark", "light", "dark"):
        settings.theme_buttons[name].click()
        colors = THEMES[name]
        assert get_setting("appearance/theme") == name
        assert to_hex(plot.figure.get_facecolor()) == colors["plot"]
        assert to_hex(plot.ax.collections[0].get_facecolor()[0]) == colors["curves"][1]
        assert to_hex(plot.dialogs[0].axes["tl"].collections[0].get_facecolor()[0]) == colors["scans"][0]
        assert plot.center_mode == "fixed" and plot.ax.get_xlim() == (20, 40)
    pump(app)
    plot.dialogs[0].close()


def test_invalid_settings_are_replaced_by_defaults(app):
    from src.gui import settings, theme
    settings.set_setting("panels/scans_size", "wide")
    settings.set_setting("appearance/theme", "pink")
    assert settings.get_setting("panels/scans_size") == settings.DEFAULTS["panels/scans_size"]
    theme.apply_theme(app, settings.get_setting("appearance/theme"))
    assert theme.theme() is theme.THEMES["light"]


def test_removing_measurements_and_colors(app, window, two_measurements, mpms3_files, monkeypatch):
    from src.gui import filecollapsiblewidget
    monkeypatch.setattr(filecollapsiblewidget.QMessageBox, "exec", lambda self: 1024)
    window.__collapsibles__()[0].__remove_from_list__(None)
    pump(app)
    assert window.current_measurement is two_measurements[1] and len(window.__plots__()) == 1
    window.add_measurement(*mpms3_files, CONSTANTS["MPMS3"], "MPMS3")
    # the free colour is used again, the other measurement keeps its colour
    assert [c.color_index for c in window.__collapsibles__()] == [1, 0]
    for _ in range(2):
        window.__collapsibles__()[0].__remove_from_list__(None)
    pump(app)
    assert window.current_measurement is None and window.datapoint_table.rowCount() == 0
    assert not window.toolbar_actions["Export"][0].isEnabled()


def test_measurement_without_matching_background(app, window, tmp_path, mpms3_files):
    background = write_mpms3(tmp_path / "far.rw.dat", [(T + 50, H, M) for T, H, M in POINTS], False)
    window.add_measurement(mpms3_files[0], background, CONSTANTS["MPMS3"], "MPMS3")
    pump(app)
    assert window.datapoint_table.rowCount() == 0 and not window.scans_panel.next_pb.isEnabled()
    assert "6 without a matching background" in window._console.toPlainText()


def test_plots_side_by_side(app, window, two_measurements):
    window.tile_all_mdi_subwindows()
    pump(app)
    first, second = window.mdiArea.subWindowList()
    assert not first.geometry().intersects(second.geometry())
    window.show_plots_as_tabs()
    assert len(window.__plots__()) == 2


def test_number_format_is_kept_after_a_change(window, two_measurements):
    plot = window.current_plot()
    plot.fixed_center_action.trigger()
    plot.log_y_action.trigger()
    plot.log_y_action.trigger()
    assert plot.ax.yaxis.get_major_formatter()(1e-4) == "1.00e\u221204"


def test_background_button_fits_into_the_narrowest_panel(app, window, mpms3_files):
    for background, texts in ((None, ("Background: none", "Add background file")),
                              (mpms3_files[1], ("Background: background.rw.dat", "Change background file"))):
        window.add_measurement(mpms3_files[0], background, CONSTANTS["MPMS3"], "MPMS3")
        card = window.__collapsibles__()[-1]
        assert (card.background_lb.full_text, card.change_bg_pb.text()) == texts
        window.panel_sizes["measurements"] = 1
        window.__restore_panel_sizes__()
        pump(app)
        for button in (card.change_bg_pb, card.more_pb, card.export_pb):
            assert button.width() >= button.sizeHint().width()


def test_active_title_bar_is_drawn_in_one_colour(app, window, two_measurements):
    from src.gui.theme import THEMES
    window.tile_all_mdi_subwindows()
    pump(app)
    sub = window.mdiArea.activeSubWindow()
    for name in THEMES:
        window.set_theme(name)
        pump(app)
        image = sub.grab().toImage()
        # the original would draw white text and use the accent colour
        row = [image.pixelColor(x, 12) for x in range(40, sub.width() - 80)]
        assert not any(min(color.red(), color.green(), color.blue()) > 250 for color in row)


def test_arrow_keys_change_the_datapoint(app, window, two_measurements):
    from PyQt6.QtCore import Qt
    from PyQt6.QtTest import QTest
    Key = Qt.Key
    window.activateWindow()
    pump(app)

    def press(key):
        QTest.keyClick(app.focusWidget(), key)
        pump(app)
        return window.selected_datapoint()

    def click_on(widget):
        window.toolbar.setFocus()
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton, pos=widget.rect().center())
        pump(app)

    # the panel itself, its title, its plot and its buttons
    for widget in (window.scans_panel.values["Field"], window.panel_titles["scans"], window.scans_panel.figure_canvas,
                   window.scans_panel.compare_pb.parentWidget(), window.current_plot().figure_canvas):
        window.select_datapoint(two_measurements[1], 2)
        click_on(widget)
        assert [press(key) for key in (Key.Key_Right, Key.Key_Down, Key.Key_Left, Key.Key_Up)] == [3, 4, 3, 2]
        assert window.current_plot().marked == (two_measurements[1], 2)
        assert window.datapoint_table.currentRow() == 2
    click_on(window.scans_panel.next_pb)
    assert window.selected_datapoint() == 3 and press(Key.Key_Right) == 4
    window.datapoint_table.setFocus()
    assert [press(key) for key in (Key.Key_Left, Key.Key_Up, Key.Key_Right, Key.Key_Down)] == [3, 2, 3, 4]
    # nothing happens without a measurement
    window.current_measurement = None
    window.step_datapoint(1)


def test_steps_skip_datapoints_which_are_not_in_the_plot(app, window, two_measurements):
    first, second = two_measurements
    window.__add_plot__([first, second], window.__collapsibles__(), [None, np.array([1, 3, 5])], ["a", "b"])
    pump(app)
    window.select_datapoint(second, 2)
    steps = []
    for difference in (1, 1, 1, -1, -1):
        window.step_datapoint(difference)
        steps.append(window.selected_datapoint())
    assert steps == [3, 5, 1, 5, 3]


def test_ring_follows_the_selected_datapoint(app, window, two_measurements, tmp_path):
    plot = window.current_plot()
    canvas, scatter = plot.figure_canvas, plot.ax.collections[0]
    pump(app)
    for index in (1, 4):
        window.select_datapoint(two_measurements[1], index)
        x, y = plot.ax.transData.transform(scatter.get_offsets()[index]) / canvas.device_pixel_ratio
        ring = canvas.ring_position()
        assert abs(ring.x() - x) < 0.01 and abs(canvas.height() - ring.y() - y) < 0.01
    assert len(plot.ax.collections) == 1  # not a part of the figure, so it is not saved
    plot.ax.set_xlim(1000, 2000)
    assert canvas.ring_position() is None
    window.select_datapoint(two_measurements[0], 1)
    assert canvas.ring_position() is None


def test_holding_an_arrow_key_draws_only_the_last_scans(app, window, two_measurements, monkeypatch):
    from PyQt6.QtTest import QTest
    QTest.qWait(150)
    drawn = []
    monkeypatch.setattr(window.scans_panel.figure, "clear", lambda: drawn.append(window.selected_datapoint()))
    window.select_datapoint(two_measurements[1], 0)
    for _ in range(3):
        window.step_datapoint(1)
    assert window.scans_panel.values["Temperature"].text() == "40.00 K"
    QTest.qWait(150)
    assert drawn == [3]


def test_ring_is_only_shown_with_the_scans(app, window, two_measurements):
    first, second = two_measurements
    window.set_panel_visible("scans", False)
    # also in a plot which is opened later
    window.__add_plot__([first, second], window.__collapsibles__(), [None, None], ["a", "b"])
    pump(app)
    window.select_datapoint(second, 2)
    assert [plot.figure_canvas.ring_position() for plot in window.__plots__()] == [None] * 3
    window.step_datapoint(1)
    assert window.selected_datapoint() == 3  # visible in the table
    window.set_panel_visible("table", False)
    window.step_datapoint(1)
    assert window.selected_datapoint() == 3
    window.open_datapoints()
    assert window.current_plot().dialogs[0].indexes["tl"] == 3
    window.set_panel_visible("scans", True)
    assert window.current_plot().figure_canvas.ring_position() is not None


def test_question_before_closing(app, two_measurements, window, monkeypatch):
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QMessageBox
    window.open_datapoints()
    dialog = window.current_plot().dialogs[0]
    monkeypatch.setattr(type(window), "confirm_close", CONFIRM_CLOSE)
    texts = []

    def close_and_answer(answer):
        def respond():
            msg = app.activeModalWidget()
            texts.append(msg.informativeText())
            if isinstance(answer, str):
                next(button for button in msg.buttons() if button.text() == answer).click()
            else:
                QTest.keyClick(msg, answer)
        QTimer.singleShot(100, respond)
        return window.close()

    for answer in ("Cancel", Qt.Key.Key_Escape, Qt.Key.Key_Return):
        assert not close_and_answer(answer)
        assert window.isVisible() and dialog.isVisible()
    assert close_and_answer("Close program")
    assert not window.isVisible() and not dialog.isVisible()
    assert texts[0].startswith("2 measurements are open.")
    monkeypatch.setattr(type(window), "confirm_close", lambda self: True)
    assert not any(isinstance(widget, QMessageBox) and widget.isVisible() for widget in app.topLevelWidgets())


@pytest.mark.parametrize("name", ["light", "dark"])
def test_active_zoom_is_highlighted(app, window, mpms3_files, name):
    from PyQt6.QtGui import QIcon
    window.add_measurement(*mpms3_files, CONSTANTS["MPMS3"], "MPMS3")
    plot = window.current_plot()
    window.set_theme(name)
    pump(app)
    action = plot.toolbar._actions["zoom"]
    widget = plot.toolbar.widgetForAction(action)

    def background():
        return widget.grab().toImage().pixelColor(widget.width() // 2, 3)
    before = background()
    action.trigger()
    pump(app)
    after = background()
    assert sum(abs(a - b) for a, b in zip(before.getRgb(), after.getRgb())) > 150
    size = plot.toolbar.iconSize()
    assert action.icon().pixmap(size, QIcon.Mode.Normal, QIcon.State.On).toImage() != \
        action.icon().pixmap(size, QIcon.Mode.Normal, QIcon.State.Off).toImage()
    action.trigger()
