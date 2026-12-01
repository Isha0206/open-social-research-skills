"""Platform-agnostic records. Every backend normalizes into these so analysis code never sees raw platform JSON."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field, fields
from datetime import UTC, datetime

VIDEO_TYPES = {"video", "reel", "short"}


def utc_iso(ts: float | int | datetime | None) -> str | None:
    if ts is None:
        return None
    if isinstance(ts, datetime):
        dt = ts if ts.tzinfo else ts.replace(tzinfo=UTC)
    else:
        dt = datetime.fromtimestamp(float(ts), tz=UTC)
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def now_iso() -> str:
    return utc_iso(datetime.now(UTC))  # type: ignore[return-value]


@dataclass
class Post:
    platform: str
    id: str
    url: str
    type: str  # image | carousel | video | reel | short | text
    author: str | None = None
    timestamp: str | None = None  # ISO 8601, UTC
    caption: str = ""
    title: str | None = None
    likes: int | None = None
    comments: int | None = None
    views: int | None = None
    shares: int | None = None
    saves: int | None = None
    duration_s: float | None = None
    hashtags: list[str] = field(default_factory=list)
    mentions: list[str] = field(default_factory=list)
    tagged: list[str] = field(default_factory=list)
    coauthors: list[str] = field(default_factory=list)
    sponsors: list[str] = field(default_factory=list)  # brands named in the platform's paid-partnership label
    location: str | None = None
    paid_partnership: bool | None = None  # platform's own "paid partnership" label; None = unknown
    pinned: bool | None = None

    @property
    def is_video(self) -> bool:
        return self.type in VIDEO_TYPES

    @property
    def engagement(self) -> int | None:
        """Likes + comments. Unknown when likes are hidden: counting them as 0 would drag baselines down."""
        if self.likes is None:
            return None
        return self.likes + (self.comments or 0)


@dataclass
class Profile:
    platform: str
    handle: str
    url: str
    name: str | None = None
    bio: str = ""
    followers: int | None = None
    following: int | None = None
    posts_count: int | None = None
    verified: bool | None = None
    private: bool | None = None
    business: bool | None = None
    category: str | None = None
    external_links: list[str] = field(default_factory=list)
    extra: dict = field(default_factory=dict)


@dataclass
class Comment:
    platform: str
    post_url: str
    id: str
    text: str
    author: str | None = None
    likes: int | None = None
    timestamp: str | None = None
    parent_id: str | None = None


@dataclass
class Bundle:
    """What a fetch returns: a profile (optional), its posts, and provenance."""

    profile: Profile | None
    posts: list[Post]
    source: str
    fetched_at: str = field(default_factory=now_iso)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "profile": asdict(self.profile) if self.profile else None,
            "posts": [asdict(p) for p in self.posts],
            "meta": {"source": self.source, "fetched_at": self.fetched_at, "notes": list(self.notes)},
        }

    @classmethod
    def from_dict(cls, data: dict) -> Bundle:
        """Tolerant loader: also accepts hand-written JSON, e.g. numbers an agent read off a page in a browser."""
        meta = data.get("meta") or {}
        prof = data.get("profile")
        profile = (
            Profile(**_known(Profile, {"platform": "unknown", "handle": "", "url": "", **prof}))
            if prof
            else None
        )
        platform = profile.platform if profile else "unknown"
        posts = []
        for i, raw in enumerate(data.get("posts") or []):
            raw = {"platform": platform, "type": "image", **raw}
            raw.setdefault("url", "")
            raw.setdefault("id", raw["url"] or str(i))
            posts.append(Post(**_known(Post, raw)))
        return cls(
            profile=profile,
            posts=posts,
            source=meta.get("source", "manual"),
            fetched_at=meta.get("fetched_at") or now_iso(),
            notes=list(meta.get("notes") or []),
        )


def _known(kind: type, raw: dict) -> dict:
    names = {f.name for f in fields(kind)}
    return {k: v for k, v in raw.items() if k in names}
