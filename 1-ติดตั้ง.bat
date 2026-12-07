@echo off
cd /d "%~dp0"
if not exist "%~dp0tools\setup.ps1" goto notextracted
echo "%~dp0" | findstr /i /c:".zip" >nul && goto notextracted
echo Folder Chat - install (first time only, downloads about 3 GB)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup.ps1"
echo.
echo Log file: logs\setup_log.txt
pause
exit /b

:notextracted
echo.
echo ============================================================
echo   Please EXTRACT the zip file first:
echo   right-click the .zip file  ^>  Extract All...  ^>  Extract
echo   then open the extracted folder and run this file again.
echo ============================================================
echo.
pause
exit /b 1
