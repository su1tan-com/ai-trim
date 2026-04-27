"""AI-powered video trimmer — faster-whisper + imageio-ffmpeg + FFmpeg."""

from __future__ import annotations

import base64
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Callable, List, Optional, Tuple

Segment = Tuple[float, float]


def _ffmpeg_bin() -> str:
    """Return the ffmpeg binary path — imageio_ffmpeg knows the real filename."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        return "ffmpeg"


class VideoTrimmer:
    """Trim videos to segments relevant to user-supplied keywords."""

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self._model = None
        self._model_size: Optional[str] = None
        self._clip_model = None
        self._clip_processor = None

    # ──────────────────────────────────────────────────────────────────────
    # Public API
    # ──────────────────────────────────────────────────────────────────────

    def trim_video(
        self,
        input_path: str,
        keywords: List[str],
        output_path: str,
        progress_callback: Optional[Callable[[str], None]] = None,
        use_vision: bool = False,
        use_clip: bool = False,
        pre_context: float = 8.0,
        post_context: float = 25.0,
        whisper_model_size: str = "base",
    ) -> dict:
        """
        Analyse *input_path* and write a trimmed copy to *output_path*.
        Returns a result dict: status, segments, original_duration, kept_duration, output.
        """
        def log(msg: str):
            if progress_callback:
                progress_callback(msg)

        log("Probing video…")
        duration = self._get_duration(input_path)

        log(f"Transcribing with Whisper '{whisper_model_size}'…")
        segments_info = self._transcribe(input_path, whisper_model_size, log)

        log(f"Transcript: {len(segments_info)} segment(s) found")
        if segments_info:
            preview = " / ".join(s["text"].strip() for s in segments_info[:3])
            log(f"  Preview: {preview[:200]}")
        log(f"Searching transcript for keywords: {keywords}")
        segs = self._segs_from_transcript(segments_info, keywords, pre_context, post_context, duration)
        if segs:
            log(f"  Keyword match: {len(segs)} segment(s) found in transcript")
        else:
            log(f"  No keyword matches — check the transcript preview above and try broader keywords")

        if not segs and use_clip:
            log("No transcript matches — trying local CLIP vision…")
            segs = self._segs_from_clip(input_path, keywords, duration, log)

        if not segs and use_vision and self.api_key:
            log("No matches — trying Claude Vision…")
            segs = self._segs_from_vision(input_path, keywords, duration, log)

        if not segs:
            log("No relevant segments found — keeping full video.")
            import shutil
            shutil.copy2(input_path, output_path)
            return {
                "status": "no_match",
                "segments": [(0.0, duration)],
                "original_duration": duration,
                "kept_duration": duration,
                "output": output_path,
            }

        kept = sum(e - s for s, e in segs)
        log(f"Keeping {len(segs)} segment(s) — {kept:.1f}s of {duration:.1f}s total.")
        self._ffmpeg_cut(input_path, segs, output_path, log)

        return {
            "status": "trimmed",
            "segments": segs,
            "original_duration": duration,
            "kept_duration": kept,
            "output": output_path,
        }

    # ──────────────────────────────────────────────────────────────────────
    # Duration (via OpenCV — no ffprobe needed)
    # ──────────────────────────────────────────────────────────────────────

    def _get_duration(self, path: str) -> float:
        import cv2
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        cap.release()
        if fps > 0 and frames > 0:
            return frames / fps
        # Fallback: parse ffmpeg stderr
        ff = _ffmpeg_bin()
        result = subprocess.run([ff, "-i", path], capture_output=True, text=True)
        m = re.search(r"Duration:\s*(\d+):(\d+):([\d.]+)", result.stderr)
        if m:
            h, mn, s = m.groups()
            return int(h) * 3600 + int(mn) * 60 + float(s)
        raise RuntimeError("Cannot determine video duration.")

    # ──────────────────────────────────────────────────────────────────────
    # Transcription (faster-whisper)
    # ──────────────────────────────────────────────────────────────────────

    def _transcribe(
        self,
        path: str,
        model_size: str,
        log: Callable[[str], None],
    ) -> List[dict]:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise RuntimeError("faster-whisper not installed. Run: pip install faster-whisper")

        if self._model is None or self._model_size != model_size:
            log(f"Loading Whisper '{model_size}' model (downloads on first use)…")
            self._model = WhisperModel(model_size, device="cpu", compute_type="int8")
            self._model_size = model_size

        segments_iter, _ = self._model.transcribe(path, beam_size=5)
        return [{"start": s.start, "end": s.end, "text": s.text} for s in segments_iter]

    # ──────────────────────────────────────────────────────────────────────
    # Transcript-based segment finding
    # ──────────────────────────────────────────────────────────────────────

    def _segs_from_transcript(
        self,
        segments: List[dict],
        keywords: List[str],
        pre: float,
        post: float,
        duration: float,
    ) -> List[Segment]:
        kws = [k.lower().strip() for k in keywords if k.strip()]
        raw: List[Segment] = []
        matched_kws: set = set()
        for seg in segments:
            text = seg["text"].lower()
            for kw in kws:
                if kw in text:
                    raw.append((max(0.0, seg["start"] - pre), min(duration, seg["end"] + post)))
                    matched_kws.add(kw)
                    break
        if matched_kws:
            pass  # caller logs segment count
        return _merge(raw)

    # ──────────────────────────────────────────────────────────────────────
    # CLIP — free local visual analysis
    # ──────────────────────────────────────────────────────────────────────

    def _segs_from_clip(
        self,
        path: str,
        keywords: List[str],
        duration: float,
        log: Callable[[str], None],
    ) -> List[Segment]:
        """Find relevant segments using OpenAI CLIP (free, fully on-device)."""
        try:
            from transformers import CLIPProcessor, CLIPModel
            from PIL import Image
            import torch
            import cv2
        except ImportError:
            log("[CLIP] Missing deps — run: pip install transformers torch pillow")
            return []

        if self._clip_model is None:
            log("[CLIP] Loading CLIP ViT-B/32 (~340 MB download on first use)…")
            self._clip_model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
            self._clip_processor = CLIPProcessor.from_pretrained("openai/clip-vit-base-patch32")
        model, processor = self._clip_model, self._clip_processor
        model.eval()

        kw = " and ".join(keywords)
        texts = [f"a person doing {kw}", kw, f"someone {kw}", "irrelevant scene or talking head"]

        cap = cv2.VideoCapture(path)
        interval = 2.0
        hits: List[float] = []
        t = 0.0

        while t < duration:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                break
            pil_img = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            with torch.no_grad():
                inputs = processor(text=texts, images=pil_img, return_tensors="pt", padding=True)
                probs = model(**inputs).logits_per_image.softmax(dim=1)[0]
            # Average score across positive prompts (all except last negative)
            pos_score = probs[:-1].mean().item()
            if pos_score > 0.28:
                hits.append(t)
                log(f"[CLIP] Visual match at {t:.1f}s (score {pos_score:.2f})")
            t += interval

        cap.release()

        if not hits:
            log("[CLIP] No visual matches found")
            return []

        ctx = 3.0
        return _merge([(max(0.0, h - ctx), min(duration, h + interval + ctx)) for h in hits])

    # Claude Vision fallback
    # ──────────────────────────────────────────────────────────────────────

    def _segs_from_vision(
        self,
        path: str,
        keywords: List[str],
        duration: float,
        log: Callable[[str], None],
    ) -> List[Segment]:
        try:
            import cv2
            import anthropic
        except ImportError:
            log("[Vision] opencv-python or anthropic not installed.")
            return []

        client = anthropic.Anthropic(api_key=self.api_key)
        cap = cv2.VideoCapture(path)
        interval = 5.0
        label = ", ".join(keywords)
        hits: List[float] = []
        t = 0.0

        while t < duration:
            cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
            ok, frame = cap.read()
            if not ok:
                break
            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
            b64 = base64.b64encode(buf).decode()
            try:
                resp = client.messages.create(
                    model="claude-opus-4-7",
                    max_tokens=10,
                    messages=[{
                        "role": "user",
                        "content": [
                            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}},
                            {"type": "text", "text": f"Does this image clearly show {label}? Reply YES or NO only."},
                        ],
                    }],
                )
                if "YES" in resp.content[0].text.upper():
                    hits.append(t)
                    log(f"[Vision] Match at {t:.1f}s")
            except Exception as e:
                log(f"[Vision] {e}")
            t += interval

        cap.release()
        if not hits:
            return []
        ctx = 3.0
        return _merge([(max(0.0, h - ctx), min(duration, h + interval + ctx)) for h in hits])

    # ──────────────────────────────────────────────────────────────────────
    # FFmpeg cutting
    # ──────────────────────────────────────────────────────────────────────

    def _ffmpeg_cut(
        self,
        src: str,
        segs: List[Segment],
        dst: str,
        log: Callable[[str], None],
    ):
        ff = _ffmpeg_bin()

        def cut_one(start: float, end: float, out: str):
            _run([
                ff, "-y",
                "-ss", str(start), "-to", str(end),
                "-i", src,
                "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                out,
            ])

        if len(segs) == 1:
            cut_one(*segs[0], dst)
            return

        with tempfile.TemporaryDirectory() as tmp:
            parts: List[str] = []
            for i, (s, e) in enumerate(segs):
                p = os.path.join(tmp, f"seg_{i:04d}.mp4")
                log(f"Cutting segment {i + 1}/{len(segs)} ({s:.1f}s–{e:.1f}s)…")
                cut_one(s, e, p)
                parts.append(p)

            list_path = os.path.join(tmp, "list.txt")
            with open(list_path, "w") as f:
                f.writelines(f"file '{p}'\n" for p in parts)

            log("Merging segments…")
            _run([
                ff, "-y",
                "-f", "concat", "-safe", "0",
                "-i", list_path,
                "-c:v", "libx264", "-preset", "fast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k",
                "-movflags", "+faststart",
                dst,
            ])


# ──────────────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────────────

def _merge(segs: List[Segment]) -> List[Segment]:
    if not segs:
        return []
    out = [list(sorted(segs)[0])]
    for s, e in sorted(segs)[1:]:
        if s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return [(float(s), float(e)) for s, e in out]


def _run(cmd: list):
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode(errors="replace")[-600:])
