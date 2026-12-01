"""Transparent creator-fit scoring from a TOML criteria file.

Every sub-score comes with a reason a person can check. Criteria without data are left out of the
weighted average (not scored as zero) and reported, so a thin profile cannot hide behind a number.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from socialfetch.errors import ConfigError
from socialfetch.models import Bundle, Profile
from socialfetch.text import contains_any

GEO_CONFIDENCE_SCORE = {"high": 1.0, "medium": 0.8, "low": 0.5}


def fmt_count(n: float | int | None) -> str:
    if n is None:
        return "?"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 10_000:
        return f"{n / 1000:.0f}k"
    if n >= 1000:
        return f"{n / 1000:.1f}k"
    return str(int(n))


@dataclass
class Criteria:
    name: str = "default"
    tiers: dict = field(default_factory=lambda: {"A": 70, "B": 50, "fallback": "C"})
    criteria: dict = field(default_factory=dict)
    exclude_keywords: list[str] = field(default_factory=list)

    @property
    def keywords(self) -> list[str]:
        return list(self.criteria.get("niche", {}).get("keywords", []))


Scorer = Callable[[dict, Profile | None, dict, dict], tuple[float | None, str]]


def _followers(cfg, profile, metrics, signals):
    f = profile.followers if profile else None
    if f is None:
        return None, "follower count unknown"
    lo, hi = cfg.get("min", 0), cfg.get("max")
    if lo and f < lo:
        return f / lo, f"{fmt_count(f)} followers, below min {fmt_count(lo)}"
    if hi and f > hi:
        return hi / f, f"{fmt_count(f)} followers, above max {fmt_count(hi)}"
    return 1.0, f"{fmt_count(f)} followers, in range"


def _engagement(cfg, profile, metrics, signals):
    er, target = metrics.get("engagement_rate_median"), cfg.get("target", 0.03)
    if er is None:
        return None, "engagement rate unknown (hidden likes, no posts or no follower count)"
    return min(1.0, er / target), f"median engagement {er:.1%} (target {target:.1%})"


def _video_views(cfg, profile, metrics, signals):
    vr, target = metrics.get("video_view_rate_median"), cfg.get("target", 0.3)
    if vr is None:
        return None, "no video view counts"
    return min(1.0, vr / target), f"median video views = {vr:.0%} of followers (target {target:.0%})"


def _niche(cfg, profile, metrics, signals):
    niche = signals.get("niche")
    if not niche:
        return None, "no niche keywords configured"
    share, target = niche["share"] or 0.0, cfg.get("target_share", 0.3)
    bio = bool(niche["bio_keywords"])
    value = min(1.0, (share / target if target else float(share > 0)) + (0.25 if bio else 0.0))
    top = ", ".join(k for k, _ in niche["top_keywords"][:3])
    reason = f"{niche['posts_with_keyword']}/{metrics['posts_analyzed']} recent posts on-niche"
    reason += f" ({top})" if top else ""
    reason += "; bio matches" if bio else ""
    return value, reason


def _language(cfg, profile, metrics, signals):
    accept, target = cfg.get("accept", ["de"]), cfg.get("target_share", 0.6)
    langs = signals.get("languages") or {}
    if not langs:
        return None, "caption language unknown"
    share = sum(v for k, v in langs.items() if k in accept)
    return min(1.0, share / target), f"{share:.0%} of captions in {'/'.join(accept)}"


def _geo(cfg, profile, metrics, signals):
    accept = cfg.get("accept", ["CH", "DE", "AT"])
    geo = signals.get("geo") or {}
    best, conf = geo.get("best"), geo.get("confidence")
    if not best:
        return None, "country unknown, check manually"
    evidence = "; ".join((geo.get("evidence") or {}).get(best, [])[:2])
    if best in accept:
        return GEO_CONFIDENCE_SCORE.get(conf, 0.5), f"looks {best}-based ({conf}: {evidence})"
    return 0.0, f"looks {best}-based, outside target ({conf}: {evidence})"


def _ad_load(cfg, profile, metrics, signals):
    share, cap = signals.get("ad_share"), cfg.get("max_share", 0.4)
    if share is None:
        return None, "no posts"
    if share <= cap:
        return 1.0, f"{share:.0%} of recent posts are ads (max {cap:.0%})"
    return (
        max(0.0, 1 - (share - cap) / cap) if cap else 0.0
    ), f"{share:.0%} of recent posts are ads, above {cap:.0%}"


def _credential(cfg, profile, metrics, signals):
    """A professional qualification named in the display name, bio or category (e.g. 'Physiotherapeutin')."""
    if profile is None:
        return None, "no profile"
    hits = contains_any(
        f"{profile.name or ''} {profile.bio} {profile.category or ''}", cfg.get("keywords", [])
    )
    if hits:
        return 1.0, f"credential in name/bio: {', '.join(hits[:3])}"
    return float(cfg.get("score_without", 0.0)), "no professional credential in name or bio"


def _codes(cfg, profile, metrics, signals):
    """Does the creator sell with codes? Captions only: codes in Stories and highlights are not visible."""
    share = signals.get("discount_share")
    if share is None:
        return None, "no posts"
    if share == 0:
        return float(cfg.get("floor", 0.0)), "no discount codes in recent captions (Stories not checked)"
    target = cfg.get("target_share", 0.1)
    codes = signals.get("discount_codes") or []
    value = min(1.0, share / target) if target else 1.0
    return value, f"discount codes in {share:.0%} of recent captions" + (
        f" ({', '.join(codes[:3])})" if codes else ""
    )


def _ad_response(cfg, profile, metrics, signals):
    """Engagement on the creator's ad posts relative to their other posts."""
    ratio = signals.get("ad_engagement_ratio")
    if ratio is None:
        return None, "no ad posts with visible engagement in the sample"
    target = cfg.get("target", 0.7)
    return min(1.0, ratio / target), f"ad posts get {ratio:.0%} of usual engagement (target {target:.0%})"


def _activity(cfg, profile, metrics, signals):
    days, cap = metrics.get("days_since_last_post"), cfg.get("max_days_since_post", 21)
    if days is None:
        return None, "last post date unknown"
    if days <= cap:
        return 1.0, f"last post {days:.0f} days ago"
    return max(0.0, 1 - (days - cap) / (2 * cap)), f"inactive: last post {days:.0f} days ago"


SCORERS: dict[str, Scorer] = {
    "followers": _followers,
    "engagement_rate": _engagement,
    "video_view_rate": _video_views,
    "niche": _niche,
    "language": _language,
    "geo": _geo,
    "ad_load": _ad_load,
    "activity": _activity,
    "credential": _credential,
    "codes": _codes,
    "ad_response": _ad_response,
}


def load_criteria(path: str | Path) -> Criteria:
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"Criteria file not found: {path}") from exc
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"Invalid TOML in {path}: {exc}") from exc
    crit = data.get("criteria", {})
    unknown = set(crit) - set(SCORERS)
    if unknown:
        raise ConfigError(f"Unknown criteria in {path}: {sorted(unknown)}", hint=f"Known: {sorted(SCORERS)}")
    tiers = {"A": 70, "B": 50, "fallback": "C", **data.get("tiers", {})}
    return Criteria(
        name=data.get("meta", {}).get("name", path.stem),
        tiers=tiers,
        criteria=crit,
        exclude_keywords=list(data.get("flags", {}).get("exclude_keywords", [])),
    )


def _tier(value: float, tiers: dict) -> str:
    thresholds = sorted(
        ((k, v) for k, v in tiers.items() if k != "fallback"), key=lambda kv: kv[1], reverse=True
    )
    return next((k for k, v in thresholds if value >= v), str(tiers.get("fallback", "C")))


def score(criteria: Criteria, bundle: Bundle, analysis: dict) -> dict:
    metrics, signals, profile = analysis["metrics"], analysis["signals"], bundle.profile
    parts, weighted, used, configured = [], 0.0, 0.0, 0.0
    for name, cfg in criteria.criteria.items():
        weight = float(cfg.get("weight", 1.0))
        value, reason = SCORERS[name](cfg, profile, metrics, signals)
        parts.append(
            {
                "criterion": name,
                "weight": weight,
                "score": None if value is None else round(value, 2),
                "reason": reason,
            }
        )
        configured += weight
        if value is not None:
            weighted += weight * value
            used += weight
    total = round(100 * weighted / used) if used else None

    flags = []
    if profile and profile.private:
        flags.append("private account")
    corpus = " ".join([profile.bio if profile else "", *(p.caption for p in bundle.posts)])
    flags += [f"brand-safety keyword: {k}" for k in contains_any(corpus, criteria.exclude_keywords)]
    coverage = round(used / configured, 2) if configured else None
    if coverage is not None and coverage < 0.6:
        flags.append("score rests on partial data")

    ranked = sorted((p for p in parts if p["score"] is not None), key=lambda p: p["weight"], reverse=True)
    pros = [p["reason"] for p in ranked if p["score"] >= 0.8][:2]
    cons = [p["reason"] for p in ranked if p["score"] < 0.5][:2]
    summary = "; ".join([*(f"+ {r}" for r in pros), *(f"- {r}" for r in cons)])
    return {
        "criteria": criteria.name,
        "score": total,
        "tier": _tier(total, criteria.tiers) if total is not None else None,
        "data_coverage": coverage,
        "summary": summary,
        "flags": flags,
        "parts": parts,
    }
