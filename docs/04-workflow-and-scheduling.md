# 4. Workflow & scheduling

## The rule: tomorrow is prepared today

At `workflow.prepare_at` (default `18:00`), `prepare` builds **tomorrow's** folder
`4-calendar/<tomorrow>/`, in this order:

1. **Files you dropped into that day's folder** are kept and approved; they take the earliest free slots.
2. **Backlog**: free slots are filled from `4-calendar/backlog/reels/` and `backlog/stories/` (name order) and approved.
3. **Generated** (assisted and auto modes): free reel slots are filled from idea cards, then designed, rendered and saved as **drafts**.
   - auto: cards with status `new` or `approved`; if there are none, new cards are written first.
   - assisted: only cards **you** set to `approved`.
4. **Captions**: every reel gets its `.txt` now, so you can read and edit it tonight.
5. **Empty slots** are listed as `(empty)` with a note. Drop a file in and it takes the slot.

Run it by hand any time: `igautopilot prepare` (tomorrow), `igautopilot prepare 2026-12-10`
(any date), or **Prepare tomorrow** on the dashboard. Running it again only fills what is still empty.

## Item statuses (`day.json`)

| status | meaning | posts? |
|---|---|---|
| `draft` | made by the app, waiting for you | no, not until approved |
| `approved` | yours, from the backlog, or approved by you | yes, at its slot |
| `manual` | the API can't post it (e.g. a carousel with `carousel_as: manual`) | you post it, then click **Posted it** |
| `posted` | live; the file moved to `5-published/` | done |
| `failed` | 3 failed tries, or a permanent error (see `error`) | no |
| `skipped` | you skipped it, an empty slot, or missed in quiet hours | no |

Approve: dashboard → **Approve** / **Approve N drafts**, or `igautopilot approve tomorrow`.
Hold an approved item: dashboard → **Hold** (back to draft).

## Posting (`tick`, every 15 minutes)

- A slot whose time has passed posts that day's **approved** item.
- **Catch-up**: if the computer was off at 13:30 and opens at 16:00, the 13:30 post goes out at 16:00.
- At least `min_gap_minutes` (90) between two automatic posts of the same kind, so two missed
  reels never go out back to back.
- Nothing posts between `quiet_from` and `quiet_until`; slots still missed by then are skipped for the day.
- If today was never prepared (off all of last evening), it is prepared now, then posted on schedule.
- Drafts still unapproved when their slot passes trigger one notification. They post as soon as you approve them, same day.

`tick` also handles reminders, research (every `research.every_days`), sync
(every `sync_every_hours`), the Monday analysis, and rewrites `workspace/dashboard.html`.

## Install the scheduler

Install it for `./workspace`:

```bash
bash scripts/install-schedule.sh
```

Or for a workspace somewhere else:

```bash
bash scripts/install-schedule.sh ~/ig/second-account
```

Remove it:

```bash
bash scripts/uninstall-schedule.sh
```

- **macOS**: one launchd job (`io.github.igautopilot.tick`), every 15 min and at login.
- **Linux**: two cron lines (every 15 min, and at reboot).
- **Windows**: create a Task Scheduler task running `python -m igautopilot tick --quiet` every
  15 minutes, with `PYTHONPATH=<repo>\src` and `IG_WORKSPACE=<workspace>` set.

On macOS, a workspace inside `~/Documents` or `~/Desktop` may need **Full Disk Access** for
python (System Settings → Privacy & Security). The installer prints this if `scheduler.err`
shows "Operation not permitted".

Change times in `config.json` at any time; there's no need to reinstall. Pause with `"paused": true`.

## The computer must be on

It runs on your machine, so a slot is posted the next time the machine is awake (same day).
For hands-off posting, keep a spare Mac mini or a small always-on Linux box running the scheduler.
