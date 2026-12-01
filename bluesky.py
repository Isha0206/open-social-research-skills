"""Bluesky via its official, open AppView API. No key, no scraping."""

from __future__ import annotations

from socialfetch import text as T
from socialfetch.errors import BROWSER_FALLBACK_HINT, Blocked, NotFound
from socialfetch.models import Bundle, Post, Profile, parse_iso, utc_iso
from socialfetch.net import HttpClient

PLATFORM = "bluesky"
API = "https://public.api.bsky.app/xrpc"


def _check(resp, handle: str) -> dict:
    if resp.status == 400 and "not found" in resp.text.lower():
        raise NotFound(f"Bluesky profile {handle} not found.")
    if resp.status != 200:
        raise Blocked(f"Bluesky API answered HTTP {resp.status}.", hint=BROWSER_FALLBACK_HINT)
    return resp.json()


def _kind(post: dict) -> str:
    embed = (post.get("embed") or {}).get("$type", "")
    if "video" in embed:
        return "video"
    if "images" in embed:
        return "image"
    return "text"


def parse_feed(feed: dict) -> list[Post]:
    posts = []
    for item in feed.get("feed") or []:
        if item.get("reason"):  # a repost of someone else's post
            continue
        post = item.get("post") or {}
        record = post.get("record") or {}
        author = (post.get("author") or {}).get("handle", "")
        text = record.get("text") or ""
        rkey = (post.get("uri") or "").rsplit("/", 1)[-1]
        posts.append(
            Post(
                platform=PLATFORM,
                id=post.get("uri", rkey),
                url=f"https://bsky.app/profile/{author}/post/{rkey}",
                type=_kind(post),
                author=author,
                timestamp=utc_iso(parse_iso(record.get("createdAt"))),
                caption=text,
                likes=post.get("likeCount"),
                comments=post.get("replyCount"),
                shares=(post.get("repostCount") or 0) + (post.get("quoteCount") or 0),
                hashtags=T.hashtags(text),
                mentions=T.mentions(text),
            )
        )
    return posts


def fetch_profile(handle: str, *, http: HttpClient, posts: int = 30) -> Bundle:
    handle = T.normalize_handle(handle).lower()
    data = _check(http.get(f"{API}/app.bsky.actor.getProfile", params={"actor": handle}), handle)
    profile = Profile(
        platform=PLATFORM,
        handle=data.get("handle", handle),
        url=f"https://bsky.app/profile/{data.get('handle', handle)}",
        name=data.get("displayName") or None,
        bio=data.get("description") or "",
        followers=data.get("followersCount"),
        following=data.get("followsCount"),
        posts_count=data.get("postsCount"),
    )
    feed = _check(
        http.get(
            f"{API}/app.bsky.feed.getAuthorFeed",
            params={"actor": handle, "limit": min(max(posts, 1), 100), "filter": "posts_no_replies"},
        ),
        handle,
    )
    return Bundle(profile, parse_feed(feed)[:posts], source="bluesky:public-api")
