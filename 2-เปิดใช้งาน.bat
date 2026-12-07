@echo off
cd /d "%~dp0"
if not exist "%~dp0tools\chat.ps1" goto notextracted
echo "%~dp0" | findstr /i /c:".zip" >nul && goto notextracted
title Folder Chat - close the chat page or this window to stop
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\chat.ps1" %*
if errorlevel 1 pause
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
