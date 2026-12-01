"""Text signals from captions and bios: hashtags, mentions, ad disclosures, discount codes, language.

All heuristics are deliberately simple and transparent. They produce evidence for a human or an
agent to weigh, not verdicts.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

HASHTAG_RE = re.compile(r"(?<![\w&])#(\w+)")
MENTION_RE = re.compile(r"(?<![\w.@])@([A-Za-z0-9._]{1,30})")
URL_RE = re.compile(r"https?://\S+|www\.\S+")
WORD_RE = re.compile(r"[^\W\d_]+")

HANDLE_URL_PATTERNS = (
    re.compile(r"instagram\.com/(?!p/|reel/|reels/|stories/|explore/|tv/)([A-Za-z0-9._]+)", re.I),
    re.compile(r"tiktok\.com/@([A-Za-z0-9._-]+)", re.I),
    re.compile(r"youtube\.com/(@[A-Za-z0-9._-]+|channel/UC[\w-]{22})", re.I),
    re.compile(r"bsky\.app/profile/([A-Za-z0-9._:-]+)", re.I),
)


def _unique(items: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(items))


def hashtags(text: str | None) -> list[str]:
    return _unique(t.lower() for t in HASHTAG_RE.findall(text or ""))


def mentions(text: str | None) -> list[str]:
    return _unique(m.rstrip(".").lower() for m in MENTION_RE.findall(text or "") if m.rstrip("."))


def normalize_handle(value: str) -> str:
    """Accept '@handle', 'handle' or a profile URL and return the bare handle."""
    value = value.strip()
    for pattern in HANDLE_URL_PATTERNS:
        if m := pattern.search(value):
            value = m.group(1)
            break
    if value.startswith("channel/"):
        return value.split("/", 1)[1]
    return value.strip().strip("/").lstrip("@")


def contains_any(text: str | None, keywords: Iterable[str]) -> list[str]:
    """Case-insensitive substring match, which suits German compounds ('wander' matches 'Familienwanderung')."""
    hay = (text or "").casefold()
    return [k for k in keywords if k and k.casefold() in hay]


# --- ad disclosure -------------------------------------------------------------------------------

_AD_HASHTAGS = (
    "ad|ads|anzeige|werbung|sponsored|sponsoring|advertisement|advertising|paidpartnership|"
    "bezahltepartnerschaft|unbezahltewerbung|kooperation|publicite|publicité|pub|adv|pubblicita|"
    "pubblicità|sponsorizzato|collab|partnerschaft"
)
AD_RE = re.compile(
    rf"(?<!\w)#(?:{_AD_HASHTAGS})(?!\w)"
    r"|\b(?:unbezahlte werbung|werbung|anzeige|bezahlte partnerschaft|paid partnership|sponsored by|"
    r"in kooperation mit|kooperation mit|in zusammenarbeit mit|in partnership with|markennennung|"
    r"affiliate[- ]?links?|partnerlinks?|provisionslinks?|collaboration commerciale|partenariat|"
    r"collaborazione commerciale)\b",
    re.I,
)


def ad_disclosure(text: str | None) -> str | None:
    """Return the first ad-disclosure marker found (e.g. 'werbung', '#ad'), or None."""
    m = AD_RE.search(text or "")
    return m.group(0).lower() if m else None


# --- discount codes ------------------------------------------------------------------------------

CODE_KEYWORD_RE = re.compile(
    r"\b(?:rabatt|gutschein|discount|promo|coupon|sconto|creator)?[- ]?codes?\b|\bcodice\b|\bcode promo\b",
    re.I,
)
CODE_TOKEN_RE = re.compile(r"[\"'„“”»«‚‘’(]*([A-Za-z0-9][A-Za-z0-9_-]{2,19})")
PERCENT_RE = re.compile(
    r"(?:-\s?\d{1,2}\s?%)|(?:\d{1,2}\s?%\s?(?:rabatt|discount|off|sparen|günstiger|réduction|sconto))", re.I
)
_NOT_CODES = {
    "CHF",
    "EUR",
    "USD",
    "UND",
    "MIT",
    "FOR",
    "THE",
    "AND",
    "DER",
    "DIE",
    "DAS",
    "LINK",
    "BIO",
    "INFO",
}


def discount_codes(text: str | None) -> list[str]:
    """Codes written in capitals right after 'Code', 'Rabattcode', 'Gutscheincode', 'discount code' etc."""
    text = text or ""
    found: list[str] = []
    for kw in CODE_KEYWORD_RE.finditer(text):
        window = text[kw.end() : kw.end() + 40]
        for tok in CODE_TOKEN_RE.finditer(window):
            token = tok.group(1)
            if token == token.upper() and any(c.isalpha() for c in token) and token not in _NOT_CODES:
                found.append(token)
                break
    return _unique(found)


def mentions_discount(text: str | None) -> bool:
    return bool(discount_codes(text) or PERCENT_RE.search(text or ""))


# --- language ------------------------------------------------------------------------------------

STOPWORDS: dict[str, frozenset[str]] = {
    "de": frozenset(
        "und der die das ich ist nicht mit ein eine einen einem auf für sich den dem auch zu wir ihr du mein "
        "meine meinen wie noch aber wenn oder schon heute kann sind habe bei nach von aus uns euch dass mehr "
        "immer sehr jetzt hier unser unsere wird werden wurde gibt alle diese dieser einfach gerade über ganz "
        "viel viele bis sie er ja nein danke liebe lieben".split()
    ),
    "en": frozenset(
        "the and is to of it you for this that with my are be have we what just but not your all our can how "
        "love today from they about when out get one like more time these there been would it's i'm she".split()
    ),
    "fr": frozenset(
        "le la les et est un une des du pour avec pas je tu il nous vous que qui dans sur mais ce cette mon "
        "ma mes très aussi tout tous plus sont être fait bien comme chez leur notre nos votre vos merci".split()
    ),
    "it": frozenset(
        "il lo gli della delle dei degli di che per con non una sono mi ti ci del nel nella questo questa "
        "anche ma come più oggi ciao nostro nostra molto tutto tutti sempre ancora perché cosa grazie è".split()
    ),
    "es": frozenset(
        "el los las y es que en por con para no mi lo como pero más hoy muy esta este del al su sus se una "
        "todo gracias también porque cuando donde nuestro".split()
    ),
    "nl": frozenset(
        "de het een en van ik je niet op met voor dat die maar ook wat zijn naar mijn wij jij heel vandaag "
        "onze deze dit nog er kan bij om ze".split()
    ),
}
# Swiss German dialect words. They count as German for language and as Swiss evidence in geo.py.
SWISS_GERMAN = frozenset(
    "isch nöd nid hüt chli öppis zäme gsi bitzli eifach chunnt luege mitenand gäll grüezi hoi sali "
    "chind chindli chindsgi znüni zvieri".split()
)


def words(text: str | None) -> list[str]:
    text = URL_RE.sub(" ", text or "")
    text = HASHTAG_RE.sub(" ", text)
    text = MENTION_RE.sub(" ", text)
    return [w.lower() for w in WORD_RE.findall(text)]


def detect_language(text: str | None) -> tuple[str, float]:
    """Stopword vote. Returns (ISO 639-1 code or 'und', share of the winning vote)."""
    tokens = words(text)
    if not tokens:
        return "und", 0.0
    scores = {lang: sum(t in vocab for t in tokens) for lang, vocab in STOPWORDS.items()}
    scores["de"] += sum(t in SWISS_GERMAN for t in tokens)
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    (best, top), (_, second) = ranked[0], ranked[1]
    if top < 2 or top == second:
        return "und", 0.0
    return best, round(top / sum(scores.values()), 2)
