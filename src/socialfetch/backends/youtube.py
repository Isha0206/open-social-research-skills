"""YouTube via yt-dlp: channel info and video list, single-video details, comments, search."""

from __future__ import annotations

import re

from socialfetch import text as T
from socialfetch.backends import _ytdlp
from socialfetch.models import Bundle, Comment, Post, Profile, utc_iso
from socialfetch.net import HttpClient

PLATFORM = "youtube"
CHANNEL_ID_RE = re.compile(r"^UC[\w-]{22}$")


def channel_url(handle: str) -> str:
    handle = T.normalize_handle(handle)
    if CHANNEL_ID_RE.match(handle):
        return f"https://www.youtube.com/channel/{handle}"
    return f"https://www.youtube.com/@{handle.lstrip('@')}"


def parse_channel(info: dict, handle: str, tab: str) -> Bundle:
    uploader_id = info.get("uploader_id") or ""
    shown = uploader_id.lstrip("@") if uploader_id.startswith("@") else T.normalize_handle(handle)
    profile = Profile(
        platform=PLATFORM,
        handle=shown,
        url=info.get("channel_url") or info.get("uploader_url") or channel_url(handle),
        name=info.get("channel") or info.get("uploader") or None,
        bio=info.get("description") or "",
        followers=info.get("channel_follower_count"),
        verified=info.get("channel_is_verified"),
        extra={
            k: v for k, v in {"channel_id": info.get("channel_id"), "tags": info.get("tags")}.items() if v
        },
    )
    kind = "short" if tab == "shorts" else "video"
    posts = [_ytdlp.post_from_entry(e, PLATFORM, kind) for e in info.get("entries") or [] if e]
    for p in posts:
        p.author = p.author or shown
    notes = [
        "Channel listings carry views but not likes/comments; use `youtube video URL` for a post's details."
    ]
    return Bundle(profile, posts, source=f"yt-dlp:{tab}", notes=notes)


def fetch_channel(
    handle: str, *, limit: int = 30, shorts: bool = False, http: HttpClient | None = None
) -> Bundle:
    tab = "shorts" if shorts else "videos"
    info = _ytdlp.extract(f"{channel_url(handle)}/{tab}", limit=limit, flat=True, http=http)
    bundle = parse_channel(info, handle, tab)
    bundle.posts = bundle.posts[:limit]
    return bundle


def fetch_video(url: str, *, http: HttpClient | None = None) -> Post:
    return _ytdlp.post_from_entry(_ytdlp.extract(url, flat=False, http=http), PLATFORM)


def parse_comments(info: dict, url: str) -> list[Comment]:
    out = []
    for c in info.get("comments") or []:
        parent = c.get("parent")
        out.append(
            Comment(
                platform=PLATFORM,
                post_url=url,
                id=str(c.get("id")),
                text=c.get("text") or "",
                author=c.get("author"),
                likes=c.get("like_count"),
                timestamp=utc_iso(c["timestamp"]) if c.get("timestamp") else None,
                parent_id=None if parent in (None, "root") else str(parent),
            )
        )
    return out


def fetch_comments(url: str, *, limit: int = 200, http: HttpClient | None = None) -> list[Comment]:
    extra = {
        "getcomments": True,
        "extractor_args": {"youtube": {"max_comments": [str(limit)], "comment_sort": ["top"]}},
    }
    return parse_comments(_ytdlp.extract(url, flat=False, extra=extra, http=http), url)[:limit]


def search(query: str, *, limit: int = 20, http: HttpClient | None = None) -> list[Post]:
    info = _ytdlp.extract(f"ytsearch{limit}:{query}", flat=True, http=http)
    return [_ytdlp.post_from_entry(e, PLATFORM) for e in info.get("entries") or [] if e]
