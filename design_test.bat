@echo off
rem Starts the test app to compare the designs. Can be double-clicked or linked on the desktop.
title MPMS Subtractor design test

rem work in the folder of this file, independent of where it is started from
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The Python environment is missing. Please follow the installation steps in README.md.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m design_test

rem keep the window open after a crash, so that the error message can be read
if errorlevel 1 pause
