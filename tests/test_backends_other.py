import pytest
from conftest import FakeHttp, fixture_json, fixture_text, resp

from socialfetch.backends import _ytdlp, bluesky, links, meta_ads, tiktok, youtube
from socialfetch.errors import Blocked, ConfigError, NotFound, RateLimited

# --- TikTok ----------------------------------------------------------------------------------------


def test_tiktok_profile_page():
    bundle = tiktok.parse_profile_page(fixture_text("tiktok_profile.html"), "example.tiktokmama")
    p = bundle.profile
    assert p.handle == "example.tiktokmama"
    assert p.followers == 51234, "statsV2 (exact strings) wins over rounded stats"
    assert p.extra["total_likes"] == 1830411
    assert p.external_links == ["https://example-mama.at"]
    assert len(bundle.posts) == 2
    first = bundle.posts[0]
    assert (first.views, first.likes, first.comments, first.shares, first.saves) == (48000, 2100, 64, 30, 120)
    assert first.url == "https://www.tiktok.com/@example.tiktokmama/video/7401"
    assert first.timestamp == "2026-11-25T09:00:00Z"


def test_tiktok_not_found_and_blocked():
    with pytest.raises(NotFound):
        tiktok.parse_profile_page(fixture_text("tiktok_not_found.html"), "nobody")
    with pytest.raises(Blocked):
        tiktok.parse_profile_page("<html>verify you are human</html>", "nobody")


def test_tiktok_fetch_uses_impersonation_and_falls_back_to_ytdlp(monkeypatch):
    http = FakeHttp([resp(200, fixture_text("tiktok_profile.html"))])
    extra = [
        _ytdlp.post_from_entry(
            {"id": str(i), "webpage_url": f"https://www.tiktok.com/@x/video/{i}", "view_count": 1000 * i},
            "tiktok",
        )
        for i in range(1, 6)
    ]
    monkeypatch.setattr(tiktok, "fetch_videos", lambda handle, limit, http=None: extra[:limit])
    bundle = tiktok.fetch_profile("@example.tiktokmama", http=http, posts=5)
    assert http.calls[0]["impersonate"] is True
    assert len(bundle.posts) == 5 and bundle.source.endswith("+ yt-dlp")


def test_tiktok_keeps_page_posts_when_ytdlp_missing(monkeypatch):
    from socialfetch.errors import missing

    def boom(handle, limit, http=None):
        raise missing("video", "yt-dlp")

    monkeypatch.setattr(tiktok, "fetch_videos", boom)
    bundle = tiktok.fetch_profile(
        "example.tiktokmama", http=FakeHttp([resp(200, fixture_text("tiktok_profile.html"))]), posts=30
    )
    assert len(bundle.posts) == 2
    assert any("yt-dlp" in n for n in bundle.notes)


# --- YouTube ---------------------------------------------------------------------------------------


def test_youtube_channel_parse():
    bundle = youtube.parse_channel(fixture_json("youtube_channel.json"), "examplefamilienkanal", "videos")
    p = bundle.profile
    assert p.handle == "examplefamilienkanal" and p.followers == 88000
    assert p.extra["channel_id"] == "UCexampleexampleexample1"
    assert [x.views for x in bundle.posts] == [42000, 18000, 21000]
    assert bundle.posts[0].timestamp == "2026-11-22T00:00:00Z"
    assert bundle.posts[1].timestamp == "2026-11-15T12:00:00Z"
    assert bundle.posts[2].timestamp is None
    assert all(x.author == "examplefamilienkanal" for x in bundle.posts)


def test_youtube_urls_and_shorts():
    assert youtube.channel_url("@Some.Channel") == "https://www.youtube.com/@Some.Channel"
    assert (
        youtube.channel_url("UCexampleexampleexample1")
        == "https://www.youtube.com/channel/UCexampleexampleexample1"
    )
    short = _ytdlp.post_from_entry({"id": "s1", "url": "https://www.youtube.com/shorts/s1"}, "youtube")
    assert short.type == "short"


def test_youtube_comments_parent_mapping():
    info = {
        "comments": [
            {
                "id": "c1",
                "text": "Toller Tipp!",
                "author": "@a",
                "like_count": 4,
                "timestamp": 1764000000,
                "parent": "root",
            },
            {"id": "c2", "text": "Danke", "author": "@b", "parent": "c1"},
        ]
    }
    out = youtube.parse_comments(info, "https://www.youtube.com/watch?v=x")
    assert out[0].parent_id is None and out[1].parent_id == "c1"
    assert out[0].timestamp.endswith("Z")


def test_ytdlp_error_translation():
    assert isinstance(_ytdlp._translate(Exception("HTTP Error 429: Too Many Requests")), RateLimited)
    assert isinstance(_ytdlp._translate(Exception("This video is unavailable")), NotFound)
    assert _ytdlp._translate(Exception("Sign in to confirm you're not a bot")).code == "login_required"


# --- Bluesky ---------------------------------------------------------------------------------------


def test_bluesky_profile_and_feed():
    http = FakeHttp(
        [resp(200, fixture_json("bluesky_profile.json")), resp(200, fixture_json("bluesky_feed.json"))]
    )
    bundle = bluesky.fetch_profile("@example.bsky.social", http=http, posts=10)
    assert bundle.profile.followers == 1520
    assert len(bundle.posts) == 2, "reposts of other people's posts are skipped"
    first = bundle.posts[0]
    assert first.type == "image" and first.shares == 31
    assert first.url == "https://bsky.app/profile/example.bsky.social/post/3k1"
    assert http.calls[1]["params"]["filter"] == "posts_no_replies"


def test_bluesky_not_found():
    http = FakeHttp([resp(400, {"error": "InvalidRequest", "message": "Profile not found"})])
    with pytest.raises(NotFound):
        bluesky.fetch_profile("nobody.bsky.social", http=http)


# --- Link in bio -----------------------------------------------------------------------------------


def test_link_page():
    out = links.parse_link_page(fixture_text("linktree.html"), "https://linktr.ee/example.bergfamilie")
    urls = [x["url"] for x in out["links"]]
    assert urls.count("https://example-bergfamilie.ch/shop") == 1, "deduplicated"
    assert "https://linktr.ee/s/about" not in urls and "https://linktr.ee/privacy" not in urls, (
        "own-site links dropped"
    )
    kinds = {x["url"]: x["kind"] for x in out["links"]}
    assert kinds["https://amzn.to/example"] == "amazon"
    assert kinds["https://www.tiktok.com/@example.bergfamilie"] == "tiktok"
    assert kinds["https://www.instagram.com/example.bergfamilie"] == "instagram"
    assert out["contact"] == ["hallo@example.ch"]
    assert out["title"] == "example.bergfamilie | Linktree"
    assert out["source"].startswith("page data")


def test_link_fetch_adds_scheme():
    http = FakeHttp([resp(200, fixture_text("linktree.html"), "https://linktr.ee/example.bergfamilie")])
    links.fetch_links("linktr.ee/example.bergfamilie", http=http)
    assert http.calls[0]["url"] == "https://linktr.ee/example.bergfamilie"


# --- Meta Ad Library -------------------------------------------------------------------------------


def test_meta_ads_requires_token():
    with pytest.raises(ConfigError) as info:
        meta_ads.search_ads(http=FakeHttp(), terms="wanderschuhe")
    assert "META_ACCESS_TOKEN" in info.value.message


def test_meta_ads_paging_and_no_token_leak(monkeypatch):
    monkeypatch.setenv("META_ACCESS_TOKEN", "SECRET123")
    http = FakeHttp(
        [resp(200, fixture_json("meta_ads_page1.json")), resp(200, fixture_json("meta_ads_page2.json"))]
    )
    ads = meta_ads.search_ads(http=http, terms="kinderjacke", countries=["DE", "AT"], limit=10)
    assert [a["id"] for a in ads] == ["101", "102", "103"]
    assert ads[2]["active"] is False and ads[0]["active"] is True
    assert ads[0]["url"] == "https://www.facebook.com/ads/library/?id=101"
    assert http.calls[0]["params"]["ad_reached_countries"] == '["DE", "AT"]'
    assert http.calls[1]["params"] is None, "the paging URL already carries the query"
    assert "SECRET123" not in str(ads)


def test_meta_ads_error_redacts_token(monkeypatch):
    monkeypatch.setenv("META_ACCESS_TOKEN", "SECRET123")
    body = {"error": {"message": "Invalid OAuth access token: access_token=SECRET123", "code": 190}}
    with pytest.raises(ConfigError) as info:
        meta_ads.search_ads(http=FakeHttp([resp(400, body)]), terms="x")
    assert "SECRET123" not in info.value.message


def test_ytdlp_network_error_and_clean_message():
    raw = Exception(
        "ERROR: [youtube:tab] @x/videos: Unable to download API page: Tunnel connection failed: 403; "
        "please report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the template"
    )
    err = _ytdlp._translate(raw)
    assert err.code == "network_error"
    assert not err.message.startswith("ERROR") and "please report" not in err.message


def test_link_page_skips_assets():
    html = (
        '<script id="__NEXT_DATA__" type="application/json">{"props": {"pageProps": {"links": ['
        '{"title": "Shop", "url": "https://shop.example.ch"},'
        '{"type": "avatar", "url": "https://cdn.example.net/pic.jpg?w=200"}]}}}</script>'
    )
    out = links.parse_link_page(html, "https://linktr.ee/x")
    assert [x["url"] for x in out["links"]] == ["https://shop.example.ch"]


def test_ytdlp_pace_books_slot_for_host():
    http = FakeHttp()
    _ytdlp.pace(http, "https://www.tiktok.com/@x")
    _ytdlp.pace(http, "ytsearch5:wandern")
    _ytdlp.pace(None, "https://www.youtube.com/@x")
    assert http.paced == ["www.tiktok.com", "www.youtube.com"]
