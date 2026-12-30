# -*- coding: utf-8 -*-
"""
All values of the calculation which can be changed, with their defaults. The settings window creates
its pages from this list. Other programs change a value by

    from mpms_subtractor.parameters import current
    current.step_size = 3

before a measurement is loaded.
"""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import NamedTuple

CONSTANTS_FOLDER : Path = Path(__file__).resolve().parent / "constants"

class Parameter(NamedTuple):
    '''
    A value of the calculation.

    Attributes
    ----------
    name : str
        The name of the value in current.
    label : str
        The description in the settings window.
    default : int | float
        The original value. Its type is also the type of the parameter.
    minimum, maximum : int | float
        The allowed range.
    unit : str
        The unit, can be empty.
    decimals : int
        The number of decimals in the settings window.
    explanation : str
        What the value changes.

    '''
    name : str
    label : str
    default : int | float
    minimum : int | float
    maximum : int | float
    unit : str = ""
    decimals : int = 2
    explanation : str = ""

class Group(NamedTuple):
    '''
    Parameters which belong together, shown on one page of the settings window.

    Attributes
    ----------
    title : str
        The title of the page.
    explanation : str
        What the parameters are used for.
    parameters : list[Parameter]
        The parameters.
    needs_calculation : bool
        If the measurements have to be calculated again after a change. Otherwise only their
        plots change.

    '''
    title : str
    explanation : str
    parameters : list[Parameter]
    needs_calculation : bool = True

def read_constants(filename : str | Path) -> dict[str, float]:
    '''
    Reads a file with one "NAME,value" pair per line.

    Parameters
    ----------
    filename : str | Path
        The filename of the constants file.

    '''
    constants : dict[str, float] = {}
    with open(filename) as f:
        for line in f:
            if line.strip():
                name, value = line.strip().split(",", 1)
                constants[name] = float(value)
    return constants

def constants_file(device : str) -> Path:
    '''
    The constants file of a device, "MPMS3" or "MPMS".
    '''
    return CONSTANTS_FOLDER / "{}_constants.txt".format(device)

def __device_group__(device : str, title : str, unit : str) -> Group:
    '''
    The constants of a device. Their defaults are the values of its constants file.
    '''
    try:
        constants = read_constants(constants_file(device))
    except (OSError, ValueError):
        # the program can start, the error is shown when a measurement is opened
        constants = {}
    labels = {"COIL_RADIUS": ("Radius of the coils", unit, 4, "Radius of the pickup coils."),
              "COIL_DISTANCE": ("Distance of the coils", unit, 4, "Distance between the center and the outer coils."),
              "SYSTEM_CALIBRATION": ("System calibration", "", 8, "Moment = -(system calibration) x (DC calibration factor) x amplitude / 1000"),
              "DC_CALIBRATION_FACTOR": ("DC calibration factor", "", 4,
                                        "Moment = -(system calibration) x (DC calibration factor) x amplitude / 1000")}
    parameters = [Parameter("{}_{}".format(device, name).lower(), label, constants[name], 10**-decimals, 1000, unit, decimals, text)
                  for name, (label, unit, decimals, text) in labels.items() if name in constants]
    return Group(title, "Geometry and calibration of the device. They are used together with the constants file of the program. "
                 "Another constants file which is selected when opening a measurement is not changed by them.", parameters)

GROUPS : list[Group] = [
    Group("Scan matching", "Sample and background scans are only subtracted if their temperature and field are similar enough.", [
        Parameter("match_temperature", "Largest temperature difference", 0.25, 0.001, 100, "K", 3,
                  "Sample scans without a background scan within this difference are left out."),
        Parameter("match_field", "Largest field difference", 2.0, 0.01, 10000, "Oe", 2,
                  "Sample scans without a background scan within this difference are left out."),
    ]),
    Group("Jump correction", "A sudden step of the SQUID voltage inside of an MPMS3 scan is removed. Its height is determined from the "
          "points on both sides.", [
        Parameter("step_size", "Smallest jump", 2.0, 0.1, 1e6, "\u00d7 average step", 2,
                  "A step of the voltage is a jump if its difference to the steps around it is this many times larger than the\n"
                  "average step of the scan. A very large value switches the correction off."),
        Parameter("step_noise", "Smallest jump, relative to the noise", 20.0, 3, 1e6, "\u00d7 noise", 1,
                  "The difference also has to be this many times larger than the usual scatter of the steps.\n"
                  "Smaller values can mistake noise for a jump."),
        Parameter("step_points", "Points on each side", 10, 4, 50, "", 0,
                  "Number of points before and after the jump which are used to determine its height."),
        Parameter("step_degree", "Degree of the polynomial", 4, 1, 6, "", 0, "Degree of the polynomial through these points."),
        Parameter("step_neighbors", "Neighboring points", 1, 0, 5, "", 0,
                  "Points directly before and after the jump can already be shifted. This number of them is replaced on each side."),
        Parameter("voltage_limit", "Largest valid raw voltage", 500.0, 0.1, 1e6, "V", 1,
                  "Points with a larger raw voltage are outside of the range of the electronics and are removed. Also used for the MPMS5."),
    ]),
    Group("Jump correction MPMS5", "Scans of the MPMS5 have fewer points. A jump is removed by extrapolating the points on one side.", [
        Parameter("jump_factor", "Smallest jump", 10.0, 1.5, 1e6, "\u00d7 average step", 1,
                  "Steps of the voltage which are this many times larger than the average step of the scan are corrected.\n"
                  "Smaller values find more jumps, but can also change real signals. A very large value switches the correction off."),
        Parameter("jump_points", "Points for the extrapolation", 10, 3, 100, "", 0,
                  "Number of points next to the jump which are used to extrapolate the signal to its other side."),
        Parameter("jump_degree", "Degree of the polynomial", 2, 1, 5, "", 0,
                  "Degree of the polynomial through these points: 1 is a line, 2 a parabola."),
    ]),
    Group("Background shift", "Estimation of the height difference between sample and background measurement. Only for the MPMS3.", [
        Parameter("max_shift", "Largest tested shift", 1.0, 0.1, 5, "mm", 2,
                  "Larger values make the calculation slower and shorten the used part of the scans."),
        Parameter("shift_step", "Step of the tested shifts", 0.01, 0.01, 0.1, "mm", 2, "Accuracy of the shift of a single scan."),
        Parameter("max_center_distance", "Largest distance of the sample to the center", 5.0, 0.5, 15, "mm", 1,
                  "The center of the sample is searched within this distance to the center given in the file.\n"
                  "Further away, the side maximum of the signal can be mistaken for a sample with the opposite sign."),
        Parameter("center_step", "Step of the tested centers", 0.1, 0.02, 1, "mm", 2, "Smaller values are slower."),
        Parameter("shift_min_temperature", "Only scans above", 50.0, 0, 1000, "K", 1,
                  "At low temperatures the background and the sample often have additional contributions."),
        Parameter("shift_scans", "Scans for each direction", 6, 1, 100, "", 0,
                  "Number of scans which are used, separately for up and down. More scans are slower."),
        Parameter("shift_points", "Points for each scan", 150, 30, 1000, "", 0, "The scans are interpolated to this number of positions."),
        Parameter("shift_weak_background", "Weakest used background", 10.0, 0, 100, "% of the strongest", 1,
                  "Weaker background scans, e.g. close to zero field, contain no information about their position."),
        Parameter("min_shift", "Smallest applied shift", 0.05, 0, 5, "mm", 2, "Smaller shifts are not applied automatically."),
        Parameter("max_shift_spread", "Largest spread of the scans", 0.1, 0.01, 5, "mm", 2,
                  "If the shifts of the single scans differ by more, the shift is not applied automatically."),
        Parameter("max_misfit_ratio", "Largest remaining misfit", 75.0, 1, 100, "%", 1,
                  "The shift is only applied automatically if it reduces the misfit of the dipole fit at least to this part."),
    ]),
    Group("Curve recognition", "Splits a measurement into its M(T) and M(H) curves.", [
        Parameter("curve_min_points", "Fewest points of a curve", 4, 2, 1000, "", 0, "Shorter parts are listed as single points."),
        Parameter("curve_field_tolerance", "Field tolerance", 2.0, 0.01, 1000, "Oe", 2,
                  "Smaller changes of the field are regarded as constant."),
        Parameter("curve_field_tolerance_percent", "Field tolerance, relative", 0.1, 0, 50, "%", 3,
                  "The larger one of both tolerances is used for M(T)."),
        Parameter("curve_temperature_tolerance", "Temperature tolerance", 0.1, 0.001, 100, "K", 3,
                  "Smaller changes of the temperature are regarded as constant."),
        Parameter("curve_temperature_tolerance_percent", "Temperature tolerance, relative", 2.0, 0, 50, "%", 2,
                  "The larger one of both tolerances is used for M(H)."),
        Parameter("curve_turn", "Smallest change of direction", 0.05, 0.001, 100, "K", 3,
                  "The temperature has to go back by more than this to separate warming and cooling."),
        Parameter("curve_turn_percent", "Smallest change of direction, relative", 10.0, 0, 100, "% of the range", 1,
                  "The larger one of both limits is used."),
        Parameter("curve_stability", "Stability of the temperature", 0.01, 0, 10, "K", 3,
                  "Deviations of repeated scans at the same setpoint. The relative value is added."),
        Parameter("curve_stability_percent", "Stability of the temperature, relative", 0.02, 0, 10, "%", 3,
                  "Relative to the largest temperature of the curve."),
        Parameter("curve_median_points", "Points before and after a new setpoint", 5, 1, 50, "", 0,
                  "The median of these points decides if the temperature changed permanently during M(H)."),
        Parameter("curve_field_step", "Largest gap in a field sweep", 3.0, 1, 100, "\u00d7 usual step", 1,
                  "After a change of the temperature, a larger step of the field starts a new curve."),
    ], False),
    Group("Derivative", "Scans at the same temperature or field are averaged before the derivative is calculated.", [
        Parameter("repeat_temperature", "Same temperature within", 0.001, 0, 10, "K", 4, "The relative value is added."),
        Parameter("repeat_temperature_percent", "Same temperature within, relative", 0.005, 0, 10, "%", 4, "Relative to the temperature."),
        Parameter("repeat_field", "Same field within", 0.1, 0, 1000, "Oe", 2, "The relative value is added."),
        Parameter("repeat_field_percent", "Same field within, relative", 0.001, 0, 10, "%", 4, "Relative to the field."),
        Parameter("repeat_step_percent", "Same point below", 20.0, 0, 90, "% of the step", 1,
                  "Points are also averaged if they are closer than this part of the largest step around them."),
    ], False),
    __device_group__("MPMS3", "MPMS3", "mm"),
    __device_group__("MPMS", "MPMS5", "cm"),
]

# the values which are used by the calculation
current : SimpleNamespace = SimpleNamespace()

def all_parameters() -> dict[str, Parameter]:
    '''
    The parameters of all groups by their name.
    '''
    return {parameter.name: parameter for group in GROUPS for parameter in group.parameters}

def set_parameter(name : str, value : int | float) -> None:
    '''
    Changes a parameter. Values outside of the allowed range are replaced by the closest allowed one.
    '''
    parameter = all_parameters()[name]
    setattr(current, name, type(parameter.default)(min(max(value, parameter.minimum), parameter.maximum)))

def reset_parameters() -> None:
    '''
    Uses the defaults again.
    '''
    vars(current).update({name: parameter.default for name, parameter in all_parameters().items()})

def snapshot() -> SimpleNamespace:
    '''
    A copy of the current values, which does not change anymore.
    '''
    return SimpleNamespace(**vars(current))

@contextmanager
def use(values : SimpleNamespace):
    '''
    Uses other values inside of a with block, e.g. the ones with which a measurement was loaded.
    '''
    before = dict(vars(current))
    vars(current).update(vars(values))
    try:
        yield
    finally:
        vars(current).update(before)

def device_constants(device : str) -> dict[str, float]:
    '''
    The current constants of a device, "MPMS3" or "MPMS", with the names of its constants file.
    '''
    return {name: getattr(current, "{}_{}".format(device, name).lower()) for name in read_constants(constants_file(device))
            if hasattr(current, "{}_{}".format(device, name).lower())}

reset_parameters()
