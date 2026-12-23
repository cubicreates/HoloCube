@echo off
setlocal EnableDelayedExpansion
set "WRAPPER_DIR=%~dp0"
for %%I in ("%WRAPPER_DIR%..") do set "TOOLS_DIR=%%~fI"

if defined HOLOCUBE_RUNTIME (
  if /I "%HOLOCUBE_RUNTIME%"=="node" goto :use_node
)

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

:use_node
where node >nul 2>nul
if !ERRORLEVEL! equ 0 (
  node "%TOOLS_DIR%\fallback_node\cli.mjs" %*
  exit /b !ERRORLEVEL!
)

echo [holocube] ERROR: Neither Python 3.11+ nor Node.js LTS was found on PATH. >&2
echo [holocube] Install Python 3.11+ (recommended) or Node.js LTS without silent auto-install. >&2
exit /b 30
