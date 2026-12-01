"""TikTok.

Profile numbers come from the public profile page, which embeds them as JSON
(`__UNIVERSAL_DATA_FOR_REHYDRATION__`). TikTok blocks plain Python clients, so the request uses a
browser-like TLS fingerprint via curl_cffi when installed (`pip install 'socialfetch[video]'`).
Recent videos come from the same page when present, otherwise from yt-dlp's TikTok user extractor.
TikTok comments have no free route: use the browser fallback.
"""

from __future__ import annotations

import json
import re

from socialfetch import text as T
from socialfetch.backends import _ytdlp
from socialfetch.errors import BROWSER_FALLBACK_HINT, Blocked, NotFound, SocialFetchError
from socialfetch.models import Bundle, Post, Profile, utc_iso
from socialfetch.net import HttpClient

PLATFORM = "tiktok"
DATA_RE = re.compile(r'<script[^>]+id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>', re.S)
PRIVATE_STATUS = 10222
NOT_FOUND_STATUS = {10202, 10221}


def profile_url(handle: str) -> str:
    return f"https://www.tiktok.com/@{handle}"


def _num(stats: dict, *keys: str) -> int | None:
    for key in keys:
        value = stats.get(key)
        if value is None or value == "":
            continue
        try:
            return int(value)
        except (TypeError, ValueError):
            continue
    return None


def parse_item(item: dict, handle: str) -> Post:
    vid = str(item.get("id"))
    author = item.get("author")
    author = (author or {}).get("uniqueId") if isinstance(author, dict) else (author or handle)
    stats = {**(item.get("stats") or {}), **(item.get("statsV2") or {})}
    desc = item.get("desc") or ""
    created = item.get("createTime")
    return Post(
        platform=PLATFORM,
        id=vid,
        url=f"https://www.tiktok.com/@{author}/video/{vid}",
        type="video",
        author=author,
        timestamp=utc_iso(int(created)) if created else None,
        caption=desc,
        views=_num(stats, "playCount"),
        likes=_num(stats, "diggCount"),
        comments=_num(stats, "commentCount"),
        shares=_num(stats, "shareCount"),
        saves=_num(stats, "collectCount"),
        duration_s=(item.get("video") or {}).get("duration"),
        hashtags=T.hashtags(desc),
        mentions=T.mentions(desc),
    )


def parse_profile_page(html: str, handle: str) -> Bundle:
    m = DATA_RE.search(html or "")
    if not m:
        raise Blocked(
            "TikTok returned a page without profile data (bot check or changed page layout).",
            hint="pip install 'socialfetch[video]' for browser-like TLS. " + BROWSER_FALLBACK_HINT,
        )
    try:
        data = json.loads(m.group(1))
    except ValueError as exc:
        raise Blocked("Could not parse TikTok's embedded profile data.", hint=BROWSER_FALLBACK_HINT) from exc
    detail = (data.get("__DEFAULT_SCOPE__") or {}).get("webapp.user-detail") or {}
    info = detail.get("userInfo") or {}
    user = info.get("user") or {}
    status = detail.get("statusCode")
    if not user.get("uniqueId"):
        if status in NOT_FOUND_STATUS:
            raise NotFound(f"TikTok profile @{handle} not found.")
        raise Blocked(f"TikTok returned no profile data (statusCode {status}).", hint=BROWSER_FALLBACK_HINT)
    stats = {**(info.get("stats") or {}), **(info.get("statsV2") or {})}
    uid = user["uniqueId"].lower()
    bio_link = (user.get("bioLink") or {}).get("link")
    extra = {
        "total_likes": _num(stats, "heartCount", "heart"),
        "language": user.get("language"),
        "region": user.get("region"),
    }
    profile = Profile(
        platform=PLATFORM,
        handle=uid,
        url=profile_url(uid),
        name=user.get("nickname") or None,
        bio=user.get("signature") or "",
        followers=_num(stats, "followerCount"),
        following=_num(stats, "followingCount"),
        posts_count=_num(stats, "videoCount"),
        verified=user.get("verified"),
        private=bool(user.get("privateAccount")) or status == PRIVATE_STATUS,
        category=(user.get("commerceUserInfo") or {}).get("category") or None,
        external_links=[bio_link] if bio_link else [],
        extra={k: v for k, v in extra.items() if v not in (None, "")},
    )
    posts = [parse_item(it, uid) for it in info.get("itemList") or [] if it.get("id")]
    return Bundle(profile, posts, source="tiktok:profile-page")


def fetch_videos(handle: str, *, limit: int = 30, http: HttpClient | None = None) -> list[Post]:
    info = _ytdlp.extract(
        profile_url(handle), limit=limit, flat=True, http=http, extra={"sleep_interval_requests": 1}
    )
    return [_ytdlp.post_from_entry(e, PLATFORM, "video") for e in info.get("entries") or [] if e][:limit]


def fetch_profile(handle: str, *, http: HttpClient, posts: int = 30) -> Bundle:
    handle = T.normalize_handle(handle).lower()
    resp = http.get(
        profile_url(handle),
        impersonate=True,
        headers={"Accept": "text/html,application/xhtml+xml", "Referer": "https://www.tiktok.com/"},
    )
    if resp.status == 404:
        raise NotFound(f"TikTok profile @{handle} not found.")
    if resp.status in (403, 429):
        raise Blocked(f"TikTok refused the request (HTTP {resp.status}).", hint=BROWSER_FALLBACK_HINT)
    bundle = parse_profile_page(resp.text, handle)
    if bundle.profile and bundle.profile.private:
        bundle.notes.append("Private account: videos are not public.")
        return bundle
    if len(bundle.posts) < posts:
        try:
            bundle.posts = fetch_videos(handle, limit=posts, http=http)
            bundle.source += " + yt-dlp"
        except SocialFetchError as exc:
            bundle.notes.append(f"Recent videos unavailable via yt-dlp ({exc.__class__.__name__}): {exc}")
    bundle.posts = bundle.posts[:posts]
    return bundle
