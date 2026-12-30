# Contributing

Bug reports and pull requests are welcome.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

## Before opening a pull request

```powershell
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m pytest
```

The tests run without a display and create their own synthetic data, see `tests/conftest.py`.
Please do not commit measurement files or copyrighted manuals.

## Structure

| Path | Content |
| --- | --- |
| `gui_test.py` | Starts the program |
| `src/calculation` | Background subtraction, jump correction, dipole fit, conversion to a moment |
| `src/data` | File readers and data model |
| `src/gui` | Windows and dialogs, with the Qt Designer layouts in `ui_files` |
| `src/data/curves.py` | Recognition of the M(T) and M(H) curves of a measurement |
| `src/data/quantity.py` | The quantities of the plots, e.g. the susceptibility times T or a derivative, and their units |
| `src/parameters.py` | All changeable values of the calculation. The settings window creates its pages from this list |
| `src/gui/theme.py` | Colours, style sheet and symbols of both themes |
| `src/gui/settings.py` | Stored settings; their window is in `settingsdialog.py` |
| `src/__init__.py` | What other programs can use. `src` is installed with the name `mpms_subtractor`, without `src/gui` |
| `src/constants` | Coil geometry and calibration factors of the devices |
| `tests` | Automatic tests |

`src/calculation` and `src/data` must not import anything from `src/gui` or PyQt6, because other programs install
them without it.

Changes which affect calculated moments need a test and an entry in `CHANGELOG.md`, so that
earlier evaluations stay traceable.
