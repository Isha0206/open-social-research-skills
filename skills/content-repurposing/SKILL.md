---
name: content-repurposing
description: Use when the user wants to turn public social videos, transcripts, posts, or creator research into reusable content assets such as LinkedIn posts, short-form scripts, newsletters, blog outlines, carousels, or content calendars.
license: MIT
compatibility: Source material via the open-source socialfetch CLI (see the social-data skill) or provided by the user.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Content Repurposing

## Overview

Turn social research and transcripts into reusable content. Works best after
`transcript-intelligence`, `outlier-post-finder`, or `creator-profile-teardown`, but can start
from URLs (`socialfetch transcript URL`, `socialfetch instagram profile HANDLE`).

## When to Use

Use this skill when the user asks to:

- turn videos or transcripts into posts
- repurpose TikToks, Reels, Shorts, podcasts, or webinars
- create LinkedIn posts, scripts, newsletters, or blog outlines
- build a content calendar from winning ideas
- adapt a competitor or creator pattern without plagiarizing

## Workflow

1. Gather source material: URLs, transcripts, posts, or a research report.
2. Extract content atoms: hooks, stories, claims, frameworks, examples, data points, CTAs.
3. Choose output formats and platform constraints.
4. Rewrite for the user's voice and audience.
5. Keep attribution notes when ideas come from a source.
6. Produce ready-to-use drafts plus variants.

## Output Format

```markdown
# Repurposed Content Pack

## Source Material
- [source](url)

## Content Atoms
| Atom | Source | Best format |
|---|---|---|

## LinkedIn Posts
1. ...

## Short-Form Scripts
### Script 1
- Hook:
- Body:
- CTA:

## Newsletter / Blog Ideas
- ...
```

## Common Pitfalls

- Do not plagiarize. Adapt structure and insight, not someone's wording, unless quoting with attribution.
- Do not flatten every platform into the same format.
- Do not lose the original hook if it is the strongest part.
