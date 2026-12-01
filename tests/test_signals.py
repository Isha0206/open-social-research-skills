from datetime import UTC, datetime

import pytest

from socialfetch import text as T
from socialfetch.analysis import compute_metrics, compute_signals, find_outliers, network
from socialfetch.geo import geo_hints

NOW = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)

# --- text ------------------------------------------------------------------------------------------


def test_hashtags_and_mentions():
    text = "Mit @Example.Brand. und @peer_1 #Wandern #wandern #Züri info@brand.ch &#39;"
    assert T.hashtags(text) == ["wandern", "züri"]
    assert T.mentions(text) == ["example.brand", "peer_1"], "emails and trailing dots are not mentions"


@pytest.mark.parametrize(
    ("raw", "handle"),
    [
        ("@lena", "lena"),
        ("https://www.instagram.com/lena.berg/?hl=de", "lena.berg"),
        ("https://www.tiktok.com/@lena_b?lang=de", "lena_b"),
        ("https://www.youtube.com/@LenaBerg/videos", "LenaBerg"),
        ("https://www.youtube.com/channel/UCexampleexampleexample1", "UCexampleexampleexample1"),
        ("https://bsky.app/profile/lena.bsky.social", "lena.bsky.social"),
    ],
)
def test_normalize_handle(raw, handle):
    assert T.normalize_handle(raw) == handle


@pytest.mark.parametrize(
    ("caption", "marker"),
    [
        ("Werbung | neue Schuhe", "werbung"),
        ("Toller Tag #ad", "#ad"),
        ("(unbezahlte Werbung) weil ich es liebe", "unbezahlte werbung"),
        ("In Kooperation mit @brand", "in kooperation mit"),
        ("Partnerlook mit der Kleinen #partnerlook", None),
        ("Heute im Wald", None),
        ("Paid partnership with @brand", "paid partnership"),
    ],
)
def test_ad_disclosure(caption, marker):
    assert T.ad_disclosure(caption) == marker


@pytest.mark.parametrize(
    ("caption", "codes"),
    [
        ("Mit dem Code LENA15 spart ihr 15%", ["LENA15"]),
        ("Rabattcode: „MAMA10“ gilt bis Sonntag", ["MAMA10"]),
        ("Gutscheincode ist BERGE20, viel Spass", ["BERGE20"]),
        ("Discount code: SUMMER-25", ["SUMMER-25"]),
        ("Den Code findet ihr im Link in Bio", []),
        ("code: lena15 (klein geschrieben)", []),
    ],
)
def test_discount_codes(caption, codes):
    assert T.discount_codes(caption) == codes


def test_mentions_discount_percent_only():
    assert T.mentions_discount("Jetzt -20% auf alles")
    assert T.mentions_discount("15% Rabatt mit meinem Link")
    assert not T.mentions_discount("Zu 100% empfehlenswert")


@pytest.mark.parametrize(
    ("text", "lang"),
    [
        ("Heute waren wir mit den Kindern auf dem Berg und es war einfach wunderschön", "de"),
        ("Hüt simmer go wandere, es isch eifach schön gsi mit de Chind", "de"),
        ("Today we went hiking with the kids and it was just the best day", "en"),
        ("Aujourd'hui nous sommes allés à la montagne avec les enfants, c'était très bien", "fr"),
        ("Oggi siamo andati in montagna con i bambini, è stato molto bello", "it"),
        ("❤️🏔️ #wandern", "und"),
    ],
)
def test_detect_language(text, lang):
    assert T.detect_language(text)[0] == lang


# --- geo -------------------------------------------------------------------------------------------


def test_geo_swiss_creator():
    g = geo_hints(
        bio="Mami von 2 🇨🇭 | Zürich",
        captions=["Hüt isch Znüni-Zyt", "Preis Fr. 49.90"],
        locations=["Bern, Switzerland"],
        links=["https://shop.example.ch"],
    )
    assert g["best"] == "CH" and g["confidence"] == "high"


def test_geo_german_creator_with_eszett():
    g = geo_hints(bio="Mama in Elternzeit aus Berlin", captions=["Großer Spaß heute", "Draußen ist es kalt"])
    assert g["best"] == "DE"
    assert any("ß" in e for e in g["evidence"]["DE"])


def test_geo_austrian_vocabulary():
    g = geo_hints(bio="Mama aus Graz 🇦🇹", captions=["Endlich Karenz!", "Im Jänner geht's los"])
    assert g["best"] == "AT"


def test_geo_ignores_everyday_words():
    g = geo_hints(captions=["Das Essen war super", "Wir fahren mit dem Zug", "Fr. 12.5. Treffen im Münster"])
    assert g["best"] is None and g["confidence"] == "unknown"


def test_geo_reports_other_countries():
    g = geo_hints(bio="Family travel 🇺🇸🇬🇧")
    assert g["other_flags"] == ["🇬🇧", "🇺🇸"]


# --- metrics, outliers, signals, network on the Instagram fixture -----------------------------------


def test_metrics(ig_bundle):
    m = compute_metrics(ig_bundle.profile, ig_bundle.posts, now=NOW)
    assert m["posts_analyzed"] == 12
    assert m["median_likes"] == 520
    assert m["median_engagement"] == 561, "hidden-like post is excluded, not counted as 0"
    assert m["engagement_rate_median"] == round(561 / 24500, 4)
    assert m["median_video_views"] == 19750
    assert m["posts_per_week"] == round(7 / 3, 2), "median gap ignores the old pinned post"
    assert m["days_since_last_post"] == 1.8
    assert m["hidden_like_counts"] == 1
    assert m["format_mix"] == {"reel": 6, "image": 4, "carousel": 2}
    assert m["confidence"] == "medium"
    likes = [p.likes for p in ig_bundle.posts if p.likes is not None]
    comments = [p.comments for p in ig_bundle.posts if p.likes is not None]
    assert m["comments_per_100_likes"] == round(100 * sum(comments) / sum(likes), 2)


def test_outliers(ig_bundle):
    out = find_outliers(ig_bundle.posts)
    assert out["baselines"]["views"] == {"median": 19750.0, "n": 6}
    top = out["outliers"]
    assert [o["url"].split("/")[-2] for o in top] == ["CPIN0001", "CREL0008"]
    assert top[0]["label"] == "huge" and top[0]["pinned"] is True
    assert top[1]["label"] == "strong" and top[1]["lift"] == round(65000 / 19750, 2)


def test_signals(ig_bundle):
    s = compute_signals(ig_bundle.profile, ig_bundle.posts, keywords=["wander", "hütte", "alp"])
    assert s["ad_share"] == round(2 / 12, 2)
    assert {a["marker"] for a in s["ad_posts"]} == {"werbung", "platform paid-partnership label"}
    assert s["discount_codes"] == ["LENA15"]
    assert s["recent_partners"] == [("example.outdoorbrand", 2)]
    assert next(iter(s["languages"])) == "de"
    assert s["geo"]["best"] == "CH" and s["geo"]["confidence"] == "high"
    assert s["niche"]["posts_with_keyword"] == 6
    assert s["niche"]["bio_keywords"] == ["wander"]


def test_network(ig_bundle):
    rows = network(ig_bundle.profile, ig_bundle.posts)
    handles = [r["handle"] for r in rows]
    assert handles[:2] == ["example.wanderpapa", "example.outdoorbrand"], (
        "collab partner ranks first on a tie"
    )
    assert "example.bergfamilie" not in handles
    brand = rows[1]
    assert brand["in_ad_posts"] == 2 and brand["sponsor_labels"] == 1
    assert rows[0]["collabs"] == 1 and rows[0]["in_ad_posts"] == 0
