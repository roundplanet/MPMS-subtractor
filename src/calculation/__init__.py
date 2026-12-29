# -*- coding: utf-8 -*-
"""
Numerical core: background subtraction, dipole fit and conversion to a magnetic moment.

Created on Mon May 12 14:24:35 2025

@author: kaisjuli
"""

from .signal_fit import gradiometer_function
from .signal_fit import gradiometer_function_fixed_center
from .signal_fit import fit_signal
from .signal_fit import convert_amplitude_to_moment
from .background_subtraction import subtract_background
from .background_shift import estimate_background_shift