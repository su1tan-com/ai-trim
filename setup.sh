#!/bin/bash
set -e

echo "============================================"
echo "  AI Video Trim — Setup"
echo "============================================"

# Python check (3.9+)
if ! command -v python3 &>/dev/null; then
    echo "Python 3 is required — https://python.org"
    exit 1
fi

PYVER=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
echo "Python $PYVER found."

# ffmpeg (only needed for dev/testing; the .app bundles its own copy via imageio-ffmpeg)
if ! command -v ffmpeg &>/dev/null; then
    echo "ffmpeg not found. Installing via Homebrew (needed for dev run)…"
    if ! command -v brew &>/dev/null; then
        echo "Homebrew not found — install from https://brew.sh, then re-run setup."
        exit 1
    fi
    brew install ffmpeg
fi

# Virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment…"
    python3 -m venv venv
fi

source venv/bin/activate

echo "Installing Python dependencies…"
pip install --upgrade pip --quiet
pip install -r requirements.txt --quiet

echo ""
echo "============================================"
echo "  Setup complete!"
echo ""
echo "  Run in development:"
echo "    source venv/bin/activate"
echo "    python main.py"
echo ""
echo "  Build distributable .app:"
echo "    bash build_app.sh"
echo "============================================"
