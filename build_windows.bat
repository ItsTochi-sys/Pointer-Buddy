@echo off
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Building Pointer Buddy
echo.
echo  ==========================================
echo   Building the Pointer Buddy installer
echo  ==========================================
echo.

rem --- 1. Python -------------------------------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY where python >nul 2>nul && set "PY=python"
if not defined PY (
    echo Python isn't installed. Get it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" when installing. Then run this again.
    pause
    exit /b 1
)
for /f "delims=" %%V in ('%PY% -c "import re;print(re.search('VERSION = .([0-9.]+)', open('pointer_buddy.py', encoding='utf-8').read()).group(1))"') do set "VERSION=%%V"
echo Buddy version: %VERSION%
echo.

rem --- 2. Turn the script into Pointer Buddy.exe ------------------------
echo Installing the packaging tool (PyInstaller)...
%PY% -m pip install --upgrade --quiet pyinstaller || goto :fail
echo Packaging Buddy (this takes a minute)...
%PY% -m PyInstaller --noconfirm --clean --windowed --name "Pointer Buddy" ^
    --icon buddy.ico --add-data "sounds;sounds" --add-data "buddy.ico;." pointer_buddy.py || goto :fail

rem --- 3. Wrap it in a normal setup.exe (Inno Setup, free) --------------
call :find_iscc
if not defined ISCC (
    echo.
    echo Inno Setup makes the installer. Installing it now with winget...
    winget install -e --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements
    call :find_iscc
)
if not defined ISCC (
    echo.
    echo Couldn't find Inno Setup, so there's no setup.exe this time.
    echo The finished app is in:  dist\Pointer Buddy
    echo You can zip that folder and share it instead.
    pause
    exit /b 0
)
"%ISCC%" /Qp /DMyAppVersion=%VERSION% installer.iss || goto :fail
echo.
echo  Done! Your installer is:  installer\PointerBuddySetup-%VERSION%.exe
echo  Send that file to friends - they double-click it to install Buddy.
echo.
explorer installer
pause
exit /b 0

:find_iscc
set "ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do (
    if exist "%%~P" set "ISCC=%%~P"
)
exit /b 0

:fail
echo.
echo Something went wrong - see the messages above.
pause
exit /b 1
