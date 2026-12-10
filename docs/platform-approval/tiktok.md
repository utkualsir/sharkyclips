# TikTok for Developers: SharkyClips app and Content Posting API audit

Portal: https://developers.tiktok.com/apps/ (log in with the SharkyClips owner account; organisation
"SharkyClips" if the portal asks for one).

## 1. Create the app

| Field | Text |
|---|---|
| App name | SharkyClips |
| App icon | the SharkyClips logo, 1024 x 1024 PNG (from `installer/make_icons.py`) |
| Category | Video & Photo (else: Entertainment) |
| Platform | Desktop (Windows, macOS, Linux) |
| Website URL | https://utkualsir.github.io/sharkyclips-site/ |
| Terms of Service URL | https://utkualsir.github.io/sharkyclips-site/terms.html |
| Privacy Policy URL | https://utkualsir.github.io/sharkyclips-site/privacy.html |

**Description (max 120 characters):**

> Free desktop app that turns your own stream recordings into short clips and posts them to your TikTok.

**Longer description (if a field asks for more):**

> SharkyClips is a free, open-source desktop app for streamers. It finds the best moments in the
> user's own stream recording on their own computer, cuts them into vertical short clips with
> captions, and lets the user share a clip to TikTok, YouTube Shorts and Instagram Reels with one
> button. Everything runs locally; there is no SharkyClips server. TikTok is used only to post the
> clips the user chooses to share, to show which account a clip goes to, and to show the views of
> those posts.

## 2. Products

Add **Login Kit** and **Content Posting API**.

### Login Kit

| Field | Text |
|---|---|
| Platform | Desktop |
| Redirect URI | `http://127.0.0.1:*/api/platforms/tiktok/callback` |

(TikTok's desktop rules: loopback host, a port, wildcard port allowed, `http` allowed, PKCE
required. SharkyClips runs its local server on a free port from 8000 upwards, so the wildcard form
is needed. If the portal refuses the path, register `http://127.0.0.1:*/` and tell the developer:
the callback route then has to move to `/`.)

### Content Posting API

* Turn on **Direct Post**.
* Upload method: **FILE_UPLOAD** (the clip is a local file on the user's computer; no URL ownership
  verification needed).

## 3. Scopes and why (copy into the "reason" box of each)

| Scope | Reason |
|---|---|
| `user.info.basic` | To show the user which TikTok account a clip will be posted to (display name and avatar on the share screen and in Settings), as TikTok's posting guidelines require. |
| `video.publish` | To post the short clip the user chose to share, directly to their own TikTok account, with the privacy level and interaction settings the user picks on the share screen. SharkyClips only posts after the user presses Share. |
| `video.list` | To show the user the views and likes of the clips they posted with SharkyClips, next to each clip, so they can see which moments work. Only the user's own videos posted with SharkyClips are matched. |

## 4. Sandbox test (before the audit)

1. In the app's **Sandbox**, add the owner's TikTok account as a target user.
2. Put the sandbox keys into `%USERPROFILE%\.sharkyclips\official_apps.json`
   (`{"tiktok": {"client_key": "...", "client_secret": "..."}}`) and start the app with
   `SHARKYCLIPS_OFFICIAL_API=tiktok` (dev only; never a user step).
3. Settings > Accounts > TikTok > **Connect** -> TikTok's page -> **Authorize**.
4. Share one clip. Unaudited apps can only post as "Only me" (`SELF_ONLY`): that is expected.
5. Record this run for the audit (see `screencast.md`).

## 5. Audit form (Content Posting API > "Apply for audit" / "Submit for review")

**Describe your app and how it uses the Content Posting API:**

> SharkyClips is a free desktop app for streamers (Windows, macOS, Linux). The user imports their own
> stream recording; the app finds highlights on the user's computer and makes vertical clips. When the
> user presses Share on a clip, SharkyClips shows TikTok's posting screen inside the app: the
> creator's nickname and avatar from creator_info, a "Who can see this video" choice with no
> preselected value (only the options creator_info returns), switches for comments, duet and stitch
> (disabled when the creator turned them off), the commercial content disclosure ("Your brand" /
> "Branded content", with the matching labels), a preview of the clip, and TikTok's Music Usage
> Confirmation. Nothing is posted before the user confirms. The clip is uploaded with Direct Post
> (FILE_UPLOAD, chunked), and the app checks the status with /v2/post/publish/status/fetch/ and tells
> the user when the post is live or why it failed. The user can disconnect at any time, which revokes
> the token.

**Expected daily posts / users:** start with "under 1,000 users, about 1-5 posts per user per day".

**Content:** only content the user created (their own stream recordings). The app does not scrape,
re-upload other people's content, or post automatically without the user pressing Share.

**Demo video:** see `screencast.md` (TikTok part). Upload as MP4, under the portal's size limit.

## 6. What the audit checks (all built; tick them in the recording)

| TikTok guideline | Where in SharkyClips |
|---|---|
| Show the creator's nickname / avatar before posting | share sheet, TikTok panel (`creator_info`) |
| Respect `max_video_post_duration_sec` | too-long clips are left out for TikTok with the reason |
| Privacy level chosen by the user, no default, only returned options | TikTok panel, privacy select (problem `privacy_missing` blocks Share) |
| Comment / Duet / Stitch toggles, disabled when the creator turned them off | TikTok panel |
| Commercial content disclosure with "Your brand" / "Branded content" and labels | TikTok panel (`disclose`, `brand_organic`, `brand_content`) |
| Music Usage Confirmation (and Branded Content Policy when branded) | consent line on the share sheet |
| Preview of the content | the big clip preview on the share sheet |
| Tell the user the post may take a few minutes and show the result | clip status (Processing -> Shared, link) |
| No watermarks / promotional branding added to user content | SharkyClips adds none (the user's own brand kit is optional) |

## 7. After approval

Follow "When a platform approves" in `README.md` (secret + `SWITCH["tiktok"] = True` + release).
