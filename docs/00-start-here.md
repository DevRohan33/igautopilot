# 0. Start here

## What it does, in one picture

```
1-resources ─▶ 2-research ─▶ 3-studio ─▶ 4-calendar ─▶ 5-published ─▶ 6-reports
 your app       what's viral   ideas,       tomorrow,      posted on      what worked,
 (you, once)    (app, weekly)  designs      ready & OK'd   time (app)     dashboard
                               (app + you)  (you approve)
```

Every box is a folder in `workspace/`. Content only moves to the right.

## A normal day

| When | What happens | Who |
|---|---|---|
| 09:30, 13:30, 20:30 | today's approved posts go out at their slots | app |
| 11:00 | reminder: comment on 10 posts in your niche | you |
| **18:00** | **tomorrow is prepared**: backlog files, generated posts and every caption go into `4-calendar/<tomorrow>/` | app |
| evening | open the dashboard, read tomorrow's captions, click **Approve** (or edit the .txt first) | you, 2 minutes |
| 21:45 | reminder: reply to comments (drafts in `6-reports/drafts/`) | you |
| Monday 09:00 | weekly analysis in `6-reports/analysis/` | app |
| weekly | viral research refreshed in `2-research/` (assisted and auto modes) | app |

All times are in `config.json`. If your computer was off at 18:00, today is prepared the next
time the scheduler runs, then posted on schedule.

## Which kind of user are you?

### A. "I make my own videos" → `manual`
You film and edit everything yourself. The app is your scheduler and analyst.
- Drop finished videos in `4-calendar/backlog/reels/` (any day), or straight into a day folder like `4-calendar/2026-12-08/` (that exact day).
- Put an optional caption in a `.txt` with the same name; otherwise one is written for you (with Claude if you added an API key).
- Your files are approved automatically: you made them.
- Use research anyway (`igautopilot research`) to decide *what* to film.

### B. "Tell me what to make, I'll make some of it" → `assisted`
- Every week the app researches your niche and writes **idea cards** in `3-studio/ideas/`.
- You set `status: approved` on the good ones (in the file or on the dashboard).
- Approved `text-reel` and `carousel` ideas are built for you, as drafts. `own-video` ideas come with shooting notes; you film them and drop the file in the calendar.
- On the evening before, you approve the drafts.

### C. "I have no time" → `auto`
- Research, ideas and building all happen on their own: carousels (posted as slideshow reels) and animated text reels, in your theme.
- Each evening, tomorrow's posts wait as **drafts**. One click approves them.
- To skip even that, set `workflow.require_approval` to `false`. We don't recommend it at first: read a week of drafts before you trust them.
- Needs `ANTHROPIC_API_KEY` (ideas) and `pip install -e ".[studio]"` (rendering).

You can switch modes any time. Your own files are always welcome in every mode.

### Do you have code access to the app you're promoting?
- **Yes** (it's your codebase): list the folder in `1-resources/access.md` and run
  `igautopilot resources --scan`. It reads the README, docs and store listing (never secrets) into
  `1-resources/_from-access.md`. Check that file, then fill the gaps by hand.
- **No** (marketing someone else's app, or the code is private): fill `product.md`, `audience.md`,
  `voice.md`, `offers.md` and `faq.md` yourself. This takes about 30 minutes, and it is the single
  biggest factor in post quality.

## Setup checklist

- [ ] `pip install -e ".[studio]"` and `python -m playwright install chromium` (or just `pip install -e .` for manual mode)
- [ ] ffmpeg installed (`brew install ffmpeg` / `sudo apt install ffmpeg`)
- [ ] `igautopilot init`
- [ ] token in `workspace/.env`: [01-instagram-api-setup.md](01-instagram-api-setup.md)
- [ ] optional: `ANTHROPIC_API_KEY` in `workspace/.env` (ideas, captions, reply drafts)
- [ ] `1-resources/` filled in: [05-resources.md](05-resources.md); check with `igautopilot resources`
- [ ] `config.json`: `brand_name`, `handle`, `workflow.mode`, `schedule`, `caption.hashtags`
- [ ] research watchlist: [06-account-research.md](06-account-research.md)
- [ ] theme colours in `3-studio/designs/_shared/base.css` (auto/assisted)
- [ ] `igautopilot doctor` passes
- [ ] `igautopilot prepare`, then look at `4-calendar/<tomorrow>/`
- [ ] `igautopilot dashboard`
- [ ] `bash scripts/install-schedule.sh`

## Where to look when…

| …you want to know | look at |
|---|---|
| what posts tomorrow | dashboard → Calendar, or `igautopilot plan` |
| why a post didn't go out | its `note` / `error` in the dashboard, then `6-reports/logs/` |
| what's working for others | `2-research/<latest>/swipe-file.md` |
| what's working for you | `6-reports/analysis/<latest>.md` |
