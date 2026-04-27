# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for AI Video Trim.app
Build with:  pyinstaller ai_video_trim.spec
"""

import os
import sys
from pathlib import Path

# ── Locate imageio-ffmpeg binary ──────────────────────────────────────────────
try:
    import imageio_ffmpeg
    FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_BIN = None

extra_binaries = []
if FFMPEG_BIN and os.path.isfile(FFMPEG_BIN):
    extra_binaries.append((FFMPEG_BIN, "."))

# ── Hidden imports needed for dynamic loaders ─────────────────────────────────
HIDDEN = [
    "faster_whisper",
    "ctranslate2",
    "yt_dlp",
    "yt_dlp.extractor",
    "yt_dlp.downloader",
    "yt_dlp.postprocessor",
    "pytubefix",
    "pytubefix.cipher",
    "pytubefix.extract",
    "cv2",
    "imageio_ffmpeg",
    "anthropic",
    "certifi",
    "charset_normalizer",
]

# ── Data files (model cache is downloaded at runtime, not bundled) ────────────
datas = []

# ── Analysis ──────────────────────────────────────────────────────────────────
a = Analysis(
    ["main.py"],
    pathex=[str(Path.cwd())],
    binaries=extra_binaries,
    datas=datas,
    hiddenimports=HIDDEN,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy", "pandas", "notebook"],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AI Video Trim",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name="AI Video Trim",
)

app = BUNDLE(
    coll,
    name="AI Video Trim.app",
    icon=None,
    bundle_identifier="com.aitrim.app",
    info_plist={
        "CFBundleName": "AI Video Trim",
        "CFBundleDisplayName": "AI Video Trim",
        "CFBundleVersion": "1.0.0",
        "CFBundleShortVersionString": "1.0.0",
        "NSHighResolutionCapable": True,
        "NSRequiresAquaSystemAppearance": False,
        "LSMinimumSystemVersion": "11.0",
        "NSHumanReadableCopyright": "AI Video Trim",
    },
)
