"""Link-in-bio pages (Linktree, Beacons, Komi, Pillar, personal sites): outbound links and public contact paths.

Works on any HTML page: reads Next.js page data when present (Linktree and others) and every anchor.
"""

from __future__ import annotations

import html as htmllib
import json
import re
from urllib.parse import urljoin, urlparse

from socialfetch.errors import BROWSER_FALLBACK_HINT, Blocked, ConfigError, NotFound
from socialfetch.net import HttpClient

NEXT_DATA_RE = re.compile(r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', re.S)
HREF_RE = re.compile(r"""<a\b[^>]*?\bhref\s*=\s*["']([^"']+)["']""", re.I)
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
ASSET_RE = re.compile(r"\.(?:jpe?g|png|gif|webp|svg|ico|css|js|woff2?|mp4)(?:\?|$)", re.I)

KINDS = (
    ("instagram.com", "instagram"),
    ("tiktok.com", "tiktok"),
    ("youtube.com", "youtube"),
    ("youtu.be", "youtube"),
    ("facebook.com", "facebook"),
    ("pinterest.", "pinterest"),
    ("spotify.com", "podcast"),
    ("podcasts.apple", "podcast"),
    ("amazon.", "amazon"),
    ("amzn.to", "amazon"),
    ("shopltk.com", "affiliate"),
    ("liketk.it", "affiliate"),
    ("rstyle.me", "affiliate"),
    ("awin1.com", "affiliate"),
    ("bit.ly", "short-link"),
    ("wa.me", "whatsapp"),
    ("t.me", "telegram"),
    ("linkedin.com", "linkedin"),
    ("x.com", "x"),
    ("twitter.com", "x"),
)


def classify(url: str) -> str:
    if url.startswith("mailto:"):
        return "email"
    host = (urlparse(url).hostname or "").lower()
    return next((kind for needle, kind in KINDS if needle in host), "web")


def _walk_links(obj, out: list[dict], depth: int = 0) -> None:
    if depth > 12:
        return
    if isinstance(obj, dict):
        url = obj.get("url")
        if isinstance(url, str) and url.startswith(("http", "mailto:")) and ("title" in obj or "type" in obj):
            out.append({"url": url, "title": obj.get("title") or obj.get("type")})
        for value in obj.values():
            _walk_links(value, out, depth + 1)
    elif isinstance(obj, list):
        for value in obj:
            _walk_links(value, out, depth + 1)


def parse_link_page(html: str, page_url: str) -> dict:
    found: list[dict] = []
    source = "html anchors"
    if m := NEXT_DATA_RE.search(html):
        try:
            _walk_links(json.loads(m.group(1)), found)
            source = "page data + html anchors"
        except ValueError:
            pass
    page_host = urlparse(page_url).hostname or ""
    for href in HREF_RE.findall(html):
        url = urljoin(page_url, htmllib.unescape(href.strip()))
        if url.startswith("mailto:") or (
            url.startswith("http") and (urlparse(url).hostname or "") != page_host
        ):
            found.append({"url": url, "title": None})
    links, seen = [], set()
    for item in found:
        url = item["url"]
        if url in seen or ASSET_RE.search(url):
            continue
        seen.add(url)
        links.append({"url": url, "title": item["title"], "kind": classify(url)})
    title = TITLE_RE.search(html)
    return {
        "url": page_url,
        "title": htmllib.unescape(title.group(1).strip()) if title else None,
        "links": [link for link in links if link["kind"] != "email"],
        "contact": [
            link["url"].split("?")[0].removeprefix("mailto:") for link in links if link["kind"] == "email"
        ],
        "source": source,
    }


def fetch_links(url: str, *, http: HttpClient) -> dict:
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    if not urlparse(url).hostname:
        raise ConfigError(f"Not a URL: {url}")
    resp = http.get(url, headers={"Accept": "text/html,application/xhtml+xml"})
    if resp.status == 404:
        raise NotFound(f"Page not found: {url}")
    if resp.status >= 400:
        raise Blocked(f"HTTP {resp.status} for {url}", hint=BROWSER_FALLBACK_HINT)
    return parse_link_page(resp.text, resp.url or url)
