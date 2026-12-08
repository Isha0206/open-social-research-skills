# Open Social Research Skills

Free, open-source social media research skills for AI agents. Find outlier posts, screen influencers,
mine comments, transcribe videos, tear down competitors and ads, with no paid scraping API.

Every workflow gets its data from **`socialfetch`**, a small Python CLI built on maintained
open-source tools (instaloader, yt-dlp, faster-whisper) and official open APIs, with the agent's
browser as a fallback.

Built by [@Isha0206](https://github.com/Isha0206) with Claude (Anthropic) as coding partner, and
tested on a real 20-creator screening run.

## What you get

**13 agent skills** (Agent Skills format: Claude Code, Cursor, Codex, Gemini CLI and others)

| Skill | Use it when you want to... |
|---|---|
| [`social-data`](skills/social-data/) | Fetch public profiles, posts, comments, transcripts, ads (the data layer the other skills use) |
| [`influencer-prospecting`](skills/influencer-prospecting/) | Build scored, spot-checked creator lists for a niche and market |
| [`audience-research`](skills/audience-research/) | Judge whether a creator reaches your market, with confidence labels |
| [`creator-profile-teardown`](skills/creator-profile-teardown/) | Understand why an account works, including its sponsored content |
| [`outlier-post-finder`](skills/outlier-post-finder/) | Find posts that beat the account's own baseline |
| [`transcript-intelligence`](skills/transcript-intelligence/) | Pull hooks, claims and quotes from video transcripts |
| [`comment-mining`](skills/comment-mining/) | Questions, objections, buying intent and exact audience language |
| [`competitor-social-research`](skills/competitor-social-research/) | Compare competitors' content, cadence, creators and gaps |
| [`ad-library-teardown`](skills/ad-library-teardown/) | Messaging, offers and test ideas from public ad libraries |
| [`trend-discovery`](skills/trend-discovery/) | Trends backed by evidence across several accounts |
| [`social-listening-brief`](skills/social-listening-brief/) | What people say about a brand or topic, with sources |
| [`product-demand-research`](skills/product-demand-research/) | Pain points and demand signals for a product idea |
| [`content-repurposing`](skills/content-repurposing/) | Turn research and transcripts into posts and scripts |

**`socialfetch` CLI** (JSON output for agents and humans)

- Instagram: profile plus the 12 latest posts in one anonymous request; more posts and comments with your own saved session
- TikTok, YouTube (channels, videos, comments, search), Bluesky, link-in-bio pages, Meta Ad Library (official API)
- Transcripts: captions first, otherwise local Whisper (nothing leaves your machine)
- Metrics computed for you: median engagement rate, video view rate, cadence, outliers by lift
- Signals: ad disclosures and paid-partnership labels, discount codes, caption language, brand partners,
  creator-country hints for Switzerland, Germany and Austria (flags, places, domains, currency, regional words, no-ß Swiss spelling)
- Fit scoring from a criteria file, with a reason per criterion and an A/B/C tier
- `batch` screening into CSV and JSONL that resumes after a rate limit
- Local cache, polite rate limiting across processes, JSON errors with exit codes agents can act on

## Install

```bash
# CLI (Python 3.11+), all extras
pip install "socialfetch[all] @ git+https://github.com/Isha0206/open-social-research-skills"
socialfetch doctor

# Skills
npx skills add Isha0206/open-social-research-skills
# or copy the skills/ folder into your project's .claude/skills/
```

Extras: `instagram` (instaloader: fallback route and logged-in depth), `video` (yt-dlp with
browser-like TLS and the Deno runtime it needs for YouTube), `transcribe` (faster-whisper).
The core install already covers Instagram profiles, Bluesky and link pages.

## Quick start

```bash
socialfetch instagram profile @some.creator --criteria examples/criteria.example.toml
socialfetch instagram network @some.creator             # who they tag, mention and collaborate with
socialfetch batch instagram handles.txt --criteria my-criteria.toml --out results/screen
socialfetch youtube channel @somechannel --posts 40
socialfetch transcript "https://www.youtube.com/watch?v=..." --lang de
socialfetch links https://linktr.ee/some.creator
socialfetch analyze data-read-in-browser.json --criteria my-criteria.toml
```

Then ask your agent things like:

```text
Screen these 40 Instagram handles against our criteria and give me the top 15 with a reason each.
Find outlier reels for @some.creator and explain the hooks.
Which creators does @some.brand work with, and how do their sponsored posts perform?
```

## What it covers

| Capability | Support |
|---|---|
| Instagram profile and recent posts | 12 posts without login, more with your own session |
| Instagram comments | with your session; browser otherwise |
| TikTok profile and videos | yes |
| TikTok comments | browser |
| YouTube channels, videos, comments, search | yes |
| Transcripts (Reels, TikTok, Shorts, YouTube) | captions, or local Whisper |
| Meta Ad Library | official API for ads that reached the EU; browser for others |
| Google and LinkedIn ad libraries | browser |
| Reddit, X, LinkedIn, Facebook, Threads, Pinterest, Twitch | browser |
| Bluesky | yes, official API |
| Link-in-bio pages | any page |
| Audience demographics | not available; creator country and language hints only |
| Metrics, outliers, fit scoring | built in and tested |
| Cost | free; you pay in rate limits and maintenance |

## Trade-offs, honestly

- **Rate limits.** Anonymous Instagram tolerates roughly one request every 15-30 seconds. The CLI
  waits for you and caches results for 24 hours, so screening 40 creators takes about ten minutes.
  Paid APIs exist largely to sell you residential proxies and speed.
- **Breakage.** Platforms change. The CLI delegates the fragile parts to instaloader and yt-dlp,
  which communities update within days: `pip install -U instaloader yt-dlp` fixes most problems.
- **No audience data.** Audience age and country splits are not public anywhere; paid tools model
  them. Ask creators for a screenshot of their insights.
- **Reddit** shut off anonymous API access in May 2026 and gates new API keys behind manual
  approval, so Reddit goes through the browser.

## Responsible use

Public data only: no private accounts, no bypassing login walls. Keep volumes human-scale.
Automated collection may conflict with platform terms; using a logged-in session risks that
account. Creator data is personal data under GDPR and the Swiss FADP, so collect what the task
needs. `results/` and `data/` are git-ignored to keep fetched data out of public repositories.

## Development

```bash
pip install -e ".[dev,instagram,video]"
pytest                      # no network needed: fixtures plus contract tests against real instaloader and yt-dlp
ruff check src tests
python scripts/validate-skills.py
```

Layout: `src/socialfetch/` (CLI, backends, analysis, scoring), `skills/` (SKILL.md files),
`examples/` (criteria and handle list templates), `tests/` (fixtures are synthetic, with
fictional `example.*` accounts).

## Credits

Some skill workflows are adapted from MIT-licensed work; the original copyright notice is kept in
[LICENSE](LICENSE).
Built on [instaloader](https://github.com/instaloader/instaloader) (MIT), [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) and [curl_cffi](https://github.com/lexiforest/curl_cffi) (MIT).
Not affiliated with or endorsed by any social media platform.
