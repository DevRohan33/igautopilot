# 7. Creating content

Three ways to get a post into the calendar. Mix them freely.

## 1. Your own content (filmed, edited, designed anywhere)

Finish it in any editor (CapCut, Premiere, Canva, your phone), then:

| You want it… | Put the file in |
|---|---|
| on a specific day | `4-calendar/2026-12-08/` |
| on the next day with a free slot | `4-calendar/backlog/reels/` (or `stories/`) |

- **Reels**: `.mp4`/`.mov`, 9:16, up to 90 s, with the audio baked into the file. Trending Instagram audio can't be added through the API.
- **Stories**: `.png`/`.jpg` 1080×1920, or a short `.mp4`. Images become 6-second videos.
- **Caption**: a `.txt` with the same name. Otherwise one is written at prepare time and you can edit it.
- Order the backlog with name prefixes: `01_`, `02_`, ...

## 2. Idea cards → generated posts

Cards live in `3-studio/ideas/` as plain Markdown:

```markdown
---
id: 2026-12-07-01
status: new            # new | approved | used | rejected
format: text-reel      # text-reel | carousel | own-video | story
pattern: number list
inspired_by: https://www.instagram.com/reel/...
---
# 3 billing mistakes

## Hook
3 billing mistakes that cost you money

## Points
- Same rate for every buyer: you lose margin on your best customers
- Dues tracked on paper: one lost page, one lost month
- No reminder dates: the customer forgets, so do you

## CTA
Save this before month-end

## Caption
...
```

- `igautopilot ideas`, or **Write 5 new ideas** on the dashboard, adds cards. To write your own, copy `_TEMPLATE.md`.
- **text-reel**: animated text, one beat per point, about 15 s. Built automatically.
- **carousel**: one slide per point. Posted as a **slideshow reel** (`workflow.carousel_as: "video"`), because the API can't upload local images. Set `"manual"` to get the slides zipped in the calendar for posting by hand.
- **own-video**: never built; it has *Shooting notes* for you to film.
- Text in `*asterisks*` is shown in the accent colour.

Build approved cards into tomorrow's calendar:

```bash
igautopilot prepare
```

Or render a single design on its own, by its idea id:

```bash
igautopilot render 2026-12-07-01
```

## 3. Your own HTML designs

`3-studio/designs/<name>/index.html` is a normal web page, which you can edit in any editor and preview in Chrome.

- **Carousel**: one `<section class="slide">` per 1080×1350 slide (see `example-carousel`).
- **Reel**: define `window.DUR`, `window.seek(t)` and `window.ready` (see `example-reel`). Opened in a browser it plays on loop.
- **Theme**: `designs/_shared/base.css`. Change the `:root` colours once and every design follows.
- **Fonts**: Inter, if installed or placed in `_shared/fonts/`; otherwise the system font.
- **Sound**: put a `beat.wav` next to `index.html` and it is mixed in. `igautopilot/create/synth.py` is a tiny sound kit if you want to generate one.

```bash
igautopilot render my-design
```

The result lands in `3-studio/renders/my-design/`.

Then copy the MP4 into `4-calendar/backlog/reels/` (or a day folder).

## Captions

Whatever made the post, its caption is the `.txt` next to it. Checks run at `plan`/`prepare`:
first line under 125 characters, no URLs (captions aren't clickable), no em dashes, at most
5 hashtags (Instagram's limit). Without a `.txt`: Claude writes it from `1-resources/` when a key is
set, otherwise `caption.template` is used.
