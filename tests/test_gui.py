"""Tests which drive the real windows and dialogs without a display."""
from pathlib import Path

import numpy as np
import pytest

from conftest import CONSTANTS, POINTS, write_mpms3, write_mpms5

pytestmark = pytest.mark.usefixtures("app")


@pytest.fixture
def window(app):
    from src.gui.main_window import MainWindow
    w = MainWindow()
    yield w
    w.close()


def add(window, sample, background=None, device="MPMS3"):
    window.add_measurement(sample, background, CONSTANTS[device], device, True)
    layout = window._file_list.layout()
    collapsible = layout.itemAt(layout.count() - 1).widget()
    return collapsible, collapsible.plot_windows[0].measurement_dataplot


def open_datapoint(plot, measurement, index=0):
    from src.gui.datapointplotdialog import DatapointPlotDialog
    dialog = DatapointPlotDialog(plot, measurement, np.arange(len(measurement)), index)
    plot.dialogs.append(dialog)
    return dialog


def patch_file_dialog(monkeypatch, module, method, result):
    monkeypatch.setattr(module.QFileDialog, method, lambda *args, **kwargs: (result, ""))


def test_fit_errors_are_standard_deviations_of_the_right_parameter(window, mpms3_files):
    collapsible, plot = add(window, *mpms3_files)
    mdp = collapsible.measurement[0]
    mdp.datapoint_result["fit_err"] = np.diag([4.0, 9.0, 16.0, 25.0])  # A, S, m, C
    dialog = open_datapoint(plot, collapsible.measurement)
    errors = [labels["tl"].text().split("\u00B1 ")[1] for labels in
              (dialog.amplitude_labels, dialog.yoffset_labels, dialog.drift_labels, dialog.xoffset_labels)]
    assert errors == ["2.0", "3.0", "4.0", "5.0"]


@pytest.mark.parametrize("center", ["free", "fixed"])
def test_copy_actions(window, mpms3_files, monkeypatch, center):
    from src.gui import datapointplotdialog
    copied = []
    monkeypatch.setattr(datapointplotdialog.pyperclip, "copy", copied.append)
    collapsible, plot = add(window, *mpms3_files)
    getattr(plot, "plot_{}_center".format(center))(None)
    dialog = open_datapoint(plot, collapsible.measurement)
    dialog.current_popup_direction = "tl"
    actions = [a for a in dialog.popMenu.actions() if not a.isSeparator()]
    for action in actions:
        action.trigger()
    assert [text.count("\n") for text in copied] == [120] * 6


def test_every_plot_mode(window, mpms3_files):
    collapsible, plot = add(window, *mpms3_files)
    modes = [plot.moment_mu_bohr_action, plot.mass_magnetisation_action, plot.molar_magnetisation_action,
             plot.volume_x_action, plot.mass_x_action, plot.molar_x_action, plot.moment_action]
    plot.molar_magnetisation_action.trigger()
    assert plot.magnetisation_mode == "moment"  # refused, no molar mass is known yet
    assert "No molar mass" in window._console.toPlainText()
    collapsible.measurement.sample_rdf.set_sample_density(5)
    collapsible.measurement.sample_rdf.set_sample_molar_mass(100)
    open_datapoint(plot, collapsible.measurement)
    for action in modes + [plot.moment_H_action, plot.fixed_center_action, plot.inverse_action]:
        action.trigger()
    assert plot.ax.get_legend() is None


def test_refused_mode_after_bohr_magneton_mode(window, mpms3_files):
    collapsible, plot = add(window, *mpms3_files)
    collapsible.measurement.sample_rdf.set_sample_molar_mass(100)
    plot.moment_mu_bohr_action.trigger()
    plot.volume_x_action.trigger()  # refused, the density is missing
    assert plot.moment_mu_bohr_action.isChecked()


def test_legend_toggles_the_matching_measurement(window, mpms3_files):
    from src.gui.measurementdataplot import MeasurementDataplot
    m = add(window, *mpms3_files)[0].measurement
    plot = MeasurementDataplot([m, m], [None, None], ["", "second"])
    assert list(plot.map_legend_to_scatter.values()) == [plot.ax.collections[1]]


def test_change_background(window, mpms3_files, tmp_path, monkeypatch):
    from src.gui import filecollapsiblewidget
    from src.gui.myqmdisubwindow import MyQMdiSubWindow
    collapsible, plot = add(window, *mpms3_files)
    subset = MyQMdiSubWindow([collapsible.measurement], [collapsible], [np.array([1, 4, 5])])
    collapsible.plot_windows.append(subset)
    open_datapoint(plot, collapsible.measurement)
    # the second temperature has no partner in the new background
    points = [(T + (5 if i == 1 else 0), H, M) for i, (T, H, M) in enumerate(POINTS)]
    new = write_mpms3(tmp_path / "new.rw.dat", points, False)
    patch_file_dialog(monkeypatch, filecollapsiblewidget, "getOpenFileName", new)
    collapsible.__change_bg__(None)
    assert len(collapsible.measurement) == 5 and plot.dialogs == []
    index_map = subset.measurement_dataplot.index_maps[0]
    assert list(collapsible.measurement.temperature_subset(index_map)) == [50.0, 60.0]


def test_remove_measurement_closes_shared_windows(window, mpms3_files, monkeypatch):
    from src.gui import filecollapsiblewidget
    from src.gui.myqmdisubwindow import MyQMdiSubWindow
    first, second = add(window, *mpms3_files)[0], add(window, *mpms3_files)[0]
    shared = MyQMdiSubWindow([first.measurement, second.measurement], [first, second], [None, None])
    window.mdiArea.addSubWindow(shared).show()
    first.plot_windows.append(shared)
    second.plot_windows.append(shared)
    monkeypatch.setattr(filecollapsiblewidget.QMessageBox, "exec", lambda self: 1024)
    first.__remove_from_list__(None)
    assert shared not in second.plot_windows and len(window.measurements) == 1


def test_export(window, mpms3_files, tmp_path, monkeypatch):
    from src.gui import filecollapsiblewidget
    collapsible, _ = add(window, *mpms3_files)
    folder = tmp_path / "run.dat.folder"
    folder.mkdir()
    patch_file_dialog(monkeypatch, filecollapsiblewidget, "getSaveFileName", (folder / "result.dat").as_posix())
    collapsible.__export_measurement__(None)
    data = np.loadtxt(folder / "result.dat", delimiter=",", skiprows=16, usecols=(1, 7))
    np.testing.assert_allclose(data[:, 1], collapsible.measurement.moment)
    info = [line for line in (folder / "result.rw.dat").read_text().splitlines() if line.startswith(";")][0]
    values = dict(part.split(" = ") for part in info.split(";") if part)
    result = collapsible.measurement[0].datapoint_result
    assert float(values["amp free subtracted"][:-2]) == result["fit_coeff"][0]
    assert float(values["amp fixed subtracted"][:-2]) == result["fit_fixed_ctr_coeff"][0]


def test_export_never_overwrites_loaded_raw_data(window, mpms3_files, monkeypatch):
    from src.gui import filecollapsiblewidget
    collapsible, _ = add(window, *mpms3_files)
    messages = []
    monkeypatch.setattr(filecollapsiblewidget.QMessageBox, "critical", lambda *args: messages.append(args))
    before = [Path(f).read_bytes() for f in mpms3_files]
    for f in mpms3_files:
        patch_file_dialog(monkeypatch, filecollapsiblewidget, "getSaveFileName", f.replace(".rw.dat", ".dat"))
        collapsible.__export_measurement__(None)
    assert before == [Path(f).read_bytes() for f in mpms3_files] and len(messages) == 2


def test_open_dialog(app, monkeypatch, mpms3_files):
    from src.gui import openmeasurementdialog as module
    dialog = module.OpenMeasurementDialog()
    assert dialog.constants_filename.endswith("MPMS3_constants.txt")
    dialog.device_cb.setCurrentText("MPMS")
    assert dialog.constants_filename.endswith("MPMS_constants.txt")
    patch_file_dialog(monkeypatch, module, "getOpenFileNames", [mpms3_files[0]])
    dialog.browse_sample_filename(None)
    patch_file_dialog(monkeypatch, module, "getOpenFileName", mpms3_files[1])
    dialog.browse_background_filename(None)
    # cancelling a file dialog keeps the previous selection
    patch_file_dialog(monkeypatch, module, "getOpenFileNames", [])
    patch_file_dialog(monkeypatch, module, "getOpenFileName", "")
    dialog.browse_sample_filename(None)
    dialog.browse_background_filename(None)
    assert (dialog.sample_filenames, dialog.background_filename) == ([mpms3_files[0]], mpms3_files[1])
    assert dialog.starting_dir == str(Path(mpms3_files[0]).parent.as_posix())


def test_converters_ignore_cancelled_dialogs(app, monkeypatch):
    from PyQt6.QtWidgets import QDialogButtonBox
    from src.gui import convert_he3_raw_data_dialog as he3, openmeasurementfromscandialog as scan
    for module, cls, browse in ((he3, he3.ConvertHe3RawDataDialog, "browse_sample_raw_filename"),
                                (scan, scan.ConvertMeasurementFromScanDialog, "browse_logfile_filename")):
        dialog = cls()
        dialog.sample_filename = dialog.save_filename = "x"
        patch_file_dialog(monkeypatch, module, "getOpenFileName", "")
        getattr(dialog, browse)(None)
        assert not dialog.buttonBox.button(QDialogButtonBox.StandardButton.Ok).isEnabled()


def test_scan_conversion(app, tmp_path):
    from src.data import MPMS3RawDataFile
    from src.gui.openmeasurementfromscandialog import ConvertMeasurementFromScanDialog
    scan, log, out = tmp_path / "a.scans.rw.dat", tmp_path / "log.dat", tmp_path / "out.rw.dat"
    rows = [",{},{},{}".format(t, z, np.sin(z)) for t in (100, 200) for z in np.linspace(20, 50, 30)]
    scan.write_text("\n".join(["[Header]", "TITLE,scan", "[Data]", "Comment,Time,Pos,Raw"] + rows) + "\n")
    log_rows = ["0,{},{},{},".format(t, T, 500) + "0," * 20 + "10" for t, T in ((101, 5), (201, 7))]
    log.write_text("\n".join(["[Header]", "[Data]", "titles"] + log_rows) + "\n")
    dialog = ConvertMeasurementFromScanDialog()
    dialog.sample_filename, dialog.logfile_filename, dialog.save_filename = str(scan), str(log), str(out)
    dialog.convert()
    rdf = MPMS3RawDataFile(str(out))
    assert [(d.temperature, d.field, d.squid_range) for d in rdf] == [(5, 500, 10), (7, 500, 10)]


def test_he3_conversion(app, tmp_path):
    from src.data import MPMS3RawDataFile
    from src.gui.convert_he3_raw_data_dialog import ConvertHe3RawDataDialog
    raw = write_mpms3(tmp_path / "a.rw.dat", POINTS[:2])
    he3, out = tmp_path / "a.dat", tmp_path / "out.rw.dat"
    he3_rows = ["0,{},".format(t) + "0," * 70 + str(T) for t, T in ((0, 0.5), (100, 0.7))]
    he3.write_text("\n".join(["[Header]", "[Data]", "titles"] + he3_rows) + "\n")
    dialog = ConvertHe3RawDataDialog()
    dialog.sample_filename, dialog.sample_raw_filename, dialog.save_filename = str(he3), raw, str(out)
    dialog.convert()
    assert [d.temperature for d in MPMS3RawDataFile(str(out))] == [0.5, 0.7]


def test_multiple_plot_dialog_needs_a_measurement(window, mpms3_files):
    from src.gui.multipleplotdialog import MultiplePlotDialog
    assert not MultiplePlotDialog(window.measurements).add_pb.isEnabled()
    add(window, *mpms3_files)
    dialog = MultiplePlotDialog(window.measurements)
    dialog.add_pb.click()
    dialog.update_pb.click()
    assert len(dialog.ax.collections) == 1


def test_mpms5_datapoint_information(window, tmp_path):
    collapsible, plot = add(window, write_mpms5(tmp_path / "a.dc.raw", POINTS), device="MPMS")
    dialog = open_datapoint(plot, collapsible.measurement)
    dialog.nr_tl_tb.click()
    assert dialog.more_info_widget.pos_shift_lb.text() == "0.0 mm"
