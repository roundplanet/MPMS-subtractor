# -*- coding: utf-8 -*-
"""
Settings which are kept after the program is closed, stored in a file of the Windows user.
"""
from PyQt6.QtCore import QSettings

from ..parameters import all_parameters, current, reset_parameters, set_parameter

# all settings with their default; the type of the default is also the type of the setting
DEFAULTS : dict[str, str | bool | int] = {
    "appearance/theme": "light",
    "panels/measurements_visible": True,
    "panels/measurements_size": 340,
    "panels/scans_visible": True,
    "panels/scans_size": 420,
    "panels/table_visible": True,
    "panels/table_size": 240,
}

def __settings_file__() -> QSettings:
    '''
    Opens the settings file.
    '''
    return QSettings(QSettings.Format.IniFormat, QSettings.Scope.UserScope, "MPMS Subtractor", "MPMS Subtractor")

def get_setting(name : str) -> str | bool | int:
    '''
    Reads a setting. The default is returned if it is not stored or not readable.
    '''
    default = DEFAULTS[name]
    try:
        return __settings_file__().value(name, default, type=type(default))
    except TypeError:
        return default

def set_setting(name : str, value : str | bool | int) -> None:
    '''
    Stores a setting, which has to be listed in DEFAULTS.
    '''
    assert name in DEFAULTS
    __settings_file__().setValue(name, value)

def load_parameters() -> None:
    '''
    Uses the stored parameters of the calculation. The defaults are used for all others and for
    values which are not readable.
    '''
    reset_parameters()
    file = __settings_file__()
    for name in all_parameters():
        try:
            value = float(file.value("calculation/" + name))
        except (TypeError, ValueError):
            continue
        # "nan" is a readable number, too
        if value == value:
            set_parameter(name, value)

def store_parameter(name : str, value : int | float) -> None:
    '''
    Changes and stores a parameter of the calculation. Defaults are not stored, so that they
    follow the constants files.
    '''
    set_parameter(name, value)
    if getattr(current, name) == all_parameters()[name].default:
        __settings_file__().remove("calculation/" + name)
    else:
        __settings_file__().setValue("calculation/" + name, getattr(current, name))
