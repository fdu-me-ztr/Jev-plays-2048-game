@echo off
cd /d "%~dp0"
set "JEVPY=%USERPROFILE%\App\miniconda\envs\Jev\python.exe"
if exist "%JEVPY%" (
  "%JEVPY%" main.py
) else (
  python main.py
)
if errorlevel 1 pause
