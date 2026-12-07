# 9. Troubleshooting

Start with `igautopilot doctor`, then the newest file in `workspace/6-reports/logs/`.

## Instagram API errors

| Symptom | Cause / fix |
|---|---|
| error **190** | token expired or revoked: make a new one ([01](01-instagram-api-setup.md)) |
| error **100** on the account call | `IG_USER_ID` is your Page id or @handle. With an IGAA… token, delete `IG_USER_ID` |
| "quota unreadable" | the publish permission wasn't granted when the token was made |
| container status **ERROR** | the video doesn't meet Reel specs; re-encode it (below) |
| comments endpoint 403 | `instagram_manage_comments` / `instagram_business_manage_comments` missing |
| worked for weeks, then stopped | a password change or Page role change killed a Facebook-login token: redo step 6 (6b never expires) |
| research: "accounts/hashtags were skipped" | they need a Facebook-login token (route B). `inbox.csv` works meanwhile |
| research: "@name: … only Business/Creator accounts" | that account is personal; remove it from `research.accounts` |

Re-encode a video that Instagram rejects:

```bash
ffmpeg -i in.mp4 -c:v libx264 -preset slow -crf 20 -vf "scale=1080:1920" \
       -c:a aac -b:a 128k -movflags +faststart out.mp4
```

## Nothing posted

| Check | Where |
|---|---|
| is today prepared? | dashboard → Calendar, or `igautopilot plan` |
| is the item `approved`? | `draft` items wait for you |
| is the scheduler installed? | `launchctl list \| grep igautopilot` (macOS) / `crontab -l` (Linux) |
| is it allowed to run? | `6-reports/logs/scheduler.err`: "Operation not permitted" means macOS Full Disk Access ([04](04-workflow-and-scheduling.md)) |
| was it quiet hours? | the item's note says "missed: computer was off until quiet hours" |
| paused? | `config.json → schedule.paused` |
| failed 3 times? | status `failed`, with the error shown. Fix it, then set status back to `approved` in `day.json` |

## Building / rendering

| Symptom | Fix |
|---|---|
| "Rendering needs Playwright" | `pip install -e ".[studio]"` then `python -m playwright install chromium` |
| "ffmpeg not found" | `brew install ffmpeg` / `sudo apt install ffmpeg` |
| text in the wrong font | add Inter to `3-studio/designs/_shared/fonts/` or install it |
| ideas are blank cards | no `ANTHROPIC_API_KEY` in `workspace/.env` (or the call failed: see the log) |
| ideas invent things | your `1-resources/` is thin: `igautopilot resources` shows what's empty |

## Dashboard

| Symptom | Fix |
|---|---|
| buttons say "This is a snapshot" | you opened `dashboard.html`; run `igautopilot dashboard` for buttons |
| "bad token - reload the page" | the server restarted; reload the page |
| port in use | `igautopilot dashboard --port 8800` |
| numbers show "–" | no sync yet: click **Sync numbers** (needs a token) |
| a section shows a traceback | the rest of the page still works; report it with the traceback (token removed) |

## Clear temporary files (keeps your content)

```bash
rm -rf workspace/.system/cache
```

To repost a published file, copy it from `5-published/<date>/` back into `4-calendar/backlog/reels/`.
