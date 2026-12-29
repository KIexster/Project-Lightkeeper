@echo off
setlocal
cd /d "%~dp0"
title Lightkeeper: for Android
set "PY="
if exist "python\python.exe" set "PY=python\python.exe"
if not defined PY if exist "tools\venv\Scripts\python.exe" set "PY=tools\venv\Scripts\python.exe"
if defined PY goto run
py -3.14 -I -c "import compression.zstd" >nul 2>nul
if not errorlevel 1 goto launcher
echo Python 3.14 was not found. It comes with the release of this project; the source code alone does not have it.
goto end
:launcher
py -3.14 -X utf8 setup\phone_folder.py
goto end
:run
"%PY%" -X utf8 setup\phone_folder.py
:end
echo.
pause
