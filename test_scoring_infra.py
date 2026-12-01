import csv
import json
import time
from pathlib import Path

import pytest

from socialfetch import export
from socialfetch.analysis import analyze
from socialfetch.cache import Cache
from socialfetch.errors import ConfigError
from socialfetch.models import Bundle, Post, Profile
from socialfetch.net import RateLimiter, interval_for
from socialfetch.scoring import load_criteria, score
from socialfetch.transcribe import parse_vtt, pick_caption_track

EXAMPLE = Path(__file__).parents[1] / "examples" / "criteria.example.toml"


# --- scoring ---------------------------------------------------------------------------------------


def test_example_criteria_scores_fixture(ig_bundle):
    crit = load_criteria(EXAMPLE)
    result = score(crit, ig_bundle, analyze(ig_bundle, keywords=crit.keywords))
    assert result["tier"] == "A" and result["score"] >= 90
    assert result["data_coverage"] == 1.0
    parts = {p["criterion"]: p for p in result["parts"]}
    assert parts["niche"]["score"] == 1.0
    assert parts["geo"]["reason"].startswith("looks CH-based (high")
    assert parts["engagement_rate"]["score"] == round((561 / 24500) / 0.03, 2)
    assert result["summary"].startswith("+ ")
    assert result["flags"] == []


def test_missing_data_is_excluded_and_flagged(tmp_path):
    (tmp_path / "c.toml").write_text(
        "[criteria.engagement_rate]\nweight = 3\n[criteria.geo]\nweight = 3\n[criteria.followers]\nmin = 1000\n",
        encoding="utf-8",
    )
    crit = load_criteria(tmp_path / "c.toml")
    bundle = Bundle(Profile("instagram", "x", "u", followers=5000), [], source="test")
    result = score(crit, bundle, analyze(bundle))
    assert result["score"] == 100, "only the follower criterion had data"
    assert result["data_coverage"] == round(1 / 7, 2)
    assert "score rests on partial data" in result["flags"]


def test_tiers_and_brand_safety(tmp_path):
    (tmp_path / "c.toml").write_text(
        '[tiers]\nA = 90\nB = 40\nfallback = "C"\n[criteria.followers]\nmin = 10000\n[flags]\nexclude_keywords = ["casino"]\n',
        encoding="utf-8",
    )
    crit = load_criteria(tmp_path / "c.toml")
    bundle = Bundle(Profile("instagram", "x", "u", followers=5000, bio="Casino nights"), [], source="test")
    result = score(crit, bundle, analyze(bundle))
    assert (result["score"], result["tier"]) == (50, "B")
    assert result["flags"] == ["brand-safety keyword: casino"]


def test_unknown_criterion_is_rejected(tmp_path):
    (tmp_path / "c.toml").write_text("[criteria.vibes]\nweight = 1\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_criteria(tmp_path / "c.toml")


# --- rate limiter and cache ------------------------------------------------------------------------


def test_rate_limiter_spaces_requests_across_instances(tmp_path):
    clock = [1000.0]
    slept = []
    state = tmp_path / "rl.json"
    a = RateLimiter(state, jitter=0, sleep=slept.append, clock=lambda: clock[0])
    b = RateLimiter(state, jitter=0, sleep=slept.append, clock=lambda: clock[0])  # e.g. a second CLI process
    a.wait("www.instagram.com", 15)
    b.wait("www.instagram.com", 15)
    b.wait("www.youtube.com", 1)
    assert slept == [15.0], "second Instagram call waits; other hosts are independent"


def test_interval_defaults_and_override(monkeypatch):
    assert interval_for("www.instagram.com") == 15.0
    assert interval_for("i.instagram.com") == 15.0
    assert interval_for("example.org") == 1.0
    assert interval_for("www.instagram.com", 30) == 30
    monkeypatch.setenv("SOCIALFETCH_DELAY", "5")
    assert interval_for("www.tiktok.com") == 5.0


def test_cache_modes(tmp_path):
    cache = Cache(tmp_path, ttl_hours=1)
    cache.set("k", {"v": 1})
    assert cache.get("k") == {"v": 1}
    assert Cache(tmp_path, mode="refresh").get("k") is None
    Cache(tmp_path, mode="off").set("k2", {"v": 2})
    assert cache.get("k2") is None
    path = cache._path("k")
    data = json.loads(path.read_text())
    data["stored_at"] = time.time() - 2 * 3600
    path.write_text(json.dumps(data))
    assert cache.get("k") is None, "older than the TTL"


# --- export ----------------------------------------------------------------------------------------


def test_csv_export_is_spreadsheet_safe(tmp_path, ig_bundle):
    from socialfetch.cli import Context, build_parser, build_result

    args = build_parser().parse_args(["analyze", "x.json", "--criteria", str(EXAMPLE)])
    result = build_result(Context(args), ig_bundle)
    result["profile"]["bio"] = '=HYPERLINK("http://evil")\nzweite Zeile'
    error_row = {"platform": "instagram", "handle": "gone", "error": "not_found"}
    path = tmp_path / "out.csv"
    export.write_csv(path, [result, error_row])
    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf"), "BOM so Excel shows umlauts"
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    assert rows[0]["bio"].startswith("'=HYPERLINK"), "formula injection neutralized"
    assert "\n" not in rows[0]["bio"]
    assert rows[0]["fit_tier"] == "A" and rows[0]["geo_best"] == "CH"
    assert rows[0]["recent_partners"] == "example.outdoorbrand"
    assert rows[1]["error"] == "not_found" and rows[1]["handle"] == "gone"


# --- transcripts -----------------------------------------------------------------------------------


def test_vtt_parsing_drops_rolling_duplicates():
    segs = parse_vtt((Path(__file__).parent / "fixtures" / "captions.vtt").read_text(encoding="utf-8"))
    assert [s["text"] for s in segs] == ["heute zeige ich euch", "unsere Packliste", "für die Berge"]
    assert segs[0]["start"] == 0.0 and segs[-1]["end"] == 7.0


def test_caption_track_preference():
    vtt = [{"ext": "json3", "url": "j"}, {"ext": "vtt", "url": "v"}]
    info = {
        "language": "de",
        "subtitles": {"en": [{"ext": "vtt", "url": "en-manual"}]},
        "automatic_captions": {"de-orig": [{"ext": "vtt", "url": "de-auto"}], "fr": vtt},
    }
    assert pick_caption_track(info, None) == ("de-auto", "de", "auto")
    assert pick_caption_track(info, "en") == ("en-manual", "en", "manual")
    assert pick_caption_track({"subtitles": {}, "automatic_captions": {}}, "de") is None


def test_hand_written_bundle_loads():
    data = {
        "profile": {"platform": "instagram", "handle": "x", "followers": 1000},
        "posts": [{"likes": 50, "comments": 5, "caption": "Werbung"}, {"likes": 40, "unknown_field": 1}],
    }
    bundle = Bundle.from_dict(data)
    assert bundle.profile.url == "" and bundle.source == "manual"
    assert [p.engagement for p in bundle.posts] == [55, 40]
    assert isinstance(bundle.posts[0], Post) and bundle.posts[0].platform == "instagram"


def test_new_criteria_credential_codes_ad_response(tmp_path, ig_bundle):
    (tmp_path / "c.toml").write_text(
        '[criteria.credential]\nweight = 1\nkeywords = ["bergführer", "physiotherap"]\n'
        "[criteria.codes]\nweight = 1\ntarget_share = 0.1\nfloor = 0.3\n"
        "[criteria.ad_response]\nweight = 1\ntarget = 0.7\n",
        encoding="utf-8",
    )
    crit = load_criteria(tmp_path / "c.toml")
    analysis = analyze(ig_bundle)
    assert analysis["signals"]["ad_engagement_ratio"] == round(((505 + 312) / 2) / 612, 2)
    parts = {p["criterion"]: p for p in score(crit, ig_bundle, analysis)["parts"]}
    assert parts["credential"]["score"] == 0.0 and parts["credential"]["reason"].startswith("no professional")
    assert (
        parts["codes"]["score"] == round(min(1, round(1 / 12, 2) / 0.1), 2)
        and "LENA15" in parts["codes"]["reason"]
    )
    assert parts["ad_response"]["score"] == round(0.67 / 0.7, 2)

    midwife = Bundle(
        Profile("instagram", "x", "u", name="Mia | Physiotherapeutin & Mama", bio="Graz"), [], source="test"
    )
    out = score(crit, midwife, analyze(midwife))
    parts = {p["criterion"]: p for p in out["parts"]}
    assert parts["credential"]["score"] == 1.0 and "physiotherap" in parts["credential"]["reason"]
    assert parts["codes"]["score"] is None and parts["ad_response"]["score"] is None, (
        "no posts = no data, not zero"
    )


def test_codes_floor_when_captions_have_no_codes(tmp_path):
    (tmp_path / "c.toml").write_text("[criteria.codes]\nfloor = 0.3\n", encoding="utf-8")
    crit = load_criteria(tmp_path / "c.toml")
    bundle = Bundle(
        Profile("instagram", "x", "u"),
        [Post("instagram", "1", "u1", "image", caption="Herbst", likes=10)],
        source="test",
    )
    part = score(crit, bundle, analyze(bundle))["parts"][0]
    assert part["score"] == 0.3 and "Stories not checked" in part["reason"]


def test_ad_response_works_for_hand_written_posts_without_urls():
    data = {
        "profile": {"platform": "instagram", "handle": "x", "followers": 15000},
        "posts": [
            {"likes": 300, "comments": 20, "caption": "Alltag"},
            {"likes": 280, "comments": 15, "caption": "Werbung | Code ANNA10"},
            {"likes": 350, "comments": 40, "caption": "Küche"},
            {"likes": 310, "comments": 25, "caption": "Wochenbett"},
        ],
    }
    signals = analyze(Bundle.from_dict(data))["signals"]
    assert signals["ad_posts_with_engagement"] == 1
    assert signals["ad_engagement_ratio"] == round(295 / 335, 2)


def test_jsonl_survives_unicode_line_separators(tmp_path):
    """Instagram captions contain U+2028/U+2029; a record holding them must still read back whole."""
    from socialfetch import export

    path = tmp_path / "run.jsonl"
    caption = "Werbung\u2028Code KINDER10\u2029mehr im Link"
    export.append_jsonl(path, {"profile": {"handle": "a"}, "caption": caption})
    # A file written by 0.1.0 holds the separators raw; it must read back too.
    with path.open("a", encoding="utf-8") as fh:
        fh.write('{"profile": {"handle": "b"}, "caption": "x\u2028y"}\n')
    rows = export.read_jsonl(path)
    assert [r["profile"]["handle"] for r in rows] == ["a", "b"]
    assert rows[0]["caption"] == caption and rows[1]["caption"] == "x\u2028y"
    assert "\u2028" not in path.read_text(encoding="utf-8").splitlines()[0], "new writes escape it"
