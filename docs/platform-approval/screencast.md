# Screen recording script (TikTok audit and Meta App Review)

Both reviews want a short video of the real app doing exactly what the permissions say, with the
platform's own consent screen. Record at 1920x1080, mouse visible, app language **English**, no music,
no third-party content: use the built-in sample project or `docs/demo/make_demo.py`'s synthetic
stream. Keep each video 2-4 minutes. Speak or caption each step (captions are fine).

Setup before recording: a fresh Windows user or a fresh settings folder, SharkyClips installed from
the website, the dev build with the platform switched on (`SHARKYCLIPS_OFFICIAL_API=tiktok` or
`=reels`, sandbox / tester keys in `official_apps.json`). Log out of TikTok / Instagram in the
browser first, so the login and consent screens are shown.

## TikTok (Login Kit + Content Posting API)

| # | Show | Caption |
|---|---|---|
| 1 | The SharkyClips home screen, then the website's privacy policy and terms (scroll to "TikTok data") | "SharkyClips is a free desktop app for streamers. Privacy policy and terms." |
| 2 | Settings > Accounts: TikTok "Not connected", press **Connect** | "The user connects TikTok once." |
| 3 | TikTok's own login and authorisation page with the three scopes, press **Authorize** | "TikTok's consent screen: user.info.basic, video.publish, video.list." |
| 4 | Back in the app: TikTok "Connected" | "Connected. The token is stored encrypted on this computer." |
| 5 | Open the sample project, pick a clip, press **Share**, keep TikTok on | "The user picks a clip and presses Share." |
| 6 | The TikTok panel: nickname + avatar, "Who can see this video" (empty, then chosen), comment / duet / stitch switches, commercial content disclosure (turn it on, show the labels, turn it off), the preview, the Music Usage Confirmation line | "TikTok's posting rules: creator info, privacy chosen by the user, interactions, disclosure, music confirmation, preview." |
| 7 | Confirm and Share; the status goes Processing -> Shared with the link | "Direct Post with FILE_UPLOAD; the app checks the status." |
| 8 | Open the link in TikTok: the post on the account (in the sandbox it is "Only me") | "The clip is on the user's TikTok." |
| 9 | Back in the app: the views / likes next to the clip (video.list) | "video.list: views of the user's own posts." |
| 10 | Settings > Accounts > TikTok > **Disconnect** | "Disconnect revokes the token and deletes the data on this computer." |

## Instagram (Instagram API with Instagram Login)

| # | Show | Caption |
|---|---|---|
| 1 | The SharkyClips home screen and the privacy policy's "Instagram data" section (also the data deletion instructions) | "Privacy policy and data deletion instructions." |
| 2 | Settings > Accounts: Instagram "Not connected", press **Connect** | "The user connects Instagram once." |
| 3 | Instagram's login and consent screen listing the permissions, press **Allow** | "instagram_business_basic, instagram_business_content_publish, instagram_business_manage_insights." |
| 4 | The short "Connecting Instagram to SharkyClips" page, then the app: Instagram "Connected", username and picture | "instagram_business_basic: the app shows which account is connected." |
| 5 | Pick a clip, press **Share** with Instagram on; the caption is visible and editable | "The user presses Share; the caption is shown first." |
| 6 | Status Uploading -> Processing -> Shared, with the Reel's link | "instagram_business_content_publish: container, upload, publish." |
| 7 | Open the link: the Reel on the account | "The Reel is live on the user's professional account." |
| 8 | Later: views / likes next to the clip | "instagram_business_manage_insights: views of Reels posted with SharkyClips." |
| 9 | Settings > Accounts > Instagram > **Disconnect** | "Disconnect deletes the token and the numbers from this computer." |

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
  "Demo recording" tag. If a reviewer insists on the platform's own consent screen, re-record steps 2-4 with
  the sandbox / tester keys (the rest of the video stays valid).
* "Open the link in TikTok / Instagram" (TikTok 8, Instagram 7) is not shown: the fake post has no real
  page. The video shows the app's "Shared" line with its **Open post** button instead.
* When the post waits for the app's next publishing round, that idle time is cut out and the caption says
  so.
