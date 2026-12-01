"""socialfetch command line.

JSON goes to stdout (indented on a terminal, compact when piped to an agent). Errors go to stderr as
JSON with a stable code and exit status: 2 config, 3 not found, 4 blocked/rate-limited/login wall,
5 missing optional dependency, 1 anything else.
"""

from __future__ import annotations

import argparse
import json
import os
import platform as pyplatform
import shutil
import sys
from collections.abc import Callable
from dataclasses import asdict
from importlib import metadata
from pathlib import Path

from socialfetch import __version__, export
from socialfetch.analysis import analyze, network
from socialfetch.backends import bluesky, instagram, links, meta_ads, tiktok, youtube
from socialfetch.cache import Cache
from socialfetch.errors import Blocked, ConfigError, NotFound, SocialFetchError
from socialfetch.models import Bundle
from socialfetch.net import HttpClient, data_dir
from socialfetch.scoring import Criteria, load_criteria, score
from socialfetch.text import normalize_handle

PROFILE_PLATFORMS = ("instagram", "tiktok", "youtube", "bluesky")
DEFAULT_POSTS = {"instagram": 12, "tiktok": 30, "youtube": 30, "bluesky": 30}


class Context:
    def __init__(self, args: argparse.Namespace):
        self.args = args
        self.cache = Cache(ttl_hours=args.cache_ttl, mode=args.cache)
        self._http: HttpClient | None = None
        self.criteria: Criteria | None = (
            load_criteria(args.criteria) if getattr(args, "criteria", None) else None
        )
        extra = [k.strip() for k in (getattr(args, "keywords", None) or "").split(",") if k.strip()]
        self.keywords = list(dict.fromkeys([*(self.criteria.keywords if self.criteria else []), *extra]))

    @property
    def http(self) -> HttpClient:
        if self._http is None:
            self._http = HttpClient(delay=self.args.delay)
        return self._http

    def cached(self, key: str, produce: Callable[[], dict]) -> dict:
        if (hit := self.cache.get(key)) is not None:
            return hit
        value = produce()
        self.cache.set(key, value)
        return value


# --- shared helpers -------------------------------------------------------------------------------


def emit(obj, args: argparse.Namespace) -> None:
    pretty = args.pretty or sys.stdout.isatty()
    text = json.dumps(obj, ensure_ascii=False, indent=2 if pretty else None, default=str)
    output = getattr(args, "output", None)
    if output and isinstance(obj, dict) and "profile" in obj:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        obj = {**summarize(obj), "saved_to": str(output)}
        text = json.dumps(obj, ensure_ascii=False, indent=2 if pretty else None, default=str)
    elif output:
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        text = json.dumps({"saved_to": str(output)})
    sys.stdout.write(text + "\n")


def summarize(result: dict) -> dict:
    """The parts of a profile result worth reading first; the full data stays in the -o file."""
    out = {k: result[k] for k in ("profile", "fit", "metrics") if k in result}
    signals = dict(result.get("signals") or {})
    signals.pop("ad_posts", None)
    out["signals"] = signals
    out["top_outliers"] = (result.get("outliers") or {}).get("outliers", [])[:5]
    out["meta"] = result.get("meta")
    return out


def fetch_bundle(ctx: Context, platform: str, handle: str, posts: int) -> Bundle:
    shorts = bool(getattr(ctx.args, "shorts", False))
    session = os.environ.get(instagram.SESSION_ENV, "") if platform == "instagram" else ""
    key = f"bundle:{platform}:{normalize_handle(handle).lower()}:{posts}:{shorts}:{session}"
    if (hit := ctx.cache.get(key)) is not None:
        bundle = Bundle.from_dict(hit)
        bundle.notes.append("served from local cache")
        return bundle
    if platform == "instagram":
        bundle = instagram.fetch_profile(handle, http=ctx.http, posts=posts)
    elif platform == "tiktok":
        bundle = tiktok.fetch_profile(handle, http=ctx.http, posts=posts)
    elif platform == "youtube":
        bundle = youtube.fetch_channel(handle, limit=posts, shorts=shorts, http=ctx.http)
    elif platform == "bluesky":
        bundle = bluesky.fetch_profile(handle, http=ctx.http, posts=posts)
    else:
        raise ConfigError(f"Unsupported platform: {platform}", hint=f"One of {', '.join(PROFILE_PLATFORMS)}")
    ctx.cache.set(key, bundle.to_dict())
    return bundle


def build_result(ctx: Context, bundle: Bundle, include_posts: bool = True) -> dict:
    data = bundle.to_dict()
    analysis = analyze(bundle, keywords=ctx.keywords)
    out: dict = {"profile": data["profile"]}
    if ctx.criteria:
        out["fit"] = score(ctx.criteria, bundle, analysis)
    out.update(analysis)
    if include_posts:
        out["posts"] = data["posts"]
    out["meta"] = data["meta"]
    return out


def _posts(args, platform: str) -> int:
    return args.posts if args.posts else DEFAULT_POSTS[platform]


# --- commands --------------------------------------------------------------------------------------


def cmd_profile(ctx: Context) -> int:
    a = ctx.args
    bundle = fetch_bundle(ctx, a.platform, a.handle, _posts(a, a.platform))
    result = build_result(ctx, bundle, include_posts=not a.summary)
    emit(summarize(result) if a.summary else result, a)
    return 0


def cmd_network(ctx: Context) -> int:
    a = ctx.args
    bundle = fetch_bundle(ctx, "instagram", a.handle, _posts(a, "instagram"))
    emit(
        {
            "handle": bundle.profile.handle if bundle.profile else a.handle,
            "posts_scanned": len(bundle.posts),
            "candidates": network(bundle.profile, bundle.posts, limit=a.limit),
            "note": "Accounts mentioned, tagged, co-authored or credited as sponsor in recent posts. "
            "High in_ad_posts usually means a brand; the rest are often peer creators. "
            "Screen candidates with `socialfetch batch`.",
            "meta": bundle.to_dict()["meta"],
        },
        a,
    )
    return 0


def cmd_ig_comments(ctx: Context) -> int:
    a = ctx.args
    data = ctx.cached(
        f"comments:instagram:{a.url}:{a.limit}",
        lambda: {"comments": [asdict(c) for c in instagram.fetch_comments(a.url, limit=a.limit)]},
    )
    emit({"url": a.url, "count": len(data["comments"]), **data}, a)
    return 0


def cmd_yt_video(ctx: Context) -> int:
    emit(
        ctx.cached(
            f"yt:video:{ctx.args.url}", lambda: asdict(youtube.fetch_video(ctx.args.url, http=ctx.http))
        ),
        ctx.args,
    )
    return 0


def cmd_yt_comments(ctx: Context) -> int:
    a = ctx.args
    data = ctx.cached(
        f"comments:youtube:{a.url}:{a.limit}",
        lambda: {
            "comments": [asdict(c) for c in youtube.fetch_comments(a.url, limit=a.limit, http=ctx.http)]
        },
    )
    emit({"url": a.url, "count": len(data["comments"]), **data}, a)
    return 0


def cmd_yt_search(ctx: Context) -> int:
    a = ctx.args
    data = ctx.cached(
        f"yt:search:{a.query}:{a.limit}",
        lambda: {"results": [asdict(p) for p in youtube.search(a.query, limit=a.limit, http=ctx.http)]},
    )
    emit({"query": a.query, **data}, a)
    return 0


def cmd_links(ctx: Context) -> int:
    emit(
        ctx.cached(f"links:{ctx.args.url}", lambda: links.fetch_links(ctx.args.url, http=ctx.http)), ctx.args
    )
    return 0


def cmd_transcript(ctx: Context) -> int:
    from socialfetch.transcribe import transcript

    a = ctx.args
    key = f"transcript:{a.url}:{a.lang}:{a.model}:{not a.no_captions}"
    emit(
        ctx.cached(
            key,
            lambda: transcript(a.url, http=ctx.http, lang=a.lang, model=a.model, captions=not a.no_captions),
        ),
        a,
    )
    return 0


def cmd_meta_ads(ctx: Context) -> int:
    a = ctx.args
    countries = a.country or ["DE", "AT"]
    status = "ALL" if a.all else "ACTIVE"
    key = f"meta-ads:{a.terms}:{a.page_id}:{countries}:{status}:{a.limit}"
    data = ctx.cached(
        key,
        lambda: {
            "ads": meta_ads.search_ads(
                http=ctx.http,
                terms=a.terms,
                page_ids=a.page_id,
                countries=countries,
                status=status,
                limit=a.limit,
            )
        },
    )
    emit(
        {
            "terms": a.terms,
            "countries": countries,
            "status": status,
            "count": len(data["ads"]),
            **data,
            "note": "Ads that never reached the EU (e.g. Switzerland-only) are not in the API.",
        },
        a,
    )
    return 0


def read_handles(path: str) -> list[str]:
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except FileNotFoundError as exc:
        raise ConfigError(f"Handle list not found: {path}") from exc
    handles = [
        normalize_handle(ln.split(",")[0]) for ln in lines if ln.strip() and not ln.lstrip().startswith("#")
    ]
    return list(dict.fromkeys(h.lower() for h in handles if h))


def cmd_batch(ctx: Context) -> int:
    a = ctx.args
    handles = read_handles(a.file)
    prefix = Path(a.out)
    jsonl, csv_path = prefix.with_suffix(".jsonl"), prefix.with_suffix(".csv")
    existing = export.read_jsonl(jsonl)
    done = {
        (r.get("profile") or {}).get("handle") or r.get("handle")
        for r in existing
        if r.get("error") != "blocked"
    }
    posts = _posts(a, a.platform)
    errors, stopped_at, fetched = [], None, 0
    for i, handle in enumerate(handles, 1):
        if handle in done:
            continue
        try:
            record = build_result(
                ctx, fetch_bundle(ctx, a.platform, handle, posts), include_posts=not a.no_posts
            )
            fit = record.get("fit") or {}
            print(
                f"[{i}/{len(handles)}] @{handle}: {record['profile'].get('followers')} followers"
                + (f", fit {fit.get('score')} ({fit.get('tier')})" if fit else ""),
                file=sys.stderr,
            )
            fetched += 1
        except NotFound:
            record = {"platform": a.platform, "handle": handle, "error": "not_found"}
            errors.append(record)
            print(f"[{i}/{len(handles)}] @{handle}: not found", file=sys.stderr)
        except Blocked as exc:
            stopped_at = handle
            print(f"[{i}/{len(handles)}] @{handle}: {exc.code}, stopping. {exc.hint or ''}", file=sys.stderr)
            break
        except SocialFetchError as exc:
            # One bad profile must not lose the run: report it, keep it out of the JSONL so a
            # re-run retries it, and carry on.
            errors.append({"platform": a.platform, "handle": handle, "error": exc.code, "message": exc.message})
            print(f"[{i}/{len(handles)}] @{handle}: {exc.code}, skipped ({exc.message})", file=sys.stderr)
            continue
        export.append_jsonl(jsonl, record)
    latest: dict = {}
    for r in export.read_jsonl(jsonl):  # a handle written twice (older versions) keeps its newest record
        latest[(r.get("profile") or {}).get("handle") or r.get("handle")] = r
    results = list(latest.values())
    export.write_csv(csv_path, results)
    ranked = sorted(
        (r for r in results if "profile" in r),
        key=lambda r: ((r.get("fit") or {}).get("score") or -1, r["profile"].get("followers") or 0),
        reverse=True,
    )
    summary = {
        "platform": a.platform,
        "handles": len(handles),
        "fetched_now": fetched,
        "already_done": len([h for h in handles if h in done]),
        "errors": errors,
        "stopped_early_at": stopped_at,
        "resume": f"Re-run the same command later to continue from @{stopped_at}." if stopped_at else None,
        "jsonl": str(jsonl),
        "csv": str(csv_path),
        "top": [
            {
                "handle": r["profile"]["handle"],
                "followers": r["profile"].get("followers"),
                "engagement_rate_median": (r.get("metrics") or {}).get("engagement_rate_median"),
                "fit": (r.get("fit") or {}).get("score"),
                "tier": (r.get("fit") or {}).get("tier"),
            }
            for r in ranked[:10]
        ],
    }
    sys.stdout.write(
        json.dumps(summary, ensure_ascii=False, indent=2 if (a.pretty or sys.stdout.isatty()) else None)
        + "\n"
    )
    return 4 if stopped_at else 0


def cmd_analyze(ctx: Context) -> int:
    a = ctx.args
    try:
        data = json.loads(Path(a.file).read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ConfigError(f"File not found: {a.file}") from exc
    except ValueError as exc:
        raise ConfigError(f"Not valid JSON: {a.file}: {exc}") from exc
    emit(build_result(ctx, Bundle.from_dict(data), include_posts=not a.summary), a)
    return 0


def _version(dist: str) -> str | None:
    try:
        return metadata.version(dist)
    except metadata.PackageNotFoundError:
        return None


def cmd_doctor(ctx: Context) -> int:
    ig_user = os.environ.get(instagram.SESSION_ENV)
    session_file = None
    if ig_user and _version("instaloader"):
        from instaloader.instaloader import get_default_session_filename

        session_file = Path(get_default_session_filename(ig_user)).exists()
    emit(
        {
            "socialfetch": __version__,
            "python": pyplatform.python_version(),
            "optional": {d: _version(d) for d in ("instaloader", "yt-dlp", "curl-cffi", "faster-whisper")},
            "deno_for_youtube": bool(shutil.which("deno") or _version("deno")),
            "instagram_session": {"user": ig_user, "session_file_found": session_file},
            "cookies_from_browser": os.environ.get("SOCIALFETCH_COOKIES_FROM_BROWSER"),
            "meta_access_token_set": bool(os.environ.get(meta_ads.TOKEN_ENV)),
            "cache_dir": str(data_dir()),
            "coverage": {
                "instagram": "profile + 12 latest posts (no login); more posts and comments with a saved session",
                "tiktok": "profile + recent videos (needs [video] extra); comments via browser only",
                "youtube": "channel, videos, video details, comments, search (needs [video] extra)",
                "bluesky": "profile + posts (official API)",
                "links": "link-in-bio pages",
                "transcripts": "captions, else local Whisper (needs [video,transcribe])",
                "meta_ads": "official Ad Library API, EU-reached ads (needs META_ACCESS_TOKEN)",
                "browser_only": "Reddit, X, LinkedIn, Facebook pages, Threads, Pinterest, Google/LinkedIn/TikTok ad libraries",
            },
        },
        ctx.args,
    )
    return 0


# --- argument parsing ------------------------------------------------------------------------------


def _profile_options(p: argparse.ArgumentParser) -> None:
    p.add_argument("--posts", type=int, help="recent posts to analyze (Instagram without login: max 12)")
    p.add_argument("--criteria", help="TOML file with fit criteria; adds a 'fit' score and A/B/C tier")
    p.add_argument("--keywords", help="comma-separated niche keywords (substring match)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="socialfetch", description=__doc__.split("\n\n")[0])
    parser.add_argument("--version", action="version", version=f"socialfetch {__version__}")
    parser.add_argument(
        "--delay", type=float, help="seconds between requests to the same host (overrides defaults)"
    )
    parser.add_argument("--cache", choices=("on", "refresh", "off"), default="on", help="local result cache")
    parser.add_argument("--cache-ttl", type=float, default=24.0, help="cache lifetime in hours (default 24)")
    parser.add_argument("--pretty", action="store_true", help="indent JSON even when piped")
    parser.add_argument("-o", "--output", help="save full JSON to this file and print a summary")
    sub = parser.add_subparsers(dest="command", required=True)

    platform_actions = {}
    for name in PROFILE_PLATFORMS:
        plat = sub.add_parser(name, help=f"{name} data")
        actions = plat.add_subparsers(dest="action", required=True)
        platform_actions[name] = actions
        label = "channel" if name == "youtube" else "profile"
        prof = actions.add_parser(label, help="profile, recent posts, metrics and signals")
        prof.add_argument("handle", help="handle, @handle or profile URL")
        _profile_options(prof)
        prof.add_argument("--summary", action="store_true", help="omit the per-post list")
        if name == "youtube":
            prof.add_argument(
                "--shorts", action="store_true", help="analyze the Shorts tab instead of Videos"
            )
        prof.set_defaults(func=cmd_profile, platform=name)

    ig = platform_actions["instagram"]
    net = ig.add_parser("network", help="accounts a creator mentions, tags or collaborates with (discovery)")
    net.add_argument("handle")
    net.add_argument("--posts", type=int)
    net.add_argument("--limit", type=int, default=30)
    net.set_defaults(func=cmd_network)
    com = ig.add_parser("comments", help="comments on a post (needs a saved Instagram session)")
    com.add_argument("url")
    com.add_argument("--limit", type=int, default=200)
    com.set_defaults(func=cmd_ig_comments)

    yt = platform_actions["youtube"]
    vid = yt.add_parser("video", help="one video's details (likes, comments, tags, description)")
    vid.add_argument("url")
    vid.set_defaults(func=cmd_yt_video)
    ytc = yt.add_parser("comments", help="top comments on a video")
    ytc.add_argument("url")
    ytc.add_argument("--limit", type=int, default=200)
    ytc.set_defaults(func=cmd_yt_comments)
    yts = yt.add_parser("search", help="search YouTube videos")
    yts.add_argument("query")
    yts.add_argument("--limit", type=int, default=20)
    yts.set_defaults(func=cmd_yt_search)

    lk = sub.add_parser("links", help="outbound links and public contact on a link-in-bio page")
    lk.add_argument("url")
    lk.set_defaults(func=cmd_links)

    tr = sub.add_parser("transcript", help="captions or local Whisper transcript of a public video")
    tr.add_argument("url")
    tr.add_argument("--lang", help="language code, e.g. de")
    tr.add_argument("--model", default="small", help="Whisper model: tiny, base, small, medium, large-v3")
    tr.add_argument("--no-captions", action="store_true", help="skip captions and always transcribe audio")
    tr.set_defaults(func=cmd_transcript)

    ads = sub.add_parser("meta-ads", help="search Meta's official Ad Library API (needs META_ACCESS_TOKEN)")
    ads.add_argument("terms", nargs="?", help="search terms")
    ads.add_argument("--page-id", action="append", help="limit to a Facebook page id (repeatable)")
    ads.add_argument(
        "--country", action="append", help="ISO country the ad reached (repeatable, default DE AT)"
    )
    ads.add_argument("--all", action="store_true", help="include inactive ads")
    ads.add_argument("--limit", type=int, default=50)
    ads.set_defaults(func=cmd_meta_ads)

    bat = sub.add_parser("batch", help="screen a list of handles into JSONL + CSV (resumable)")
    bat.add_argument("platform", choices=PROFILE_PLATFORMS)
    bat.add_argument("file", help="text file, one handle or profile URL per line")
    bat.add_argument("--out", default="socialfetch-batch", help="output path prefix (writes .jsonl and .csv)")
    bat.add_argument("--no-posts", action="store_true", help="keep per-post data out of the JSONL")
    _profile_options(bat)
    bat.set_defaults(func=cmd_batch)

    an = sub.add_parser("analyze", help="metrics/signals/fit for a saved or hand-written profile JSON")
    an.add_argument("file")
    an.add_argument("--summary", action="store_true")
    _profile_options(an)
    an.set_defaults(func=cmd_analyze)

    doc = sub.add_parser("doctor", help="show installed extras, login state and coverage")
    doc.set_defaults(func=cmd_doctor)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(Context(args)) or 0
    except SocialFetchError as exc:
        print(json.dumps(exc.to_dict(), ensure_ascii=False), file=sys.stderr)
        return exc.exit_code
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
