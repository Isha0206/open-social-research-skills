---
name: transcript-intelligence
description: Use when the user wants to summarize, analyze, or repurpose transcripts from TikTok, Instagram Reels, YouTube, or other public social videos. Extracts hooks, claims, quotes, content atoms, themes, and reusable scripts.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); local transcription needs the video and transcribe extras.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Transcript Intelligence

## Overview

Turn public video transcripts into research and content assets: hooks, claims, stories,
objections, examples, CTAs, and reusable angles.

## When to Use

Use this skill when the user asks to:

- summarize a video, reel, short, TikTok, or podcast clip
- analyze a creator's hooks or speaking style
- extract quotes, claims, examples, and CTAs
- turn transcripts into posts, scripts, newsletters, or ideas
- compare what several creators say about a topic

## Transcript Source

`socialfetch transcript URL [--lang de] [--model small]` works for any public video yt-dlp can
open (YouTube, TikTok, Instagram Reels, Facebook, X, Vimeo and more):

1. **Captions first.** Human captions are exact; auto-captions are fast but garble names.
2. **Otherwise local Whisper.** Audio is transcribed on this machine with faster-whisper, nothing
   is uploaded. `small` suits German and English; use `medium` for dialect-heavy speech
   (Swiss German is hard for every model: mark quotes as approximate).

Output: `text`, timestamped `segments`, `language`, `source`, and a `note` on reliability.
Instagram reels may need `SOCIALFETCH_COOKIES_FROM_BROWSER=chrome` for the download.

## Workflow

1. **Collect URLs or discover videos.** For a creator, fetch recent posts first
   (`socialfetch instagram profile HANDLE`, `tiktok profile`, `youtube channel`) and pick by
   relevance or by `outliers`.
2. **Transcribe** each video. Keep the source URL with each transcript.
3. **Segment:** hook, setup, main claim, evidence, payoff, CTA.
4. **Analyze:** exact hooks, claims and contrarian takes, stories, frameworks, objections addressed,
   emotional language, quotable lines, stand-alone content atoms.
5. **Synthesize across transcripts:** cluster by topic and angle, count recurring themes and hook
   formulas, cite the strongest examples.

## Output Format

```markdown
# Transcript Intelligence Report

## TL;DR
- Main themes:
- Strongest hooks:
- Best reusable ideas:

## Transcript-by-Transcript Notes
### [Video title or URL](url) (source: captions/whisper)
- Hook: "..."
- Core idea: ...
- Best quote: "..."
- CTA: ...
- Content atoms:
  1. ...

## Patterns Across the Set
| Pattern | Evidence | Example URLs |
|---|---|---|

## Hooks Swipe File
- "..."

## Repurposing Ideas
- LinkedIn post:
- Short-form script:
- Newsletter section:
```

## Common Pitfalls

- Do not summarize from the title if the user asked for transcript analysis. Transcribe first.
- Do not lose exact wording. Hooks and quotes are more valuable verbatim.
- Do not treat machine transcripts as perfect. Mark garbled passages as approximate.
- Do not mix source attribution. Every quote traces back to a URL.
