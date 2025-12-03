#!/bin/bash
# macOS Build Script for Forge Launcher (Nuitka)
# Builds Forge Launcher.app into releases/macos/

set -e

echo "========================================"
echo " Forge Launcher - macOS Build Script"
echo " Using Nuitka Compiler"
echo "========================================"
echo ""

# Navigate to script directory (project root)
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

# Install/update dependencies from requirements.txt
echo "Installing dependencies..."
pip3 install -r requirements.txt --quiet
if [ $? -ne 0 ]; then
    echo ""
    echo "Failed to install dependencies. Make sure Python 3 and pip3 are installed."
    exit 1
fi
echo "Dependencies installed."
echo ""

# Clean previous build artifacts
echo "Cleaning previous build..."
rm -rf "$SCRIPT_DIR/build"
rm -rf "$SCRIPT_DIR/releases/macos/forge_launcher.build"
rm -rf "$SCRIPT_DIR/releases/macos/forge_launcher.dist"
rm -rf "$SCRIPT_DIR/releases/macos/forge_launcher.onefile-build"
rm -rf "$SCRIPT_DIR/releases/macos/Forge Launcher.app"
rm -f "$SCRIPT_DIR/releases/macos/Forge Launcher"

# Run Nuitka
echo ""
echo "Building application (this may take several minutes)..."
echo ""
python3 -m nuitka \
    --onefile \
    --macos-create-app-bundle \
    --macos-app-name="Forge Launcher" \
    --macos-app-icon=assets/mtg_icon.png \
    --include-data-dir=assets=assets \
    --include-package=customtkinter \
    --enable-plugin=tk-inter \
    --output-dir=releases/macos \
    --output-filename="Forge Launcher" \
    forge_launcher.py

# Check if build was successful
if [ -d "$SCRIPT_DIR/releases/macos/Forge Launcher.app" ]; then
    echo ""
    echo "========================================"
    echo " Build successful!"
    echo " Output: releases/macos/Forge Launcher.app"
    echo "========================================"
    echo ""
    echo "Note: First launch may require right-click -> Open due to Gatekeeper."

    # Clean up Nuitka build folders
    rm -rf "$SCRIPT_DIR/releases/macos/forge_launcher.build"
    rm -rf "$SCRIPT_DIR/releases/macos/forge_launcher.dist"
    rm -rf "$SCRIPT_DIR/releases/macos/forge_launcher.onefile-build"
else
    echo ""
    echo "========================================"
    echo " Build failed!"
    echo "========================================"
    exit 1
fi
