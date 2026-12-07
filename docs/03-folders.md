# 3. Folders

There are two separate places: **the repository** (code, shared on GitHub) and **your workspace**
(your files, never committed). Every path the app uses is defined in one file,
`src/igautopilot/paths.py`, so nothing writes anywhere unexpected.

## Your workspace

```
workspace/
├── config.json · .env · dashboard.html
├── 1-resources/     IN    you fill once        product, audience, voice, offers, faq, access, media/
├── 2-research/      IN+OUT inbox.csv is yours;  <date>/swipe-file.md + posts.json are written by the app
├── 3-studio/        IN+OUT ideas/ (both),       designs/ (both), renders/ (app)
├── 4-calendar/      IN+OUT backlog/ (you),      <date>/ (prepared by the app, approved by you)
├── 5-published/     OUT   files that went out + records.jsonl
├── 6-reports/       OUT   analysis/ performance/ drafts/ data/ logs/
└── .system/         internal: state.json, cache/   (don't edit)
```

**Content only moves forward:** a backlog file moves *into* a day folder, and a posted file moves
*into* `5-published/`. Nothing is ever posted twice by accident.

`igautopilot where` prints this map with live file counts. Each folder also has a `_README.md`
explaining itself; files starting with `_` are always ignored by the app.

## Every file the app writes

| File | Written by | When |
|---|---|---|
| `2-research/<date>/swipe-file.md`, `posts.json` | `research` | weekly (assisted/auto) or on demand |
| `3-studio/ideas/<id>_<slug>.md` | `ideas`, `prepare` (auto) | on demand / when cards run out |
| `3-studio/designs/<id>/index.html` | `prepare` | when building a card |
| `3-studio/renders/<design>/…png / .mp4` | `render`, `prepare` | when building |
| `4-calendar/<date>/*` + `day.json` | `prepare` | daily at `prepare_at` |
| `5-published/<date>/*`, `records.jsonl` | `tick`, `post` | when a post goes live |
| `6-reports/analysis/analysis-<date>.md/.json` | `analyze` | Mondays |
| `6-reports/performance/report-<date>.json` | `report` | on demand |
| `6-reports/drafts/comments-<date>.md`, `dms-<date>.md` | `comments`, `dms` | on demand |
| `6-reports/data/account-history.csv`, `posts.json` | `sync` | every 6 h |
| `6-reports/logs/<yyyy-mm>.log` | every command | always |
| `6-reports/logs/scheduler.out/.err` | the OS scheduler | every 15 min |
| `dashboard.html` | `tick`, `dashboard` | every 15 min |
| `.system/state.json` | everything | token renewals, last runs, posted ids |
| `1-resources/_from-access.md` | `resources --scan` | on demand |

## Several Instagram accounts

One workspace per account:

```bash
igautopilot --workspace ~/ig/brand-a init
igautopilot --workspace ~/ig/brand-b init
bash scripts/install-schedule.sh ~/ig/brand-a
```

(The installer manages one scheduler job; for several accounts, add a cron line or launchd job per workspace.)

## Keeping the workspace elsewhere

Anywhere works: a synced Dropbox folder, an external disk, outside `~/Documents` (macOS permissions).
Point to it with `--workspace PATH` or `IG_WORKSPACE=PATH`. The repo's own `workspace/` folder is
just the default.

## Backing up

Back up the whole workspace folder except `.system/cache/`. Never put `.env` anywhere public.
