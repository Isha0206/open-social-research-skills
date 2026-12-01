# Open Social Research Skills repo

Agent skills for social media research plus `socialfetch`, the free data layer they use.

## Layout

- `skills/<skill-name>/SKILL.md`: one skill per folder. `social-data` documents the CLI for agents.
- `src/socialfetch/`: CLI (`cli.py`), platform backends (`backends/`), metrics and signals
  (`analysis.py`, `text.py`, `geo.py`), fit scoring (`scoring.py`), CSV/JSONL (`export.py`).
- `tests/`: offline tests. Fixtures are synthetic with fictional `example.*` accounts; never commit
  real fetched data.

## Authoring guidelines

- Keep skills workflow-first. Commands live in `social-data`; workflow skills reference them.
- Customer-facing wording should be simple and informal.
- Every workflow should produce a concrete artifact: report, table, CSV, swipe file, brief.
- Do not promise private or logged-in-only data.
- New platform backends: normalize into `socialfetch.models`, map failures to the error classes in
  `errors.py` (agents branch on their codes), add a fixture-based test, and prefer official open
  APIs or a maintained library (instaloader, yt-dlp) over hand-written scraping.

## Validation

```bash
ruff check src tests
pytest
python3 scripts/validate-skills.py
```
