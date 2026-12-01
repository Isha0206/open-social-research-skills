"""Country hints for DACH creators (Switzerland, Germany, Austria) from public text.

Platforms do not expose audience geography publicly (paid tools estimate it). These hints use
what is visible: flags, cities, domains, currencies, regional vocabulary, post locations, and the
fact that Swiss Standard German never uses 'ß'. They say where the *creator* appears to be based;
audience location usually follows for German-language micro creators, but verify for big accounts.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field

from socialfetch.text import SWISS_GERMAN, words


@dataclass(frozen=True)
class CountryProfile:
    code: str
    flags: tuple[str, ...]
    names: tuple[str, ...]
    places: tuple[str, ...]
    tlds: tuple[str, ...]
    vocabulary: tuple[str, ...] = ()
    phrases: tuple[str, ...] = ()
    currency: tuple[str, ...] = ()  # regex patterns, matched on casefolded text


# Place names that are also everyday words are left out on purpose: 'Zug' (train), 'Essen' (to eat),
# 'Münster' (cathedral, e.g. in Basel or Bern), 'Baden' (bathing), 'Wels' (catfish).
COUNTRIES: dict[str, CountryProfile] = {
    "CH": CountryProfile(
        code="CH",
        flags=("🇨🇭",),
        names=("schweiz", "suisse", "svizzera", "switzerland", "swiss"),
        places=(
            "zürich",
            "zurich",
            "bern",
            "basel",
            "luzern",
            "lucerne",
            "st. gallen",
            "st.gallen",
            "winterthur",
            "aarau",
            "thun",
            "chur",
            "schaffhausen",
            "solothurn",
            "rapperswil",
            "baden ag",
            "biel",
            "kanton zug",
            "lausanne",
            "genf",
            "genève",
            "geneva",
            "lugano",
            "fribourg",
            "olten",
            "wil sg",
            "frauenfeld",
            "aargau",
            "graubünden",
            "thurgau",
            "wallis",
            "tessin",
            "ticino",
            "zentralschweiz",
            "ostschweiz",
        ),
        tlds=(".ch",),
        vocabulary=tuple(
            sorted(
                SWISS_GERMAN
                | {
                    "velo",
                    "grillieren",
                    "parkieren",
                    "poulet",
                    "rüebli",
                    "glace",
                    "natel",
                    "spielgruppe",
                    "mütterberatung",
                    "zmittag",
                    "zmorge",
                    "znacht",
                    "schoggi",
                }
            )
        ),
        phrases=("merci vielmal", "en guete", "hoi zäme", "liebi grüess"),
        # "Fr." only when price-shaped (49.90 / 49.–): "Fr. 12.5." in German is a date (Friday)
        currency=(r"(?<![\w.])chf(?!\w)", r"(?<![\w.])fr\.\s?\d{1,5}(?:[.,]\d{2}(?![\d.])|\.[–-])"),
    ),
    "DE": CountryProfile(
        code="DE",
        flags=("🇩🇪",),
        names=("deutschland", "germany"),
        places=(
            "berlin",
            "hamburg",
            "münchen",
            "munich",
            "köln",
            "cologne",
            "frankfurt",
            "stuttgart",
            "düsseldorf",
            "leipzig",
            "dresden",
            "hannover",
            "nürnberg",
            "bremen",
            "dortmund",
            "bonn",
            "karlsruhe",
            "mannheim",
            "freiburg im breisgau",
            "augsburg",
            "kiel",
            "rostock",
            "potsdam",
            "bayern",
            "nrw",
            "ruhrgebiet",
            "schwarzwald",
            "ostsee",
            "nordsee",
            "sachsen",
            "hessen",
        ),
        tlds=(".de",),
        vocabulary=("elternzeit", "elterngeld", "moin", "kita-platz", "u-untersuchung"),
        currency=("€", r"(?<!\w)eur(?!\w)"),
    ),
    "AT": CountryProfile(
        code="AT",
        flags=("🇦🇹",),
        names=("österreich", "austria"),
        places=(
            "wien",
            "vienna",
            "graz",
            "linz",
            "salzburg",
            "innsbruck",
            "klagenfurt",
            "villach",
            "bregenz",
            "st. pölten",
            "dornbirn",
            "steiermark",
            "tirol",
            "kärnten",
            "vorarlberg",
            "niederösterreich",
            "oberösterreich",
            "burgenland",
        ),
        tlds=(".at",),
        vocabulary=(
            "jänner",
            "paradeiser",
            "topfen",
            "sackerl",
            "karenz",
            "kinderbetreuungsgeld",
            "mutter-kind-pass",
            "eltern-kind-pass",
            "oida",
            "bussi",
        ),
        currency=("€", r"(?<!\w)eur(?!\w)"),
    ),
}

WEIGHTS = {"bio": 3, "location": 3, "link": 2, "caption": 1}
_FLAG_RE = re.compile("[\U0001f1e6-\U0001f1ff]{2}")


@dataclass
class GeoHint:
    scores: dict[str, int] = field(default_factory=dict)
    evidence: dict[str, list[str]] = field(default_factory=dict)

    def add(self, country: str, weight: int, why: str) -> None:
        self.scores[country] = self.scores.get(country, 0) + weight
        bucket = self.evidence.setdefault(country, [])
        if why not in bucket and len(bucket) < 8:
            bucket.append(why)

    def summary(self) -> dict:
        ranked = sorted(self.scores.items(), key=lambda kv: kv[1], reverse=True)
        best, top = ranked[0] if ranked else (None, 0)
        second = ranked[1][1] if len(ranked) > 1 else 0
        if not best or top <= 0:
            confidence, best = "unknown", None
        elif top >= 6 and top >= 2 * max(second, 1):
            confidence = "high"
        elif top >= 3 and top > second:
            confidence = "medium"
        else:
            confidence = "low"
        return {"best": best, "confidence": confidence, "scores": dict(ranked), "evidence": self.evidence}


def _scan(text: str, where: str, hint: GeoHint, countries: Iterable[CountryProfile]) -> None:
    if not text:
        return
    low = text.casefold()
    tokens = set(words(text))
    weight = WEIGHTS[where]
    for c in countries:
        for flag in c.flags:
            if flag in text:
                hint.add(c.code, weight + 1, f"{where}: {flag}")
        for name in c.names:
            if re.search(rf"(?<!\w){re.escape(name)}(?!\w)", low):
                hint.add(c.code, weight, f"{where}: '{name}'")
        for place in c.places:
            if re.search(rf"(?<!\w){re.escape(place)}(?!\w)", low):
                hint.add(c.code, weight, f"{where}: '{place}'")
        for vocab in c.vocabulary:
            if vocab in tokens or ("-" in vocab and vocab in low):
                hint.add(c.code, 1, f"{where}: word '{vocab}'")
        for phrase in c.phrases:
            if phrase in low:
                hint.add(c.code, 1, f"{where}: phrase '{phrase}'")
        if where != "caption" or c.code == "CH":  # '€' in captions does not separate DE from AT
            for cur in c.currency:
                if m := re.search(cur, low):
                    hint.add(c.code, 1, f"{where}: currency '{m.group(0).strip()}'")


def geo_hints(
    bio: str = "",
    captions: Iterable[str] = (),
    locations: Iterable[str | None] = (),
    links: Iterable[str] = (),
    countries: Iterable[str] = ("CH", "DE", "AT"),
) -> dict:
    profiles = [COUNTRIES[c] for c in countries if c in COUNTRIES]
    hint = GeoHint()
    _scan(bio or "", "bio", hint, profiles)
    captions = [c for c in captions if c]
    for cap in captions:
        _scan(cap, "caption", hint, profiles)
    for loc in locations:
        if loc:
            _scan(loc, "location", hint, profiles)
    for link in links:
        host = re.sub(r"^https?://", "", link or "").split("/")[0].lower()
        for c in profiles:
            if any(host.endswith(tld) for tld in c.tlds):
                hint.add(c.code, WEIGHTS["link"], f"link: {host}")
    # Swiss Standard German has no 'ß'. Several ß-words are evidence of DE/AT rather than CH.
    eszett = sum(t.count("ß") for t in [bio, *captions])
    if eszett >= 2:
        for code in ("DE", "AT"):
            if code in countries:
                hint.add(code, 1, f"writes 'ß' ({eszett}x), not used in Swiss German")
    other_flags = {f for t in [bio, *captions] for f in _FLAG_RE.findall(t or "")} - {
        f for c in profiles for f in c.flags
    }
    out = hint.summary()
    if other_flags:
        out["other_flags"] = sorted(other_flags)
    return out
