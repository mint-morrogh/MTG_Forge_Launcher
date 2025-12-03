@echo off
REM Windows Build Script for Forge Launcher (Nuitka)
REM Builds forge_launcher.exe into releases\windows\

echo ========================================
echo  Forge Launcher - Windows Build Script
echo  Using Nuitka Compiler
echo ========================================
echo.

cd /d "%~dp0"

REM Install/update dependencies from requirements.txt
echo Installing dependencies...
pip install -r requirements.txt --quiet
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Failed to install dependencies. Make sure Python and pip are installed.
    pause
    exit /b 1
)
echo Dependencies installed.
echo.

REM Clean previous build artifacts
echo Cleaning previous build...
if exist "build" rmdir /s /q "build"
if exist "releases\windows\forge_launcher.build" rmdir /s /q "releases\windows\forge_launcher.build"
if exist "releases\windows\forge_launcher.dist" rmdir /s /q "releases\windows\forge_launcher.dist"
if exist "releases\windows\forge_launcher.onefile-build" rmdir /s /q "releases\windows\forge_launcher.onefile-build"
if exist "releases\windows\forge_launcher.exe" del /q "releases\windows\forge_launcher.exe"

REM Run Nuitka
echo.
echo Building executable (this may take several minutes)...
echo.
python -m nuitka ^
    --onefile ^
    --windows-console-mode=disable ^
    --windows-icon-from-ico=assets\mtg_icon.ico ^
    --include-data-dir=assets=assets ^
    --include-package=customtkinter ^
    --enable-plugin=tk-inter ^
    --output-dir=releases\windows ^
    --output-filename=forge_launcher.exe ^
    forge_launcher.py

if exist "releases\windows\forge_launcher.exe" (
    echo.
    echo ========================================
    echo  Build successful!
    echo  Output: releases\windows\forge_launcher.exe
    echo ========================================

    REM Clean up Nuitka build folders
    if exist "releases\windows\forge_launcher.build" rmdir /s /q "releases\windows\forge_launcher.build"
    if exist "releases\windows\forge_launcher.dist" rmdir /s /q "releases\windows\forge_launcher.dist"
    if exist "releases\windows\forge_launcher.onefile-build" rmdir /s /q "releases\windows\forge_launcher.onefile-build"
) else (
    echo.
    echo ========================================
    echo  Build failed!
    echo ========================================
    pause
    exit /b 1
)
