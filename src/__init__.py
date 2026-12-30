# -*- coding: utf-8 -*-
"""
Background subtraction of the raw scans of the MPMS3 and the MPMS5.

The calculation does not need the windows. Other programs install it as the package mpms_subtractor:

    from mpms_subtractor import Measurement

    m = Measurement("sample.rw.dat", "background.rw.dat", device="MPMS3", direct_mapping=False)
    m.temperature, m.field, m.moment_fixed_ctr      # K, Oe, emu
"""
from .calculation import convert_amplitude_to_moment, estimate_background_shift, fit_signal, gradiometer_function
from .data import Measurement, MeasurementDataPoint, MPMS3RawDataFile, MPMSRawDataFile
from .data.curves import Curve, find_curves
from .data.measurement import read_constants
