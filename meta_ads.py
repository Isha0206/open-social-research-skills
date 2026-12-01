"""Meta Ad Library via Meta's official, free Ad Library API.

Coverage: every ad (commercial included) that reached the EU, kept for a year after its last
impression, plus political and issue ads. Ads shown only outside the EU (Switzerland, for example)
are not returned; use the Ad Library website in a browser for those.

Setup: a Meta developer account with identity confirmation, then an access token in META_ACCESS_TOKEN.
"""

from __future__ import annotations

import json
import os
import re

from socialfetch.errors import BROWSER_FALLBACK_HINT, Blocked, ConfigError, RateLimited
from socialfetch.net import HttpClient

TOKEN_ENV = "META_ACCESS_TOKEN"
VERSION_ENV = "META_GRAPH_VERSION"
DEFAULT_VERSION = "v26.0"
FIELDS = (
    "id,page_id,page_name,ad_creation_time,ad_delivery_start_time,ad_delivery_stop_time,ad_creative_bodies,"
    "ad_creative_link_titles,ad_creative_link_descriptions,ad_creative_link_captions,publisher_platforms,"
    "languages,eu_total_reach"
)
SETUP_HINT = (
    "Create a Meta for Developers account, confirm your identity at facebook.com/ID, open "
    "facebook.com/ads/library/api to get access, then export META_ACCESS_TOKEN=<token>. "
    "Without a token, read facebook.com/ads/library in the browser."
)
TOKEN_RE = re.compile(r"access_token=[^&\s\"']+")


def redact(text: str) -> str:
    return TOKEN_RE.sub("access_token=REDACTED", text)


def normalize_ad(ad: dict) -> dict:
    ad_id = str(ad.get("id"))
    return {
        "id": ad_id,
        "url": f"https://www.facebook.com/ads/library/?id={ad_id}",
        "page_name": ad.get("page_name"),
        "page_id": ad.get("page_id"),
        "created": ad.get("ad_creation_time"),
        "started": ad.get("ad_delivery_start_time"),
        "stopped": ad.get("ad_delivery_stop_time"),
        "active": not ad.get("ad_delivery_stop_time"),
        "bodies": ad.get("ad_creative_bodies") or [],
        "titles": ad.get("ad_creative_link_titles") or [],
        "descriptions": ad.get("ad_creative_link_descriptions") or [],
        "captions": ad.get("ad_creative_link_captions") or [],
        "platforms": ad.get("publisher_platforms") or [],
        "languages": ad.get("languages") or [],
        "eu_total_reach": ad.get("eu_total_reach"),
    }


def search_ads(
    *,
    http: HttpClient,
    terms: str | None = None,
    page_ids: list[str] | None = None,
    countries: list[str] | None = None,
    status: str = "ACTIVE",
    limit: int = 50,
) -> list[dict]:
    token = os.environ.get(TOKEN_ENV)
    if not token:
        raise ConfigError(f"{TOKEN_ENV} is not set.", hint=SETUP_HINT)
    if not terms and not page_ids:
        raise ConfigError("Give search terms or at least one page id.")
    version = os.environ.get(VERSION_ENV, DEFAULT_VERSION)
    params = {
        "access_token": token,
        "ad_type": "ALL",
        "ad_reached_countries": json.dumps(countries or ["DE", "AT"]),
        "ad_active_status": status,
        "fields": FIELDS,
        "limit": min(limit, 100),
    }
    if terms:
        params["search_terms"] = terms
    if page_ids:
        params["search_page_ids"] = json.dumps([int(p) for p in page_ids])
    url: str | None = f"https://graph.facebook.com/{version}/ads_archive"
    ads: list[dict] = []
    while url and len(ads) < limit:
        resp = http.get(url, params=params)
        try:
            data = resp.json()
        except ValueError as exc:
            raise Blocked(
                f"Meta API answered HTTP {resp.status} without JSON.", hint=BROWSER_FALLBACK_HINT
            ) from exc
        if err := data.get("error"):
            message = redact(str(err.get("message", err)))
            if resp.status == 429 or err.get("code") in (4, 17, 613):
                raise RateLimited(f"Meta API rate limit: {message}")
            raise ConfigError(f"Meta API error: {message}", hint=SETUP_HINT)
        ads.extend(normalize_ad(a) for a in data.get("data") or [])
        url = (data.get("paging") or {}).get("next")
        params = None  # the 'next' URL already carries every parameter
    return ads[:limit]
