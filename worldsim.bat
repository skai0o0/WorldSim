@echo off
setlocal
chcp 65001 >nul
set "WORLDSIM_LAUNCHER=%~dp0scripts\launcher.ps1"
if not exist "%WORLDSIM_LAUNCHER%" (
    echo [ERROR] Missing scripts\launcher.ps1
    if "%~1"=="" pause
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%WORLDSIM_LAUNCHER%" %*
set "WORLDSIM_EXIT=%ERRORLEVEL%"
if not "%WORLDSIM_EXIT%"=="0" (
    if "%~1"=="" pause
)
exit /b %WORLDSIM_EXIT%
