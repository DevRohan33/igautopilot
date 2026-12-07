# 2. Configuration: `workspace/config.json`

Every key is optional. Missing keys fall back to the defaults in `src/igautopilot/config.py`.
Times are in the computer's local time, as `"HH:MM"`.

## Identity

| Key | Default | Meaning |
|---|---|---|
| `brand_name` | `"My App"` | dashboard title, notification title |
| `handle` | `"@yourhandle"` | printed on generated designs |

## `workflow`: how you work

| Key | Default | Meaning |
|---|---|---|
| `mode` | `"manual"` | `manual` · `assisted` · `auto` ([00-start-here.md](00-start-here.md)) |
| `prepare_at` | `"18:00"` | when tomorrow is prepared |
| `require_approval` | `true` | generated posts wait as drafts until you approve |
| `auto_formats` | `["carousel-video", "text-reel"]` | what may be built from idea cards |
| `carousel_as` | `"video"` | `video`: slideshow reel, posts by itself · `manual`: zip of slides, you post by hand |

## `schedule`: when

| Key | Default | Meaning |
|---|---|---|
| `paused` | `false` | stop all automatic actions |
| `reels` | `["20:30"]` | reel slots per day |
| `stories` | `[]` | story slots per day |
| `reminders` | `{}` | `{"11:00": "text"}`: desktop notifications for things the API can't do |
| `quiet_from` / `quiet_until` | `23:00` / `07:00` | never post in between |
| `min_gap_minutes` | `90` | minimum gap between two automatic posts of one kind |
| `weekly_analysis` | `{"weekday": 0, "time": "09:00"}` | 0 = Monday; `{}` turns it off |
| `sync_every_hours` | `6` | refresh dashboard numbers; `0` turns it off |

## `research`: what to study ([06-account-research.md](06-account-research.md))

| Key | Default | Meaning |
|---|---|---|
| `accounts` | `[]` | Business/Creator usernames to study |
| `hashtags` | `[]` | niche hashtags (max 30 different per 7 days) |
| `per_account` | `25` | recent posts read per account |
| `min_outlier` | `1.5` | "viral" = this many times the account's median |
| `every_days` | `7` | refresh interval (assisted/auto) |

## `caption`

| Key | Default | Meaning |
|---|---|---|
| `mode` | `"auto"` | `auto` (Claude if key, else template) · `sidecar` (only .txt files) · `template` · `none` |
| `template` | `"{title}\n\n{hashtags}"` | `{title}` comes from the file name; `{filename}` also works |
| `hashtags` | `[]` | used by the template |
| `max_hashtags` | `5` | capped at 5 (Instagram's limit) |
| `max_chars` | `2200` | Instagram's limit |

## Others

| Key | Meaning |
|---|---|
| `profile.search_words`, `profile.audience_words` | used by `analyze` to check your name field and bio |
| `stories.seconds`, `stories.background` | length of image stories; padding colour (hex) |
| `comments.auto_reply` | `false`: replies are drafts only. Turning it on also needs `igautopilot comments --apply` |
| `comments.escalate_keywords` | comments containing these words are flagged for you, never auto-drafted |
| `dashboard.port`, `dashboard.sections` | [08-dashboard.md](08-dashboard.md) |
| `api_version`, `share_to_feed` | Graph API version; show reels in the main feed too |

## Secrets: `workspace/.env`

```
IG_ACCESS_TOKEN=       # required
IG_USER_ID=            # only for Facebook-login tokens
ANTHROPIC_API_KEY=     # optional: ideas, captions, reply drafts
```

## Environment variables

| Variable | Meaning |
|---|---|
| `IG_WORKSPACE` | which workspace to use (same as `--workspace`) |
