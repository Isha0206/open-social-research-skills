---
name: influencer-prospecting
description: Use when the user wants to find creators, influencers, affiliates, or social accounts in a niche for outreach, partnerships, sponsorships, UGC, seeding, or competitive research. Produces scored, verified prospect lists from public social data.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); falls back to a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Influencer Prospecting

## Overview

Build creator prospect lists that hold up to a spot check. The goal is accounts that fit the niche,
reach the right market and show evidence that their audience acts on recommendations, with every
number fetched rather than remembered.

Data comes from the `social-data` skill (`socialfetch` CLI, browser fallback).

## When to Use

Use this skill when the user asks to:

- find influencers or creators in a niche or country
- build a UGC, affiliate, sponsorship, or seeding list
- find micro-influencers with strong engagement
- identify creators who already talk about a product category
- export prospects as CSV or a spreadsheet

## Workflow

1. **Write the brief as criteria.** Copy `examples/criteria.example.toml` and set niche keywords
   (use word stems for German compounds), target countries and languages, follower range,
   engagement target and ad-load ceiling. If the user has past results per creator (sales, codes
   redeemed, clicks), compare the winners' and losers' public signals first and derive the
   criteria from that instead of guessing.

2. **Collect candidates.** Aim for 3-4x the final list size.
   - Web search with site operators, in the market's language:
     `site:instagram.com "wandern mit kindern" schweiz`, `site:tiktok.com/@ familienleben österreich`.
   - `socialfetch instagram network SEED` on the best existing creators and on brand accounts in
     the category: creators mention, tag and co-author with peers, and brands credit the creators
     they work with.
   - `socialfetch youtube search "query"` for YouTube.
   - Drop accounts the user already works with.

3. **Screen in one batch.** Put handles in a file, one per line, then:
   `socialfetch batch instagram candidates.txt --criteria crit.toml --out results/screen`.
   It writes `results/screen.csv` and resumes after a rate limit when re-run.

4. **Review like a person would.**
   - Read flags (`private account`, `score rests on partial data`, brand-safety words).
   - Check `recent_partners` for competitors (exclusivity) and for proof the category fits.
   - Open the top candidates' recent posts: does the content show the situations where the
     product is used? A keyword match is not a content match.
   - Treat `geo` as a hint. Confirm country from the bio, locations or language before listing it.

5. **Verify the numbers you publish.** For every A-tier creator, and a sample of the rest, open the
   profile in the browser and compare followers with the CLI value. Report the fetch date.

6. **Write the list.** One sentence per creator on why they fit, tied to the criteria, and a
   priority. Say what was checked by hand.

## Scoring Framework

`--criteria` scores each creator 0-100 with a reason per criterion and an A/B/C tier. Map the
classic dimensions onto it:

- **Credibility**: `credential` keywords matched in name and bio (for example a professional title).
- **Niche fit**: `niche` keywords and a manual content check.
- **Audience fit**: `geo` and `language` (creator location and caption language; audience data
  is not public).
- **Reach**: `followers`, plus `video_view_rate` for video-first accounts.
- **Engagement quality**: `engagement_rate`; read a few comments for real conversation.
- **Commercial signals**: `ad_load` (heavy ad load can mean an ad-tired audience), `codes`
  (discount codes in recent captions), `ad_response` (engagement on ad posts vs the creator's usual).
- **Brand safety**: `flags.exclude_keywords` plus a look at recent posts.
- **Contactability**: `socialfetch links URL` on the bio link for a public business email.

## Output Format

```markdown
# Influencer Prospect List: {niche}, {markets}
Data fetched {date} with socialfetch (Instagram, public data). Followers spot-checked for all A-tier.

| Creator | Handle | Country | Followers | Niche | Why they fit | Priority |
|---|---|---|---:|---|---|---|
| Name | [@handle](https://www.instagram.com/handle/) | CH | 24,500 | Family hiking | 6/12 recent posts on family outdoor days, CH-based (Zürich, .ch shop), 2.3% engagement | A |

## Best Fits
1. ...

## Outreach Angles
- ...

## Method and Caveats
- Criteria file, sources, what was verified by hand, what is heuristic (country).
```

Also hand over `results/screen.csv` for spreadsheet work.

## Common Pitfalls

- Do not equate large follower count with good fit.
- Do not write follower counts from memory or search snippets. Fetch them, then spot-check.
- Do not list an account you have not looked at.
- Do not present `geo` as audience demographics.
- Do not scrape or expose private contact data. Public business contacts only.
- Do not hide uncertainty when profiles have limited public data.
