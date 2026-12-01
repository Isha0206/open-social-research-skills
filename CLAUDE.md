# Claude Instructions

Use these skills as practical social media research workflows. They need no paid API.

When a user asks for social research, prefer the narrow workflow skill that matches the job:

- Creator lists and screening -> `influencer-prospecting`
- Audience or market fit of a creator -> `audience-research`
- Why an account works -> `creator-profile-teardown`
- Outlier performance -> `outlier-post-finder`
- Video/transcript analysis -> `transcript-intelligence`
- Comment/VOC mining -> `comment-mining`
- Competitor comparison -> `competitor-social-research`
- Ad library analysis -> `ad-library-teardown`
- Raw data lookup -> `social-data`

Live data comes from the `socialfetch` CLI (see `social-data` for commands, error codes and the
browser fallback). Run `socialfetch doctor` once per session to see what is installed.

Rules that matter most:

- Never state follower counts or metrics from memory. Fetch them and cite `fetched_at`.
- Exit code 4 means the platform refused: do not retry in a loop; switch to the browser fallback.
- Spot-check the numbers you put in a final list in the browser.
- Country hints (`signals.geo`) are heuristics about the creator, not audience data.
