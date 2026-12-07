# 1. Instagram API setup

You need an access token for **your own** Instagram account. Do this once.

There are two routes.

| | Route A: Instagram login | Route B: Facebook login |
|---|---|---|
| time | ~10 minutes | 30–45 minutes |
| needs a Facebook Page | no | yes |
| token | `IGAA…`, renews itself weekly | `EAA…`; the system-user version never expires |
| posting, insights, comments | yes | yes |
| **research of other accounts / hashtags** | **no** (use `2-research/inbox.csv`) | **yes** |

**Start with route A.** Move to route B later if you want automatic viral research
([06-account-research.md](06-account-research.md)).

---

## Route A: Instagram login (about 10 minutes)

1. Instagram account is a **Business** (or Creator) account. See step 1 below.
2. **developers.facebook.com/apps** → your app → **Use cases** → the Instagram
   use case → **Customize** → **API setup with Instagram login**.
3. Check that these permissions are listed (Standard access is enough; do not
   request advanced access):
   `instagram_business_basic`, `instagram_business_content_publish`,
   `instagram_business_manage_insights`. Add any that are missing.
4. **App roles → Roles → Add people → Instagram Tester** → enter your Instagram username.
5. Accept the invite: open **instagram.com** in a browser, logged in as your account →
   **Settings → Apps and websites → Tester invites → Accept**.
6. Back on the API setup page, section **"Generate access tokens"** → **Add account**
   → log in as your account → allow. Then click **Generate token** next to the account
   and copy it (it starts with `IGAA`).
7. Open `workspace/.env` (made by `igautopilot init`) and paste it: `IG_ACCESS_TOKEN=IGAA...`
   (`IG_USER_ID` is optional on this route; the token knows the account.)
8. `igautopilot doctor`

The token lasts 60 days. Every scheduled run renews it once a week, so it never
runs out as long as the scheduler runs at least once in 60 days. To renew
by hand: `igautopilot token` (works once the token is a day old).

Ignore "Redirect URL" and "Login URL" on that page: they are for apps where
other people log in. You are the only user.

---

## Route B: Facebook login (the original route)

Budget 30-45 minutes. Meta's UI moves around, so match on the wording rather
than exact menu positions. Do these in order; each step needs the one before it.

## 1. Make the Instagram account a Business account

In the Instagram app: **Settings → Account type and tools → Switch to
professional account → Business**.

A personal account cannot use the API at all - it has to be converted first.
Creator accounts have gaps for publishing, so pick **Business**.

## 2. Create a Facebook Page and link it

Instagram's publishing API authenticates through a Facebook Page, even if you
never post to Facebook.

- Create a Page at facebook.com/pages/create (a bare one is fine).
- In the Instagram app: **Settings → Account type and tools → Sharing to other
  apps → Facebook** and connect your Page.
- Confirm from the Page side: **Page → Settings → Linked accounts → Instagram**.

## 3. Create a Meta Business portfolio

Go to **business.facebook.com**, create a portfolio, and add both the Page and
the Instagram account under **Business settings → Accounts**.

You can skip this and still get a working 60-day token, but you need it for the
non-expiring token in step 6b. Do it now; it saves redoing step 6 later.

## 4. Create the developer app

At **developers.facebook.com/apps → Create app**:

- Use case: **Other** → type: **Business**
- Link it to the business portfolio from step 3
- Add the **Instagram** product, choosing **Instagram API with Facebook Login**

Then under **App settings → Basic**, note your **App ID** and **App secret**.

### Permissions you need

| Permission | For |
|---|---|
| `instagram_basic` | reading the account |
| `instagram_content_publish` | posting Reels |
| `instagram_manage_insights` | the performance report |
| `instagram_manage_comments` | reading and replying to comments |
| `instagram_basic` + `pages_read_engagement` | research: Business Discovery and Hashtag Search |
| `pages_show_list`, `pages_read_engagement` | resolving the linked Page |

While your app is in **development mode** these work for accounts with a role on
the app - which includes yours. That is enough for your own brand account, and
you do **not** need App Review for that. App Review only matters if you want to
publish on behalf of other people's accounts.

## 5. Find your Instagram user id

In **Graph API Explorer** (developers.facebook.com/tools/explorer):

1. Pick your app, click **Generate access token**, grant the permissions above.
2. Run: `me/accounts?fields=instagram_business_account,name`

The `instagram_business_account.id` in the response is your **IG_USER_ID**.
It is a long number starting `1784...`. It is *not* your @handle and *not* the
Page id - mixing these up is the single most common cause of error code 100.

## 6. Get a durable access token

The Explorer token from step 5 dies in an hour or two. Pick one of these.

### 6a. The quick route - about 60 days

Exchange the short-lived token (fill in your own values):

```bash
curl -s "https://graph.facebook.com/v23.0/oauth/access_token\
?grant_type=fb_exchange_token\
&client_id=YOUR_APP_ID\
&client_secret=YOUR_APP_SECRET\
&fb_exchange_token=SHORT_LIVED_TOKEN_FROM_STEP_5"
```

That returns a long-lived user token, which generally lasts about 60 days.
Then get the Page token, which inherits from it:

```bash
curl -s "https://graph.facebook.com/v23.0/me/accounts\
?fields=name,access_token\
&access_token=LONG_LIVED_USER_TOKEN"
```

Use that Page `access_token` as `IG_ACCESS_TOKEN`. A Page token derived from a long-lived user token carries no expiry of its own, but it still dies when you change your password or lose your role on the Page.
Set a calendar reminder for ~55 days out.

### 6b. The durable route - never expires (recommended)

A system user is a non-physical account owned by your business portfolio rather than by an individual, and it gives long-lived tokens that do not break when employees change passwords or leave.

1. **business.facebook.com → Business settings → Users → System users → Add**,
   role **Admin**.
2. **Add assets** → assign your Page and Instagram account, with full control.
3. **Generate new token** → choose your app → **Token expiration: Never** →
   tick the permissions from step 4.
4. Copy it immediately; it is shown once.

Use that as `IG_ACCESS_TOKEN`.

## 7. Verify

Paste the token into **developers.facebook.com/tools/debug/accesstoken** and
check that **Expires** says `Never` (or ~60 days), and that the scopes list the
permissions from step 4. Then:

Run `igautopilot init` if you haven't yet, paste `IG_ACCESS_TOKEN` (and `IG_USER_ID`) into
`workspace/.env`, then check:

```bash
igautopilot doctor
```

`doctor` tells you exactly which piece is wrong if something is.

---

## Limits and rules worth knowing

- **Posting quota.** Instagram limits how many posts an account can publish through the API per rolling 24 hours.
  You can query the `content_publishing_limit` endpoint to check your current usage - `doctor` and `post` both do this for you automatically.
- **Reel format.** MOV or MP4, with no edit lists and the moov atom at the front of the file, 9:16, up to 90 seconds. If Meta returns a container `ERROR`, re-encode:
  ```bash
  ffmpeg -i in.mp4 -c:v libx264 -preset slow -crf 20 -vf "scale=1080:1920" \
         -c:a aac -b:a 128k -movflags +faststart out.mp4
  ```
- **What the API cannot do:** add trending audio from Instagram's library, use
  stickers or polls, tag products, or post to a carousel containing a Reel.
  Those are app-only. Original audio in your video file is fine.
- **Your videos stay local.** Local files are a supported source: the tool creates a resumable container, then uploads the bytes to `rupload.facebook.com` and publishes. Nothing needs a public URL.

## Why DMs are drafts only

Instagram DM automation needs the separate Messaging API, with
`instagram_manage_messages` and Meta App Review, and it is restricted to a
24-hour window after a user messages you. Automated outbound DMs are a fast way
to get an account restricted. So `igautopilot dms` reads threads and writes a
digest to `workspace/6-reports/drafts/`; you reply by hand. If you later want this fully automated, that is a
Meta App Review submission, not a code change.

## If something breaks

See [09-troubleshooting.md](09-troubleshooting.md).
