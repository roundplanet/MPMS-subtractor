# -*- coding: utf-8 -*-
"""
Settings which are kept after the program is closed, stored in a file of the Windows user.
"""
from PyQt6.QtCore import QSettings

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
