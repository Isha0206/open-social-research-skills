---
name: comment-mining
description: Use when the user wants to mine comments and replies for audience reactions, customer language, questions, objections, complaints, product ideas, buying intent, sentiment, or voice-of-customer insights from public social posts and videos.
license: MIT
compatibility: Live data via the open-source socialfetch CLI (see the social-data skill); falls back to a browser tool.
allowed-tools: Bash, Read, Write, WebFetch, WebSearch
metadata:
  version: "0.1.0"
  adapted-from: "MIT-licensed work; original notice in the repository LICENSE"
---

# Comment Mining

## Overview

Mine public comments for what people ask, complain about, want, misunderstand, or repeat. The
output feeds product research, content ideas, copywriting, objection handling, and audience
understanding.

## When to Use

Use this skill when the user asks to:

- analyze comments on a YouTube video, Instagram post or reel, TikTok, or Reddit thread
- find audience questions, objections, complaints, or buying intent
- extract voice-of-customer language
- understand sentiment around a post, creator, product, or topic

## Comment Sources

| Platform | Route |
|---|---|
| YouTube | `socialfetch youtube comments URL --limit 300` (top comments, with replies) |
| Instagram | `socialfetch instagram comments URL --limit 300` (needs a saved session, see `social-data`) |
| TikTok, Reddit, Facebook, X | browser fallback: open the post, expand comments, copy the text you need |

For Instagram without a session, the browser shows the first comments of a post; that is often
enough for a qualitative read. Say how many you read.

## Workflow

1. **Fetch comments.** Use the post URL. Preserve text, public author name, likes, timestamp, URL.
2. **Clean lightly.** Remove spam and duplicates. Keep slang, misspellings, and emotional wording.
3. **Classify useful comments:** questions, objections, complaints, praise, confusion, requests,
   buying intent ("where can I get this?", "code?", "does it work for..."), debate, culture signals.
4. **Cluster themes.** Score by frequency and intensity, with exact quotes per theme.
5. **Turn insights into actions:** content ideas, FAQ, landing-page angles, product ideas,
   objection-handling bullets, notes for creator briefings.

## Output Format

```markdown
# Comment Mining Report

## Summary
- Source(s): {urls}
- Comments analyzed: {count}, fetched {date}
- Confidence: High/Medium/Low

## Top Themes
| Theme | Type | Frequency | Intensity | Representative quote |
|---|---|---:|---|---|

## Audience Questions
- "..."

## Objections and Concerns
- **Objection:** ...
  - Evidence: "..."
  - Response angle: ...

## Buying Intent / Demand Signals
- "..."

## Exact Language to Reuse
- "..."

## Content Ideas From Comments
1. ...
```

## Quality Guardrails

- Label sample size and confidence.
- Separate one loud comment from a repeated pattern.
- Avoid claiming broad sentiment from one post's comments.
- Call out moderation bias: creators delete or hide some comments.

## Common Pitfalls

- Do not flatten comments into generic sentiment. The value is in questions, objections, and wording.
- Do not include personal details beyond the public display name, and only when needed.
- Do not treat bot or giveaway comments ("done!", tag chains) as audience signal.
- For Reddit, read the original post as well as the comments.
