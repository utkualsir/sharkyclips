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
> captions, and lets the user share a clip to TikTok, YouTube Shorts and Instagram Reels from one
> share screen. The videos are made locally and go straight from the user's computer to the platform; SharkyClips has
> no server for them. Only the sign-in passes through a small stateless service that adds the app's secret key and
> stores nothing. TikTok is used only to post the clips the user chooses to share and to show which account a clip goes to.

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

* Turn on **Direct Post** (clips the user posts). "Send to TikTok as a draft" uses the product's inbox upload.
* Upload method: **FILE_UPLOAD** (the clip is a local file on the user's computer; no URL ownership
  verification needed).

## 3. Scopes and why (copy into the "reason" box of each)

| Scope | Reason |
|---|---|
| `user.info.basic` | To show the user which TikTok account is connected (name and profile picture in Settings) and which account a clip will be posted to (shown on the share screen before posting), as TikTok's posting guidelines require. |
| `video.upload` | To send a short clip to the user's own TikTok inbox as a draft (/v2/post/publish/inbox/video/init/, FILE_UPLOAD). Until the Content Posting API audit is passed, every clip a user shares to TikTok goes this way, and the share screen says so before the user presses Share. After the audit it happens only when the user ticks "Send to TikTok as a draft" (off by default) and presses Share. Only the video file is sent. SharkyClips tells the user to open the notification in their TikTok inbox, where they edit the video and post it themselves. It then checks the status (/v2/post/publish/status/fetch/) and shows "Draft sent"; a draft is never shown as shared before TikTok reports that the user posted it. Without the tick, a clip then goes out as a Direct Post with video.publish. |
| `video.publish` | To read the creator's posting options (creator_info) and to post the short clip the user chose to share directly to their own TikTok account, with the privacy level, interaction and disclosure settings the user picks on the share screen. Nothing is shared until the user presses Share or turns on Autopilot themselves. Autopilot is off by default and shares to YouTube only, so nothing is ever posted to TikTok without the user pressing Share. |

**Not asked for:** `video.list` (taken out on 12 December 2026, SharkyClips 1.2.106). The app shows no views or likes
of TikTok posts.

**`video.upload` is used since SharkyClips 1.2.131** (25 December 2026) for "Send to TikTok as a draft". The review asks
that every chosen scope is shown in the demo video, and the portal adds this one together with the Content Posting API.
The inbox upload takes the video only (no caption, no settings), at most 5 drafts may wait in 24 hours, and the app has to
tell the user to open the notification in the TikTok inbox: all three are said in the app. The demo video shows it.

## 4. Sandbox test (before the audit)

1. In the app's **Sandbox**, add the owner's TikTok account as a target user.
2. Since 1.2.132 the app never holds a secret: `record_real.py` starts the relay on this computer with the sandbox keys
   from `%USERPROFILE%\.sharkyclips\official_apps.json` and gives the app the public key only (dev only; never a user step).
3. Settings > Accounts > TikTok > **Connect** -> TikTok's page -> **Authorize**.
4. Set the test account to **private** (TikTok's rule for apps before the audit) and share one clip with
   "Only me": other choices are refused until the audit is done.
5. Record this run for the audit: `record_real.py` (see `real-consent.md`).

## 5. Audit form (Content Posting API > "Apply for audit" / "Submit for review")

**Describe your app and how it uses the Content Posting API:**

> SharkyClips is a free desktop app for streamers (Windows, macOS, Linux). The user imports their
> own stream recording; the app finds highlights on the user's computer and makes vertical clips.
> When the user opens the share screen for a clip with TikTok switched on, SharkyClips reads
> creator_info and shows TikTok's posting questions on that screen, above the Share button: the
> creator's username, nickname and profile picture, "Who can view this video" with no preselected
> value (only the options creator_info returns), checkboxes for comments, duet and stitch (all off
> at first, and disabled when the creator turned them off in TikTok), the commercial content
> disclosure (off at first; "Your brand" / "Branded content" with the matching labels), a preview of
> the clip, the editable caption, and TikTok's Music Usage Confirmation (plus the Branded Content
> Policy for branded content), which the user has to tick. Nothing is sent to TikTok before the user
> presses Share. The app's optional Autopilot is off by default and shares to YouTube only, never to
> TikTok. After Share there are 10 seconds to undo. The clip is uploaded with Direct Post
> (FILE_UPLOAD, chunked). Instead of a Direct Post, the user can tick "Send to TikTok as a draft" (off by
> default): the video then goes to the user's TikTok inbox with the inbox upload, the app says that the
> last step is the user's, and the user edits and posts it in TikTok. The app says that TikTok can take a few minutes to process the video,
> checks the status with /v2/post/publish/status/fetch/ and shows when the post is live or why it
> failed. The app adds no watermark or promotional text of its own. The user can disconnect at any
> time, which revokes the token and deletes it and the profile picture from the computer. The app reads no
> views, likes or lists of videos from TikTok.

**Expected daily posts / users:** start with "under 1,000 users, about 1-5 posts per user per day".

**Content:** Only content the user created (clips from their own stream recordings). The app does not copy or re-upload other people's TikTok posts, and nothing is posted to TikTok without the user pressing Share.

**Demo video:** see `screencast.md` (TikTok part). Upload as MP4, under the portal's size limit.

## 6. What the audit checks (all built; tick them in the recording)

Checked against TikTok's Content Sharing Guidelines (last updated 30 November 2026) on 11 December 2026.

| TikTok guideline | Where in SharkyClips |
|---|---|
| Fresh creator info; show the creator's nickname before posting | share screen, TikTok panel: picture, @username and nickname (`creator_info` is read every time the share screen opens; the picture is our addition, the rule asks for the nickname) |
| Stop when the creator can't post right now | TikTok's message is shown and Share is blocked until TikTok works again or the user switches TikTok off |
| Respect `max_video_post_duration_sec` | too-long clips are left out for TikTok with the reason |
| Title editable | the caption is shown on the share screen and can be edited under "More options" |
| Privacy level chosen by the user, no default, only returned options | TikTok panel, privacy list (problem `privacy_missing` blocks Share) |
| Comment / Duet / Stitch: none checked by default, greyed out when the creator turned them off | TikTok panel (`TIKTOK_DEFAULTS`) |
| Commercial content disclosure, off by default, "Your brand" / "Branded content" and labels | TikTok panel (`disclose`, `brand_organic`, `brand_content`); Share is blocked while it is on with nothing chosen |
| Branded content can't be private | "Only me" is disabled for branded content, with TikTok's sentence |
| Music Usage Confirmation (and Branded Content Policy when branded), before the button | linked consent line with a tick box right above Share |
| Preview of the content | the big clip preview on the share screen |
| Nothing is sent before consent | Share is blocked until the box is ticked; then 10 seconds to undo |
| Tell the user the post may take a few minutes and show the result | note under the result, clip status (Processing -> Shared, link) |
| Drafts: tell the user to open the inbox notification to finish and post | the line under "Send to TikTok as a draft", the confirm line above Share, and "Draft sent. Open the notification in your TikTok inbox to post it." |
| No watermarks / promotional branding added to user content | SharkyClips adds none (the user's own brand kit is optional and off) |

## 7. Where we stand

* **Approved on 25 December 2026** (Login Kit, Content Posting API; the three scopes above): everybody can connect since
  1.2.132 (`official.SWITCH["tiktok"]`).
* **The Content Posting API audit is still open.** Until it is passed, a Direct Post would only work for a private account
  with "Only me", so SharkyClips sends every clip as a draft (`official.AUDITED["tiktok"] = False`,
  `platforms.tiktok_drafts_only`), and the app shows no direct-post choices.
* **When the audit is passed:** set `AUDITED["tiktok"] = True` and release. The posting questions of section 6 come back by
  themselves, and "Send to TikTok as a draft" is a choice again.
* The app's secret is only in the relay (`relay/README.md`). TikTok's rules forbid giving it to users.
