# 8. Dashboard

Two ways to open it:

| | How | Data | Buttons |
|---|---|---|---|
| **Live** | `igautopilot dashboard` → http://127.0.0.1:8765 | refreshes every 30 s | yes: approve, skip, prepare, research, ideas, sync |
| **Snapshot** | double-click `workspace/dashboard.html` | as of the last scheduler run (every 15 min) | no |

The live server only listens on your own computer (`127.0.0.1`). Its buttons need a token that is
generated fresh each run, so other websites can't trigger them. Your workspace is never uploaded.

## What's on it

| Group | Section | Shows |
|---|---|---|
| Overview | Overview | followers, 7-day views and reach, next post, drafts waiting, mode |
| | Pipeline | the 6 stages with counts: where your content is right now |
| Plan | Calendar | next 7 days, each post with preview, caption, status and buttons |
| | Idea cards | open ideas with **Approve** / **Reject** |
| | Viral research | top outlier posts from the latest research |
| | Hook patterns | which hook types are working in your niche |
| Results | Followers | growth line (one point per synced day) |
| | Recent posts | views, reach, likes, saves, shares |
| | Views per post | bar chart |
| | Published log | everything that went out through the app |
| Setup | Resources | which `1-resources/` notes are filled in |
| | Activity log | the latest lines of `6-reports/logs/` |
| Yours | anything you add ↓ | |

Numbers come from `igautopilot sync` (automatic every 6 h; **Sync numbers** button), stored in
`6-reports/data/`. Every button runs the same code as the CLI command of the same name.

## Add a section, no code

In `config.json`:

```json
"dashboard": {
  "sections": [
    { "title": "Launch checklist", "file": "1-resources/launch.md" },
    { "title": "Leads from bio link", "file": "6-reports/data/leads.csv", "group": "Results" },
    { "title": "Goals", "file": "6-reports/data/goals.json", "order": 15 },
    { "title": "Note", "type": "markdown", "text": "Ship the **Diwali** post by Friday." }
  ]
}
```

| File type | Drawn as |
|---|---|
| `.md` / `.txt` | text (headings, lists, bold, links) |
| `.csv` | table (first row = headers) |
| `.json` object `{"label": value}` | stat tiles |
| `.json` list of objects | table |

Optional keys: `group` (sidebar heading), `order` (position: 10 = top, 200+ = bottom), `help` (subtitle).
Any tool that writes those files feeds your dashboard: a spreadsheet export, a script, a webhook.

## Add a section, with code

In `src/igautopilot/dashboard/sections.py`:

```python
@section("signups", "Sign-ups this week", order=65, group="Results")
def signups(ctx):
    """Shown under the title."""
    rows = my_signups()                         # your code
    return "bars", {"items": [{"label": d, "value": n} for d, n in rows]}
```

Return one of these shapes: `stats`, `pipeline`, `calendar`, `ideas`, `table`, `bars`, `line`,
`markdown`, `list` (documented at the top of `sections.py`). `ctx` gives you `cfg`, `paths`,
`state`, `records` (published posts), `posts` (synced numbers) and `history` (follower history).
A section that raises an error shows its traceback in its own card; the rest of the page still works.

To add a new *visual* type, add a renderer to the `R` object in `dashboard/static/index.html`.
