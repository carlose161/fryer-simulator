@echo off
REM Fryer Simulator - creates the Python environment the first time and starts the dashboard.
REM Everything is also written to run_log.txt (next to this file) so errors can be read later.
setlocal
cd /d "%~dp0"
set "LOG=%~dp0run_log.txt"
set "VPY=%~dp0.venv\Scripts\python.exe"
echo ===== %date% %time% ===== > "%LOG%"

REM ---- Python launcher: "py -3" if available, otherwise "python"
set "PY=python"
where py >nul 2>&1
if not errorlevel 1 set "PY=py -3"
%PY% --version >> "%LOG%" 2>&1
if errorlevel 1 goto :no_python
for /f "delims=" %%v in ('%PY% --version 2^>^&1') do echo Using %%v

REM ---- Virtual environment (recreated if a previous attempt left it broken)
if exist "%VPY%" goto :venv_ok
echo Creating the virtual environment .venv ...
if exist ".venv" rmdir /s /q ".venv"
%PY% -m venv .venv >> "%LOG%" 2>&1
if errorlevel 1 goto :fail_venv
:venv_ok

REM ---- Dependencies: installed until they succeed once (marker file .venv\deps_ok.txt)
if exist ".venv\deps_ok.txt" goto :deps_ok
echo Installing the dependencies, first run only, it can take a few minutes ...
if exist "%~dp0wheels\*.whl" goto :deps_offline
"%VPY%" -m pip install --upgrade pip >> "%LOG%" 2>&1
"%VPY%" -m pip install -r requirements.txt >> "%LOG%" 2>&1
if errorlevel 1 goto :fail_pip
goto :deps_check
:deps_offline
REM Offline package: install only from the wheels folder, no internet needed
echo Offline install from the wheels folder ...
"%VPY%" -m pip install --no-index --find-links "%~dp0wheels" -r requirements.txt >> "%LOG%" 2>&1
if errorlevel 1 goto :fail_pip
:deps_check
"%VPY%" -c "import PySide6, pyqtgraph, pymodbus, yaml" >> "%LOG%" 2>&1
if errorlevel 1 goto :fail_pip
echo ok> ".venv\deps_ok.txt"
:deps_ok

REM ---- Start the dashboard
echo Starting the Fryer Simulator ...
"%VPY%" main.py %* 2>> "%LOG%"
if errorlevel 1 goto :fail_run
exit /b 0

:no_python
echo.
echo ERROR: Python was not found. Install Python 3.12 64-bit from https://www.python.org
echo and tick "Add python.exe to PATH" during the installation.
goto :end_error

:fail_venv
echo.
echo ERROR: could not create the virtual environment .venv
goto :end_error

:fail_pip
echo.
echo ERROR: the dependencies could not be installed. Check the internet connection and the Python
echo version: use Python 3.10 to 3.12 64-bit if a newer one fails. The next run will try again.
echo If the company network blocks pypi.org, use the offline package (folder "wheels" next to this file).
goto :end_error

:fail_run
echo.
echo ERROR: the simulator stopped with an error.
goto :end_error

:end_error
echo.
echo ---------------- last lines of run_log.txt ----------------
powershell -NoProfile -Command "Get-Content -Tail 25 -LiteralPath '%LOG%'"
echo -----------------------------------------------------------
echo Full log: %LOG%
echo.
pause
exit /b 1
