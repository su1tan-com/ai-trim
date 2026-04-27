#!/bin/bash
# Build AI Video Trim.app using PyInstaller
set -e

echo "============================================"
echo "  Building AI Video Trim.app"
echo "============================================"

# Activate venv if it exists and we're not already in one
if [ -z "$VIRTUAL_ENV" ] && [ -d "venv" ]; then
    echo "Activating venv…"
    source venv/bin/activate
fi

# Ensure PyInstaller is installed
if ! python -c "import PyInstaller" 2>/dev/null; then
    echo "Installing PyInstaller…"
    pip install pyinstaller --quiet
fi

# Clean previous build
echo "Cleaning previous build…"
rm -rf build dist

# Run PyInstaller
echo "Running PyInstaller…"
pyinstaller ai_video_trim.spec --noconfirm

APP="dist/AI Video Trim.app"
if [ -d "$APP" ]; then
    echo ""
    echo "============================================"
    echo "  Build succeeded!"
    echo "  App: $APP"
    echo ""
    echo "  To install:"
    echo "    cp -r \"$APP\" /Applications/"
    echo ""
    echo "  To run directly:"
    echo "    open \"$APP\""
    echo "============================================"
    open dist/
else
    echo "Build failed — check output above."
    exit 1
fi
