@echo off
setlocal
cd /d "%~dp0"
set "PY=.venv\Scripts\python.exe"
if not exist "%PY%" (
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3.12 -m venv .venv
    )
    if errorlevel 1 goto setup_error
)
"%PY%" -c "import numpy, scipy, sklearn, pandas; assert sklearn.__version__=='1.8.0'" >nul 2>nul
if errorlevel 1 (
    echo Installing the project requirements...
    "%PY%" -m pip install -r requirements.txt
    if errorlevel 1 goto setup_error
)
"%PY%" app.py --open
if errorlevel 1 (
    echo Check the error above and the instructions in analysis\LOCAL_APP.md.
    pause
    exit /b 1
)
exit /b 0

:setup_error
echo Setup failed. Check Python 3.12 and your internet connection for the first install.
pause
exit /b 1
