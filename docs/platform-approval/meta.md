# Meta for Developers: Instagram posting through the official API

## 0. First decision: appeal the restriction, or make a new app?

**Background.** On 2026-11-16 Meta's Account Integrity team restricted the owner's business account for
"automation that breaks the rules". At that time SharkyClips drove Instagram through the API with a
self-made developer app and, separately, offered browser helpers. Since 1.2.50 every automatic call
to Meta is off, and since 1.2.103 the only automatic path left is the official Instagram API behind a
switch that stays off until Meta approves the app.

**Research (Dec 2026, Meta's own docs plus secondary sources):**

* A Meta app is owned by a developer account and, for Advanced Access, by a verified **Business
  portfolio**. Enforcement looks at the account and the assets connected to it, not only at one app.
  A new app under the same restricted developer account or portfolio inherits the risk and can be
  blocked at App Review or at Business Verification.
* Creating new accounts or apps **to get around** an enforcement action is itself against Meta's
  Platform Terms and Community Standards ("circumventing enforcement"). It can turn a temporary
  restriction into a permanent ban of the person, including their private Instagram / Facebook.
* A new app needs a full App Review anyway (screencasts, permission reasons, Business Verification).
  It does not skip any work compared to fixing the old standing.
* The appeal route depends on what was restricted: a business portfolio or ad account ->
  **Meta Business Suite > Account Quality** (business.facebook.com/accountquality) > the restricted
  asset > **Request review**; an Instagram profile -> Instagram app > Settings > **Account Status** >
  Request a review. Appeals have a time window (often stated as 180 days; verify the date shown on
  the Account Quality page).

**Recommendation: appeal first.** Do not create a new app or a new business portfolio while the
restriction stands.

1. Account Quality > restricted asset > Request review, with the appeal text below.
2. If the review restores the account: create the SharkyClips app **under that portfolio** (sections 1-6).
3. If the review is refused: wait for the end of any stated restriction period, then appeal once more
   with the 1.2.103 changes (official API only, no browser automation clicks Post). Only if Meta
   confirms the restriction does not cover developer apps should a new app be made; never a new
   identity to avoid the decision.
4. Until then Instagram keeps working for users the safe way: Share opens Instagram's upload page
   filled in and the person presses Share.

**Appeal text (paste into "Request review", max ~1,000 characters):**

> Hello, our business account was restricted on 16 November 2026 for automation. SharkyClips is a free,
> open-source desktop app that helps streamers post short clips of their own streams. We have since
> removed every unofficial or automated way of using Instagram. The app no longer contacts Meta by
> itself at all; by default it only opens Instagram's normal upload page with the user's video and
> caption filled in, and the person presses Share themselves. In the future we want to use only the
> official Instagram API with Instagram Login (content publishing) after a normal App Review, with
> clear consent, a public privacy policy (https://utkualsir.github.io/sharkyclips-site/privacy.html)
> and posting only when the user presses Share. We are sorry for the earlier setup and ask you to
> review and lift the restriction so we can go through App Review the official way. Thank you.

## 1. Create the app (only after section 0 allows it)

https://developers.facebook.com/apps/ > **Create app**

| Field | Text |
|---|---|
| App name | SharkyClips |
| App contact email | the owner's developer email (fill in by hand) |
| Use case | **Manage messaging and content on Instagram** ("Instagram API with Instagram Login") |
| Business portfolio | the verified SharkyClips / owner portfolio |

## 2. App settings > Basic

| Field | Text |
|---|---|
| Display name | SharkyClips |
| App domains | utkualsir.github.io |
| Privacy Policy URL | https://utkualsir.github.io/sharkyclips-site/privacy.html |
| Terms of Service URL | https://utkualsir.github.io/sharkyclips-site/terms.html |
| User data deletion | "Data deletion instructions URL": https://utkualsir.github.io/sharkyclips-site/privacy.html#instagram |
| App icon | SharkyClips logo, 1024 x 1024 |
| Category | Entertainment (or "Photo and video" if offered) |
| Platform | Website: https://utkualsir.github.io/sharkyclips-site/ |

## 3. Instagram > API setup with Instagram login

* Permissions to add: `instagram_business_basic`, `instagram_business_content_publish`,
  `instagram_business_manage_insights`.
* **Business login settings > OAuth redirect URIs:**
  `https://utkualsir.github.io/sharkyclips-site/connect/instagram.html`
  (the page forwards the code to the app on the user's own computer; see `README.md`).
* Deauthorize callback URL and Data deletion request URL: leave empty if the form allows it (no
  server stores anything); otherwise use the privacy page URL above.
* Add the owner's Instagram professional account as an **Instagram tester** for the test run.

## 4. Permission reasons (App Review > "Tell us how you'll use this permission")

**instagram_business_basic**

> SharkyClips is a desktop app that helps streamers share short clips of their own streams. We use
> instagram_business_basic to show the user which Instagram account they connected (username and
> profile picture) in Settings and on the share screen, so they always know where a clip will be
> posted. We read nothing else.

**instagram_business_content_publish**

> When the user presses Share on a clip they made from their own stream recording, SharkyClips posts
> that one clip as a Reel to the user's own Instagram professional account, with the caption the user
> sees and can edit on the share screen. We create a media container, upload the video, wait until it
> is processed and publish it, then show the user the link. Nothing is posted without the user
> pressing Share, and the app never posts on a schedule the user did not set.

**instagram_business_manage_insights**

> After a clip is posted, SharkyClips shows the user how many views and likes that Reel got, next to
> the clip in the app, so they can see which moments their audience likes. We only read insights of
> Reels the user posted with SharkyClips. Numbers stay on the user's computer and are deleted after 30
> days without a refresh and at once when the user disconnects.

**Platform / test instructions for the reviewer:**

> SharkyClips is a desktop app (Windows installer: https://utkualsir.github.io/sharkyclips-site/download.html).
> 1) Install and open SharkyClips. 2) Open Settings > Accounts and press Connect next to Instagram;
> log in with the test Instagram professional account and press Allow. 3) Open the sample project
> (included in the app) or import any short video, open a clip and press Share; keep Instagram
> switched on and press Share. 4) The clip appears as a Reel on the test account; the app shows the
> link and later the views. 5) Settings > Accounts > Disconnect removes the access.
> The screencast shows the same steps.

## 5. Business Verification and access level

* Meta normally asks for **Business Verification** of the portfolio before giving **Advanced Access**
  to these permissions (needed so accounts other than testers can connect). Prepare: legal name,
  address, a document (tax / registration or a utility bill in the business name), a phone number,
  and the website. If no company exists, Meta allows verification as an individual developer in some
  regions; check the options shown on the verification page.
* Request **Advanced Access** for all three permissions in App Review together with the screencast.
* Switch the app to **Live** mode after approval.

## 6. After approval

Follow "When a platform approves" in `README.md` (secret `reels` entry + `SWITCH["reels"] = True` +
release). Keep posting volume modest at first (SharkyClips already spaces Instagram posts, see
`web/igpace.py`), and never re-enable any browser automation that clicks Share.
