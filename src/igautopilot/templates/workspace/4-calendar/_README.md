# 4-calendar/ - ready to post

- `backlog/reels/`, `backlog/stories/`: finished files for ANY day. Each evening the
  next free slots of tomorrow are filled from here (name order: prefix 01_, 02_...).
  A same-name .txt is the caption.
- `<date>/`: one folder per day, prepared the day before (workflow.prepare_at).
  - drop a video straight in here to post it that day (it gets the next free slot)
  - `*.txt` next to each file is its caption: edit it before the slot
  - `day.json` is the status of each item: draft -> approved -> posted

Drafts (made by the app) post only after you approve them: dashboard, or
`igautopilot approve <date>`. Guide: docs/04-workflow-and-scheduling.md
