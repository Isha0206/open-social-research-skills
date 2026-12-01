import pytest
from conftest import FakeHttp, fixture_json, resp

from socialfetch.backends import instagram
from socialfetch.errors import ConfigError, LoginRequired, NotFound, RateLimited


def test_profile_fields(ig_bundle):
    p = ig_bundle.profile
    assert p.handle == "example.bergfamilie"
    assert p.url == "https://www.instagram.com/example.bergfamilie/"
    assert (p.followers, p.following, p.posts_count) == (24500, 610, 812)
    assert p.category == "Digital creator"
    assert p.extra["account_type"] == "creator"
    assert p.business is False and p.private is False
    assert p.external_links == [
        "https://linktr.ee/example.bergfamilie",
        "https://example-bergfamilie.ch/shop",
    ]
    assert ig_bundle.source == "instagram:web_profile_info"


def test_post_parsing(ig_bundle):
    posts = {p.url.rstrip("/").split("/")[-1]: p for p in ig_bundle.posts}
    assert len(ig_bundle.posts) == 12
    pinned = posts["CPIN0001"]
    assert pinned.type == "reel" and pinned.pinned is True
    assert pinned.url == "https://www.instagram.com/reel/CPIN0001/"
    assert pinned.views == 310000, "play count is preferred over the older 3-second view count"
    assert posts["CIMG0003"].type == "image" and posts["CIMG0003"].views is None
    assert posts["CCAR0004"].type == "carousel"
    assert posts["CCAR0004"].tagged == ["example.outdoorbrand"]
    assert posts["CCAR0004"].mentions == ["example.outdoorbrand"]
    assert "anzeige" in posts["CCAR0004"].hashtags
    hidden = posts["CIMG0007"]
    assert hidden.likes is None and hidden.engagement is None and hidden.comments == 30
    paid = posts["CREL0006"]
    assert paid.paid_partnership is True and paid.sponsors == ["example.outdoorbrand"]
    collab = posts["CREL0008"]
    assert collab.coauthors == ["example.wanderpapa"], "the owner is not listed as their own co-author"
    assert posts["CREL0002"].location == "Luzern, Switzerland"
    assert posts["CREL0002"].timestamp == "2026-11-24T18:00:00Z"
    assert all(p.author == "example.bergfamilie" for p in ig_bundle.posts)


def test_fetch_profile_sends_web_app_headers(no_instaloader):
    http = FakeHttp([resp(200, fixture_json("instagram_web_profile_info.json"))])
    bundle = instagram.fetch_profile("@Example.Bergfamilie", http=http, posts=5)
    call = http.calls[0]
    assert call["params"] == {"username": "example.bergfamilie"}
    assert call["headers"]["x-ig-app-id"] == instagram.APP_ID
    assert len(bundle.posts) == 5


def test_more_than_12_posts_without_login_adds_note(no_instaloader):
    http = FakeHttp([resp(200, fixture_json("instagram_web_profile_info.json"))])
    bundle = instagram.fetch_profile("https://www.instagram.com/example.bergfamilie/", http=http, posts=40)
    assert len(bundle.posts) == 12
    assert any(instagram.SESSION_ENV in n for n in bundle.notes)


@pytest.mark.parametrize(
    ("status", "body", "url", "error"),
    [
        (404, "", "https://www.instagram.com/api/", NotFound),
        (
            401,
            {"message": "Please wait a few minutes before you try again.", "status": "fail"},
            "x",
            RateLimited,
        ),
        (429, "", "x", RateLimited),
        (200, {"message": "Please wait a few minutes", "status": "fail"}, "x", RateLimited),
        (400, "", "x", LoginRequired),
        (200, "<html>login</html>", "https://www.instagram.com/accounts/login/", LoginRequired),
        (200, {"data": {"user": None}, "status": "ok"}, "x", NotFound),
    ],
)
def test_error_mapping(no_instaloader, status, body, url, error):
    http = FakeHttp([resp(status, body, url)])
    with pytest.raises(error) as info:
        instagram.fetch_profile("example.bergfamilie", http=http)
    assert info.value.exit_code in (3, 4)
    if error is not NotFound:
        assert info.value.hint, "blocked errors tell the agent what to do next"


def test_comments_require_login():
    with pytest.raises(LoginRequired):
        instagram.fetch_comments("https://www.instagram.com/p/CIMG0003/")


@pytest.mark.parametrize(
    ("url", "code"),
    [
        ("https://www.instagram.com/p/CIMG0003/", "CIMG0003"),
        ("https://www.instagram.com/reel/CREL0002/?igsh=abc", "CREL0002"),
        ("https://www.instagram.com/example.bergfamilie/p/CCAR0004/", "CCAR0004"),
    ],
)
def test_shortcode_from_url(url, code):
    assert instagram.shortcode_from_url(url) == code


def test_shortcode_rejects_profile_url():
    with pytest.raises(ConfigError):
        instagram.shortcode_from_url("https://www.instagram.com/example.bergfamilie/")
