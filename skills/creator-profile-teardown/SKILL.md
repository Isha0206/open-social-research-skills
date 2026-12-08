---
name: creator-profile-teardown
description: Use when the user wants to analyze a creator, influencer, founder, or brand social account and understand positioning, content pillars, outlier posts, hooks, format choices, audience reaction, commercial patterns, and what can be copied or tested.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); falls back to a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Creator Profile Teardown

## Overview

Create a practical teardown of a creator or brand account. Explain what the account is about, why
the content appears to work, what patterns repeat, how it handles sponsored content, and what the
user should copy, adapt, or avoid.

## When to Use

Use this skill when the user asks to:

- analyze a creator or brand profile
- explain why an account is growing or performing
- compare a creator's sponsored and organic posts
- create a swipe file from one creator
- identify content pillars, hooks, CTAs, and formats

## Workflow

1. **Pull the profile:** `socialfetch instagram profile HANDLE -o data/HANDLE.json`
   (or `tiktok profile`, `youtube channel`). Note `meta.notes` (for example "12 latest posts").
2. **Outliers:** read `outliers`, which compares each post with the account's own median
   (views for video, likes+comments otherwise). Pinned posts are flagged; they are often old hits.
3. **Commercial pattern:** `signals.ad_share`, `ad_posts`, `discount_codes`, `recent_partners`.
   Compare engagement on ad posts with the account's median: does the audience follow the creator
   into sponsored content?
4. **Enrich the best examples:** `socialfetch transcript URL` for videos, comments via
   `youtube comments` or `instagram comments` (session) to see audience reaction.
5. **Positioning:** who the account serves, the promise, recurring topics, voice, links in bio
   (`socialfetch links URL`).
6. **Summarize** lessons and tests.

## Output Format

```markdown
# Creator Profile Teardown: {creator}
Data: {n} recent posts, fetched {date}.

## Positioning
- Who they serve:
- Promise:
- Personality/voice:

## Content Pillars
| Pillar | Evidence | Example posts |
|---|---|---|

## Outlier Posts
| Post | Metric | Lift | Pattern |
|---|---:|---:|---|

## Sponsored Content
- Share of recent posts that are ads, partners, codes:
- Ad posts vs median engagement:

## Hooks and Formats to Steal
- ...

## What Not to Copy
- ...

## Tests for Us
1. ...
```

## Common Pitfalls

- Do not reduce the teardown to a profile summary. Find repeatable mechanics.
- Do not judge from 12 posts as if it were a full history; say the sample size.
- Do not copy personal details or private information.
- Do not assume causation from performance. Say what the evidence suggests.
