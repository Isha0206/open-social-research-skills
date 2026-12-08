---
name: ad-library-teardown
description: Use when the user wants to analyze active ads from the Meta (Facebook/Instagram), Google, LinkedIn or TikTok ad libraries; tear down a competitor's messaging; extract hooks, offers, CTAs, video transcripts, landing page claims, and test ideas from public ads.
license: MIT
compatibility: Meta ads via the official Ad Library API (free, needs META_ACCESS_TOKEN) through socialfetch; other libraries via a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Ad Library Teardown

## Overview

Analyze public ads to understand a competitor's messaging, offers, creative strategy, and testing
angles, as a teardown marketers can act on.

## When to Use

Use this skill when the user asks to:

- analyze a competitor's active ads
- search the Meta, Google, LinkedIn, or TikTok ad libraries
- extract hooks, CTAs, claims, offers, and landing page angles
- compare ad messaging across competitors
- generate ad test ideas from competitor ads

## Data Sources

| Library | Route | Coverage |
|---|---|---|
| Meta (Facebook, Instagram) | `socialfetch meta-ads "brand or terms" --country DE --country AT [--all]` or `--page-id ID` | Official API: every ad that reached the EU (kept a year after its last impression) plus political ads. Needs `META_ACCESS_TOKEN`. |
| Meta, non-EU only (e.g. Switzerland) | browser: facebook.com/ads/library | The website shows active ads in any country. |
| Google | browser: adstransparency.google.com | Search the advertiser, filter by country. |
| LinkedIn | browser: linkedin.com/ad-library | Search by company or keyword. |
| TikTok | browser: library.tiktok.com (EU) and the TikTok Creative Center | |
| Video ad transcripts | `socialfetch transcript URL` when the video URL is public | |

Setting up the Meta token takes a few days the first time (developer account and identity
check). Until then, use the website in the browser.

## Workflow

1. **Find the advertiser:** page name or page id (visible on the brand's Facebook page and in the
   Ad Library website URL).
2. **Fetch active ads.** Capture platform, page, ad id, start date, text, headline, CTA, link, and
   the Ad Library URL (`url` field). The CLI never outputs the access token.
3. **Enrich representative ads:** open the Ad Library URL for creative and landing page; transcribe
   video ads when the video is reachable.
4. **Cluster messaging** by pain point, persona, offer, proof, feature/benefit, objection handled,
   comparison angle, urgency or discount.
5. **Extract swipeable elements:** hooks, headlines, primary text patterns, CTAs, claims, offers.
6. **Recommend tests** based on repeated patterns and gaps.

## Output Format

```markdown
# Ad Library Teardown: {brand}

## Summary
- Ads analyzed: {count} ({libraries}, countries, fetched {date})
- Main positioning:
- Strongest repeated offer:

## Messaging Angles
| Angle | Evidence | Example ads | Notes |
|---|---|---|---|

## Hooks and Headlines Swipe File
- "..."

## Offers and CTAs
| Offer | CTA | Platform | Example |
|---|---|---|---|

## What They Appear to Be Testing
1. ...

## Recommended Tests for Us
1. ...

## Sources
- [Ad](url)
```

## Common Pitfalls

- Do not claim an ad is winning because it is active. Long-running or repeated ads are a signal,
  not proof.
- `eu_total_reach` is reach, not spend or results.
- Do not invent spend, conversion rate, or targeting.
- Remember the API's blind spot: ads shown only outside the EU are missing.
