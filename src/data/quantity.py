# -*- coding: utf-8 -*-
"""
The quantities which can be calculated from the moments of a measurement, e.g. the molar
susceptibility, its product with the temperature or its derivative, and their names.
"""
from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from .measurement import Measurement

import numpy as np

from .curves import curve_derivative

# name, unit above and below the fraction line, needed properties of the sample
QUANTITIES : dict[str, tuple] = {
    "moment": ("Magnetisation", ["emu"], [], ()),
    "moment mu bohr": ("Magnetisation", [r"$\mu_B$"], ["f.u."], ("molar mass", "sample mass")),
    "mass magnetisation": ("Magnetisation", ["emu"], ["g"], ("sample mass",)),
    "molar magnetisation": ("Magnetisation", ["emu"], ["mol"], ("molar mass", "sample mass")),
    "volume": ("Susceptibility", ["emu"], ["cm^3"], ("density", "sample mass")),
    "mass": ("Mass susceptibility", ["emu"], ["g"], ("sample mass",)),
    "molar": ("Molar susceptibility", ["emu"], ["mol"], ("molar mass", "sample mass")),
}

def is_missing(value : str | float | None) -> bool:
    '''
    Checks if a sample property from the file header is unusable for a conversion.

    Parameters
    ----------
    value : str | float | None
        The property, e.g. the mass, the density or the molar mass of the sample.

    Returns
    -------
    bool
        True if the value is not given, is not a number or is not positive.

    '''
    try:
        return not float(value) > 0
    except (TypeError, ValueError):
        return True

def missing_property(measurement : Measurement, quantity : str) -> str | None:
    '''
    The first property of the sample which is needed for a quantity, but not known.

    Parameters
    ----------
    measurement : Measurement
        The measurement with the properties of its sample.
    quantity : str
        A name in QUANTITIES.

    Returns
    -------
    str | None
        "sample mass", "molar mass" or "density", None if nothing is missing.

    '''
    file = measurement.sample_rdf
    values = {"sample mass": file.sample_mass, "molar mass": file.sample_molar_mass, "density": file.sample_density}
    return next((name for name in QUANTITIES[quantity][3] if is_missing(values[name])), None)

def calculate_quantity(measurement : Measurement, quantity : str = "moment", center : str = "free",
                       times_temperature : bool = False, inverse : bool = False,
                       derivative : str | None = None, points : int = 3) -> np.ndarray:
    '''
    Calculates a quantity for all datapoints of a measurement.

    Parameters
    ----------
    measurement : Measurement
        The measurement.
    quantity : str
        A name in QUANTITIES: "moment", "moment mu bohr", "mass magnetisation", "molar
        magnetisation", or the susceptibilities "volume", "mass" and "molar".
    center : str
        If the fits with a "free" or a "fixed" center are used.
    times_temperature : bool
        Multiplies the quantity by the temperature.
    inverse : bool
        Takes the inverse, after the multiplication.
    derivative : str | None
        "T" or "H" for the derivative against temperature or field as the last step.
    points : int
        The number of points for the derivative, see calculation.derivative.

    Returns
    -------
    np.ndarray
        The values, nan where the derivative is not defined.

    '''
    fixed = center == "fixed"
    if quantity in ("volume", "mass", "molar"):
        name = quantity + "_susceptibility"
        y = getattr(measurement, name + "_fixed_ctr" if fixed else name)
    else:
        y = measurement.moment_fixed_ctr if fixed else measurement.moment
        file = measurement.sample_rdf
        # the mass is given in mg
        if quantity == "moment mu bohr":
            # 1 mu_B per formula unit corresponds to 5585 emu/mol
            y = 1000 * y * float(file.sample_molar_mass) / (float(file.sample_mass) * 5585)
        elif quantity == "mass magnetisation":
            y = 1000 * y / float(file.sample_mass)
        elif quantity == "molar magnetisation":
            y = 1000 * y * float(file.sample_molar_mass) / float(file.sample_mass)
    if times_temperature:
        y = y * measurement.temperature
    if inverse:
        y = 1 / y
    if derivative is not None:
        y = curve_derivative(measurement.temperature, measurement.field, y, derivative, points)
    return y

def quantity_label(quantity : str = "moment", times_temperature : bool = False, inverse : bool = False,
                   derivative : str | None = None) -> str:
    '''
    The name and the unit of a quantity for the axis of a plot. The parameters are the same as
    for calculate_quantity.
    '''
    name, above, below, _ = QUANTITIES[quantity]
    above, below = list(above), list(below)
    if times_temperature:
        name += " \u00b7 T"
        above.append("K")
    if inverse:
        above, below = below, above
        if derivative is None and not times_temperature:
            name = "Inverse " + name[0].lower() + name[1:]
        else:
            name = "1/({})".format(name)
    if derivative is not None:
        name = "d({})/d{}".format(name, derivative)
        unit = "K" if derivative == "T" else "Oe"
        if unit in above:
            above.remove(unit)
        else:
            below.append(unit)
    text = " ".join(above) or "1"
    if len(below) > 0:
        text += "/" + (below[0] if len(below) == 1 else "({})".format(" ".join(below)))
    return "{} [{}]".format(name, text)
