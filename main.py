#!/usr/bin/env python3
"""AI Video Trim — entry point."""

from __future__ import annotations

import subprocess
import sys


def preflight():
    missing = []
    for imp, pkg in [
        ("PyQt6",         "PyQt6"),
        ("yt_dlp",        "yt-dlp"),
        ("faster_whisper","faster-whisper"),
        ("cv2",           "opencv-python"),
        ("imageio_ffmpeg","imageio-ffmpeg"),
    ]:
        try:
            __import__(imp)
        except ImportError:
            missing.append(pkg)

    if missing:
        print("Missing Python packages:", ", ".join(missing))
        print("Run:  pip install -r requirements.txt")
        sys.exit(1)


if __name__ == "__main__":
    # Skip when running as a PyInstaller bundle — deps are already bundled
    if not getattr(sys, "frozen", False):
        preflight()

    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtCore import Qt
    from app import AITrimApp

    qt_app = QApplication(sys.argv)
    qt_app.setApplicationName("AI Video Trim")
    qt_app.setApplicationVersion("1.0.0")

    window = AITrimApp()
    window.show()

    sys.exit(qt_app.exec())
