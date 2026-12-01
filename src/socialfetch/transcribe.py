"""Transcripts for public videos.

1. Captions first (free, fast, exact when human-made): YouTube and some TikToks carry them.
2. Otherwise download the audio with yt-dlp and transcribe locally with faster-whisper
   (`pip install 'socialfetch[video,transcribe]'`). Nothing leaves the machine.
"""

from __future__ import annotations

import os
import re
import tempfile
from typing import Any

from socialfetch.backends import _ytdlp
from socialfetch.errors import NotFound, missing
from socialfetch.net import HttpClient

TIME_RE = re.compile(r"(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}\s+-->\s+(\d{1,2}:)?\d{2}:\d{2}[.,]\d{3}")
TAG_RE = re.compile(r"<[^>]+>")


def _seconds(stamp: str) -> float:
    parts = stamp.replace(",", ".").split(":")
    parts = ["0"] * (3 - len(parts)) + parts
    h, m, s = parts
    return int(h) * 3600 + int(m) * 60 + float(s)


def parse_vtt(vtt: str) -> list[dict]:
    """WebVTT to segments. Auto-captions repeat rolling lines; consecutive duplicates are dropped."""
    segments: list[dict] = []
    last_line = None
    for block in re.split(r"\n\s*\n", vtt.replace("\r\n", "\n")):
        lines = [ln for ln in block.strip().split("\n") if ln.strip()]
        idx = next((i for i, ln in enumerate(lines) if TIME_RE.search(ln)), None)
        if idx is None:
            continue
        start, end = (s.strip().split(" ")[0] for s in lines[idx].split("-->"))
        for raw in lines[idx + 1 :]:
            line = TAG_RE.sub("", raw).strip()
            if not line or line == last_line:
                continue
            segments.append(
                {"start": round(_seconds(start), 1), "end": round(_seconds(end), 1), "text": line}
            )
            last_line = line
    return segments


def pick_caption_track(info: dict, lang: str | None) -> tuple[str, str, str] | None:
    """Return (url, language, kind) for the best VTT caption track, or None."""
    manual, auto = info.get("subtitles") or {}, info.get("automatic_captions") or {}
    original = (info.get("language") or "").split("-")[0] or None
    wanted = [x for x in (lang, original) if x]
    candidates: list[tuple[dict, str, str]] = []
    for code in wanted:
        for track_set, kind in ((manual, "manual"), (auto, "auto")):
            for key in (code, f"{code}-orig"):
                if key in track_set:
                    candidates.append((track_set, key, kind))
    if not candidates and manual:
        first = next(iter(manual))
        candidates.append((manual, first, "manual"))
    for track_set, key, kind in candidates:
        for fmt in track_set[key]:
            if fmt.get("ext") == "vtt" and fmt.get("url"):
                return fmt["url"], key.replace("-orig", ""), kind
    return None


def _download_audio(url: str, directory: str) -> str:
    try:
        import yt_dlp
    except ImportError as exc:
        raise missing("video", "yt-dlp") from exc
    opts: dict[str, Any] = {
        **_ytdlp.base_options(flat=False),
        "skip_download": False,
        "format": "bestaudio/best",
        "outtmpl": os.path.join(directory, "%(id)s.%(ext)s"),
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            return ydl.prepare_filename(info)
    except yt_dlp.utils.DownloadError as exc:
        raise _ytdlp._translate(exc) from exc


def transcript(
    url: str, *, http: HttpClient, lang: str | None = None, model: str = "small", captions: bool = True
) -> dict:
    if captions:
        info = _ytdlp.extract(url, flat=False, http=http)
        track = pick_caption_track(info, lang)
        if track:
            track_url, track_lang, kind = track
            segments = parse_vtt(http.get(track_url).text)
            if segments:
                return {
                    "url": url,
                    "language": track_lang,
                    "source": f"captions ({kind})",
                    "text": " ".join(s["text"] for s in segments),
                    "segments": segments,
                    "note": "Auto-captions can garble names and brands." if kind == "auto" else None,
                }
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise missing("transcribe", "faster-whisper") from exc
    with tempfile.TemporaryDirectory(prefix="socialfetch-") as tmp:
        _ytdlp.pace(http, url)
        audio = _download_audio(url, tmp)
        if not os.path.exists(audio):
            raise NotFound(f"Could not download audio for {url}")
        whisper = WhisperModel(model, device="auto", compute_type="int8")
        segs, info = whisper.transcribe(audio, language=lang, vad_filter=True)
        segments = [
            {"start": round(s.start, 1), "end": round(s.end, 1), "text": s.text.strip()} for s in segs
        ]
    return {
        "url": url,
        "language": info.language,
        "source": f"whisper ({model}, local)",
        "text": " ".join(s["text"] for s in segments),
        "segments": segments,
        "note": "Machine transcription: check names, brands and numbers before quoting.",
    }
