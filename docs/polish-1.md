# Polish 1 (1.2.81): one job, done well

<!-- REPORT-TR -->

## Status (paused 2026-12-03, work in progress on branch `polish-1-wip`, not released)

Done (tests green for the touched suites):
- A1 swears masked in titles / descriptions / hashtags (also stored ones, at load time and in the upload path)
- A2 no Turkish apostrophes / re-casing on English game words or ALL-CAPS words ("KİL'L" -> "KILL")
- A3 shared status from the upload history (other project of the same video, re-made clips): `history.match_posts`
- A4 TikTok "safe posts a day" cap, its setting and "next day" texts removed; one-full-video-a-day rule
  removed; planner texts no longer mention a daily limit (11 languages). YouTube's real upload quota stays.
- A5 opening an old project never re-renders clips that already have a video (`keep_existing`)
- C removed: mini game, hook A/B test + YouTube Analytics scope (scorer kept as `hookscore.py`), owner quota
  view, shared-pool counter + worker, Publish queue (its published / planned posts are imported once into the
  upload history: `history.import_publish_queue`, the old calendar file is only read)
- Dependabot PR #13 (Actions updates): fixed (composite actions, dependabot dirs, macOS test timeout), CI all
  green, MERGEABLE: merge it when resuming, then rebase this branch.

Still to do:
- A6 Settings page freeze (profile with a fixture server, then lazy sections)
- remove Game debug page link, UploadsLeft / "shared daily pool" pill, IG strip + waiting badge on Create
- B1 top bar (Create, Library, Settings + Pro switch + "..." menu), B2-B6 (home, clip cards, first-person
  descriptions, no "#Shorts" check done for captions, plain words), themes -> 3 presets + accent (migration)
- docs / site / privacy / verification docs: remove analytics scope, mini game, A/B, publish queue, pool
- full suite, UI build after the VERSION bump, golden path, checks in the real app, before/after screenshots
- release 1.2.81 (CHANGELOG 11 languages incl. what was removed and why), CI, site, app restart, Turkish report

## Decision log (written while working, unattended)

Goal: drop a video -> clips -> check / edit -> share. Bug fixes and simplification only (feature
freeze). Nothing is published to the owner's accounts, no project / clip / history / settings data is
deleted (old settings keys are left in config.json and simply ignored).

### Feature inventory: keep / move / remove

| Feature | Decision | Why |
|---|---|---|
| Import: file drop, link (YouTube / Twitch / Kick), recording folder (watch) | **keep (core)** | the first step of the one job |
| Clip finding (transcribe, signals, LLM picks, non-kill moments, talk profile) | **keep (core)** | the product |
| Captions + bleeps + swear check (bleep report, strict check, voice pass) | **keep (core)** | needed for safe posting |
| Caption words per game / corrections | keep (core, inside captions) | captions must be right |
| My-style titles + descriptions | **keep (core)**, fixed (first person, no swears) | the text that goes out |
| Clip editing (trim, captions, edit sheet, Pro editor, transcript editor) | **keep (core)** | "check / edit" step |
| Share sheet: YouTube automatic, TikTok / Instagram assisted, Upload manually | **keep (core)** | the last step |
| Upload history | **keep (core)**, moved into Library (tab) | "did I post this?" |
| Trash (30 days) | **keep (core)** | safe deletes |
| Updates (release history) | **move** -> small "..." menu | not part of the daily job |
| UI language switch in the top bar | **move** -> "..." menu (home keeps one big switch) | one language control per screen |
| Photo slideshow | **move** -> "..." menu (was a button on Create) | extra, not the main path |
| Themes / personalization | **move/trim**: Settings only, 3 presets (Classic, Light, Midnight) + accent | fewer choices |
| Upload stats | **move** -> Library > History | numbers, not a daily step |
| Live markers (hotkey, "clip it", !clip) | **move** -> Settings > More | extra |
| Motion graphics (on/off) | **move** -> Settings > More | extra |
| Translated captions | **move** -> Settings > More / clip edit sheet | extra |
| Pro mode (Library, Publish list/calendar, Queue, Studio, Best-of, Stories) | keep behind the Pro switch; Stats -> "..." menu | power users |
| Channel monitoring (Kick / Twitch / YouTube), Autopilot, phone approval, LAN | keep in Settings (off by default) | automation users rely on it |
| Cover studio, my-voice dub, study cards, visualizer, music | keep (Pro / clip edit), unchanged | not on the main path already |
| Waiting mini game ("Beklerken oyna") | **remove** | toy, not part of the job; loads code and a dock on every screen |
| Hook A/B test + YouTube Analytics (yt-analytics.readonly scope) | **remove** | half-used; needs an extra Google permission; the predicted hook stays as the normal hook |
| Owner quota view (Cloud Console link setting) | **remove** | developer tool inside the user app |
| Shared-pool counter (prepared, always off) | **remove** | dead code |
| "Shared daily pool" pill in the top bar | **remove** | technical term on every screen; quota shows only in the share screen when it matters |
| Publish queue / Yayın Kuyruğu (folder for an outside uploader, own per-day limits and next-day rollover) | **remove** | duplicate queue next to the share sheet + assisted upload; source of the leftover daily-limit rules |
| TikTok "safe posts a day" cap + next-day rollover texts | **remove** | 1.2.68 already said "no daily limit"; leftovers confused (bug A4) |
| Yellow "Instagram posts waiting" strip + "N uploads waiting" badge on Create | **remove from Create** (pending items live in Library) | no nagging |
| "Find clips" button | **remove** (drop / pick starts at once; a link starts with Enter or its small Start button) | one less step |
| Game debug page (#/p/<id>/game, linked from Pro project) | **remove** | debug page reachable from the normal UI |

### Bugs (section A)

(filled in below as they are fixed)
