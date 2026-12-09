@echo off
if exist "C:\TouchDesigner\TouchDesigner\bin\python.exe" (
  "C:\TouchDesigner\TouchDesigner\bin\python.exe" -B "%~dp0scripts\launch_seattle_sun.py"
) else (
  python -B "%~dp0scripts\launch_seattle_sun.py"
)
if errorlevel 1 pause
