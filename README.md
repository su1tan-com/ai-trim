# AI Video Trim

A macOS app that **searches the web for videos**, **downloads them automatically**, and **uses AI to cut out everything except the content you asked for**.

> Built with Python · PyQt6 · pytubefix · faster-whisper · FFmpeg · CLIP

---

## What it does

You tell the app two things: **what to find** and **what to keep**.

**Example:** Search for *"bench press tutorial"*, trim keywords *"bench press, barbell"* → the app downloads matching videos, transcribes the audio, finds every moment the instructor mentions bench press, and exports a shorter video containing only those segments (plus surrounding context so you don't miss the actual exercise).

Works for talking-head tutorials, workout videos, cooking demos, language lessons — anything where the relevant content is a subset of the full video.

---

## How to run

### Option A — macOS app (recommended)

1. Copy `AI Video Trim.app` to `/Applications/`
2. **First launch:** right-click → **Open** (bypasses Gatekeeper)
3. Done. FFmpeg is bundled inside the app, nothing else to install.

### Option B — From source

**Requirements:** Python 3.9+, Homebrew

```bash
# Clone / download the project
cd ~/Documents/Claude/Projects/ai-trim

# One-time setup (installs ffmpeg + Python deps in a virtualenv)
bash setup.sh

# Every time you want to run
source venv/bin/activate
python main.py
```

### Build a new .app after making changes

```bash
source venv/bin/activate
bash build_app.sh
# Output: dist/AI Video Trim.app
# Install: cp -r "dist/AI Video Trim.app" /Applications/
```

---

## How trimming works

```
Downloaded video
      │
      ▼
Whisper transcribes audio → word-level timestamps
      │
      ▼
Find segments where your keywords appear in the transcript
      │
      ▼
Expand each match: keep [pre-context] seconds before + [context window] seconds after
      │
      ▼
Merge overlapping segments
      │
      ▼
FFmpeg cuts and joins the kept segments
      │
      ▼
name_trimmed.mp4  (shorter, relevant-only video)
```

If no speech matches are found, the **Vision Fallback** kicks in (see below).

---

## Settings explained

### Query or URL

What you want to find. Two modes:

| Input | Behaviour |
|---|---|
| Search phrase (`bench press tutorial`) | Searches the selected platform and downloads the top N results |
| Direct URL (`https://youtube.com/watch?v=...`) | Downloads that specific video regardless of platform selection |

### Platform

Only matters when you type a **search phrase** (not a URL).

| Selection | What it does |
|---|---|
| **YouTube** | Searches YouTube and downloads via pytubefix |
| **TikTok** | Searches TikTok via yt-dlp (may need cookies for some content) |
| **Instagram** | Searches Instagram via yt-dlp (may need cookies) |
| **Direct URL** | Downloads whatever URL you paste — YouTube, TikTok, Vimeo, etc. |

> **Smart URL detection:** if you paste a YouTube link (`youtube.com` or `youtu.be`) but have TikTok or any other platform selected, the app automatically switches to the YouTube downloader. You'll see a note in the Log: `[Note] YouTube URL detected — ignoring 'TikTok' selection`.

### Max videos

How many search results to download and trim. Ignored for direct URLs (always 1).

### Keep content about

**The most important field.** Comma-separated keywords describing the content you want to *keep*. The app transcribes each video and finds every sentence containing these words.

| Keywords | What gets kept |
|---|---|
| `bench press` | Segments where "bench press" is spoken |
| `bench press, barbell, grip` | Segments mentioning any of those words |
| `how to, tutorial, step` | Any instructional segment |

More specific keywords → shorter, more focused output. Too specific and you might miss relevant content.

### Whisper model

Controls the **accuracy** of speech recognition, at the cost of speed and download size.

| Model | Size | Speed | Best for |
|---|---|---|---|
| **tiny** | 75 MB | Very fast | Quick tests, clear audio |
| **base** | 145 MB | Fast | Most videos (default) |
| **small** | 460 MB | Moderate | Accented speech, background noise |
| **medium** | 1.5 GB | Slow | Poor audio quality, non-English |
| **large** | 3 GB | Very slow | Maximum accuracy |

Model files are **downloaded once** to `~/.cache/huggingface/hub/` and reused on every subsequent run. If your keywords aren't being matched even though they're spoken in the video, try `small` or `medium`.

### Context window

**Why it exists:** when someone says *"now I'm going to show you the bench press"* and then exercises silently for 30 seconds, the transcript match is at the spoken sentence — but the actual content you want is the 30 seconds that follow.

The context window adds padding *after* (and a smaller amount *before*) every keyword match.

| Value | Effect |
|---|---|
| 10s | Keep 10s after each keyword mention |
| 20s (default) | Good for most tutorials |
| 40–60s | Use when activity follows the narration by a long gap |

Segments that overlap after expansion are automatically merged into one continuous clip.

---

## Vision fallback

Used **only when** Whisper finds no keyword matches in the transcript — e.g. silent workout footage, videos in a language Whisper can't transcribe, or videos where the keywords are never spoken.

### None — transcript only
No visual analysis. If speech doesn't match, the full original video is kept.

### Local CLIP (free, on-device)

Uses **OpenAI's CLIP model** to analyse individual frames and score how well each frame matches your keyword text. No internet required, no API key, fully private.

**How to enable:**
```bash
source venv/bin/activate
pip install transformers torch
```
Then select *Local CLIP* in the dropdown. The CLIP model (~340 MB) downloads once on first use.

**How it works:** samples a frame every 2 seconds, asks CLIP *"does this frame show [your keywords]?"*, keeps scenes where the score exceeds a threshold. Works well for visual activities (exercises, cooking techniques, sports).

### Claude Vision (API key required)

Sends individual JPEG frames to Anthropic's Claude API for analysis. Requires an Anthropic API key (paid). More accurate than CLIP for complex or ambiguous scenes.

Paste your key in the field that appears when you select this option.

---

## Output

For each downloaded video `title.mp4`, the app writes `title_trimmed.mp4` to your output folder.

The **Queue tab** shows the status of each video:

| Badge | Meaning |
|---|---|
| Pending | Waiting to be processed |
| Downloading | Being downloaded |
| Trimming… | Whisper + FFmpeg running |
| Done 34% | Finished — kept 34% of the original |
| Error | Something went wrong — check the Log tab |

The **Log tab** shows a colour-coded breakdown of every step. Switch to it if something goes wrong.

---

## Tips

- For **silent exercise videos**, enable Local CLIP and use descriptive keywords like `deadlift, barbell, gym floor`.
- If the trimmed video is **too short**, increase the context window or use a broader keyword like just `press` instead of `bench press`.
- If the trimmed video **keeps too much**, use more specific keywords and lower the context window.
- For **non-English videos**, use `medium` or `large` Whisper — `base` has lower accuracy on non-English speech.
- **TikTok / Instagram** may require browser cookies for some content. Export your cookies with a browser extension (e.g. "Get cookies.txt") and set the path in the query field.
- Whisper model files persist in `~/.cache/` — delete them there if you need to free disk space.

---

## Privacy

| Component | Where data goes |
|---|---|
| Whisper transcription | Fully on-device. Audio never leaves your Mac. |
| Local CLIP vision | Fully on-device. Frames never leave your Mac. |
| Claude Vision | Individual JPEG frames sent to Anthropic API. |
| yt-dlp / pytubefix | Standard HTTP requests to YouTube/TikTok/etc. No credentials stored by this app. |

---

## Dependencies

| Package | Purpose |
|---|---|
| PyQt6 | macOS UI |
| pytubefix | YouTube search and download |
| yt-dlp | TikTok, Instagram, other direct URLs |
| faster-whisper | On-device speech transcription |
| imageio-ffmpeg | Bundled FFmpeg binary |
| opencv-python | Frame extraction, video duration |
| anthropic | Claude Vision API (optional) |
| transformers + torch | Local CLIP vision (optional) |
| pyinstaller | Builds the .app bundle |

---

## Building from source — full steps

```bash
# 1. Install system dependencies
brew install ffmpeg

# 2. Create virtualenv and install packages
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# 3. Run in development
python main.py

# 4. Build distributable .app
pyinstaller ai_video_trim.spec --noconfirm
# → dist/AI Video Trim.app

# 5. Install
cp -r "dist/AI Video Trim.app" /Applications/
xattr -dr com.apple.quarantine "/Applications/AI Video Trim.app"
```
# ai-trim
