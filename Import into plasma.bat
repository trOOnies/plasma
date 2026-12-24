@echo off
rem Import the titles listed in the info folder: double-click this file. It is safe to
rem repeat: it never undoes what you changed in plasma. It works while plasma is open too.
setlocal
title Import into plasma
cd /d "%~dp0" 2>nul
if errorlevel 1 goto bad_folder
if not exist ".venv\Scripts\plasma.exe" goto not_installed

".venv\Scripts\python.exe" -m plasma.importer info
if errorlevel 1 goto failed
echo.
echo Done. If plasma is open, reload its page to see the changes.
echo.
pause
exit /b

:bad_folder
echo plasma can't import from this folder:
echo.
echo     %~dp0
echo.
echo This file is for a copy of plasma in a normal Windows folder. To import into one inside
echo WSL, run "make import" there.
echo.
pause
exit /b 1

:not_installed
echo plasma isn't installed yet: double-click "Start plasma.bat" first, then this file again.
echo.
pause
exit /b 1

:failed
echo.
echo Fix what the messages above say, then double-click "Import into plasma.bat" again.
echo.
pause
exit /b 1
