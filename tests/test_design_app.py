"""
Tests of the design test app. Can be deleted together with the folder design_test.
"""
import matplotlib as mpl
import pytest
from matplotlib.backend_bases import MouseEvent
from PyQt6.QtWidgets import QMessageBox

from design_test.__main__ import Session, Shell
from design_test.window import QUANTITIES, Card


def pump(app):
    for _ in range(5):
        app.processEvents()


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return str(tmp_path_factory.mktemp("examples"))


@pytest.fixture
def shell(app, folder):
    # the designs change the look of the whole application
    palette, font = app.palette(), app.font()
    with mpl.rc_context():
        shell = Shell(Session(folder))
        shell.resize(1400, 900)
        shell.show()
        shell.set_design("A")
        pump(app)
        yield shell
        shell.close()
        shell.deleteLater()
        pump(app)
    app.setStyleSheet("")
    app.setPalette(palette)
    app.setFont(font)


def click_datapoint(plot, scatter_nr, index, dblclick=False):
    """Clicks on the drawn position of a datapoint, like the mouse."""
    canvas = plot.figure_canvas
    canvas.draw()
    x, y = plot.ax.transData.transform(plot.ax.collections[scatter_nr].get_offsets()[index])
    canvas.callbacks.process("button_press_event", MouseEvent("button_press_event", canvas, x, y, 1, dblclick=dblclick))


def test_session_is_kept_in_all_designs(app, shell):
    m = shell.session.measurements[1]
    shell.design.select(m, 7)
    shell.design.current_plot().action_dic["molar"].trigger()
    for key in "BCDEFGHA":
        shell.set_design(key)
        pump(app)
        design = shell.design
        assert len(design.plots()) == 5
        assert design.current_plot().magnetisation_mode == "molar"
        assert design.plots()[4].temperature_dependent is False
        assert (shell.session.current, design.selected_index()) == (m, 7)
        assert design.current_plot().marked == (m, 7)
        cards = [c for c in design.findChildren(Card) if not c.isHidden()]
        assert len(cards) == (0 if key in "AB" else 4)


@pytest.mark.parametrize("key", "ABCDEFGH")
def test_click_and_double_click(app, shell, key):
    shell.set_design(key)
    pump(app)
    design = shell.design
    for name in design.panels:
        design.set_panel_visible(name, True)
    pump(app)
    plot = design.current_plot()
    click_datapoint(plot, 2, 20)
    pump(app)
    m = shell.session.measurements[2]
    assert (shell.session.current, design.selected_index()) == (m, 20)
    assert design.table.currentRow() == 20
    assert design.scans.values["Temperature"].text() == "{:.2f} K".format(m.temperature[20])
    click_datapoint(plot, 2, 20, dblclick=True)
    pump(app)
    assert plot.dialogs[0].indexes["tl"] == 20
    shell.set_design("A")
    assert plot.dialogs == []


@pytest.mark.parametrize("key", "DF")
def test_plot_options(app, shell, key):
    shell.set_design(key)
    design = shell.design
    plot = design.current_plot()
    for mode, _ in QUANTITIES:
        design.options.choose("quantity", mode)
        assert plot.magnetisation_mode == mode
    for name in ("inverse", "log_x", "log_y"):
        design.options.choose(name, None)
        assert getattr(plot, name) and design.options.checks[name].isChecked()
    design.options.choose("center", "fixed")
    # the right click menu changes the options as well
    plot.moment_H_action.trigger()
    group = design.options.groups["axis"]
    assert group[False].isChecked() if key == "D" else group.currentData() is False
    # without a mass the quantity is refused and the old one stays selected
    plot.measurements[0].sample_rdf.sample_mass = None
    design.options.choose("quantity", "mass")
    group = design.options.groups["quantity"]
    assert plot.magnetisation_mode == "molar"
    assert group["molar"].isChecked() if key == "D" else group.currentData() == "molar"
    assert "No sample mass" in design.statusBar().currentMessage()


def test_panels_steps_and_closed_plots(app, shell):
    shell.set_design("F", "B")
    pump(app)
    design = shell.design
    design.table.selectRow(5)
    assert design.selected_index() == 5
    design.step(-6)
    assert design.selected_index() == len(shell.session.current) - 1
    design.mdiArea.closeAllSubWindows()
    pump(app)
    assert design.plots() == []
    design.open_datapoints()
    pump(app)
    assert len(design.plots()) == 1 and len(design.current_plot().dialogs) == 1


def test_remove_all_measurements(app, shell, monkeypatch):
    shell.set_design("E")
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Ok.value)
    for remaining in (3, 2, 1, 0):
        shell.design.collapsible(shell.session.current).remove_pb.click()
        pump(app)
        assert len(shell.session.measurements) == remaining
    assert shell.design.plots() == [] and shell.session.current is None
    shell.set_design("F")
    pump(app)
