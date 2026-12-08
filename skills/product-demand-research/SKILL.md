---
name: product-demand-research
description: Use when the user wants to validate a product idea, find pain points, mine demand signals, discover objections, or gather voice-of-customer language from social posts, video transcripts, comments and forums. Produces evidence-backed product research.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill), web search, and a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Product Demand Research

## Overview

Use public social data to see whether people complain about, ask for, buy, hack around, or
recommend solutions in a category, so founders and marketers can decide what to build, position,
or test.

## When to Use

Use this skill when the user asks to:

- validate a product idea
- find pain points in a niche
- mine comments for product ideas
- find buyer language and objections
- understand alternatives people use today

## Signals to Extract

- repeated complaints
- "I wish", "is there something that", "how do I", "wo bekomme ich" phrases
- workarounds and DIY hacks
- comparisons and alternatives mentioned
- buying intent and price talk
- objections to existing solutions
- the exact words people use for the problem

## Sources

| Source | Route |
|---|---|
| YouTube reviews, how-tos, and their comments | `socialfetch youtube search "query"`, `youtube comments URL`, `transcript URL` |
| Creator posts about the category | Instagram/TikTok profiles via `socialfetch`, comments via session or browser |
| Forums, Reddit, parenting or hobby boards | web search with `site:` operators, then read in the browser |
| Marketplace reviews | browser |

## Workflow

1. Turn the idea into search queries and synonyms, in each target language.
2. Search YouTube and forums first: long-form reviews and threads hold the most explicit pain.
3. Pull comments and transcripts for promising posts and videos.
4. Cluster pains, triggers, alternatives, and desired outcomes.
5. Score demand by frequency, intensity, recency, and willingness-to-pay hints.
6. Produce messaging and product implications.

## Output Format

```markdown
# Product Demand Research: {idea/category}

## Verdict
- Demand signal: Strong/Medium/Weak
- Confidence: High/Medium/Low
- Why:

## Pain Points
| Pain | Evidence | Exact language | Source |
|---|---|---|---|

## Existing Alternatives / Workarounds
- ...

## Objections and Barriers
- ...

## Messaging Angles
- "..."

## Product Ideas / Tests
1. ...
```

## Common Pitfalls

- Do not claim validation from a handful of comments.
- Do not ignore negative evidence or existing alternatives.
- Do not paraphrase away the best customer language.
