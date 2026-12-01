"""Thin wrapper around yt-dlp, the maintained open-source extractor for YouTube, TikTok and many more."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

from socialfetch import text as T
from socialfetch.errors import (
    BROWSER_FALLBACK_HINT,
    Blocked,
    LoginRequired,
    NetworkError,
    NotFound,
    RateLimited,
    missing,
)
from socialfetch.models import Post, utc_iso
from socialfetch.net import HttpClient, interval_for

COOKIES_ENV = "SOCIALFETCH_COOKIES_FROM_BROWSER"  # e.g. "chrome" or "firefox"


class _SilentLogger:
    """yt-dlp prints errors to stderr even with quiet=True; we re-raise them as clean JSON errors instead."""

    def debug(self, msg: str) -> None:
        pass

    info = warning = error = debug


def base_options(limit: int | None = None, flat: bool = True) -> dict[str, Any]:
    opts: dict[str, Any] = {
        "logger": _SilentLogger(),
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "skip_download": True,
        "extract_flat": "in_playlist" if flat else False,
    }
    if limit:
        opts["playlistend"] = limit
    if browser := os.environ.get(COOKIES_ENV):
        opts["cookiesfrombrowser"] = (browser,)
    return opts


_NETWORK_MARKERS = (
    "tunnel connection failed",
    "connection refused",
    "timed out",
    "name resolution",
    "network is unreachable",
    "unable to connect to proxy",
    "connection reset",
)


def clean_message(exc: Exception) -> str:
    """yt-dlp messages carry an 'ERROR: [site] id:' prefix and a 'please report this issue' tail."""
    msg = str(exc).strip().splitlines()[0] if str(exc).strip() else exc.__class__.__name__
    msg = msg.removeprefix("ERROR: ")
    return msg.split("; please report this issue")[0].split(" please report this issue")[0].strip()


def _translate(exc: Exception) -> Exception:
    msg = clean_message(exc)
    low = str(exc).lower()
    if any(s in low for s in _NETWORK_MARKERS):
        return NetworkError(msg)
    if any(s in low for s in ("404", "does not exist", "not found", "unavailable", "removed")):
        return NotFound(msg)
    if any(s in low for s in ("429", "too many requests", "rate-limit", "rate limit")):
        return RateLimited(msg, hint=BROWSER_FALLBACK_HINT)
    if any(s in low for s in ("login", "log in", "sign in", "private", "cookies")):
        return LoginRequired(
            msg, hint=f"Set {COOKIES_ENV}=chrome to reuse your browser's login. {BROWSER_FALLBACK_HINT}"
        )
    return Blocked(
        msg, hint="Update yt-dlp (pip install -U yt-dlp); platforms change often. " + BROWSER_FALLBACK_HINT
    )


def pace(http: HttpClient | None, url: str) -> None:
    """Book a slot in the shared rate limiter before a library (yt-dlp, instaloader) makes its own requests."""
    if http is None:
        return
    host = urlparse(url).hostname or "www.youtube.com"  # ytsearch: pseudo-URLs have no host
    http.limiter.wait(host, interval_for(host, http.delay))


def extract(
    url: str,
    *,
    limit: int | None = None,
    flat: bool = True,
    extra: dict | None = None,
    http: HttpClient | None = None,
) -> dict:
    try:
        import yt_dlp
    except ImportError as exc:
        raise missing("video", "yt-dlp") from exc
    pace(http, url)
    opts = {**base_options(limit, flat), **(extra or {})}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return ydl.sanitize_info(info) or {}
    except yt_dlp.utils.DownloadError as exc:
        raise _translate(exc) from exc


def upload_date_iso(value: str | None) -> str | None:
    if not value or len(value) != 8 or not value.isdigit():
        return None
    return utc_iso(datetime.strptime(value, "%Y%m%d").replace(tzinfo=UTC))


def post_from_entry(entry: dict, platform: str, default_type: str = "video") -> Post:
    url = entry.get("webpage_url") or entry.get("url") or ""
    if url and not url.startswith("http") and platform == "youtube":
        url = f"https://www.youtube.com/watch?v={entry.get('id')}"
    kind = "short" if "/shorts/" in url else default_type
    caption = entry.get("description") or ""
    title = entry.get("title")
    ts = entry.get("timestamp") or entry.get("release_timestamp")
    return Post(
        platform=platform,
        id=str(entry.get("id")),
        url=url,
        type=kind,
        author=entry.get("uploader_id") or entry.get("uploader") or entry.get("channel"),
        timestamp=utc_iso(ts) if ts else upload_date_iso(entry.get("upload_date")),
        caption=caption,
        title=title,
        likes=entry.get("like_count"),
        comments=entry.get("comment_count"),
        views=entry.get("view_count"),
        shares=entry.get("repost_count"),
        saves=entry.get("save_count"),
        duration_s=entry.get("duration"),
        hashtags=T.hashtags(f"{title or ''} {caption}") or [t.lower() for t in entry.get("tags") or []][:15],
        mentions=T.mentions(caption),
    )
