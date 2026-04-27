"""Main PyQt6 application window for AI Video Trim."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Dict, List, Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QTextCursor
from PyQt6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from crawler import VideoCrawler
from trimmer import VideoTrimmer


# ─────────────────────────────────────────────────────────────────────────────
# Constants
# ─────────────────────────────────────────────────────────────────────────────

MODE_SEARCH_TRIM  = 0
MODE_DOWNLOAD     = 1
MODE_TRIM_LOCAL   = 2

STATUS_STYLE: dict[str, tuple[str, str]] = {
    "pending":     ("#1E2130", "#64748B"),
    "downloading": ("#0C1A2E", "#60A5FA"),
    "downloaded":  ("#022C22", "#34D399"),
    "trimming":    ("#2D1A00", "#FBBF24"),
    "done":        ("#022C22", "#34D399"),
    "error":       ("#2D0A0A", "#F87171"),
}

VIDEO_FILTER = "Video Files (*.mp4 *.mov *.mkv *.avi *.webm *.m4v *.flv)"


# ─────────────────────────────────────────────────────────────────────────────
# Stylesheet
# ─────────────────────────────────────────────────────────────────────────────

DARK_QSS = """
QMainWindow, QWidget {
    background-color: #0D0F14;
    color: #CBD5E1;
    font-family: -apple-system, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif;
    font-size: 13px;
}
QWidget#sidebar   { background-color: #111318; border-right: 1px solid #1A1D26; }
QWidget#mainPanel { background-color: #0D0F14; }

QLabel#appTitle { font-size: 17px; font-weight: 700; color: #F1F5F9; letter-spacing: -0.3px; }
QLabel#appSub   { font-size: 11px; color: #3B4254; }
QLabel#section  { font-size: 10px; font-weight: 600; color: #3B4254; letter-spacing: 1.4px; }
QLabel#status   { color: #3B4254; font-size: 11px; }
QLabel#empty    { color: #2D3348; font-size: 14px; font-weight: 500; }

/* Mode selector pill */
QFrame#modePill   { background: #181B24; border-radius: 10px; border: 1px solid #23273A; }
QPushButton#modeBtn {
    background: transparent; color: #475569;
    border: none; border-radius: 7px;
    padding: 6px 4px; font-size: 11px; font-weight: 500;
}
QPushButton#modeBtn:checked { background: #6366F1; color: #FFFFFF; font-weight: 600; }
QPushButton#modeBtn:hover:!checked { background: #1E2130; color: #94A3B8; }

/* Inputs */
QLineEdit, QComboBox {
    background-color: #181B24; border: 1px solid #23273A;
    border-radius: 8px; padding: 7px 10px;
    color: #E2E8F0; selection-background-color: #4338CA; min-height: 16px;
}
QLineEdit:hover, QComboBox:hover { border-color: #2E3347; }
QLineEdit:focus, QComboBox:focus { border-color: #6366F1; background-color: #1A1D28; }
QLineEdit:disabled { color: #3B4254; }

QComboBox::drop-down { border: none; width: 22px; }
QComboBox::down-arrow {
    border-left: 4px solid transparent; border-right: 4px solid transparent;
    border-top: 5px solid #4B5680; margin-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #181B24; border: 1px solid #23273A; border-radius: 8px;
    selection-background-color: #4338CA; color: #E2E8F0; outline: none; padding: 4px;
}

/* Slider */
QSlider::groove:horizontal { background: #181B24; height: 4px; border-radius: 2px; }
QSlider::handle:horizontal {
    background: #6366F1; width: 16px; height: 16px;
    border-radius: 8px; margin: -6px 0; border: 2px solid #0D0F14;
}
QSlider::sub-page:horizontal { background: #6366F1; border-radius: 2px; }

/* Checkbox */
QCheckBox { spacing: 8px; color: #94A3B8; }
QCheckBox::indicator {
    width: 16px; height: 16px; border-radius: 5px;
    border: 1.5px solid #2E3347; background: #181B24;
}
QCheckBox::indicator:hover   { border-color: #6366F1; }
QCheckBox::indicator:checked { background: #6366F1; border-color: #6366F1; }

/* Buttons */
QPushButton {
    background-color: #181B24; color: #94A3B8;
    border: 1px solid #23273A; border-radius: 8px;
    padding: 7px 14px; font-weight: 500;
}
QPushButton:hover   { background-color: #1E2130; border-color: #2E3347; color: #CBD5E1; }
QPushButton:pressed { background-color: #161923; }
QPushButton:disabled { background-color: #111318; color: #2E3347; border-color: #1A1D26; }

QPushButton#primary {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #6366F1, stop:1 #4F46E5);
    color: #FFFFFF; border: 1px solid #4338CA; border-radius: 10px;
    font-size: 14px; font-weight: 600; letter-spacing: 0.2px;
}
QPushButton#primary:hover {
    background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #7C7FF5, stop:1 #6366F1);
    border-color: #6366F1;
}
QPushButton#primary:disabled { background: #1A1B2E; color: #2E3347; border-color: #1E1F3A; }

QPushButton#stop { color: #3B4254; border-color: #1A1D26; }
QPushButton#stop:enabled { background-color: #1F0A0A; color: #F87171; border-color: #5C1A1A; }
QPushButton#stop:enabled:hover { background-color: #2D0F0F; }

/* Progress */
QProgressBar {
    background-color: #181B24; border: none; border-radius: 3px; height: 6px;
}
QProgressBar::chunk {
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #6366F1, stop:1 #8B5CF6);
    border-radius: 3px;
}

/* Tabs */
QTabWidget::pane { border: 1px solid #1A1D26; border-radius: 10px; background: #111318; top: -1px; }
QTabBar::tab { background: transparent; color: #3B4254; padding: 9px 20px; border: none; font-size: 13px; font-weight: 500; }
QTabBar::tab:selected  { color: #F1F5F9; border-bottom: 2px solid #6366F1; font-weight: 600; }
QTabBar::tab:hover:!selected { color: #64748B; }

/* Scrollbars */
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { width: 5px; background: transparent; border: none; }
QScrollBar::handle:vertical { background: #23273A; border-radius: 3px; min-height: 20px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }

/* Log */
QTextEdit#logEdit {
    background-color: #0A0B0F; border: 1px solid #1A1D26; border-radius: 10px;
    font-family: 'Menlo', 'Monaco', 'Courier New', monospace;
    font-size: 12px; color: #94A3B8; padding: 10px;
    selection-background-color: #4338CA;
}
"""


# ─────────────────────────────────────────────────────────────────────────────
# Video queue item widget
# ─────────────────────────────────────────────────────────────────────────────

class VideoItem(QFrame):
    def __init__(self, title: str, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(
            "VideoItem { background:#181B24; border-radius:10px; border:1px solid #23273A; }"
            "VideoItem:hover { border-color:#2E3347; }"
        )
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 10, 14, 10)

        self._lbl = QLabel(_trunc(title, 68))
        self._lbl.setStyleSheet("color:#CBD5E1; background:transparent; border:none; font-size:13px;")
        row.addWidget(self._lbl, 1)

        self._badge = QLabel("Pending")
        self._badge.setFixedWidth(114)
        self._badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._set_badge("pending", None)
        row.addWidget(self._badge)

    def set_status(self, status: str, label: Optional[str] = None):
        self._set_badge(status, label)

    def _set_badge(self, status: str, label: Optional[str]):
        bg, fg = STATUS_STYLE.get(status, STATUS_STYLE["pending"])
        self._badge.setText(label or status.capitalize())
        self._badge.setStyleSheet(
            f"QLabel {{ background:{bg}; color:{fg}; border-radius:6px;"
            f" padding:4px 10px; font-size:11px; font-weight:600; border:none; }}"
        )


# ─────────────────────────────────────────────────────────────────────────────
# Background worker thread
# ─────────────────────────────────────────────────────────────────────────────

class Worker(QThread):
    log        = pyqtSignal(str, bool)
    progress   = pyqtSignal(float)
    add_item   = pyqtSignal(str)
    set_status = pyqtSignal(str, str, str)
    done       = pyqtSignal()

    def __init__(self, params: dict):
        super().__init__()
        self._p    = params
        self._stop = False

    def stop(self):
        self._stop = True

    def _emit(self, msg: str, err: bool = False):
        self.log.emit(msg, err)

    def run(self):
        p    = self._p
        mode = p.get("mode", MODE_SEARCH_TRIM)
        try:
            # ── Acquire files ─────────────────────────────────────────────
            if mode == MODE_TRIM_LOCAL:
                files = p["local_files"]
                self._emit(f"Trim local: {len(files)} file(s) selected")
                for f in files:
                    self.add_item.emit(f)

            else:
                # Download
                self.progress.emit(0.05)
                self._emit(f"Output folder: {p['output_dir']}")
                crawler = VideoCrawler(p["output_dir"])
                downloaded = crawler.download(
                    query=p["query"],
                    platform=p["platform"],
                    max_results=p["max_results"],
                    progress_callback=lambda m: self._emit(m),
                )
                if not downloaded:
                    self._emit("No videos downloaded.", err=True)
                    return
                self._emit(f"Downloaded {len(downloaded)} video(s).")
                for f in downloaded:
                    self.add_item.emit(f)
                files = downloaded

            # ── Download-only mode: mark done and exit ────────────────────
            if mode == MODE_DOWNLOAD:
                self.progress.emit(1.0)
                for f in files:
                    self.set_status.emit(f, "downloaded", "Downloaded")
                self._emit("\nAll downloads complete.")
                return

            # ── Trim phase ────────────────────────────────────────────────
            trimmer = VideoTrimmer(api_key=p.get("api_key"))
            total   = len(files)

            for idx, video_path in enumerate(files):
                if self._stop:
                    break

                name = Path(video_path).stem
                self.set_status.emit(video_path, "trimming", "Trimming…")
                self._emit("")
                self._emit(f"── Trimming: {name}")

                out_dir = p.get("output_dir") or str(Path(video_path).parent)
                trimmed = str(Path(out_dir) / f"{name}_trimmed.mp4")

                try:
                    res = trimmer.trim_video(
                        input_path=video_path,
                        keywords=p["keywords"],
                        output_path=trimmed,
                        progress_callback=lambda m: self._emit(f"  {m}"),
                        use_clip=p.get("use_clip", False),
                        use_vision=p.get("use_vision", False),
                        pre_context=max(5, p["context_secs"] // 3),
                        post_context=p["context_secs"],
                        whisper_model_size=p["whisper_model"],
                    )
                    kept = res["kept_duration"]
                    orig = res["original_duration"]
                    pct  = int(kept / orig * 100) if orig else 0
                    if res["status"] == "trimmed":
                        self._emit(f"  Done — kept {kept:.0f}s / {orig:.0f}s ({pct}%)")
                    else:
                        self._emit(f"  No keyword match — full video kept ({orig:.0f}s)")
                    self._emit(f"  Saved: {trimmed}")
                    self._emit("")
                    self.set_status.emit(video_path, "done", f"Done {pct}%")

                except Exception as exc:
                    self._emit(f"  Error: {exc}", err=True)
                    self._emit("")
                    self.set_status.emit(video_path, "error", "Error")

                self.progress.emit(0.1 + 0.9 * (idx + 1) / total)

        except Exception as exc:
            self._emit(f"Fatal: {exc}", err=True)
        finally:
            self.done.emit()


# ─────────────────────────────────────────────────────────────────────────────
# Main window
# ─────────────────────────────────────────────────────────────────────────────

class AITrimApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI Video Trim")
        self.resize(1080, 720)
        self.setMinimumSize(880, 580)
        self._worker:   Optional[Worker]          = None
        self._items:    Dict[str, VideoItem]      = {}
        self._empty_lbl: Optional[QLabel]         = None
        self._mode      = MODE_SEARCH_TRIM
        self._build_ui()
        self.setStyleSheet(DARK_QSS)

    # ─── Root layout ─────────────────────────────────────────────────────

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self._build_sidebar())
        row.addWidget(self._build_main(), 1)

    # ─── Sidebar ─────────────────────────────────────────────────────────

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(290)

        col = QVBoxLayout(sidebar)
        col.setContentsMargins(18, 24, 18, 18)
        col.setSpacing(4)

        # Title
        t = QLabel("AI Video Trim"); t.setObjectName("appTitle"); col.addWidget(t)
        s = QLabel("Search · Download · Trim"); s.setObjectName("appSub"); col.addWidget(s)
        col.addSpacing(14)

        # ── Mode selector ─────────────────────────────────────────────────
        col.addWidget(self._build_mode_pill())
        col.addSpacing(6)

        # ── SEARCH section (hidden in Trim Local mode) ────────────────────
        self._search_box = self._make_section_box()
        sb = self._search_box.layout()
        self._sec(sb, "SEARCH")
        sb.addWidget(self._lbl("Query or URL"))
        self._query = QLineEdit(); self._query.setPlaceholderText("e.g. bench press tutorial")
        sb.addWidget(self._query); sb.addSpacing(8)
        sb.addWidget(self._lbl("Platform"))
        self._platform = QComboBox()
        self._platform.addItems(["YouTube", "TikTok", "Instagram", "Direct URL"])
        sb.addWidget(self._platform); sb.addSpacing(8)
        self._max_lbl = QLabel("Max videos: 3"); sb.addWidget(self._max_lbl)
        self._max_sl = QSlider(Qt.Orientation.Horizontal)
        self._max_sl.setRange(1, 15); self._max_sl.setValue(3)
        self._max_sl.valueChanged.connect(lambda v: self._max_lbl.setText(f"Max videos: {v}"))
        sb.addWidget(self._max_sl)
        col.addWidget(self._search_box)

        # ── LOCAL FILE section (shown only in Trim Local mode) ────────────
        self._local_box = self._make_section_box()
        self._local_box.setVisible(False)
        lb = self._local_box.layout()
        self._sec(lb, "LOCAL FILES")
        lb.addWidget(self._lbl("Select video file(s) to trim"))
        local_row = QWidget(); lrl = QHBoxLayout(local_row)
        lrl.setContentsMargins(0, 0, 0, 0); lrl.setSpacing(6)
        self._local_path = QLineEdit()
        self._local_path.setPlaceholderText("No files selected…")
        self._local_path.setReadOnly(True)
        lrl.addWidget(self._local_path)
        brw_local = QPushButton("Browse"); brw_local.setFixedHeight(34)
        brw_local.clicked.connect(self._browse_local)
        lrl.addWidget(brw_local)
        lb.addWidget(local_row)
        self._local_files: List[str] = []
        col.addWidget(self._local_box)

        # ── TRIM SETTINGS section (hidden in Download Only mode) ──────────
        self._trim_box = self._make_section_box()
        tb = self._trim_box.layout()
        self._sec(tb, "TRIM SETTINGS")
        tb.addWidget(self._lbl("Keep content about"))
        self._kw = QLineEdit(); self._kw.setPlaceholderText("e.g. bench press, barbell, form")
        tb.addWidget(self._kw); tb.addSpacing(8)
        self._ctx_lbl = QLabel("Context window: 20s"); tb.addWidget(self._ctx_lbl)
        self._ctx_sl = QSlider(Qt.Orientation.Horizontal)
        self._ctx_sl.setRange(5, 60); self._ctx_sl.setValue(20)
        self._ctx_sl.valueChanged.connect(lambda v: self._ctx_lbl.setText(f"Context window: {v}s"))
        tb.addWidget(self._ctx_sl); tb.addSpacing(8)
        tb.addWidget(self._lbl("Whisper model"))
        self._whisper = QComboBox()
        self._whisper.addItems(["tiny", "base", "small", "medium", "large"])
        self._whisper.setCurrentText("base")
        tb.addWidget(self._whisper)
        col.addWidget(self._trim_box)

        # ── OUTPUT section ────────────────────────────────────────────────
        out_box = self._make_section_box()
        ob = out_box.layout()
        self._sec(ob, "OUTPUT")
        ob.addWidget(self._lbl("Save to folder"))
        out_row = QWidget(); orl = QHBoxLayout(out_row)
        orl.setContentsMargins(0, 0, 0, 0); orl.setSpacing(6)
        self._out = QLineEdit(); self._out.setText(str(Path.home() / "Movies" / "AI-Trim"))
        orl.addWidget(self._out)
        brw = QPushButton("…"); brw.setFixedSize(34, 34); brw.clicked.connect(self._browse_out)
        orl.addWidget(brw)
        ob.addWidget(out_row)
        col.addWidget(out_box)

        # ── VISION section (hidden in Download Only mode) ─────────────────
        self._vision_box = self._make_section_box()
        vb = self._vision_box.layout()
        self._sec(vb, "VISION FALLBACK")
        vb.addWidget(self._lbl("When no speech match found, use:"))
        self._vision_mode = QComboBox()
        self._vision_mode.addItems([
            "None — transcript only",
            "Local CLIP  (free, on-device)",
            "Claude Vision  (API key required)",
        ])
        self._vision_mode.currentIndexChanged.connect(lambda i: self._apikey.setEnabled(i == 2))
        vb.addWidget(self._vision_mode); vb.addSpacing(6)
        self._apikey = QLineEdit()
        self._apikey.setPlaceholderText("Anthropic API key")
        self._apikey.setEchoMode(QLineEdit.EchoMode.Password)
        self._apikey.setEnabled(False)
        vb.addWidget(self._apikey)
        col.addWidget(self._vision_box)

        col.addStretch()

        # ── Action buttons ────────────────────────────────────────────────
        self._run_btn = QPushButton("▶  Search & Trim")
        self._run_btn.setObjectName("primary"); self._run_btn.setMinimumHeight(46)
        self._run_btn.clicked.connect(self._start)
        col.addWidget(self._run_btn); col.addSpacing(6)

        self._stop_btn = QPushButton("■  Stop")
        self._stop_btn.setObjectName("stop"); self._stop_btn.setMinimumHeight(36)
        self._stop_btn.setEnabled(False); self._stop_btn.clicked.connect(self._stop)
        col.addWidget(self._stop_btn)

        return sidebar

    def _build_mode_pill(self) -> QWidget:
        pill = QFrame(); pill.setObjectName("modePill")
        row  = QHBoxLayout(pill)
        row.setContentsMargins(4, 4, 4, 4); row.setSpacing(2)

        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)

        for i, label in enumerate(["Search & Trim", "Download Only", "Trim Local File"]):
            btn = QPushButton(label)
            btn.setObjectName("modeBtn")
            btn.setCheckable(True)
            btn.setChecked(i == 0)
            self._mode_group.addButton(btn, i)
            row.addWidget(btn)

        self._mode_group.idClicked.connect(self._set_mode)
        return pill

    # ─── Main panel ──────────────────────────────────────────────────────

    def _build_main(self) -> QWidget:
        panel = QWidget(); panel.setObjectName("mainPanel")
        col = QVBoxLayout(panel)
        col.setContentsMargins(16, 16, 16, 16); col.setSpacing(10)

        pr_row = QWidget(); pr = QHBoxLayout(pr_row)
        pr.setContentsMargins(0, 0, 0, 0); pr.setSpacing(12)
        self._prog = QProgressBar()
        self._prog.setRange(0, 100); self._prog.setValue(0)
        self._prog.setTextVisible(False); self._prog.setFixedHeight(6)
        pr.addWidget(self._prog)
        self._status = QLabel("Idle")
        self._status.setObjectName("status"); self._status.setFixedWidth(150)
        pr.addWidget(self._status)
        col.addWidget(pr_row)

        self._tabs = QTabWidget(); col.addWidget(self._tabs, 1)
        self._build_queue_tab()
        self._build_log_tab()
        self._build_about_tab()
        return panel

    def _build_queue_tab(self):
        scroll = QScrollArea(); scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        container = QWidget()
        self._q_layout = QVBoxLayout(container)
        self._q_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._q_layout.setSpacing(6); self._q_layout.setContentsMargins(6, 6, 6, 6)
        self._empty_lbl = QLabel("No videos yet.\nChoose a mode and click  ▶  to start.")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setObjectName("empty")
        self._empty_lbl.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._q_layout.addWidget(self._empty_lbl)
        scroll.setWidget(container)
        self._tabs.addTab(scroll, "Queue")

    def _build_log_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        v.setContentsMargins(4, 6, 4, 4); v.setSpacing(6)
        self._log = QTextEdit(); self._log.setReadOnly(True); self._log.setObjectName("logEdit")
        v.addWidget(self._log)
        clr = QPushButton("Clear Log"); clr.setFixedWidth(90)
        clr.clicked.connect(self._log.clear)
        v.addWidget(clr, alignment=Qt.AlignmentFlag.AlignRight)
        self._tabs.addTab(w, "Log")

    def _build_about_tab(self):
        lbl = QLabel(
            "<h2 style='color:#F1F5F9;margin-bottom:4px'>AI Video Trim</h2>"
            "<p style='color:#64748B;margin-top:0'>Search · Download · Trim</p>"
            "<p><b>Three modes</b></p>"
            "<ul>"
            "<li><b>Search &amp; Trim</b> — find videos online, download, and auto-trim to relevant segments.</li>"
            "<li><b>Download Only</b> — search and download videos without any trimming.</li>"
            "<li><b>Trim Local File</b> — pick video file(s) already on your Mac and trim them.</li>"
            "</ul>"
            "<p><b>Trimming</b></p>"
            "<ul>"
            "<li>Whisper transcribes audio → keyword timestamps → FFmpeg cuts matching segments.</li>"
            "<li>Context window: seconds kept around each keyword mention.</li>"
            "<li>Vision fallback (Local CLIP or Claude) for silent videos with no speech.</li>"
            "</ul>"
            "<p><b>Tips</b></p>"
            "<ul>"
            "<li>Pasting a YouTube URL works in any platform mode — auto-detected.</li>"
            "<li>Larger Whisper model = better accuracy, slower speed.</li>"
            "<li>Increase context window if action follows narration by a long gap.</li>"
            "<li>Local CLIP: run <code>pip install transformers torch</code> once to enable.</li>"
            "</ul>"
        )
        lbl.setWordWrap(True); lbl.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        lbl.setContentsMargins(18, 16, 18, 16)
        lbl.setStyleSheet("QLabel { color:#94A3B8; background:transparent; }")
        scroll = QScrollArea(); scroll.setWidget(lbl)
        scroll.setWidgetResizable(True); scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._tabs.addTab(scroll, "About")

    # ─── Helpers ─────────────────────────────────────────────────────────

    def _make_section_box(self) -> QWidget:
        w = QWidget()
        v = QVBoxLayout(w); v.setContentsMargins(0, 0, 0, 0); v.setSpacing(4)
        return w

    def _sec(self, layout: QVBoxLayout, title: str):
        layout.addSpacing(10)
        lbl = QLabel(title); lbl.setObjectName("section"); layout.addWidget(lbl)
        layout.addSpacing(4)

    def _lbl(self, text: str) -> QLabel:
        l = QLabel(text)
        l.setStyleSheet("color:#64748B; font-size:12px; margin-bottom:1px;")
        return l

    def _set_running(self, running: bool):
        self._run_btn.setEnabled(not running)
        self._stop_btn.setEnabled(running)

    # ─── Mode switching ───────────────────────────────────────────────────

    def _set_mode(self, idx: int):
        self._mode = idx
        self._search_box.setVisible(idx != MODE_TRIM_LOCAL)
        self._local_box.setVisible(idx == MODE_TRIM_LOCAL)
        self._trim_box.setVisible(idx != MODE_DOWNLOAD)
        self._vision_box.setVisible(idx != MODE_DOWNLOAD)

        labels = ["▶  Search & Trim", "▶  Download", "▶  Trim Video"]
        self._run_btn.setText(labels[idx])

    # ─── File pickers ─────────────────────────────────────────────────────

    def _browse_out(self):
        d = QFileDialog.getExistingDirectory(self, "Select Output Folder")
        if d:
            self._out.setText(d)

    def _browse_local(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Select Video Files",
            str(Path.home() / "Movies"),
            VIDEO_FILTER,
        )
        if files:
            self._local_files = files
            if len(files) == 1:
                self._local_path.setText(Path(files[0]).name)
            else:
                self._local_path.setText(f"{len(files)} files selected")

    # ─── Start / stop ─────────────────────────────────────────────────────

    def _start(self):
        output_dir = self._out.text().strip() or str(Path.home() / "Movies" / "AI-Trim")

        # Validate inputs per mode
        if self._mode == MODE_TRIM_LOCAL:
            if not self._local_files:
                QMessageBox.warning(self, "AI Video Trim", "Please select at least one video file.")
                return
            kw_raw = self._kw.text().strip()
            if not kw_raw:
                QMessageBox.warning(self, "AI Video Trim", "Please enter keywords for content to keep.")
                return
        elif self._mode == MODE_DOWNLOAD:
            if not self._query.text().strip():
                QMessageBox.warning(self, "AI Video Trim", "Please enter a search query or URL.")
                return
        else:  # Search & Trim
            if not self._query.text().strip():
                QMessageBox.warning(self, "AI Video Trim", "Please enter a search query or URL.")
                return
            if not self._kw.text().strip():
                QMessageBox.warning(self, "AI Video Trim", "Please enter keywords for content to keep.")
                return

        keywords = [k.strip() for k in self._kw.text().split(",") if k.strip()]
        vision_idx = self._vision_mode.currentIndex()

        # Clear queue
        self._items.clear()
        while self._q_layout.count():
            w = self._q_layout.takeAt(0).widget()
            if w: w.deleteLater()
        self._empty_lbl = QLabel("Working…")
        self._empty_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_lbl.setObjectName("empty")
        self._q_layout.addWidget(self._empty_lbl)

        self._set_running(True)
        self._prog.setValue(0)
        self._status.setText("Starting…")

        params = {
            "mode":         self._mode,
            "query":        self._query.text().strip(),
            "platform":     self._platform.currentText(),
            "max_results":  self._max_sl.value(),
            "keywords":     keywords,
            "local_files":  list(self._local_files),
            "output_dir":   output_dir,
            "context_secs": self._ctx_sl.value(),
            "whisper_model":self._whisper.currentText(),
            "use_clip":     vision_idx == 1,
            "use_vision":   vision_idx == 2,
            "api_key":      self._apikey.text().strip() or None,
        }

        self._worker = Worker(params)
        self._worker.log.connect(self._on_log)
        self._worker.progress.connect(self._on_progress)
        self._worker.add_item.connect(self._on_add)
        self._worker.set_status.connect(self._on_status)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _stop(self):
        if self._worker:
            self._worker.stop()
        self._set_running(False)
        self._status.setText("Stopped.")

    # ─── Worker slots ─────────────────────────────────────────────────────

    def _on_log(self, text: str, error: bool):
        self._log.moveCursor(QTextCursor.MoveOperation.End)
        if not text:
            self._log.setTextColor(QColor("#1A1D26"))
            self._log.insertPlainText("\n")
        elif text.startswith("──"):
            self._log.setTextColor(QColor("#6366F1"))
            self._log.insertPlainText(text + "\n")
        elif text.startswith("  Saved:"):
            self._log.setTextColor(QColor("#34D399"))
            self._log.insertPlainText(text + "\n")
        elif "Done —" in text or "Keeping" in text:
            self._log.setTextColor(QColor("#A78BFA"))
            self._log.insertPlainText(text + "\n")
        elif error:
            self._log.setTextColor(QColor("#F87171"))
            self._log.insertPlainText(text + "\n")
            self._tabs.setCurrentIndex(1)
        elif text.startswith("Output") or text.startswith("Platform"):
            self._log.setTextColor(QColor("#475569"))
            self._log.insertPlainText(text + "\n")
        elif "[CLIP]" in text:
            self._log.setTextColor(QColor("#F59E0B"))
            self._log.insertPlainText(text + "\n")
        else:
            self._log.setTextColor(QColor("#64748B"))
            self._log.insertPlainText(text + "\n")
        self._log.moveCursor(QTextCursor.MoveOperation.End)

    def _on_progress(self, v: float):
        self._prog.setValue(int(v * 100))
        self._status.setText(f"Processing… {int(v * 100)}%")

    def _on_add(self, path: str):
        if self._empty_lbl:
            self._empty_lbl.deleteLater()
            self._empty_lbl = None
        item = VideoItem(Path(path).stem)
        self._q_layout.addWidget(item)
        self._items[path] = item

    def _on_status(self, path: str, status: str, label: str):
        if item := self._items.get(path):
            item.set_status(status, label)

    def _on_done(self):
        self._set_running(False)
        self._prog.setValue(100)
        self._status.setText("Finished.")


# ─────────────────────────────────────────────────────────────────────────────
# Utility
# ─────────────────────────────────────────────────────────────────────────────

def _trunc(text: str, n: int) -> str:
    return text if len(text) <= n else text[:n - 1] + "…"
