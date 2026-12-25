# Screen recording script (TikTok audit and Meta App Review)

Both reviews want a short video of the real app doing exactly what the permissions say, with the
platform's own consent screen. Record at 1920x1080, mouse visible, app language **English**, no music,
no third-party content: use `docs/demo/make_demo.py`'s synthetic stream as a normal import (clips of the
built-in sample project can't be shared). Keep each video 2-4 minutes. Speak or caption each step (captions are fine).

Setup before recording: a fresh Windows user or a fresh settings folder, SharkyClips installed from
the website, the dev build with the platform switched on (`SHARKYCLIPS_OFFICIAL_API=tiktok` or
`=reels`, sandbox / tester keys in `official_apps.json`, which only the relay on this computer reads). Log out of TikTok / Instagram in the
browser first, so the login and consent screens are shown.

`record_real.py` does all of this (see `real-consent.md`); the tables below are its storyboard.

## TikTok (Login Kit + Content Posting API)

Every scene names the permission it uses, in a white box next to the caption. The video is about TikTok only: the
recorder leaves the rows, tiles and lines of the other platforms out of the picture (it changes nothing on the TikTok
parts) and stops when one is still on the screen. Real run: the TikTok account must be **private** (TikTok's rule for
an app that is not audited yet), and the permission page opens in a window without an address bar, because the address
holds the client key.

| # | Show | Permission in the box |
|---|---|---|
| 1 | The SharkyClips home screen: what the app is | none yet |
| 2 | Settings > Accounts: TikTok "Not connected", press **Connect** | none yet |
| 3 | TikTok's own permission page with the three permissions, press **Authorize** | all three |
| 4 | Back in the app: TikTok "Connected" with the account's name and picture | user.info.basic |
| 5 | Pick a clip, **Share**. The TikTok panel: account, "Who can view this video" (empty, then "Only me"), comment / duet / stitch (all off), commercial content disclosure (on, labels, off), the preview, the Music Usage Confirmation | user.info.basic, video.publish |
| 6 | Share: Direct Post, "Only me", until TikTok says it is posted: "Shared" | video.publish |
| 7 | A second clip: tick **Send to TikTok as a draft** | video.upload |
| 8 | Share: "Draft sent. Open the notification in your TikTok inbox to post it." The board shows one clip "Shared", one "Draft sent" | video.upload |
| 9 | Settings > Accounts > TikTok > **Disconnect** | all three end here |

## Instagram (Instagram API with Unified Login)

| # | Show | Caption |
|---|---|---|
| 1 | The SharkyClips home screen and the privacy policy's "Instagram data" section (also the data deletion instructions) | "Privacy policy and data deletion instructions." |
| 2 | Settings > Accounts: Instagram "Not connected", press **Connect** | "The user connects Instagram once." |
| 3 | Meta's login page (Instagram or Facebook), the business portfolio, the Instagram account, then the list of permissions: confirm | "instagram_basic, instagram_content_publish, instagram_manage_insights. Meta adds the messages permission by itself; SharkyClips doesn't use it." |
| 4 | The short "Connecting Instagram to SharkyClips" page, then the app: Instagram "Connected", username and picture | "instagram_basic: the app shows which account is connected." |
| 5 | Pick a clip, press **Share** with Instagram on; the account (username, picture) and the caption show, the caption is editable | "The share screen shows the account; the caption is shown first." |
| 6 | Status Uploading -> Processing -> Shared, with the Reel's link | "instagram_content_publish: container, upload, publish." |
| 7 | Open the link: the Reel on the account | "The Reel is live on the user's professional account." |
| 8 | Later: the views next to the clip | "instagram_manage_insights: views of Reels posted with SharkyClips." |
| 9 | Settings > Accounts > Instagram > **Disconnect** | "Disconnect deletes the token and the numbers from this computer." |

## Google (YouTube)

| # | Show | Caption |
|---|---|---|
| 1 | The home screen and the privacy policy's "YouTube data" section | "Privacy policy: YouTube data (YouTube API Services)." |
| 2 | Settings > Accounts: YouTube "Not connected", press **Connect**, the app's note about Google's page | "Connecting is optional; the user presses Connect." |
| 3 | Google's account chooser and consent screen; the address bar shows the client ID | "One scope: youtube." |
| 4 | Back in the app: YouTube "Connected" with the channel's name and picture | "channels.list: the app shows the channel." |
| 5 | Pick a clip, press **Share**: title, text and channel; **More options** > a later time | "With a later time the clip is uploaded as private with that release time." |
| 6 | The upload, then "Goes out ..." | "videos.insert" |
| 7 | The planned clip, **Unschedule** | "The user can change or cancel it (videos.update, videos.delete). The app never touches videos it didn't upload." |
| 8 | Studio > **Channel style**, press the analyse button | "Only after the user starts it: titles, descriptions, tags and views of the user's own videos, read-only." |
| 9 | Settings > Accounts > YouTube > **Disconnect** | "Disconnect revokes the token and deletes the YouTube numbers and the Channel style data." |

## Do not show

* Any developer key, token, the settings folder contents, or the dev switch.
* Other people's content, real viewers' names or chat.
* Any browser helper filling in a page (that path is for users before approval and is not what the
  permission is for).

## The recorded videos (`videos/`, made by `record_demos.py`)

The three MP4s follow the tables above with the real app, the built-in synthetic sample stream and local
fake platform servers (the official TikTok / Instagram switch on, as after approval). Differences from the
tables, so nobody is surprised:

* The platform's login / consent pages are local **stand-ins** showing the real scopes, each with a visible
  "Demo recording" tag. For the reviewers, record them again with the platform's own consent screen
  (`record_real.py`, `real-consent.md`).
* "Open the link" (Instagram 7) is not shown: the fake post has no real
  page. The video shows the app's "Shared" line with its **Open post** button instead.
* When the post waits for the app's next publishing round, that idle time is cut out and the caption says
  so.
