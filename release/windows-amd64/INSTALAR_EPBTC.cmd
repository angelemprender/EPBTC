@echo off
setlocal
title EPBTC R4 - Instalador Windows / Windows Setup
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" (
  echo Windows PowerShell is required.
  pause
  exit /b 1
)
set "EPBTC_RESUME="
if /I "%~1"=="resume" set "EPBTC_RESUME=-Resume"
"%PS%" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0asistente.ps1" %EPBTC_RESUME%
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo Instalacion no completada / Setup not completed. Codigo / Code: %RC%
  pause
)
exit /b %RC%
