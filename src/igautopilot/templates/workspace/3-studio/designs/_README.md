# 3-studio/designs/ - HTML sources for carousels and text reels

Each folder is one design. Render it:

    igautopilot render example-carousel   -> 3-studio/renders/example-carousel/*.png
    igautopilot render example-reel       -> 3-studio/renders/example-reel/example-reel.mp4

- `_shared/base.css` is the theme (colours, type). Change it once, every design follows.
- `_shared/fonts/`: put Inter .ttf files here (see the README there) or it falls back to the system font.
- Carousel: one `<section class="slide">` per slide (1080x1350).
- Reel: define `window.DUR` (seconds), `window.seek(t)` and `window.ready` (see example-reel).
- Designs made from idea cards (`auto` mode) appear here named after the idea id. Open
  `index.html` in a browser to preview; edit the text; render again.
