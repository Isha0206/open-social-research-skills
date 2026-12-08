---
name: trend-discovery
description: Use when the user wants to discover trending social topics, hashtags, sounds, posts, reels, shorts, creators, or formats in a niche. Gathers public evidence, ranks it, and turns trends into practical content angles.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); trend dashboards via a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Trend Discovery

## Overview

Find trends worth acting on, separating real evidence from vague "this is trending" claims.

## When to Use

Use this skill when the user asks to:

- find trends in a niche or category
- discover trending sounds, hashtags, creators, or videos
- find Reels or Shorts ideas that are working now
- build a weekly trend brief
- decide which formats or angles to jump on

## Sources

| Signal | Route |
|---|---|
| Trending hashtags, sounds, creators by country | browser: TikTok Creative Center (ads.tiktok.com/business/creativecenter), public, no login |
| What is overperforming for niche creators | `socialfetch batch instagram niche_creators.txt --out results/trend` then each account's `outliers` and `top_hashtags` |
| YouTube | `socialfetch youtube search "topic" --limit 30`, channel `--shorts` listings |
| Search interest | browser: Google Trends for the country |
| Reddit, Pinterest | browser |

A free substitute for platform-wide trending feeds: follow 15-30 creators in the niche and look
at what overperforms across several of them in the same weeks. Repeated outliers across accounts
are better evidence than one viral post.

## Workflow

1. Define niche, country or region, platform, and time window.
2. Pull evidence from 2-4 sources.
3. Normalize evidence: URL, creator, metric, lift, date, topic, sound or hashtag.
4. Cluster into trends by topic, format, hook, sound, meme, or audience problem.
5. Rank by evidence strength and relevance, not raw views.
6. Translate each trend into content the user can make.

## Output Format

```markdown
# Trend Discovery Brief: {niche}, {country}, {window}

## Trends Worth Acting On
| Trend | Platforms | Evidence (accounts, lift) | Why it matters | Content angle |
|---|---|---|---|---|

## Sounds / Hashtags / Formats
- ...

## Example Posts to Study
- [hook](url): why it matters

## Content Ideas
1. ...

## Caveats
- Public data only; trend evidence is directional unless repeated across sources.
```

## Common Pitfalls

- Do not call something a trend from one post.
- Do not ignore region. Trends are often country-specific.
- Do not recommend trends that do not fit the brand or audience.
