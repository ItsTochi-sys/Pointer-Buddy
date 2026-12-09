@echo off
cd /d "%~dp0"
title Building Pointer Buddy
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo Python isn't installed. Get it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" when installing. Then run this again.
    pause
    exit /b 1
)
%PY% build_windows.py
