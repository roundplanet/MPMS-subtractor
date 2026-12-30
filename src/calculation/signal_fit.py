# -*- coding: utf-8 -*-
"""
Dipole response of the second order gradiometer and the fit of it to a measured scan.

Created on Mon May 12 13:55:18 2025

@author: kaisjuli
"""
import numpy as np
from scipy.optimize import curve_fit

def dipole_response(distance : np.ndarray, radius : float, coil_distance : float) -> np.ndarray:
    '''
    The signal of a point-like dipole with the amplitude 1.

    Parameters
    ----------
    distance : np.ndarray
        The distance of the dipole to the center of the gradiometer.
    radius : float
        The radius of the pickup coils.
    coil_distance : float
        The distance between the center and the outer coils.

    '''
    def coil(z):
        # the same as (radius**2 + z**2)**(-3/2), but several times faster
        square = radius**2 + z * z
        return 1 / (square * np.sqrt(square))
    return radius**2 * (2 * coil(distance) - coil(distance + coil_distance) - coil(distance - coil_distance))

def dipole_derivative(distance : np.ndarray, radius : float, coil_distance : float) -> np.ndarray:
    '''
    The derivative of dipole_response with respect to the distance.
    '''
    def coil(z):
        square = radius**2 + z * z
        return -3 * z / (square * square * np.sqrt(square))
    return radius**2 * (2 * coil(distance) - coil(distance + coil_distance) - coil(distance - coil_distance))

def gradiometer_function(COIL_RADIUS : float, COIL_DISTANCE : float) -> callable:
    '''
    Creates the response function of a second order gradiometer with a free center.

    Parameters
    ----------
    COIL_RADIUS : float
        The radius of the pickup coils, in the unit of the scan position.
    COIL_DISTANCE : float
        The distance between the center and the outer coils, in the same unit.

    Returns
    ----------
    callable
        The function voltage(z, A, S, m, C), which can be passed to curve_fit.

    '''

    def gradiometer_function(z : float, A : float, S : float, m : float, C : float) -> float:
        '''
        The theoretical function of a magnetic pointlike dipol crossing a second gradiometer. The
        radius of the coils and the distance between them is defined in the constant file.
    
        Parameters
        ----------
        z : float
            The position of the dipole.
        A : float
            The amplitude of the signal.
        S : float
            The veritcal shift of the signal.
        m : float
            The slope of the signal.
        C : float
            The center of the signal.
    
        Returns
        -------
        float
            The generated signal at the given position of the dipole.
    
        '''
        return S + A * dipole_response(z - C, COIL_RADIUS, COIL_DISTANCE) + m * z
    return gradiometer_function

def gradiometer_function_fixed_center(C : float, COIL_RADIUS : float, COIL_DISTANCE : float) -> callable:
    '''
    The theoretical function of a magnetic pointlike dipol crossing a second gradiometer
    at a fixed center.

    Parameters
    ----------
    C : float
        The fixed center.

    Returns
    -------
    callable
        The gradiometer fucntion with a fixed center.

    '''
    def gradiometer_function(z : float, A : float, S : float, m : float) -> float:
        '''
        The theoretical function of a magnetic pointlike dipol crossing a second gradiometer. The
        radius of the coils and the distance between them is defined in the constant file.

        Parameters
        ----------
        z : float
            The position of the dipole.
        A : float
            The amplitude of the signal.
        S : float
            The veritcal shift of the signal.
        m : float
            The slope of the signal.
        C : float
            The center of the signal.

        Returns
        -------
        float
            The generated signal at the given position of the dipole.

        '''
        return S + A * dipole_response(z - C, COIL_RADIUS, COIL_DISTANCE) + m * z
    return gradiometer_function

def fit_signal(position : np.ndarray,
               voltage : np.ndarray,
               constants : dict[str, float],
               p0 : None | list[float] = None,
               fixed_center : bool = False,
               center_pos : float = 0.0
               ) -> list[np.ndarray]:
    '''
    Fits the signal to the theoretical function of of a magnetic pointlike dipol crossing
    a second gradiometer.

    Parameters
    ----------
    position : np.ndarray
        The position of the dipole.
    voltage : np.ndarray
        The generated voltage of the dipole.
    p0 : None | list[float], optional
        The initial starting condition for the fit. The default is None.
    fixed_center : bool, optional
        If the fit is performed with a fixed center of the signal. The default is False.
    center_pos : float, optional
        The fixed center of the signal. The default is 0.0.

    Returns
    -------
    result : list[np.ndarray]
        The fitting result.

    '''
    if p0 is None:
        # amplitude, offset, slope and center; 37 mm is a typical center of the MPMS3
        p0 : list[float] = [0, np.mean(voltage), 0, 37]
    coils = constants["COIL_RADIUS"], constants["COIL_DISTANCE"]
    if fixed_center:
        # amplitude, offset and slope are linear parameters, so the best values are calculated directly
        functions = np.stack([dipole_response(position - center_pos, *coils), np.ones_like(position), position], axis=1)
        q, r = np.linalg.qr(functions)
        inverse = np.linalg.inv(r)
        coefficients = inverse @ (q.T @ voltage)
        variance = np.sum((voltage - functions @ coefficients)**2) / (len(position) - 3)
        return coefficients, inverse @ inverse.T * variance
    
    def jacobian(z, A, S, m, C):
        # the exact derivatives save most of the evaluations of the function
        return np.stack([dipole_response(z - C, *coils), np.ones_like(z), z, -A * dipole_derivative(z - C, *coils)], axis=1)
    return curve_fit(gradiometer_function(*coils), position, voltage, p0=p0, jac=jacobian)

def convert_amplitude_to_moment(amplitude : float, constants : dict[str, float]) -> float:
    '''
    Converts the fitted ampliutde to the corresponding moment value. The corresponding
    calibration factors are defined in the constants file.

    Parameters
    ----------
    amplitude : float
        The fitted amplitude of the signal.

    Returns
    -------
    float
        The converted moment.

    '''
    return - constants["SYSTEM_CALIBRATION"] * constants["DC_CALIBRATION_FACTOR"] * amplitude / 1000