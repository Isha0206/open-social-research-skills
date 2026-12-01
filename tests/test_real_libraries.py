"""Contract tests against the real instaloader and yt-dlp packages (no network).

They catch renamed attributes, options or exceptions when those libraries update.
Skipped when the optional extras are not installed.
"""

import pytest
from conftest import fixture_json

from socialfetch.backends import instagram

instaloader = pytest.importorskip("instaloader")


def _ig_nodes():
    user = fixture_json("instagram_web_profile_info.json")["data"]["user"]
    nodes = [e["node"] for e in user["edge_owner_to_timeline_media"]["edges"]]
    return user, nodes


def test_instaloader_constructor_and_exceptions_exist():
    loader, mod = instagram._loader(None)
    assert isinstance(loader, mod.Instaloader)
    for name in (
        "ProfileNotExistsException",
        "LoginRequiredException",
        "PrivateProfileNotFollowedException",
        "TooManyRequestsException",
        "ConnectionException",
        "InstaloaderException",
    ):
        assert hasattr(mod.exceptions, name), name
    from instaloader.instaloader import get_default_session_filename

    assert "session-someone" in get_default_session_filename("someone")


def test_instaloader_post_mapping_matches_fast_path():
    """Real instaloader Post objects built from the same nodes map to the same normalized posts."""
    loader, mod = instagram._loader(None)
    user, nodes = _ig_nodes()
    fast = {p.url: p for p in instagram.parse_web_profile_info({"data": {"user": user}}).posts}
    for node in nodes:
        mapped = instagram._post_from_instaloader(mod.Post(loader.context, node), "example.bergfamilie")
        ref = fast[mapped.url]
        assert (mapped.type, mapped.caption, mapped.comments, mapped.timestamp) == (
            ref.type,
            ref.caption,
            ref.comments,
            ref.timestamp,
        )
        assert mapped.views == ref.views
        assert mapped.tagged == ref.tagged
        assert mapped.coauthors == ref.coauthors
        if node.get("is_paid_partnership"):
            assert mapped.sponsors == ["example.outdoorbrand"] and mapped.paid_partnership is True


def test_instaloader_fallback_path(monkeypatch):
    """fetch_profile falls back to instaloader when the fast path is refused."""
    from conftest import FakeHttp, resp

    user, nodes = _ig_nodes()

    def from_username(context, handle):
        profile = instaloader.Profile(context, {k: v for k, v in user.items()})
        monkeypatch.setattr(profile, "get_posts", lambda: iter(instaloader.Post(context, n) for n in nodes))
        return profile

    monkeypatch.setattr(instaloader.Profile, "from_username", staticmethod(from_username))
    http = FakeHttp([resp(401, "")])
    bundle = instagram.fetch_profile("example.bergfamilie", http=http, posts=12)
    assert bundle.source == "instaloader (anonymous)"
    assert http.paced == ["www.instagram.com"], "the fallback books a rate-limit slot too"
    assert bundle.profile.followers == 24500 and bundle.profile.handle == "example.bergfamilie"
    assert len(bundle.posts) == 12
    assert any("used instaloader" in n for n in bundle.notes)


def test_fallback_generic_failure_keeps_rate_limit(monkeypatch):
    """A 429 followed by a generic instaloader failure stays rate_limited, so batch pauses and saves."""
    from conftest import FakeHttp, resp

    from socialfetch.errors import RateLimited

    def from_username(context, handle):
        raise instaloader.exceptions.BadResponseException("Fetching Post metadata failed.")

    monkeypatch.setattr(instaloader.Profile, "from_username", staticmethod(from_username))
    with pytest.raises(RateLimited) as info:
        instagram.fetch_profile("example.bergfamilie", http=FakeHttp([resp(429, "")]), posts=12)
    assert info.value.code == "rate_limited"
    assert "HTTP 429" in info.value.message and "Fetching Post metadata failed" in info.value.message


def test_instaloader_errors_are_translated():
    _, mod = instagram._loader(None)
    ex = mod.exceptions
    assert instagram._translate(ex.ProfileNotExistsException("x"), mod).code == "not_found"
    assert instagram._translate(ex.LoginRequiredException("x"), mod).code == "login_required"
    assert (
        instagram._translate(ex.ConnectionException('401 "Please wait a few minutes"'), mod).code
        == "rate_limited"
    )
    assert instagram._translate(ex.ConnectionException("reset"), mod).code == "blocked"


def test_ytdlp_options_and_error_class():
    yt_dlp = pytest.importorskip("yt_dlp")
    from socialfetch.backends import _ytdlp

    with yt_dlp.YoutubeDL(_ytdlp.base_options(limit=5)) as ydl:
        assert ydl.params["playlistend"] == 5 and ydl.params["extract_flat"] == "in_playlist"
    assert issubclass(yt_dlp.utils.DownloadError, Exception)
    assert callable(yt_dlp.YoutubeDL.sanitize_info)
