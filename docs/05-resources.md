# 5. Resources: describing your app

`workspace/1-resources/` is everything the app knows about your product. Ideas, captions and
comment-reply drafts are written **only** from these files, so the more concrete they are,
the better every post gets. Claude is told never to invent a feature, price or number that isn't here.

## The files

| File | Put in it | Example line |
|---|---|---|
| `product.md` | name, one-liner, platforms, every feature, pricing, what's different, proof | "Bills in 3 taps: pick buyer, items, payment. PDF goes on WhatsApp." |
| `audience.md` | who buys, their day, problems in their own words, search words | "Wholesalers who still keep udhaar in a notebook" |
| `voice.md` | tone, words you use, words you never use | "Never: revolutionary, seamless, game-changer" |
| `offers.md` | current offers **with end dates** | "7-day free trial, no card - ongoing" |
| `faq.md` | real questions with real answers | "Does it work offline? Yes, it syncs when back online." |
| `media/` | screenshots, logo, product photos | `media/billing-screen.png` |
| any `*.md` you add | anything else: case studies, changelog, launch notes | |

Text in `[square brackets]` is a placeholder and is ignored. Lines left exactly as the
template wrote them don't count either.

```bash
igautopilot resources
  done      product.md         212 words written, 0 [placeholder]s left
  partial   audience.md        64 words written, 2 [placeholder]s left
  empty     voice.md           0 words written, 4 [placeholder]s left
```

The dashboard shows the same table under **Setup → Resources**.

## If you have code or docs access: `access.md`

List folders, files and links as bullet points:

```markdown
## Folders and files
- ~/code/my-app
- ~/Documents/launch/pricing.md

## Links
- https://myapp.com
- https://play.google.com/store/apps/details?id=com.example.app
```

Then:

```bash
igautopilot resources --scan
```

It writes `1-resources/_from-access.md` with the readable parts only:
- from a folder: `README*`, `CHANGELOG*`, `FEATURES*`, `PRICING*`, `FAQ*`, plus `docs/`, `marketing/`, `store/`, `fastlane/`, and the name and description in `package.json` / `pubspec.yaml` / `app.json`
- from a link: the page's visible text
- **never**: `.env*`, anything named secret / credential / password / token / key, `.pem`, keystores, `node_modules/`, `.git/`, build folders

**Read `_from-access.md` before relying on it.** Delete anything private or out of date: it is
fed to Claude like the other notes. Re-run the scan after big releases.

## Not giving code access?

That's the normal case, and the hand-written files are enough. Spend 30 minutes on
`product.md` and `audience.md`: it's the most valuable half hour in the whole setup.

## Tips

- **Facts beat adjectives.** "Clears the oldest bill first when a payment comes in" beats "smart payments".
- **Use your audience's words**, including local language mixes, so captions sound like them.
- **Delete expired offers** the day they end.
- **Add screenshots** to `media/`. Designs can use them via `../../../1-resources/media/<file>`.
