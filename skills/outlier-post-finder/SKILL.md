---
name: outlier-post-finder
description: Use when the user wants to find posts, videos, reels, shorts, or social content that overperformed versus a creator, brand, or competitor baseline. Finds outliers, explains why they worked, extracts hooks and formats, and produces a practical swipe file.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); falls back to a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Outlier Post Finder

## Overview

Find posts that beat an account's normal performance. Not the highest raw numbers: posts that did
unusually well for that creator or brand, and the repeatable patterns behind them.

`socialfetch` already computes the baseline and lift for every post (`outliers` in its output).

## When to Use

Use this skill when the user asks to:

- find outlier, viral, or top posts, reels, shorts, or TikToks
- analyze why a creator's content is working
- find competitor posts worth learning from
- build a swipe file from high-performing posts

## Data Sources

| Platform | Command | Sample |
|---|---|---|
| Instagram | `socialfetch instagram profile HANDLE` | 12 latest without login; `--posts 50` with a session |
| TikTok | `socialfetch tiktok profile HANDLE --posts 40` | views, likes, comments, shares, saves |
| YouTube | `socialfetch youtube channel HANDLE --posts 40` (add `--shorts` for Shorts) | views per video |
| Bluesky | `socialfetch bluesky profile HANDLE --posts 50` | likes, replies, reposts |
| Details | `socialfetch youtube video URL`, `socialfetch transcript URL` | for the winners |
| Others | browser fallback, then `socialfetch analyze file.json` | see `social-data` |

## Workflow

1. **Clarify scope only if needed:** platforms, handles, window, whether to include transcripts.
2. **Fetch recent posts.** At least 20 when the platform allows; Instagram without login gives 12,
   so label confidence low and offer a session or a second source.
3. **Read the computed baseline.** `outliers.baselines` holds the median per metric: views for
   video, likes+comments for the rest. Medians keep one viral post from distorting the baseline.
   Posts with hidden like counts are left out.
4. **Read the labels:** huge 5x+, strong 2-5x, mild 1.5-2x. `pinned: true` marks old pinned hits.
5. **Enrich the winners:** transcripts for videos, comments for reaction.
6. **Explain why they worked:** hook style, topic, format, emotional trigger, timing, authority,
   debate, comments showing desire or buying intent.

## Output Format

```markdown
# Outlier Posts Report: {creator_or_brand}

## Summary
- Sample: {n} posts from {platforms}, fetched {date}
- Baseline: median {metric} = {value}
- Confidence: High/Medium/Low

## Biggest Outliers
| Rank | Post | Platform | Date | Metric | Lift | Why it likely worked |
|---:|---|---|---|---:|---:|---|

## Repeatable Patterns
1. **Pattern**: evidence and examples.

## Hooks to Steal
- "Exact hook from caption or transcript"

## Content Ideas Based on the Outliers
1. ...

## Notes and Caveats
- Public data only. Small samples are directional.
```

## Common Pitfalls

- Do not call the highest raw-view post the best outlier when comparing accounts of different size.
- Do not mix platforms into one baseline.
- Do not invent transcript quotes. Fetch transcripts or quote visible captions.
- Do not overstate confidence from fewer than 10 posts.
- Do not treat a pinned post from last year as recent performance.
