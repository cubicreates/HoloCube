@echo off
setlocal EnableDelayedExpansion
set "WRAPPER_DIR=%~dp0"
for %%I in ("%WRAPPER_DIR%..") do set "TOOLS_DIR=%%~fI"

where python3 >nul 2>nul
if !ERRORLEVEL! equ 0 (
  set "PYTHONPATH=%TOOLS_DIR%"
  python3 -m holocube_cli %*
  exit /b !ERRORLEVEL!
)

where python >nul 2>nul
if !ERRORLEVEL! equ 0 (
  set "PYTHONPATH=%TOOLS_DIR%"
  python -m holocube_cli %*
  exit /b !ERRORLEVEL!
)

where py >nul 2>nul
if !ERRORLEVEL! equ 0 (
  set "PYTHONPATH=%TOOLS_DIR%"
  py -3 -m holocube_cli %*
  exit /b !ERRORLEVEL!
)

echo [holocube] ERROR: Python 3.11+ was not found on PATH. >&2
exit /b 30
