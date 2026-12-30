# Changelog

## Unreleased

### Changes which can affect results

- **MPMS5:** the jump correction now acts on the voltage. Before, it was applied to the temperature.
- **Jumps within the first ten points of a scan:** the last point before the jump is now shifted as well.
- **Jump correction of the MPMS3:** jumps which are spread over several points are found and removed completely. Before,
  a part of them was left or they were not found, so the up and down scan had different moments. Scans without a
  jump are not changed. The MPMS5 keeps the previous correction.
- **Indirect mapping at negative fields:** the closest background scan is used. Before, the one with the
  largest field deviation within the tolerance of 2 Oe was preferred.
- **Exported `.rw.dat` files:** `amp fixed` and `amp free` were swapped. The moments in the `.dat` file
  were not affected.
- **Datapoint dialog:** the errors are standard deviations. Before, variances were shown, and the errors
  of the x- and y-offset were swapped.
- **MPMS5 constants** are selected together with the device. Before, the MPMS3 constants stayed selected.

- **Shift of the background (MPMS3):** if the scans above 50 K show that the background was measured at a different
  height, it is moved before the subtraction. The original results are shown with *no shift* in the menu of the
  plot. Measurements without a clear displacement are not changed.
- **Background files with `POS_SHIFT`:** the fixed center of the background fit is moved as well. The moments
  of the subtracted signal are not affected.

### Fixed

- A new background file which could not be read left the measurement in an unusable state.
- Zoom and move in the toolbar of a plot were not visibly highlighted while they are active.
- The number format of the y-axis was lost after changing the shown quantity.
- A double click on overlapping measurements opened one window for each of them.
- The export could overwrite the loaded raw data without asking.
- The sample information of MPMS5 files was always empty.
- MPMS5 files with a single scan could not be opened.
- Crashes when changing the background, copying fits with a fixed center, showing details of MPMS5
  datapoints, selecting a quantity without the needed sample properties, or cancelling a file dialog.
- Molar magnetisation asked for the density instead of the molar mass.
- Double click selected the wrong datapoint if the temperature or the field was constant.
- Legend entries toggled the wrong measurement if some labels were empty.
- Sample scans without a background partner were not counted with direct mapping.
- The converters accept headers of any length.

### Changed

- New appearance: a toolbar instead of the menu, plots as tabs and measurements as cards with their own
  colour. The measurements, the scans of the selected datapoint and a table of all datapoints are panels
  which can be hidden. Light and dark theme, selected in the new settings window.
- Menu *Windows*: *minimize* and *cascade* were removed, *tile* is now *Plots > Side by side*.
- New window *Compare*: the M(T) and M(H) curves inside of the measurements are recognised automatically and only
  have to be ticked. Typing the limits is still possible with *Add own range*.
- A window with the progress and a cancel button is shown if loading takes longer.
- The program asks before it is closed.
- The background file is shown for each measurement.
- Loading and fitting are faster. The moments stay the same within the accuracy of the fit.
- The arrow keys change the selected datapoint. It is marked in the plots while the panel with its scans is open.
- PyQt6 6.8 or newer is required.
- The program uses PyQt6 instead of PyQt5 and is developed with Python 3.15. An existing environment has to
  be created again, see `README.md`. The windows have the current Windows style and follow its dark mode.

### Added

- The shift of the background, e.g. of a pressure cell mounted at a different height, can be changed in the panel
  on the right. It belongs to one measurement, and the raw files are not changed.
- The limits and constants of the calculation can be changed in the settings: scan matching, jump correction, background
  shift, curve recognition, derivative and the constants of the devices. The defaults are the previous
  values except for the jump correction of the MPMS3. Changed values are written to exported files as `SETTING_...`.
- *Multiply by T* in the menu of a plot shows the susceptibility times the temperature, or the moment times the
  temperature if the mass of the sample is not known.
- *Derivative* in the menu of a plot shows the derivative of each quantity against the temperature or the field.
  It is calculated separately for each recognised curve and can be smoothed.
- *Curves* above the plot of a single measurement selects which of its M(T) or M(H) curves are shown.
- A right click on a plot switches between *no shift* (original data) and *shift applied* (corrected data).
- The calculation can be installed and used in other programs as the package `mpms_subtractor`, see `README.md`.
- Exported files contain the shift of the exported results as `BACKGROUND_SHIFT`. Their header is therefore one line longer.
- Documentation of the complete code, tests, continuous integration, dependency lists and license.

### Removed

- The window *Constants*. It always showed the values of the MPMS3; the constants file is selected when
  opening a measurement.
- Bytecode files and the third-party PDFs in `literature`.
