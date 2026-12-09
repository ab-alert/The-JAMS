@echo off
"C:\TouchDesigner\TouchDesigner\bin\python.exe" -B "%~dp0scripts\launch_seattle_dataset.py"
if errorlevel 1 pause
