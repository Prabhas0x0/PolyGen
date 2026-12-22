@echo off
setlocal
cd /d "%~dp0"
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import importlib.util as u;import sys;sys.path.insert(0,'runtime');sys.exit(any(u.find_spec(x) is None for x in 'flask dotenv numpy PIL requests onnxruntime torch transformers cv2 imageio_ffmpeg espeakng_loader resvg_py'.split()))" >nul 2>&1
if errorlevel 1 call setup.cmd
if errorlevel 1 goto failed
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" launch.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo PolyGen could not start. Read the error above and check README.md.
pause
exit /b 1
