@echo off
"C:\TouchDesigner\TouchDesigner\bin\python.exe" -B "%~dp0scripts\launch_seattle_cesium_quake.py" --district
if errorlevel 1 pause
