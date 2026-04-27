"""Video crawler.

YouTube (search + direct URLs) → pytubefix  (avoids YouTube 403/SABR blocks)
TikTok / Instagram / other URLs → yt-dlp
"""

from __future__ import annotations

import os
import re
import traceback
from pathlib import Path
from typing import Callable, List, Optional

VIDEO_EXTENSIONS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".flv"}

Log = Optional[Callable[[str], None]]


def _log(cb: Log, msg: str):
    if cb:
        cb(msg)


class VideoCrawler:
    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ─────────────────────────────────────────────────────────────────────
    # Public API
    # ─────────────────────────────────────────────────────────────────────

    def download(
        self,
        query: str,
        platform: str = "YouTube",
        max_results: int = 5,
        progress_callback: Log = None,
        cookies_file: Optional[str] = None,
    ) -> List[str]:
        query = query.strip()
        is_url = bool(re.match(r"https?://", query))
        is_youtube_url = is_url and re.search(r"(youtube\.com|youtu\.be)", query)

        _log(progress_callback, f"Output folder: {self.output_dir}")

        # Route: YouTube URLs are always handled by pytubefix regardless of platform selection
        if is_youtube_url:
            if platform != "YouTube":
                _log(progress_callback, f"[Note] YouTube URL detected — ignoring '{platform}' selection, using YouTube downloader")
            return self._download_youtube(query, max_results, progress_callback, is_direct_url=True)
        elif platform == "YouTube":
            return self._download_youtube(query, max_results, progress_callback, is_direct_url=False)
        else:
            if is_url:
                _log(progress_callback, f"Direct URL — using yt-dlp for: {query}")
            else:
                _log(progress_callback, f"Searching {platform} for: {query}")
            return self._download_ytdlp(query, platform, max_results, progress_callback, cookies_file)

    # ─────────────────────────────────────────────────────────────────────
    # YouTube via pytubefix
    # ─────────────────────────────────────────────────────────────────────

    def _download_youtube(
        self,
        query: str,
        max_results: int,
        cb: Log,
        is_direct_url: bool,
    ) -> List[str]:
        try:
            from pytubefix import YouTube, Search
        except ImportError:
            raise RuntimeError("pytubefix not installed. Run: pip install pytubefix")

        downloaded: List[str] = []

        if is_direct_url:
            videos = [query]
            _log(cb, f"Downloading 1 video from URL")
        else:
            _log(cb, f"Searching YouTube for: {query}")
            try:
                results = Search(query)
                found = results.videos[:max_results]
                _log(cb, f"Found {len(found)} result(s)")
                videos = [v.watch_url for v in found]
            except Exception as exc:
                _log(cb, f"[Error] YouTube search failed: {exc}")
                _log(cb, traceback.format_exc())
                return []

        for i, url in enumerate(videos):
            _log(cb, f"[{i+1}/{len(videos)}] Fetching: {url}")
            try:
                yt = YouTube(url, on_progress_callback=self._make_yt_progress(cb))
                _log(cb, f"  Title: {yt.title}")

                # Prefer progressive mp4 (video+audio in one file, no merge needed)
                stream = (
                    yt.streams
                    .filter(progressive=True, file_extension="mp4")
                    .order_by("resolution")
                    .last()
                )

                if not stream:
                    # Fallback: any mp4 stream
                    stream = yt.streams.filter(file_extension="mp4").order_by("resolution").last()

                if not stream:
                    _log(cb, f"  [Warning] No suitable stream found — skipping")
                    continue

                _log(cb, f"  Stream: {stream.resolution} {stream.mime_type}")
                _log(cb, f"  Downloading…")

                safe_title = _safe_filename(yt.title)
                out_path = stream.download(
                    output_path=str(self.output_dir),
                    filename=f"{safe_title}.mp4",
                    skip_existing=False,
                )
                _log(cb, f"  Saved: {Path(out_path).name}")
                downloaded.append(out_path)

            except Exception as exc:
                _log(cb, f"  [Error] {exc}")
                _log(cb, traceback.format_exc())

        _log(cb, f"YouTube download complete — {len(downloaded)}/{len(videos)} succeeded")
        return [f for f in downloaded if os.path.isfile(f)]

    def _make_yt_progress(self, cb: Log):
        """Returns a pytubefix on_progress callback that logs download %."""
        def on_progress(stream, chunk, bytes_remaining):
            total = stream.filesize
            if total and cb:
                done = total - bytes_remaining
                pct = int(done / total * 100)
                cb(f"  Downloading… {pct}%")
        return on_progress

    # ─────────────────────────────────────────────────────────────────────
    # TikTok / Instagram / other via yt-dlp
    # ─────────────────────────────────────────────────────────────────────

    def _download_ytdlp(
        self,
        query: str,
        platform: str,
        max_results: int,
        cb: Log,
        cookies_file: Optional[str],
    ) -> List[str]:
        try:
            import yt_dlp
        except ImportError:
            raise RuntimeError("yt-dlp not installed. Run: pip install yt-dlp")

        files_before = self._scan_videos()
        downloaded: List[str] = []

        def progress_hook(d: dict):
            status = d.get("status", "")
            if status == "downloading" and cb:
                stem = Path(d.get("filename", "")).stem[:50]
                pct  = d.get("_percent_str", "?%").strip()
                spd  = d.get("_speed_str", "").strip()
                cb(f"  Downloading {stem} — {pct} {spd}")
            elif status == "finished":
                fp = d.get("filename", "")
                if fp and fp not in downloaded:
                    downloaded.append(fp)
                if cb and fp:
                    cb(f"  Saved: {Path(fp).name}")
            elif status == "error":
                if cb:
                    cb(f"  [yt-dlp error] {d.get('error', 'unknown')}")

        is_url = bool(re.match(r"https?://", query))
        url = query if is_url else f"ytsearch{max_results}:{query}"

        _log(cb, f"Using yt-dlp for {platform}: {url}")

        ydl_opts: dict = {
            "format": "bestvideo[height<=1080]+bestaudio/best",
            "outtmpl": str(self.output_dir / "%(title).80s.%(ext)s"),
            "progress_hooks": [progress_hook],
            "ignoreerrors": True,
            "writeinfojson": False,
            "quiet": True,
            "no_warnings": False,
            "merge_output_format": "mp4",
        }

        if not is_url:
            ydl_opts["max_downloads"] = max_results
            ydl_opts["noplaylist"] = False

        if cookies_file and os.path.exists(cookies_file):
            _log(cb, f"Using cookies file: {cookies_file}")
            ydl_opts["cookiefile"] = cookies_file

        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            try:
                ydl.download([url])
            except Exception as exc:
                if "max-downloads" not in str(exc).lower():
                    _log(cb, f"[yt-dlp exception] {exc}")

        # Fallback: diff the directory
        if not downloaded:
            new_files = self._scan_videos() - files_before
            if new_files:
                _log(cb, f"Detected {len(new_files)} new file(s) via directory scan")
                downloaded = [str(f) for f in new_files]

        result = [f for f in downloaded if os.path.isfile(f)]
        _log(cb, f"yt-dlp complete — {len(result)} file(s) downloaded")
        return result

    # ─────────────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────────────

    def _scan_videos(self) -> set:
        return {
            f for f in self.output_dir.iterdir()
            if f.suffix.lower() in VIDEO_EXTENSIONS
        }


def _safe_filename(title: str, maxlen: int = 80) -> str:
    """Strip characters that are invalid in filenames."""
    safe = re.sub(r'[\\/*?:"<>|]', "", title)
    safe = safe.strip(". ")
    return safe[:maxlen] or "video"
