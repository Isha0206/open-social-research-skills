"""Metrics, outliers, signals and network discovery computed from normalized posts.

Medians, not means: one viral post should not define an account's baseline.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from datetime import UTC, datetime
from statistics import median

from socialfetch import text as T
from socialfetch.geo import geo_hints
from socialfetch.models import Bundle, Post, Profile, parse_iso


def _label(lift: float) -> str:
    if lift >= 5:
        return "huge"
    if lift >= 2:
        return "strong"
    return "mild" if lift >= 1.5 else "above baseline"


def _median(values: Iterable[float | int | None]) -> float | None:
    vals = [v for v in values if v is not None]
    return median(vals) if vals else None


def _ratio(num: float | None, den: float | None, digits: int = 4) -> float | None:
    return round(num / den, digits) if num is not None and den else None


def _confidence(n: int) -> str:
    return "low" if n < 10 else ("medium" if n < 25 else "high")


def compute_metrics(profile: Profile | None, posts: list[Post], now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    followers = profile.followers if profile else None
    likes = [p.likes for p in posts if p.likes is not None]
    comments = [p.comments for p in posts if p.comments is not None]
    engagement = [p.engagement for p in posts if p.engagement is not None]
    video_views = [p.views for p in posts if p.is_video and p.views is not None]
    med_eng = _median(engagement)
    med_views = _median(video_views)
    dated = sorted((d for d in (parse_iso(p.timestamp) for p in posts) if d), reverse=True)
    # The median gap between posts is robust to old pinned posts at the top of a grid.
    gaps = [(a - b).total_seconds() / 86400 for a, b in zip(dated, dated[1:], strict=False)]
    med_gap = _median(gaps)
    # Same posts on both sides of the ratio: posts with hidden likes are left out entirely.
    pairs = [(p.likes, p.comments) for p in posts if p.likes is not None and p.comments is not None]
    pair_likes = sum(lk for lk, _ in pairs)
    return {
        "posts_analyzed": len(posts),
        "median_likes": _median(likes),
        "median_comments": _median(comments),
        "median_engagement": med_eng,
        "median_video_views": med_views,
        "engagement_rate_median": _ratio(med_eng, followers),
        "comments_per_100_likes": round(100 * sum(c for _, c in pairs) / pair_likes, 2)
        if pair_likes
        else None,
        "video_view_rate_median": _ratio(med_views, followers),
        "posts_per_week": round(7 / med_gap, 2) if med_gap else None,
        "days_since_last_post": round((now - dated[0]).total_seconds() / 86400, 1) if dated else None,
        "window_days": round((dated[0] - dated[-1]).total_seconds() / 86400, 1) if len(dated) > 1 else None,
        "format_mix": dict(Counter(p.type for p in posts)),
        "hidden_like_counts": sum(1 for p in posts if p.likes is None),
        "confidence": _confidence(len(posts)),
    }


def _primary_metric(post: Post) -> tuple[str, int | None]:
    if post.is_video and post.views is not None:
        return "views", post.views
    return "engagement", post.engagement


def find_outliers(posts: list[Post], min_lift: float = 1.5) -> dict:
    """Lift = post metric / median of the same metric. Videos are judged on views, the rest on likes+comments."""
    groups: dict[str, list[tuple[Post, int]]] = {}
    for p in posts:
        metric, value = _primary_metric(p)
        if value is not None:
            groups.setdefault(metric, []).append((p, value))
    baselines, outliers = {}, []
    for metric, items in groups.items():
        base = median(v for _, v in items)
        baselines[metric] = {"median": base, "n": len(items)}
        if not base:
            continue
        for p, v in items:
            lift = v / base
            if lift < min_lift:
                continue
            outliers.append(
                {
                    "url": p.url,
                    "type": p.type,
                    "timestamp": p.timestamp,
                    "metric": metric,
                    "value": v,
                    "baseline": base,
                    "lift": round(lift, 2),
                    "label": _label(lift),
                    "caption_start": (p.caption or p.title or "")[:140],
                    "pinned": p.pinned,
                }
            )
    outliers.sort(key=lambda o: o["lift"], reverse=True)
    return {"baselines": baselines, "outliers": outliers, "confidence": _confidence(len(posts))}


def _handles(post: Post) -> tuple[set[str], set[str], set[str]]:
    return set(post.mentions or T.mentions(post.caption)), set(post.tagged), set(post.coauthors)


def compute_signals(
    profile: Profile | None,
    posts: list[Post],
    *,
    keywords: Iterable[str] = (),
    countries: Iterable[str] = ("CH", "DE", "AT"),
) -> dict:
    n = len(posts)
    own = profile.handle.lower() if profile else None
    ad_posts: list[tuple[Post, str]] = []
    for p in posts:
        marker = "platform paid-partnership label" if p.paid_partnership else T.ad_disclosure(p.caption)
        if marker:
            ad_posts.append((p, marker))
    discount_posts = [p for p in posts if T.mentions_discount(p.caption)]
    codes = list(dict.fromkeys(c for p in posts for c in T.discount_codes(p.caption)))

    langs = Counter(T.detect_language(p.caption or p.title)[0] for p in posts if (p.caption or p.title))
    langs.pop("und", None)
    total = sum(langs.values())

    tags = Counter(h for p in posts for h in (p.hashtags or T.hashtags(p.caption)))
    ments = Counter(m for p in posts for m in _handles(p)[0])
    partners: Counter[str] = Counter()
    for p, _ in ad_posts:
        partners.update(set.union(*_handles(p)) | set(p.sponsors))
    for c in (ments, partners):
        c.pop(own, None)

    # Do followers engage with recommendations? Median engagement of ad posts vs the creator's other posts.
    ad_ids = {id(p) for p, _ in ad_posts}  # identity, not URL: hand-written posts may have no URL
    ad_eng = [p.engagement for p in posts if id(p) in ad_ids and p.engagement is not None]
    other_eng = [p.engagement for p in posts if id(p) not in ad_ids and p.engagement is not None]
    other_median = _median(other_eng)
    ad_ratio = (
        round(median(ad_eng) / other_median, 2) if ad_eng and len(other_eng) >= 3 and other_median else None
    )

    out = {
        "ad_share": round(len(ad_posts) / n, 2) if n else None,
        "ad_posts": [{"url": p.url, "marker": m} for p, m in ad_posts],
        "ad_engagement_ratio": ad_ratio,
        "ad_posts_with_engagement": len(ad_eng),
        "discount_share": round(len(discount_posts) / n, 2) if n else None,
        "discount_codes": codes,
        "languages": {k: round(v / total, 2) for k, v in langs.most_common()} if total else {},
        "bio_language": T.detect_language(profile.bio)[0] if profile else "und",
        "top_hashtags": tags.most_common(10),
        "top_mentions": ments.most_common(10),
        "recent_partners": partners.most_common(10),
        "geo": geo_hints(
            bio=profile.bio if profile else "",
            captions=[p.caption for p in posts],
            locations=[p.location for p in posts],
            links=profile.external_links if profile else [],
            countries=tuple(countries),
        ),
    }
    keywords = [k for k in keywords if k]
    if keywords:
        hits = [
            m
            for m in (
                T.contains_any(f"{p.caption} {p.title or ''} {' '.join(p.hashtags)}", keywords) for p in posts
            )
            if m
        ]
        out["niche"] = {
            "posts_with_keyword": len(hits),
            "share": round(len(hits) / n, 2) if n else None,
            "bio_keywords": T.contains_any(f"{profile.bio} {profile.category or ''}", keywords)
            if profile
            else [],
            "top_keywords": Counter(k for m in hits for k in m).most_common(8),
        }
    return out


def network(profile: Profile | None, posts: list[Post], limit: int = 30) -> list[dict]:
    """Accounts this creator mentions, tags or co-authors with: a free way to discover similar creators and brands."""
    own = profile.handle.lower() if profile else None
    ad_ids = {id(p) for p in posts if p.paid_partnership or T.ad_disclosure(p.caption)}
    rows: dict[str, dict] = {}
    for p in posts:
        mentioned, tagged, coauthors = _handles(p)
        sponsors = set(p.sponsors)
        for handle in mentioned | tagged | coauthors | sponsors:
            if handle == own:
                continue
            row = rows.setdefault(
                handle,
                {
                    "handle": handle,
                    "score": 0,
                    "mentions": 0,
                    "tags": 0,
                    "collabs": 0,
                    "sponsor_labels": 0,
                    "in_ad_posts": 0,
                    "example_post": p.url,
                },
            )
            row["mentions"] += handle in mentioned
            row["tags"] += handle in tagged
            row["collabs"] += handle in coauthors
            row["sponsor_labels"] += handle in sponsors
            row["in_ad_posts"] += id(p) in ad_ids
            row["score"] += (
                (handle in mentioned) + (handle in tagged) + 2 * (handle in coauthors) + (handle in sponsors)
            )
    ranked = sorted(rows.values(), key=lambda r: (r["score"], r["collabs"]), reverse=True)
    return ranked[:limit]


def analyze(
    bundle: Bundle, *, keywords: Iterable[str] = (), countries: Iterable[str] = ("CH", "DE", "AT")
) -> dict:
    return {
        "metrics": compute_metrics(bundle.profile, bundle.posts),
        "signals": compute_signals(bundle.profile, bundle.posts, keywords=keywords, countries=countries),
        "outliers": find_outliers(bundle.posts),
    }
