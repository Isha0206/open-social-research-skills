"""Flat rows for CSV export and JSONL helpers for resumable batches."""

from __future__ import annotations

import csv
import json
from pathlib import Path

CSV_COLUMNS = [
    "platform",
    "handle",
    "profile_url",
    "name",
    "followers",
    "following",
    "posts_count",
    "category",
    "account_type",
    "verified",
    "private",
    "bio",
    "link",
    "engagement_rate_median",
    "median_likes",
    "median_comments",
    "median_video_views",
    "video_view_rate_median",
    "posts_per_week",
    "days_since_last_post",
    "ad_share",
    "discount_share",
    "discount_codes",
    "ad_engagement_ratio",
    "languages",
    "geo_best",
    "geo_confidence",
    "geo_evidence",
    "niche_share",
    "niche_keywords",
    "recent_partners",
    "fit_score",
    "fit_tier",
    "fit_summary",
    "flags",
    "posts_analyzed",
    "source",
    "fetched_at",
    "error",
]
_FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _cell(value):
    """Plain strings for spreadsheets. Text starting like a formula is prefixed so Excel cannot execute it."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        return value
    text = str(value).replace("\r", " ").replace("\n", " ").strip()
    return "'" + text if text.startswith(_FORMULA_START) else text


def to_row(result: dict) -> dict:
    """Flatten one `analyze` result (or an error record) into CSV columns."""
    if "error" in result and "profile" not in result:
        return {"platform": result.get("platform"), "handle": result.get("handle"), "error": result["error"]}
    prof = result.get("profile") or {}
    metrics, signals = result.get("metrics") or {}, result.get("signals") or {}
    geo, niche, fit = signals.get("geo") or {}, signals.get("niche") or {}, result.get("fit") or {}
    meta = result.get("meta") or {}
    best = geo.get("best")
    return {
        "platform": prof.get("platform"),
        "handle": prof.get("handle"),
        "profile_url": prof.get("url"),
        "name": prof.get("name"),
        "followers": prof.get("followers"),
        "following": prof.get("following"),
        "posts_count": prof.get("posts_count"),
        "category": prof.get("category"),
        "account_type": (prof.get("extra") or {}).get("account_type"),
        "verified": prof.get("verified"),
        "private": prof.get("private"),
        "bio": (prof.get("bio") or "")[:200],
        "link": (prof.get("external_links") or [None])[0],
        "engagement_rate_median": metrics.get("engagement_rate_median"),
        "median_likes": metrics.get("median_likes"),
        "median_comments": metrics.get("median_comments"),
        "median_video_views": metrics.get("median_video_views"),
        "video_view_rate_median": metrics.get("video_view_rate_median"),
        "posts_per_week": metrics.get("posts_per_week"),
        "days_since_last_post": metrics.get("days_since_last_post"),
        "ad_share": signals.get("ad_share"),
        "discount_share": signals.get("discount_share"),
        "ad_engagement_ratio": signals.get("ad_engagement_ratio"),
        "discount_codes": " ".join(signals.get("discount_codes") or []),
        "languages": " ".join(f"{k}:{v}" for k, v in (signals.get("languages") or {}).items()),
        "geo_best": best,
        "geo_confidence": geo.get("confidence"),
        "geo_evidence": "; ".join((geo.get("evidence") or {}).get(best, [])[:3]) if best else "",
        "niche_share": niche.get("share"),
        "niche_keywords": " ".join(k for k, _ in niche.get("top_keywords") or []),
        "recent_partners": " ".join(h for h, _ in signals.get("recent_partners") or []),
        "fit_score": fit.get("score"),
        "fit_tier": fit.get("tier"),
        "fit_summary": fit.get("summary"),
        "flags": "; ".join(fit.get("flags") or []),
        "posts_analyzed": metrics.get("posts_analyzed"),
        "source": meta.get("source"),
        "fetched_at": meta.get("fetched_at"),
        "error": None,
    }


def write_csv(path: Path, results: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as fh:  # BOM so Excel reads umlauts correctly
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for result in results:
            row = to_row(result)
            writer.writerow({c: _cell(row.get(c)) for c in CSV_COLUMNS})


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    # Split on "\n" only: str.splitlines() also breaks on U+2028/U+2029, which Instagram captions
    # contain and json.dumps(ensure_ascii=False) writes raw, so whole records were silently dropped.
    for line in path.read_text(encoding="utf-8").split("\n"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                continue
    return out


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        text = json.dumps(record, ensure_ascii=False).replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
        fh.write(text + "\n")
