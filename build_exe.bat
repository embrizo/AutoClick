@echo off
setlocal

cd /d "%~dp0"

py -m pip install -r requirements.txt
if errorlevel 1 goto :fail

py -m pip install -r requirements-build.txt
if errorlevel 1 goto :fail

py -m PyInstaller --noconfirm --clean --onefile --windowed --name AutoClicker autoclicker.py
if errorlevel 1 goto :fail

echo.
echo Build finished.
echo EXE: dist\AutoClicker.exe
goto :end

:fail
echo.
echo Build failed.
exit /b 1

:end
endlocal
