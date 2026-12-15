@echo off
cd /d "%~dp0"
if exist "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe" (
 start "" "%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe" -B -I "%~dp0reader.py"
 exit /b
)
py -3 -I -B reader.py
if errorlevel 1 pause
