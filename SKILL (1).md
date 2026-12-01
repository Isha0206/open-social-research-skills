---
name: social-data
description: >-
  Fetch public social media data for free with the open-source socialfetch CLI: Instagram, TikTok,
  YouTube and Bluesky profiles, posts, reels, comments and engagement; link-in-bio pages; video
  transcripts; the Meta Ad Library. Falls back to a browser tool for platforms the CLI does not cover.
  Use when the user asks to look up, fetch, scrape or check a social profile, follower count, posts,
  comments, transcripts or ads, or when another research skill needs live social data.
license: MIT
compatibility: Needs Python 3.11+ and the socialfetch CLI from this repository; a browser tool for the fallback.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  replaces: scrapecreators-api (paid) from ScrapeCreators/social-media-research-skills
---

# Social Data (free, open-source data layer)

Public social data without a paid API. Two routes, in this order:

1. **`socialfetch` CLI**: structured JSON, metrics computed for you, cached locally, rate-limited.
2. **Browser fallback**: the agent's browser tool (for example Claude in Chrome) on the public page,
   for platforms the CLI does not cover or when a platform blocks the CLI.

## Setup check

Run `socialfetch doctor` once per session. It lists installed extras, login state and coverage.
If `socialfetch` is missing:

```bash
pip install "socialfetch[all] @ git+https://github.com/Isha0206/open-social-research-skills"
```

Extras: `instagram` (instaloader fallback, logged-in depth), `video` (yt-dlp for TikTok/YouTube),
`transcribe` (local Whisper). Without extras, Instagram profiles, Bluesky and link pages still work.

## Route the request

| Need | Command | Notes |
|---|---|---|
| Instagram profile, 12 latest posts, metrics | `socialfetch instagram profile HANDLE` | no login needed |
| More Instagram posts | `socialfetch instagram profile HANDLE --posts 50` | needs `SOCIALFETCH_IG_SESSION_USER` (see below) |
| Instagram comments | `socialfetch instagram comments POST_URL --limit 200` | needs a saved session |
| Related accounts (discovery) | `socialfetch instagram network HANDLE` | mentions, tags, collabs, sponsors |
| TikTok profile and videos | `socialfetch tiktok profile HANDLE --posts 30` | `video` extra |
| YouTube channel | `socialfetch youtube channel HANDLE [--shorts]` | listings carry views only |
| YouTube video details | `socialfetch youtube video URL` | likes, comment count, tags |
| YouTube comments | `socialfetch youtube comments URL --limit 200` | |
| YouTube search | `socialfetch youtube search "query" --limit 20` | |
| Bluesky | `socialfetch bluesky profile HANDLE` | official open API |
| Link-in-bio page | `socialfetch links URL` | outbound links, public contact email |
| Transcript of any public video | `socialfetch transcript URL --lang de` | captions first, else local Whisper |
| Meta ads that reached the EU | `socialfetch meta-ads "terms" --country DE --country AT` | needs `META_ACCESS_TOKEN` |
| Screen a list of handles | `socialfetch batch instagram handles.txt --criteria crit.toml --out results/run` | resumable JSONL + CSV |
| Score data read in a browser | `socialfetch analyze file.json --criteria crit.toml` | same metrics and fit |

Handles may be given as `name`, `@name` or a profile URL. Add `--criteria FILE` (TOML, see
`examples/criteria.example.toml`) to get a `fit` score with reasons and an A/B/C tier, and
`--keywords "a,b"` for niche matching. Use `-o data/HANDLE.json` to save the full JSON and print
only a summary: it keeps large post lists out of the conversation.

## Read the output

- `profile`: followers, bio, links, category, account type.
- `metrics`: `engagement_rate_median` (median likes+comments over followers), `video_view_rate_median`,
  `posts_per_week`, `days_since_last_post`, `hidden_like_counts`, `confidence` (from sample size).
- `signals`: `ad_share` (ad disclosures or paid-partnership labels), `ad_engagement_ratio` (ad posts'
  median engagement over the other posts'), `discount_codes`, `languages`,
  `geo` (best guess CH/DE/AT with evidence), `recent_partners`, `top_hashtags`, `niche`.
- `outliers`: posts beating the account's own median, with lift and label.
- `meta`: `source`, `fetched_at`, `notes`. Cite source and date; pass notes on as caveats.

`geo` describes where the creator appears to be based, from flags, places, domains, currency and
regional words. It is a heuristic, not audience data. Say so when you use it.

## When a command fails

Errors are JSON on stderr with an exit code:

| Exit | `error` | Do this |
|---|---|---|
| 3 | `not_found` | Check the spelling; search the web for the right handle. |
| 4 | `rate_limited`, `login_required`, `blocked` | Do not retry in a loop. Use the browser fallback for this item. A batch resumes when re-run later. |
| 5 | `missing_dependency` | Run the `pip install` in the hint, or use the browser fallback. |
| 2 | `config_error` | Fix the arguments or environment as the hint says. |
| 1 | `network_error` | Connection problem; retry once. |

## Browser fallback protocol

1. Open the public profile or post URL in the browser tool.
2. Read the numbers as displayed. Convert "24,5K" or "24.5K" to 24500 and note they are rounded.
3. Write what you read as JSON: `{"profile": {"platform", "handle", "followers", "bio"}, "posts": [{"url", "likes", "comments", "views", "caption", "timestamp"}], "meta": {"source": "browser: URL", "fetched_at": "ISO date"}}`.
4. Run `socialfetch analyze that.json` to get the same metrics, signals and fit as CLI data.
5. Label these figures as read from the page in the final output.

Browser-only today: Reddit (anonymous JSON access was shut off in May 2026; new API access needs
Reddit's approval), X/Twitter, LinkedIn, Facebook pages and groups, Threads, Pinterest, Instagram
search and hashtag pages, Google Ads Transparency Center, LinkedIn Ad Library, TikTok Creative
Center trends, and TikTok comments.

## Optional Instagram login

Anonymous access returns 12 posts per profile and no comments. For more, the user can save a
session with their own browser login (a secondary account is safer):

```bash
pip install "instaloader[browser_cookie3]"
instaloader --load-cookies chrome        # after logging in to instagram.com in Chrome
export SOCIALFETCH_IG_SESSION_USER=that_username
```

Only do this if the user asks for it. Automated access with a login carries a risk of the
account being restricted.

## Ground rules

- Public data only. Never try to see private accounts or bypass a login wall.
- Keep volume human-scale: dozens of profiles per session, not thousands. The CLI spaces requests
  (about 15 s apart for anonymous Instagram); do not run several instances in parallel.
- Platform terms may restrict automated collection; that is the user's call. Creator data is
  personal data under GDPR and the Swiss FADP: collect what the task needs and keep it out of
  public places.
- Numbers change daily. State `fetched_at`, and spot-check the top results in a browser before
  calling them final.
