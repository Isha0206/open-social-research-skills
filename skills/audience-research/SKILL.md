---
name: audience-research
description: Use when the user wants to evaluate a creator, influencer, or brand audience using public profile signals, caption and comment language, location signals, and content fit. Helps judge sponsorship and market fit, with confidence labels.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); falls back to a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Audience Research

## Overview

Judge whether a creator or account reaches the right audience, using only what is public.
Platforms do not publish audience demographics; paid tools estimate them. This skill works from
observable evidence and labels its confidence.

## When to Use

Use this skill when the user asks to:

- check if a creator's audience fits a market or country
- compare audience fit across creators
- find country-specific or language-specific creators
- evaluate sponsorship or influencer opportunities
- understand who appears to engage with an account

## Evidence and Where It Comes From

| Signal | Command | Field |
|---|---|---|
| Creator location | `socialfetch instagram profile HANDLE` | `signals.geo` (flags, places, domains, currency, regional words, ß usage) |
| Caption language | same | `signals.languages`, `signals.bio_language` |
| Post locations | same | `posts[].location` |
| Commenter language and intent | `socialfetch youtube comments URL`, `socialfetch instagram comments URL` (session) | comment text |
| Link and shop domains | `socialfetch links BIO_URL` | `.ch`, `.de`, `.at` shops, affiliate links |
| Content topics | profile posts | `signals.top_hashtags`, `signals.niche` |
| Audience activity | profile | `metrics.engagement_rate_median`, `comments_per_100_likes` |

For TikTok and YouTube use the matching `profile` or `channel` command. Where the CLI is blocked,
read the page in a browser and run `socialfetch analyze`.

## Workflow

1. Pull the profile with `--keywords` for the niche.
2. Read `signals.geo` evidence and `signals.languages`. Strong: flags, home city, local domains,
   regional vocabulary, local currency. Weak: one place name in a caption.
3. When fit matters, sample comments on 2-3 recent posts. Commenter language and the questions
   people ask say more about the audience than the creator's bio.
4. Score audience fit against the target market and label confidence by evidence strength.
5. Name what would raise confidence (for example the creator's own audience insights screenshot).

## Output Format

```markdown
# Audience Research: {creator}

## Fit Summary
- Target market:
- Fit: High/Medium/Low
- Confidence: High/Medium/Low (why)

## Evidence
| Signal | Evidence | Source |
|---|---|---|

## Audience Notes
- Geography (creator):
- Language:
- Niche/content fit:
- Comment quality:

## Sponsorship Recommendation
- Good fit / Maybe / Poor fit
- Why:
- To confirm: ask the creator for a screenshot of audience country and age split.
```

## Common Pitfalls

- Do not infer exact demographics from vibes. Use evidence and label assumptions.
- Do not present creator location as audience location. For big or English-language accounts the
  audience is often international.
- Do not ignore mismatch between creator location and the language of comments.
- Do not overpromise audience details platforms do not expose publicly.
