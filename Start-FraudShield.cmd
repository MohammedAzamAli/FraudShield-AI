@echo off
setlocal
cd /d "%~dp0backend" || goto fail
set "PYTHONUTF8=1"
set "OMP_NUM_THREADS=2"
set "OPENBLAS_NUM_THREADS=2"
if not exist "..\frontend\dist\index.html" goto build
:setup
if exist ".venv\Scripts\python.exe" goto packages
echo Creating a local Python 3.12 environment...
py -3.12 -m venv .venv
if not errorlevel 1 goto packages
python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)" || goto missing
python -m venv .venv || goto fail
:packages
if not exist ".venv\review-lab-requirements.txt" goto install
fc /b requirements.txt ".venv\review-lab-requirements.txt" >nul
if not errorlevel 1 goto serve
:install
echo The first run downloads packages, including PyTorch. Please keep this window open.
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
copy /y requirements.txt ".venv\review-lab-requirements.txt" >nul
:serve
echo Once Uvicorn starts, open http://127.0.0.1:8000 and choose ML Research.
echo Press Ctrl+C in this window to stop the local server.
".venv\Scripts\python.exe" serve.py
if errorlevel 1 goto fail
exit /b 0
:build
echo Building the frontend from source...
pushd "..\frontend" || goto fail
call npm ci || goto fail
call npm run build || goto fail
popd
goto setup
:missing
echo Install Python 3.12 with the Windows Python Launcher, then run this file again.
:fail
echo Setup stopped. Check the first error above. See START_HERE.md for manual steps.
pause
exit /b 1
