# Platform approval: TikTok, Instagram and Google (SharkyClips' one-time job)

> **Türkçe özet:** Bu klasör, TikTok denetimi ve Meta incelemesi için formlara girilecek metinleri
> içerir. Kullanıcılar hiçbir başvuru yapmaz; bu iş SharkyClips'in. Formları Claude in Chrome
> doldurabilir: her alanın metni `tiktok.md`, `meta.md` ve `form-fields.json` içinde hazır. Onay
> gelince `backend/sharkyclips/official.py` içindeki `SWITCH` açılır ve yeni sürüm çıkar; gerisi hazır.
> Gizli anahtarlar yalnızca aracıda (`relay/`) durur, uygulamada ve CI'da asla.

Users never apply for anything. SharkyClips registers its own TikTok and Meta apps once, passes the
platform reviews once, and every user then just presses **Connect** (the platform's own page,
**Allow**) and later **Share**.

## Files

| File | What it is |
|---|---|
| `tiktok.md` | TikTok for Developers: app registration, Login Kit (Desktop), Content Posting API (Direct Post), scope reasons, the audit form, and what the audit checks |
| `meta.md` | Meta for Developers: the decision **appeal first vs. a new app**, app settings, Instagram API with Unified Login, permission reasons, App Review, Business Verification |
| `screencast.md` | The screen-recording script both reviews ask for (scene by scene, what to show and say) |
| `real-consent.md` | **Read before recording:** the videos with the platforms' real consent screens: what to set up, who does what, when the owner signs in |
| `form-fields.json` | The same form texts as plain field -> text pairs, for Claude in Chrome |
| `google.md` | Google OAuth verification: why SharkyClips asks for the `youtube` scope, API calls per feature, Channel style, limited-use statement |
| `videos/` | The demo videos: `real/sharkyclips-tiktok-demo-final.mp4` (TikTok review, only on the owner's computer; `sharkyclips-tiktok-demo.mp4` is an older stand-in without the drafts), `sharkyclips-instagram-demo.mp4` (Meta App Review), `sharkyclips-google-demo.mp4` (Google verification, as an unlisted YouTube link); `form-fields.json` > `videos` says which form takes which |
| `record_demos.py` + `.mjs` | Remakes the three videos from the real app (sample stream, fake platform servers, tagged consent stand-ins): `.venv/Scripts/python docs/platform-approval/record_demos.py [--only tiktok,instagram,google]` |
| `record_real.py` | The same videos with the platform's own consent page, into `videos/real/` (`real-consent.md`). Send these to the reviewers |

## What every text must say the same way

* Nothing is shared until the user presses **Share** or turns on **Autopilot** themselves. Autopilot is off by default
  and shares to YouTube only.
* The app shows the connected account's name and picture (Settings > Accounts, and the share screen).
* "Channel style" reads the titles, descriptions, tags and views of the user's own channel's videos, only after the
  user starts it, read-only, kept on the user's computer.
* `backend/tests/test_approval_texts.py` compares the permissions in the app, the privacy policy and these texts.

## Public pages the forms point to (already live on the website)

TikTok and Meta know the address below, so it stays open as it is (no custom domain, no redirect). Google's form
points to https://sharkyclips.com/ (`google.md`): the same website, with "why it uses YouTube data" on its home page.

| What | URL |
|---|---|
| Website / app homepage | https://utkualsir.github.io/sharkyclips-site/ |
| Privacy policy | https://utkualsir.github.io/sharkyclips-site/privacy.html |
| TikTok data section | https://utkualsir.github.io/sharkyclips-site/privacy.html#tiktok |
| Instagram data section (also the data deletion instructions) | https://utkualsir.github.io/sharkyclips-site/privacy.html#instagram |
| Terms of use | https://utkualsir.github.io/sharkyclips-site/terms.html |
| Instagram sign-in relay (OAuth redirect URI) | https://utkualsir.github.io/sharkyclips-site/connect/instagram.html |
| App icon (1024 px source) | `assets/icon/` in the repo (`installer/make_icons.py` makes every size) |

## What is already built (and tested against fake servers)

* `backend/sharkyclips/official.py`: per platform `SWITCH` (the app is approved: everybody may connect), `AUDITED` (it may
  post for everybody to see) and the app's public id. No secret is in the repo, in CI or in the installer
  (`installer/windows/build_installer.py` stops when it finds one).
* `relay/`: a small Cloudflare Worker that adds the app's secret to the sign-in request and keeps nothing
  (`relay/README.md`); `backend/sharkyclips/relay.py` is the app's side.
* Connect: TikTok Login Kit for Desktop with PKCE and the loopback redirect
  `http://127.0.0.1:*/api/platforms/tiktok/callback`; Instagram through Meta's Unified Login (`config_id`, login with Instagram or Facebook) with the website relay above
  (the app's port travels in the OAuth `state`, the code works once and only together with the app's secret, which the relay adds).
* Posting: TikTok Direct Post (`/v2/post/publish/video/init/`, chunked upload, status fetch) or a draft (`/v2/post/publish/inbox/video/init/`),
  Instagram Reels (resumable container, status, `media_publish`), retries, rate limits, token refresh
  in the background, one-click "Reconnect" when a sign-in really ends.
* Settings shows per platform "Connected" (with the account's name and picture) or "Not connected". Nothing about reviews or apps is
  shown to users.
* Until the switch is on: Share uploads to YouTube by itself. Instagram and Facebook already post by themselves for
  people with a role on the Meta app (1.2.116). For everybody else the upload page opens filled in (with the Helper) or
  together with the copied text and the selected video. No platform ever holds YouTube up.
* Tests: `backend/tests/test_one_click_publish.py`.

## When a platform approves

1. The relay must have the app's keys (`npx wrangler secret put ...`, see `relay/README.md`), and the public id in
   `official.IDS` must be the same one: `python scripts/relay_check.py` compares them.
2. Set that platform to `True` in `official.SWITCH`. TikTok's posting audit is a second yes: `official.AUDITED`.
3. Release as usual (patch bump, changelog). Nothing else changes: users see a **Connect** button for
   that platform in Settings > Accounts, and from then on Share posts there by itself.

## One honest limit (TikTok's rule, not ours)

TikTok's Content Sharing Guidelines (checked in the audit) require, for every Direct Post, that the
person sees the account the post goes to, picks who can see it (no preselected value), can turn
comments / duet / stitch on or off, discloses paid partnerships, and agrees to TikTok's Music Usage
Confirmation. So after approval, a TikTok post through the API keeps one short confirmation on the
share sheet (already built: `TikTokPanel` + the consent line). YouTube and Instagram go without any
question.
