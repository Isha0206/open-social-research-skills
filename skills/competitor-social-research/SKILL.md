---
name: competitor-social-research
description: Use when the user wants to research competitors' social media strategy, compare brands or creators, find what content is working in a niche, identify content gaps, or produce a practical social strategy brief from public social data.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); falls back to a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Competitor Social Research

## Overview

Analyze what competitors do on social and what appears to work: profiles, recent posts, outliers,
creator partnerships, ads, and transcripts, combined into a practical brief.

## When to Use

Use this skill when the user asks to:

- compare competitors on Instagram, TikTok, YouTube, or other platforms
- find what content is working in a niche
- benchmark posting frequency, formats, topics, and engagement
- see which creators competitors work with
- identify content gaps or opportunities

## Workflow

1. **Define competitors and platforms.** If only names are given, find the official accounts by web
   search and confirm matches when names are ambiguous.
2. **Profile snapshots.** `socialfetch batch instagram competitors.txt --out results/competitors`
   gives one comparable row per account (followers, engagement, cadence, ad share, formats).
   Use `tiktok`, `youtube` or `bluesky` for other platforms.
3. **Recent content and outliers per competitor:** `socialfetch instagram profile HANDLE -o data/HANDLE.json`,
   then read `outliers` (each account against its own median).
4. **Creator partnerships:** `socialfetch instagram network BRAND` lists creators the brand mentions,
   tags, co-authors with, or is credited by. Check those creators' own posts for the brand.
5. **Ads:** see `ad-library-teardown` (Meta Ad Library API for EU-delivered ads).
6. **Content strategy:** pillars, formats, hook styles, cadence, offers and codes, founder or
   creator faces, community patterns in comments.
7. **Gaps:** topics competitors avoid, formats that overperform but few use, unanswered audience
   questions, weak hooks, platform whitespace.

## Output Format

```markdown
# Competitor Social Research Brief
Data fetched {date}.

## Executive Summary
- Biggest opportunity:
- Competitor to study closest:
- Content format to test first:

## Competitor Snapshot
| Competitor | Platforms | Audience size | Posting cadence | Engagement | Best-performing format | Notes |
|---|---|---:|---|---:|---|---|

## What Is Working
### Competitor A
- Content pillars:
- Outlier examples:
- Creator partners:
- Hooks/formats:

## Cross-Competitor Patterns
1. ...

## Gaps and Opportunities
| Opportunity | Evidence | Suggested test |
|---|---|---|

## Recommended Content Tests
1. ...

## Sources
- [Post/profile/ad](url)
```

## Common Pitfalls

- Do not compare competitors only by follower count. Engagement and lift matter more.
- Do not mix platforms without context. A good Reel and a good YouTube video are different artifacts.
- Do not assume a profile match from a company name.
- Present inferred strategy as inference: "appears to", "suggests".
