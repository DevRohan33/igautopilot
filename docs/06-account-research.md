# 6. Account research guide

Goal: find posts that did **far better than their own account usually does**, learn the
*shape* that made them work (hook, format, structure), and reuse that shape for your product.

> Copy the shape, never the content. Another creator's words, footage or audio stay theirs.

## Why "outlier", not "most views"

A 50k-view reel on a 2-million-follower account is a normal Tuesday. A 50k-view reel on a
3k-follower account is a signal: something in *that post* worked. So every post is scored
against its own account's median:

```
outlier_x = this post's views (or likes + 3 × comments) / the account's median
```

Posts at or above `research.min_outlier` (default 1.5×) go into the swipe file.

## The four sources

| Source | How | Token needed |
|---|---|---|
| **Accounts** you watch | `config.json → research.accounts: ["acct1", "acct2"]` | Facebook-login (EAA…, route B) |
| **Hashtags** in your niche | `config.json → research.hashtags: ["smallbusiness"]` | Facebook-login (EAA…, route B) |
| **Your inbox** | paste rows into `2-research/inbox.csv` | none |
| **Your own posts** | automatic | any |

Accounts and hashtags use Instagram's official *Business Discovery* and *Hashtag Search*
endpoints, which only exist with a Facebook-login token. With an Instagram-login token
(IGAA…, route A), the inbox and your own posts still work, and `doctor` tells you so.

Limits worth knowing:
- Only **Business or Creator** accounts can be read; personal accounts are skipped with a note.
- Instagram allows **30 different hashtags per 7 days** per account.
- Views of other accounts' posts aren't exposed, so they're scored by likes + comments. If you
  can see the view count yourself, put it in `inbox.csv`.

## Step 1: choose who to watch (15 minutes, once)

Pick **8–15 accounts** in four groups:

1. **Direct competitors**: apps solving the same problem.
2. **Adjacent creators**: people your audience already follows (a shop-owner influencer, an accounting tips page).
3. **Same audience, different product**: tools for the same buyer.
4. **Format leaders**: small accounts (1k–50k) whose posts often outperform their size. These teach the most.

How to find them: search your audience's words in Instagram search, open the **Reels** tab,
and note who appears twice. Check *Suggested for you* on a competitor's profile.

Add 3–6 hashtags your audience actually uses: specific ones (`#retailshopowner`), not giant ones (`#business`).

```json
"research": {
  "accounts": ["competitor1", "nichecreator", "formatleader"],
  "hashtags": ["smallbusinessindia", "retailshop"],
  "per_account": 25,
  "min_outlier": 1.5,
  "every_days": 7
}
```

## Step 2: feed the inbox while you scroll (2 minutes a day)

When a post in your niche stops your thumb, add a row to `2-research/inbox.csv`:

```csv
url,account,format,views,likes,comments,first_line,notes
https://www.instagram.com/reel/XXXX/,someshop,reel,240000,,,"5 mistakes new shop owners make",hook in 1s; text only
```

Numbers can be "240,000" or "240000"; empty is fine. This works on every token type, and your
own eye is often the best filter.

## Step 3: run it

```bash
igautopilot research
```

This writes `2-research/<date>/swipe-file.md` (for you) and `posts.json` (for the dashboard
and the idea writer). The scheduler re-runs it every `every_days` in assisted and auto modes.

## Step 4: read the swipe file

```
## Patterns that are working
- number list (4 viral posts): N specific items, promised up front
- mistake / warning (3): name the mistake your audience is making
Formats: reel 5, carousel 2
```

The hook patterns it recognises are number list, mistake / warning, question, how-to,
contrarian, proof / result, before / after, and story / POV. Anything else is labelled statement.

Read the top 10 posts yourself and note for each:
- **first 2 seconds**: what was on screen? Text, face, or the product in action?
- **length** and **pace**: how many cuts?
- **the ask**: save, share, comment a word?
- **why your audience cares**: the pain or desire it touches.

## Step 5: turn it into ideas

```bash
igautopilot ideas --count 5
```

- `igautopilot ideas --count 5`: or: Write 5 new ideas on the dashboard

With `ANTHROPIC_API_KEY`, Claude writes cards from the swipe file and your `1-resources/`,
using only facts that are in your resources. Without a key you get blank cards pre-shaped by
the top patterns, for you to fill in.

## Step 6: close the loop

After 2–3 weeks, `6-reports/analysis/` ranks **your** posts the same way (against your
median). Do more of the shapes that worked for you, drop the ones that didn't, and prune
`research.accounts` to the ones that keep producing useful outliers.

## Researching your OWN account first

Before anything else, run `igautopilot analyze`. It writes
`6-reports/analysis/analysis-<date>.md` with your profile check, cadence, best posts by
outlier, and sends-per-reach. Your own outliers are the most reliable signal you have.
