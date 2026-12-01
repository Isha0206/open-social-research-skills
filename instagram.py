"""Instagram.

Fast path (no login, no extra dependency): one request to the web app's `web_profile_info`
endpoint returns the profile and its 12 latest posts with like, comment and view counts.

Fallback and deep path: instaloader (`pip install 'socialfetch[instagram]'`), a maintained
open-source library that tracks Instagram's changes. Anonymously it reads the public profile page
(slower: one request per post). With a saved session it paginates past 12 posts and reads comments.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable
from itertools import islice
from typing import Any

from socialfetch import text as T
from socialfetch.errors import (
    BROWSER_FALLBACK_HINT,
    Blocked,
    ConfigError,
    LoginRequired,
    NotFound,
    RateLimited,
    SocialFetchError,
    missing,
)
from socialfetch.models import Bundle, Comment, Post, Profile, utc_iso
from socialfetch.net import HttpClient, interval_for

PLATFORM = "instagram"
APP_ID = "936619743392459"  # the public web app's id, sent by instagram.com itself
PROFILE_API = "https://www.instagram.com/api/v1/users/web_profile_info/"
SESSION_ENV = "SOCIALFETCH_IG_SESSION_USER"
ANON_POST_LIMIT = 12

LOGIN_HINT = (
    "Optional login: pip install 'socialfetch[instagram]' 'instaloader[browser_cookie3]', log in to Instagram "
    "in your browser (a secondary account is safer), run `instaloader --load-cookies chrome`, then set "
    f"{SESSION_ENV}=<that username>. Otherwise: {BROWSER_FALLBACK_HINT}"
)
RATE_HINT = f"Slow down (--delay 30), use a saved session, or wait. {BROWSER_FALLBACK_HINT}"

TYPENAMES = {
    "GraphImage": "image",
    "GraphSidecar": "carousel",
    "GraphVideo": "video",
    "XDTGraphImage": "image",
    "XDTGraphSidecar": "carousel",
    "XDTGraphVideo": "video",
}
SHORTCODE_RE = re.compile(r"instagram\.com/(?:[A-Za-z0-9._]+/)?(?:p|reel|reels|tv)/([A-Za-z0-9_-]+)")


def profile_url(handle: str) -> str:
    return f"https://www.instagram.com/{handle}/"


def _count(obj: dict, *keys: str) -> int | None:
    for key in keys:
        edge = obj.get(key)
        if isinstance(edge, dict) and isinstance(edge.get("count"), int):
            return edge["count"]
    return None


def parse_post_node(node: dict, owner: str | None = None) -> Post:
    shortcode = node.get("shortcode") or node.get("code") or ""
    is_video = bool(node.get("is_video"))
    kind = TYPENAMES.get(node.get("__typename", ""), "video" if is_video else "image")
    if is_video and node.get("product_type") == "clips":
        kind = "reel"
    caption = ""
    cap_edges = (node.get("edge_media_to_caption") or {}).get("edges") or []
    if cap_edges:
        caption = (cap_edges[0].get("node") or {}).get("text") or ""
    elif isinstance(node.get("caption"), dict):
        caption = node["caption"].get("text") or ""
    elif isinstance(node.get("caption"), str):
        caption = node["caption"]

    hidden = bool(node.get("like_and_view_counts_disabled"))
    likes = None if hidden else _count(node, "edge_liked_by", "edge_media_preview_like")
    if likes is not None and likes < 0:
        likes = None
    views = None
    if is_video and not hidden:
        views = node.get("video_play_count") or node.get("video_view_count")

    tagged = [
        ((e.get("node") or {}).get("user") or {}).get("username", "").lower()
        for e in (node.get("edge_media_to_tagged_user") or {}).get("edges") or []
    ]
    coauthors = [c.get("username", "").lower() for c in node.get("coauthor_producers") or []]
    sponsor = node.get("edge_media_to_sponsor_user")
    sponsors = [
        ((e.get("node") or {}).get("sponsor") or {}).get("username", "").lower()
        for e in (sponsor or {}).get("edges") or []
    ]
    paid = node.get("is_paid_partnership")
    if paid is None and isinstance(sponsor, dict):
        paid = bool(sponsor.get("edges"))
    pinned = None
    if "pinned_for_users" in node or "timeline_pinned_user_ids" in node:
        pinned = bool(node.get("pinned_for_users") or node.get("timeline_pinned_user_ids"))
    location = node.get("location")
    return Post(
        platform=PLATFORM,
        id=str(node.get("id") or shortcode),
        url=f"https://www.instagram.com/{'reel' if kind == 'reel' else 'p'}/{shortcode}/",
        type=kind,
        author=owner,
        timestamp=utc_iso(node.get("taken_at_timestamp") or node.get("taken_at")),
        caption=caption,
        likes=likes,
        comments=_count(node, "edge_media_to_comment", "edge_media_preview_comment"),
        views=views,
        duration_s=node.get("video_duration"),
        hashtags=T.hashtags(caption),
        mentions=T.mentions(caption),
        tagged=[t for t in tagged if t],
        coauthors=[c for c in coauthors if c and c != owner],
        sponsors=[s for s in sponsors if s],
        location=location.get("name") if isinstance(location, dict) else None,
        paid_partnership=paid,
        pinned=pinned,
    )


def parse_web_profile_info(data: dict) -> Bundle:
    user = ((data or {}).get("data") or {}).get("user")
    if not user:
        raise NotFound("Instagram returned no user for this handle.")
    handle = (user.get("username") or "").lower()
    links: list[str] = []
    for url in [user.get("external_url"), *[(b or {}).get("url") for b in user.get("bio_links") or []]]:
        if url and url not in links:
            links.append(url)
    account_type = (
        "business"
        if user.get("is_business_account")
        else ("creator" if user.get("is_professional_account") else "personal")
    )
    profile = Profile(
        platform=PLATFORM,
        handle=handle,
        url=profile_url(handle),
        name=user.get("full_name") or None,
        bio=user.get("biography") or "",
        followers=_count(user, "edge_followed_by"),
        following=_count(user, "edge_follow"),
        posts_count=_count(user, "edge_owner_to_timeline_media"),
        verified=user.get("is_verified"),
        private=user.get("is_private"),
        business=bool(user.get("is_business_account")) if "is_business_account" in user else None,
        category=user.get("category_name") or user.get("business_category_name"),
        external_links=links,
        extra={"account_type": account_type, "id": user.get("id")},
    )
    edges = (user.get("edge_owner_to_timeline_media") or {}).get("edges") or []
    posts = [parse_post_node(e["node"], owner=handle) for e in edges if e.get("node")]
    notes = []
    if profile.private:
        notes.append("Private account: posts are only visible to followers.")
    return Bundle(profile, posts, source="instagram:web_profile_info", notes=notes)


def _fetch_web_profile_info(handle: str, http: HttpClient) -> Bundle:
    resp = http.get(
        PROFILE_API,
        params={"username": handle},
        headers={
            "x-ig-app-id": APP_ID,
            "Accept": "*/*",
            "Referer": profile_url(handle),
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    if resp.status == 404:
        raise NotFound(f"Instagram profile @{handle} not found.")
    if resp.status in (401, 429):
        raise RateLimited(f"Instagram throttled anonymous access (HTTP {resp.status}).", hint=RATE_HINT)
    if resp.status in (400, 403) or "/accounts/login" in resp.url:
        raise LoginRequired(f"Instagram refused anonymous access (HTTP {resp.status}).", hint=LOGIN_HINT)
    if resp.status != 200:
        raise Blocked(f"Unexpected HTTP {resp.status} from Instagram.", hint=BROWSER_FALLBACK_HINT)
    try:
        data = resp.json()
    except ValueError as exc:
        raise LoginRequired(
            "Instagram answered with a web page instead of data (login wall or bot check).", hint=LOGIN_HINT
        ) from exc
    if data.get("status") == "fail":
        raise RateLimited(f"Instagram: {data.get('message') or 'request refused'}", hint=RATE_HINT)
    return parse_web_profile_info(data)


# --- instaloader path ------------------------------------------------------------------------------


def _loader(session_user: str | None):
    try:
        import instaloader
    except ImportError as exc:
        raise missing("instagram", "instaloader") from exc
    loader = instaloader.Instaloader(
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        compress_json=False,
        quiet=True,
        max_connection_attempts=1,
    )
    if session_user:
        try:
            loader.load_session_from_file(session_user)
        except FileNotFoundError as exc:
            raise ConfigError(f"No saved instaloader session for '{session_user}'.", hint=LOGIN_HINT) from exc
    return loader, instaloader


def _translate(exc: Exception, instaloader: Any) -> SocialFetchError:
    ex = instaloader.exceptions
    msg = str(exc) or exc.__class__.__name__
    if isinstance(exc, ex.ProfileNotExistsException):
        return NotFound(msg)
    if isinstance(exc, (ex.LoginRequiredException, ex.PrivateProfileNotFollowedException)):
        return LoginRequired(msg, hint=LOGIN_HINT)
    if isinstance(exc, ex.TooManyRequestsException) or "wait a few minutes" in msg.lower() or "401" in msg:
        return RateLimited(msg, hint=RATE_HINT)
    if isinstance(exc, ex.ConnectionException):
        return Blocked(msg, hint=BROWSER_FALLBACK_HINT)
    return SocialFetchError(f"instaloader: {msg}")


def _safe(getter: Callable[[], Any]) -> Any:
    """Optional fields can trigger extra requests inside instaloader; never let one fail the whole fetch."""
    try:
        return getter()
    except Exception:
        return None


def _post_from_instaloader(post: Any, owner: str) -> Post:
    node = getattr(post, "_node", {}) or {}
    is_video = bool(_safe(lambda: post.is_video))
    kind = TYPENAMES.get(_safe(lambda: post.typename) or "", "video" if is_video else "image")
    if is_video and node.get("product_type") == "clips":
        kind = "reel"
    caption = _safe(lambda: post.caption) or ""
    location = _safe(lambda: post.location)
    # Read sponsor names from the raw node: instaloader's sponsor_users builds Profile objects and
    # asserts on fields Instagram does not always send.
    sponsors = [
        ((e.get("node") or {}).get("sponsor") or {}).get("username", "").lower()
        for e in (node.get("edge_media_to_sponsor_user") or {}).get("edges") or []
    ]
    sponsors = (
        [s for s in sponsors if s] or _safe(lambda: [u.username.lower() for u in post.sponsor_users]) or []
    )
    coauthors = [(c or {}).get("username", "").lower() for c in node.get("coauthor_producers") or []]
    shortcode = post.shortcode
    return Post(
        platform=PLATFORM,
        id=str(_safe(lambda: post.mediaid) or shortcode),
        url=f"https://www.instagram.com/{'reel' if kind == 'reel' else 'p'}/{shortcode}/",
        type=kind,
        author=owner,
        timestamp=utc_iso(_safe(lambda: post.date_utc)),
        caption=caption,
        likes=_safe(lambda: post.likes),
        comments=_safe(lambda: post.comments),
        views=(_safe(lambda: post.video_play_count) or _safe(lambda: post.video_view_count))
        if is_video
        else None,
        duration_s=_safe(lambda: post.video_duration) if is_video else None,
        hashtags=T.hashtags(caption),
        mentions=T.mentions(caption),
        tagged=[t.lower() for t in (_safe(lambda: post.tagged_users) or [])],
        coauthors=[c for c in coauthors if c and c != owner],
        sponsors=sponsors,
        location=getattr(location, "name", None),
        paid_partnership=_safe(lambda: post.is_sponsored),
    )


def _fetch_with_instaloader(
    handle: str, limit: int, session_user: str | None, http: HttpClient | None = None
) -> Bundle:
    loader, instaloader = _loader(session_user)
    if http is not None:  # instaloader paces itself within a process; this spaces profiles across processes
        http.limiter.wait("www.instagram.com", interval_for("www.instagram.com", http.delay))
    try:
        prof = instaloader.Profile.from_username(loader.context, handle)
        external = _safe(lambda: prof.external_url)
        profile = Profile(
            platform=PLATFORM,
            handle=prof.username.lower(),
            url=profile_url(prof.username.lower()),
            name=_safe(lambda: prof.full_name) or None,
            bio=_safe(lambda: prof.biography) or "",
            followers=_safe(lambda: prof.followers),
            following=_safe(lambda: prof.followees),
            posts_count=_safe(lambda: prof.mediacount),
            verified=_safe(lambda: prof.is_verified),
            private=_safe(lambda: prof.is_private),
            business=_safe(lambda: prof.is_business_account),
            category=_safe(lambda: prof.business_category_name) or None,
            external_links=[external] if external else [],
        )
        posts: list[Post] = []
        if not (profile.private and not session_user):
            posts = [_post_from_instaloader(p, profile.handle) for p in islice(prof.get_posts(), limit)]
    except instaloader.exceptions.InstaloaderException as exc:
        raise _translate(exc, instaloader) from exc
    mode = "logged in" if session_user else "anonymous"
    return Bundle(profile, posts, source=f"instaloader ({mode})")


# --- public API ------------------------------------------------------------------------------------


def fetch_profile(
    handle: str, *, http: HttpClient, posts: int = ANON_POST_LIMIT, session_user: str | None = None
) -> Bundle:
    handle = T.normalize_handle(handle).lower()
    session_user = session_user or os.environ.get(SESSION_ENV) or None
    if session_user:
        return _fetch_with_instaloader(handle, posts, session_user, http)
    try:
        bundle = _fetch_web_profile_info(handle, http)
    except Blocked as first:  # includes RateLimited and LoginRequired
        try:
            import instaloader  # noqa: F401
        except ImportError:
            raise first from None
        # instaloader reads the public profile page, which Instagram serves even when the API refuses.
        try:
            bundle = _fetch_with_instaloader(handle, min(posts, ANON_POST_LIMIT), None, http)
        except SocialFetchError as second:
            if isinstance(second, (Blocked, NotFound)):
                second.message = f"{first.message} Fallback via instaloader also failed: {second.message}"
                raise second from first
            # A generic fallback failure says nothing new: keep the first, classified error (e.g.
            # rate_limited) so callers such as `batch` pause and save instead of crashing.
            first.message = f"{first.message} Fallback via instaloader also failed: {second.message}"
            raise first from second
        bundle.notes.append(f"web_profile_info failed ({first.code}); used instaloader's anonymous route.")
    if posts > ANON_POST_LIMIT and not (bundle.profile and bundle.profile.private):
        bundle.notes.append(
            f"Without login Instagram returns the {ANON_POST_LIMIT} latest posts; set {SESSION_ENV} for more."
        )
    bundle.posts = bundle.posts[:posts]
    return bundle


def shortcode_from_url(url: str) -> str:
    if m := SHORTCODE_RE.search(url):
        return m.group(1)
    if re.fullmatch(r"[A-Za-z0-9_-]{5,}", url):
        return url
    raise ConfigError(f"Not an Instagram post URL: {url}")


def fetch_comments(post_url: str, *, limit: int = 200, session_user: str | None = None) -> list[Comment]:
    session_user = session_user or os.environ.get(SESSION_ENV) or None
    if not session_user:
        raise LoginRequired("Instagram shows comments only to logged-in users.", hint=LOGIN_HINT)
    shortcode = shortcode_from_url(post_url)
    loader, instaloader = _loader(session_user)
    out: list[Comment] = []
    try:
        post = instaloader.Post.from_shortcode(loader.context, shortcode)
        for c in post.get_comments():
            out.append(
                Comment(
                    PLATFORM,
                    post_url,
                    str(c.id),
                    c.text or "",
                    author=_safe(lambda c=c: c.owner.username),
                    likes=_safe(lambda c=c: c.likes_count),
                    timestamp=utc_iso(c.created_at_utc),
                )
            )
            for a in _safe(lambda c=c: list(c.answers)) or []:
                if len(out) >= limit:
                    break
                out.append(
                    Comment(
                        PLATFORM,
                        post_url,
                        str(a.id),
                        a.text or "",
                        author=_safe(lambda a=a: a.owner.username),
                        likes=a.likes_count,
                        timestamp=utc_iso(a.created_at_utc),
                        parent_id=str(c.id),
                    )
                )
            if len(out) >= limit:
                break
    except instaloader.exceptions.InstaloaderException as exc:
        raise _translate(exc, instaloader) from exc
    return out[:limit]
