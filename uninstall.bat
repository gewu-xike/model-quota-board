@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 "src\plugin\install_plugin.py" --uninstall
) else (
  python "src\plugin\install_plugin.py" --uninstall
)
echo.
pause
