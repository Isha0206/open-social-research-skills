---
name: social-listening-brief
description: Use when the user wants a social listening report about what people are saying about a brand, person, product, topic, category, or niche across public social platforms. Produces cited themes, sentiment caveats, notable posts, and recommended actions.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill), web search, and a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Social Listening Brief

## Overview

Research what people say publicly about a brand, product, or topic: brand monitoring, category
research, product feedback, reputation checks.

## When to Use

Use this skill when the user asks:

- what are people saying about X?
- monitor this brand, topic, or category
- find complaints or praise about a product
- summarize recent social discussion

## Sources

| Source | Route |
|---|---|
| Web and forums | web search with the brand plus words like "Erfahrung", "review", "Problem", "lohnt sich", in the market's languages |
| YouTube videos and comments | `socialfetch youtube search "brand review"`, then `youtube comments URL` |
| Creator posts that mention the brand | `socialfetch instagram network BRAND` (creators credited by the brand), then their profiles |
| Instagram comments on key posts | `socialfetch instagram comments URL` (session) or browser |
| Reddit, TikTok, X, Facebook groups, Threads | browser fallback (Reddit closed anonymous API access in 2026) |
| Video content | `socialfetch transcript URL` |

## Workflow

1. Define the topic, aliases, misspellings, competitor names, languages, and date window.
2. Search several relevant sources, not every source blindly.
3. Keep URLs, dates, platform, engagement, and exact quotes.
4. Cluster conversations into themes.
5. Separate positive, negative, neutral, and mixed signals.
6. Highlight representative examples and action items.

## Output Format

```markdown
# Social Listening Brief: {topic}
Sources and window: ...

## Executive Summary
- Main takeaway:
- Conversation volume: Low/Medium/High (relative, from what was found)
- Sentiment: Positive/Neutral/Negative/Mixed
- Confidence: High/Medium/Low

## Top Themes
| Theme | Sentiment | Evidence | Representative quote/source |
|---|---|---|---|

## Notable Posts
- [source](url): why it matters

## Risks / Opportunities
- ...

## Recommended Actions
1. ...
```

## Common Pitfalls

- Do not present this as exhaustive monitoring. It is public-data research with a sample.
- Do not average sentiment across very different communities.
- Do not use engagement as a proxy for truth.
- Sponsored creator posts are not organic sentiment. Check `signals.ad_posts`.
