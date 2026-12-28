@echo off
rem Creates a desktop and start menu shortcut for the MPMS Subtractor.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\install_shortcut.ps1"
pause
