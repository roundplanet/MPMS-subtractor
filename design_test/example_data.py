"""
Four calculated example curves, written as MPMS3 raw files like the ones of the device.

The scans are created with the dipole function of the program, a background signal, noise
and a few voltage jumps. No measured data is used.
"""
import os

import numpy as np

from src.calculation import gradiometer_function

CONSTANTS_FILE : str = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                    "src", "constants", "MPMS3_constants.txt")
# moment per fitted amplitude in emu/V, from the constants file
MOMENT_PER_VOLT : float = 0.00285897 * 14.7029 / 1000
CENTER : float = 36.6  # mm, slightly beside the 37 mm in the files, so free and fixed center differ

def __ferromagnet__() -> list[tuple]:
    '''
    Zero field cooled and field cooled curve with a Curie temperature of 35 K.
    '''
    T = np.concatenate([np.arange(2, 30, 2), np.arange(30, 42, 1), np.arange(42, 101, 4)])
    x = 1 - (T / 35)**1.5
    # order parameter, rounded at the transition by the field
    fc = 2.0e-3 * (0.5 * (x + np.sqrt(x**2 + 1e-3)))**0.4
    zfc = fc * (0.35 + 0.65 * np.clip(T / 35, 0, 1)**3)
    return list(zip(T, 100 + 0 * T, zfc)) + list(zip(T, 100 + 0 * T, fc))[::-1]

def __antiferromagnet__() -> list[tuple]:
    '''
    Maximum at the Neel temperature of 18 K.
    '''
    T = np.concatenate([np.arange(2, 14, 1), np.arange(14, 23, 0.5), np.arange(23, 101, 3)])
    above = 3.6e-2 / (T + 12)
    peak = 3.6e-2 / 30
    moment = np.where(T > 18, above, peak * (0.62 + 0.38 * (T / 18)**2))
    return list(zip(T, 1000 + 0 * T, moment))

def __paramagnet__() -> list[tuple]:
    '''
    Curie-Weiss law with a small Weiss temperature.
    '''
    T = np.concatenate([np.arange(2, 10, 0.5), np.arange(10, 30, 2), np.arange(30, 101, 5)])
    return list(zip(T, 1000 + 0 * T, 6.0e-3 / (T + 1.5) + 2e-5))

def __hysteresis_loop__() -> list[tuple]:
    '''
    Loop at 2 K with a coercive field of 1.5 kOe.
    '''
    # half steps, because the susceptibility M/H is not defined at zero field
    H = np.concatenate([np.linspace(20000, 6000, 12), np.arange(5250, -5251, -500), np.linspace(-6000, -20000, 12)])
    def branch(field):
        return 5e-3 * np.tanh(field / 2500) + 4e-8 * field
    return list(zip(2 + 0 * H, H, branch(H + 1500))) + list(zip(2 + 0 * H, -H, branch(-H - 1500)))

# name, material, mass [mg], density [g/cm^3], molar mass [g/mol], function
CURVES : list[tuple] = [
    ("Ferromagnet_100Oe", "Example ferromagnet", 4.2, 7.9, 310.5, __ferromagnet__),
    ("Antiferromagnet_1kOe", "Example antiferromagnet", 6.8, 7.1, 402.3, __antiferromagnet__),
    ("Paramagnet_1kOe", "Example paramagnet", 3.5, 5.6, 285.7, __paramagnet__),
    ("Hysteresis_loop_2K", "Example ferromagnet", 1.1, 7.9, 310.5, __hysteresis_loop__),
]

def __write_file__(filename : str, points : list[tuple], header : list[str], with_sample : bool, seed : int) -> None:
    '''
    Writes one scan of 100 positions for each (temperature, field, moment).
    '''
    rng = np.random.default_rng(seed)
    position = np.linspace(20, 54, 100)
    dipole = gradiometer_function(8.3654, 7.96)
    lines = ["[Header]", "TITLE,Calculated example", "INFO,MPMS3,APPNAME"]
    lines += header
    lines += ["[Data]", "Comment,Time Stamp (sec),Raw Position (mm),Raw Voltage (V),Processed Voltage (V)"]
    for i, (T, H, moment) in enumerate(points):
        lines.append(";low temp = {0:.3f} K;high temp = {0:.3f} K;avg. temp = {0:.3f} K;low field = {1:.2f} Oe;"
                     "high field = {1:.2f} Oe;drift = 0 V/s;slope = 0 V/mm;squid range = 1;given center = 37 mm;"
                     "calculated center = 37 mm;amp fixed = 0 V;amp free = 0 V".format(T, H))
        # signal of the sample holder and a slow drift
        voltage = dipole(position, 6 + 2e-4 * H, 0.4, 0.01, 35.5) + 0.002 * i
        if with_sample:
            voltage += dipole(position, -moment / MOMENT_PER_VOLT, 0, 0, CENTER)
        voltage += rng.normal(0, 0.015 + 0.002 * np.ptp(voltage), position.size)
        if with_sample and i % 23 == 11:
            voltage[60:] += 8
        lines += [",{:.2f},{:.4f},{:.6f},{:.6f}".format(100 * i + j, z, v, v)
                  for j, (z, v) in enumerate(zip(position, voltage))]
    with open(filename, "w") as file:
        file.write("\n".join(lines) + "\n")

def write_example_files(folder : str) -> list[tuple[str, str]]:
    '''
    Writes all curves.

    Parameters
    ----------
    folder : str
        An existing folder for the files.

    Returns
    -------
    list[tuple[str, str]]
        The filenames of the sample and the background measurement of each curve.

    '''
    filenames = []
    for i, (name, material, mass, density, molar_mass, function) in enumerate(CURVES):
        points = function()
        header = ["INFO,{},{}".format(value, key) for key, value in (
            ("SAMPLE_MATERIAL", material), ("SAMPLE_COMMENT", "calculated"), ("SAMPLE_MASS", mass),
            ("SAMPLE_HOLDER", "Quartz"), ("SAMPLE_HOLDER_DETAIL", "Standard"), ("SAMPLE_OFFSET", 68),
            ("SAMPLE_DENSITY", density), ("SAMPLE_MOLAR_MASS", molar_mass))]
        # the program expects forward slashes
        sample = "/".join([folder.replace("\\", "/"), name + ".rw.dat"])
        background = sample.replace(".rw.dat", "_background.rw.dat")
        __write_file__(sample, points, header, True, i)
        __write_file__(background, points, header, False, 100 + i)
        filenames.append((sample, background))
    return filenames
