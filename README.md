# MPMS Subtractor

## Overview

**MPMS Subtractor** is a software tool for performing background subtraction on DC scans acquired using Quantum Design MPMS3 or MPMS5 systems.

When measurements are available both with and without the sample mounted on the sample holder (or in a pressure cell or other measurement device), the software performs a point-by-point subtraction of the raw measurement scans. The resulting signal is then fitted with a new dipole function using the provided fitting parameters.

This approach determines the resulting magnetic moment directly from the background-subtracted signal, providing significantly more accurate results than simply subtracting the magnetic moments reported by Quantum Design's MultiVu software.

### Additional Features

- **Raw Data Subtraction:** Point-by-point subtraction of raw DC scan data from measurements with and without the sample.
- **Improved Moment Determination:** Refitting of the background-subtracted signal using a dipole function to obtain a more accurate magnetic moment.
- **He3 Data Support:** Processing of He3 measurements, including conversion of the original data into a compatible format directly within the software.
- **Missing Data Point Reconstruction:** Recovery of missing measurement points caused by signal acquisition errors, provided that the corresponding `.scans.rw.dat` file has also been generated.

The software is designed to improve the accuracy and reliability of magnetic moment measurements, particularly when background contributions from sample holders, pressure cells, or other measurement devices are significant.

## Installation

Python 3.11 or newer is required, Python 3.15 is recommended. The program uses PyQt6 and is developed and
tested on Windows.

```powershell
git clone https://github.com/roundplanet/MPMS-subtractor
cd MPMS-subtractor
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

The separate environment is recommended, so that the packages do not interfere with those of other programs,
e.g. Anaconda.

After updating from a version with PyQt5, delete the folder `.venv` and repeat the last two commands.

## Usage

Double click `install_shortcut.bat` once. It creates the shortcut *MPMS Subtractor* on the desktop and in the
start menu, which starts the program like any other Windows application. To keep it in the taskbar, right
click the symbol of the running program and select *Pin to taskbar*. Run the file again if the folder was moved.

To see messages in a console, double click `start.bat` instead, or run

```powershell
.\.venv\Scripts\python.exe gui_test.py
```

1. Open one or several sample files and, optionally, a background file. Select the device; the matching
   constants file is chosen automatically.
2. Choose how sample and background scans are matched:
   - **direct mapping:** by their order, for two identical sequences
   - **indirect mapping:** by the closest temperature and field and the same scan direction
   - In both cases, scans which differ by more than 0.25 K or 2 Oe are left out. Their number is shown as
     *unmatched* in the measurements panel.
3. Right click on the plot to change the shown quantity. Click on a datapoint to select it, double click to
   compare its scans with those of the next datapoints. The arrow keys change the selected datapoint.
4. Click on a measurement in the panel on the left to change the background, to set density and molar mass
   (*More*), or to export.
5. If the background, e.g. a pressure cell, was mounted at a different height than the sample measurement, the
   subtracted signal is not symmetric. For the MPMS3, the shift with the best dipole fit of the scans above 50 K
   is applied automatically if it clearly improves the fit. It can be changed in the panel on the right.
   Right click on the plot to switch between *no shift* (original data) and *shift applied* (corrected data).
   The export contains the shown results. Use the moment with the free center for shifted backgrounds.

*Curves* above the plot of a measurement lists its recognised M(T) and M(H) curves. Ticked curves are shown in their
own colours, without a tick all datapoints are shown.

The menu of the right click also contains:

- *multiply by T*: the susceptibility times the temperature (the molar one if mass and molar mass are known, otherwise
  the mass susceptibility). Without the sample mass it is the moment times the temperature. Another quantity can be
  selected afterwards.
- *derivative*: against the temperature for M(T), or against the field for M(H), also of the inverse or of the
  quantity times the temperature. Repeated scans at the same temperature are averaged first. *smooth the derivative*
  fits a parabola to more neighbouring points, which reduces the noise but makes peaks lower and broader.

*Compare* splits the measurements into their single curves, e.g. M(T) at 100 Oe or M(H) at 2 K, and combines the
ticked ones in a common plot:

- *M(T)* and *M(H)* select the kind of the curves. The search shows only fitting curves, e.g. `100 Oe` of all files.
- The legend entries are filled in automatically. Double click to rename them, drag them to change the order.
- *Quantity and axes* selects e.g. the susceptibility or a logarithmic axis.
- *Add own range* selects datapoints by temperature and field, if a curve is not recognised as wanted.

The window has three panels around the plots. Each one can be hidden and shown again with the buttons at the
left and right end of the toolbar:

| Panel | Content | Shortcut |
| --- | --- | --- |
| left | opened measurements | Ctrl+1 |
| bottom | table of all datapoints, and the log | Ctrl+2 |
| right | scans and fit of the selected datapoint | Ctrl+3 |

*Settings* contains the light or dark theme and, in groups, the limits and constants of the calculation, e.g. the
smallest jump which is corrected. Changed values are bold, *Reset this page* brings back the defaults. They are kept
after a restart and apply to every file which is opened afterwards. If measurements are open, the program asks whether
to calculate them again. An exported file lists all values which were not the default.

*Plots* arranges the plots as tabs or side by side.

### Supported files

| Device | Files |
| --- | --- |
| MPMS3 | `.rw.dat` |
| MPMS5 (device "MPMS") | `.dc.raw`, with the `.dc.diag` file in the same folder |

The export always writes two files: `<name>.dat` with the moments and `<name>.rw.dat` with all scans and fits.

### Good to know

- Density and molar mass are written into the header of the **loaded raw file**. Work on a copy if the
  original has to stay untouched.
- Jumps of the voltage inside of a scan are corrected automatically. For the MPMS3, the height of a jump is
  determined from the points on both sides, and points which were measured during the jump are replaced. The
  number of corrected scans is shown as *jump corrections*. The limits of this
  correction and of the scan matching can be changed in the settings.
- The constants in `src/constants` belong to specific devices. Check them before evaluating data of
  another MPMS.

## Use in other programs

The calculation can be installed without the windows. It only needs numpy and scipy:

```powershell
python -m pip install "git+https://github.com/roundplanet/MPMS-subtractor"
```

```python
from mpms_subtractor import Measurement

m = Measurement("sample.rw.dat", "background.rw.dat", device="MPMS3", direct_mapping=False)
m.temperature, m.field, m.moment_fixed_ctr  # K, Oe, emu
```

All limits of the calculation are in `mpms_subtractor.parameters`, e.g. `parameters.current.step_size = 3` before
loading. The program itself stores its settings separately, they do not change the results of other programs.

The constants file of the device is used unless another one is given. This installation doesn't contain the program
itself.

## Method

The scan is described by the response of a second order gradiometer to a point-like dipole,

```math
V(z) = S + m z + A \left[ \frac{2R^2}{(R^2+(z-C)^2)^{3/2}} - \frac{R^2}{(R^2+(z-C+\Lambda)^2)^{3/2}} - \frac{R^2}{(R^2+(z-C-\Lambda)^2)^{3/2}} \right]
```

with the coil radius $R$, the coil distance $\Lambda$, the amplitude $A$, the center $C$, the offset $S$ and the
slope $m$. The moment is proportional to $A$. It is determined with a free and with a fixed center.

## Development

See [CONTRIBUTING.md](CONTRIBUTING.md) for the tests and the structure of the code, and
[CHANGELOG.md](CHANGELOG.md) for changes which can affect results.

## License

[GPL-3.0](LICENSE)

## Contact

For further information, questions, or support, please contact:

julian.kaiser@uni-a.de
