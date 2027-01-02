# SharkyClips - notes for Claude Code

SharkyClips (called ClipForge before 1.2.1) is a free, local stream-highlight clipper: Python backend
(`backend/`, package `sharkyclips`, CLI `backend/cli.py`), React/Vite UI (`frontend/`, the built
`frontend/dist` is committed), installers in `installer/`. GitHub: `utkualsir/sharkyclips`.

## Permanent rules

### 1. Versioning (every update / phase)

- Every update or phase bumps the **patch** version by 0.0.1 (1.2.0 -> 1.2.1 -> 1.2.2 ...), unless
  the user asks for a different bump.
- The version lives in **one place: `VERSION`** at the repo root. The backend (`sharkyclips.__version__`,
  the UI via `/api/meta` and `/api/app`), the CLI, the updater and both installers read it. Never
  write the version anywhere else by hand (the READMEs are the one exception: README.md and the 11
  README.<lang>.md carry the version badge and the installer download link; AFTER the release,
  by `scripts/release.py readme`, `test_readme.py` checks them). README media: `python docs/demo/capture_readme.py --site --photos <folder>` (pictures of sharkyclips.com only; real app,
  synthetic demo, fresh settings folder; social preview: `docs/demo/make_social_preview.py`).
- Every bump gets a **CHANGELOG.md** entry `## [x.y.z] - YYYY-MM-DD`, written in **simple English
  first** (max B2, no file names, no code, no developer jargon): a 1-2 line summary paragraph, then
  the details under `### New` / `### Improved` / `### Fixed`. Then Turkish after `<!-- lang:tr -->`
  (summary + `### Yeni` / `### İyileştirmeler` / `### Düzeltmeler`), then es / pt / de / fr / hu /
  ru / ar / zh / ja, each after `<!-- lang:xx -->` inside `<details><summary>Language</summary> ...
  </details>`, translated from the English (summary first; group headings in that language, see
  `welcome.GROUP_HEADINGS`). The app's "What's new in x.y.z" popup (once per version, config
  `seen_version`) and the **Updates** page (every version, `welcome.release_history`, "New" badge
  until opened, config `updates_seen`) show the block of the UI language, English fallback.
  `test_updates_page.py` checks the format, so write it for users, not developers.
- Fixes that wait on main without a release stand at the top of CHANGELOG.md under `## Next version (not released yet)` (no
  brackets: the app, the website and the release notes skip it). The next bump moves them into its entry, in all 12 languages, and
  removes that part.
- Build the UI (`npm run build`) AFTER the VERSION bump: the bundle carries the version it was
  built from (`test_committed_ui_build_matches_version` fails otherwise; a build made before the
  bump caused the 1.2.47 / 1.2.49 "updated to an older version" bar).
- Also rebuild the website after the bump (`python docs/sitegen/build.py`): the committed `docs/site` must
  offer VERSION (`test_website.py`). The live site updates itself (1.2.78): installer.yml's "Publish the
  website" job attaches `website-<v>.zip` (real sizes + SHA-256), the site repo's hourly workflow puts it live,
  `site-check.yml` goes red daily when the live site != the newest release. Check by hand:
  `python docs/sitegen/check_release.py --site https://utkualsir.github.io/sharkyclips-site/`.
- Two addresses, one sitegen (after 1.2.135, `docs/sitegen/sites.json`): "old" = docs/site -> repo sharkyclips-site; TikTok's application,
  Meta's sign-in page (`connect/instagram.html`, `official.RELAY`) and the proof files are bound to it: never a custom domain, a redirect or a
  removed page there. "web" = https://sharkyclips.com/ -> repo sharkyclips-web (`build.py --site web --out <dir>`, never committed here): the app,
  the READMEs and Google's form link to it; its home page says why YouTube data is used (`about` in the texts). Its zip on the release is
  `website-sharkyclips.com-<v>.zip`; its CNAME file must stay. By hand: `bash docs/publish-site.sh [--web] "message"`.
- Before tagging, run EVERY CI check locally (1.2.93 owner rule): axe, layout, preview, release-note
  length / language checks (`test_updates_page.py`, `test_welcome.py`), i18n, ruff, the golden paths
  (`golden_path.py`, `swipe_check.py`, `timeline_check.py`, `manual-clip-check.mjs`). A check that can't run
  locally: push to main first and tag only once CI is green. No half-fix releases for one feature.
- Then (1.2.130: draft first, public last; never push a tag or create a release by hand): commit, `git push`, and
  `gh workflow run installer.yml --ref main -f release=true`. It waits until CI is green for that commit, makes a
  DRAFT release, attaches the installer, install.sh and the website (+ SHA-256), checks every file and only then
  publishes (this makes the tag): `scripts/release.py`, `test_release_flow.py`. A red step = nothing is public: find the
  cause, fix it, never "run it until it passes" (only a job that never got a machine is asked for again: start the release once an hour,
  at most 5 times a day, without asking the owner; then one line to the owner and the same the next day. Never skip that test).
- Last (1.2.130): `python scripts/release.py readme` downloads the public installer, checks its SHA-256 and only then moves
  the 12 READMEs to the new version; commit + push that. Until then they keep offering the last release that works.
  The updater offers only a strictly higher VERSION (semver) and never goes back.

- A commit that fixes an issue says `Fixes #N` on a line of its own (1.2.133; `(#N)` only names it: #57, #58 and #61 stayed open
  and nobody was told). A second line `Issue-Note #N: ...` (one line, indented lines after it belong to it; plain, short English:
  what was wrong, what changed, what to do now) goes into the comment the issue gets when the release is out
  (`scripts/issue_notes.py`, release-comment.yml; text only, never run, once per issue and version; try it with
  `tell --tag vX --dry-run`). `release.py gate` warns when a commit names an open bug without "Fixes". Never write "Fixes" for
  something that was not reproduced and proved: then answer by hand and leave the issue open.

### 2. "Under construction" flag (every work session)

- At the **start** of every work session, create `~/.sharkyclips/dev_in_progress.json`:
  `{"started_at": "<UTC ISO time>", "task": "<short task description>"}`
  (on Windows: `%USERPROFILE%\.sharkyclips\dev_in_progress.json`; honour `SHARKYCLIPS_HOME`).
- While it exists, the running app shows a slim "Update in progress - under construction" banner on
  every screen (task + start time), and starting heavy jobs asks first.
- **Remove it** when the work is committed and pushed, **and also when the session fails or is
  abandoned**. A flag older than 12 hours counts as stale: the banner hides and Settings shows a
  small note with a Remove button (`welcome.py`, `STALE_HOURS`).

### 3. Restart the running app after a release

- After the push, the user's running SharkyClips still runs the OLD Python code behind the new
  UI files (1.2.9 and 1.2.22 "bugs" were exactly that). So after every release: find the servers
  on ports 8000-8010 (`/api/app` shows `version`), and for each one still on the old version
  check `/api/jobs`: if nothing is queued / running, `POST /api/update/restart` (the supervisor
  restarts it on the new code) and wait until `/api/app` reports the new version. If jobs are
  running, don't interrupt them: tell the user (the UI shows a "restart to finish the update"
  bar). Only then test on the user's app or report the release as done.

### 4. Safe deletes (every command, every session)

- Destructive commands (delete, move, cleanup, `rm`, `rm -rf`, `Remove-Item`, `del`, `rmdir`,
  `shutil.rmtree`, `git clean`, overwriting moves) may ONLY target throwaway test / temp folders
  created in the SAME session (e.g. a `mkdtemp` folder, the scratchpad, a pytest `tmp_path`).
- NEVER run them on `~/.sharkyclips` (or `%USERPROFILE%\.sharkyclips`, `SHARKYCLIPS_HOME` when it
  points at a real folder), the user's projects / workspace folder, their videos, Downloads, or
  anything outside the repo and the temp folders. Inside the repo only files this session created.
  The app's own deletes go through `trash.py`; the user's data is never cleaned up by hand.
- Before ANY delete: print the resolved absolute path (symlinks / junctions / `..` followed), check
  it against this rule, and stop if it does not clearly pass. Never delete a path built from an
  empty or unset variable, a wildcard at a folder root, or the temp root itself.
- Tests clean up with `backend/tests/safe_delete.py` (`safe_rmtree`, `safe_unlink`,
  `check_target`): it prints the resolved path and raises `UnsafeDelete` for anything not strictly
  inside the system temp folder or inside a protected folder (`~/.sharkyclips`, Videos, Downloads,
  `~/SharkyClips`, the repo). `conftest.py` also routes every `shutil.rmtree` during tests through
  the same check (`test_safe_delete.py`).

### 5. No long jobs on the owner's PC (every session)

- No benchmark, test run or other job may take more than **30 minutes** on the owner's PC. Checks that
  need longer run in CI, or the result is **estimated** from a shorter run (and marked "estimated"
  wherever it is shown).
- Never start a long job (anything that may take more than a few minutes, or keeps the GPU / CPU busy)
  without saying so in the plan first: what it is, how long it should take, and its hard time limit.
- Give every such job a hard stop (timeout) at 30 minutes, run it only while no game is running, and stop
  it (with any local AI server it started, e.g. Ollama's `llama-server`) as soon as a game starts. The owner
  plays on this PC: a leftover benchmark once made a game run at 1-2 fps (phase D7, 2026-11-28).
- Before ANY heavy step (test suite, render, model, golden path) run `.venv/Scripts/python scripts/game_guard.py`
  (1.2.90): it checks every game SharkyClips knows (Delta Force, LoL, ... + the owner's own list), not lobbies,
  not a LoL end-of-game screen; exit 3 = a game runs: don't start (`--wait` waits). conftest (>=150 tests),
  quick-check --full/--layout, golden_path.py and swipe_check.py call it themselves.
- Option "run during the game": the default is OFF (stop when a game starts). Only when the owner says so
  in that session ("maç sırasında çalıştır") may jobs keep running while a game runs: then at below-normal
  priority, fewer test workers (`-n 4`), the 30-minute limit still holds, and it ends with that session.

### 6. Stop only your own processes, by PID (every command, every session)

- Never kill processes by name or image (`taskkill /IM`, `Stop-Process -Name`, `pkill`, `killall`,
  `Get-Process ollama | Stop-Process`, ...): not Ollama / `llama-server`, ffmpeg, python, node,
  browsers (Chrome, Edge, msedge), OBS, games or anything else. The owner's own copies may be running.
- Only stop a process this session started itself, by the PID it got when it started it (note the PID
  at start; `taskkill /PID <pid> /T`, `Stop-Process -Id <pid>`, `proc.kill()`). Before stopping it,
  check that the PID still belongs to that same command (name + command line), since Windows reuses PIDs.
- Never touch the owner's running SharkyClips or its jobs: no killing its server, its ffmpeg / Whisper /
  LLM workers or its browsers, no cancelling its jobs. The only allowed action is rule 3's
  `POST /api/update/restart`, and only when `/api/jobs` shows nothing queued or running.

### 7. Never touch the browsers' cookies (every test, check and lab script)

- No test, check, benchmark or lab script reads the cookies of a browser on this computer, not even to see whether it could.
  `SHARKYCLIPS_VOD_COOKIES=none` is the switch: the app then reads none at all (Kick / Twitch, YouTube, the check on the Settings page),
  whatever the settings say (`browsers.blocked`).
- Every script that imports sharkyclips or starts the app has `os.environ.setdefault("SHARKYCLIPS_VOD_COOKIES", "none")` below its
  imports, also a throwaway one in the scratchpad; a server started by hand gets it in its command. `scripts/vod_check.py` is "none" too;
  `--cookies <browser>` only when the owner asks for it in that session.
- `test_no_browser_cookies.py` checks the scripts, the CI files and the switch itself.

## Tools

Installed for the user (`--scope user`), not part of the repo. The permanent rules above always win over
what a skill or agent says (safe deletes, no long jobs, no commit / push / tag outside the release steps).

- **Context7** (MCP): look up the current docs before writing code against an outside API or library.
- **Playwright** (MCP; headless Edge, only `127.0.0.1` / `localhost`): proof of UI changes on a fixture
  server. It does not replace the layout / axe / golden path checks. `webapp-testing` (skill) = the same
  idea as a Python script.
- **superpowers** (plugin): multi-step phases: plan -> test first -> build -> review. Not for small fixes.
- **planning-with-files** (plugin): long tasks, the plan stays on disk across context resets.
- **code-reviewer** (agent): before every release, next to `product-supervisor` and `security-auditor`.
  `test-automator`: new or flaky tests. `accessibility-tester`: new screens and dialogs (after axe).
- Never commit their working files: `task_plan.md`, `findings.md`, `progress.md`, `.planning/`,
  `.playwright-mcp/`, `docs/superpowers/`.

## Working here

- Tests: `.venv/Scripts/python -m pytest -q` (from the repo root; tests use a throwaway
  `SHARKYCLIPS_HOME` and set `SHARKYCLIPS_NO_MIGRATE=1`). Lint: `.venv/Scripts/python -m ruff check backend`.
- Fast local loop (1.2.75, `docs/test-speed.md`): `.venv/Scripts/python scripts/quick-check.py`
  (lint + tests of the changed files, parallel), `--layout [--screens a,b]` adds a small layout
  smoke set, `--full` the whole suite (`-n 6 --dist loadfile`: more workers run the dev PC out of
  memory). The full layout matrix runs only in CI, in 4 shards (`LAYOUT_SHARD=i/n`).
- First language (1.2.125, owner decision): a NEW user (no settings, no videos) starts in the display language of Windows / macOS
  (`languages.system_language`, English when it is none of the 12), interface and content alike; existing settings never change. The
  release notes stay English first. Tests set it themselves: `SHARKYCLIPS_SYSTEM_LANGUAGE` (conftest: "en").
- Frontend: `cd frontend && npm run build` (also typechecks), `node scripts/check-i18n.mjs` (every
  key in all 12 locales of `UI_LANGUAGES`: en, tr, es, pt, de, fr, hu, ru, ar, zh, ja, pl; 1.2.98: also flags a sentence left in English and `{placeholders}` English lacks). Commit the rebuilt `frontend/dist`.
- Layout check (CI job "Layout"): `python frontend/scripts/layout-fixture.py <dir>`, serve with
  `SHARKYCLIPS_HOME=<dir>/home SHARKYCLIPS_VOD_COOKIES=none ... --port 8799`, then `LAYOUT_CHANNEL=msedge node
  frontend/scripts/layout-check.mjs http://127.0.0.1:8799 <project-id> [shots]` (`LAYOUT_QUICK=1`
  for a fast pass). It fails on overlapping panels, squeezed lists, cut-off content and sideways
  page scroll on every screen at 1024-1920 px, 700-1080 px high and phone width.
- Preview check (same CI job, same server): `node frontend/scripts/preview-check.mjs
  http://127.0.0.1:8799 <project-id>` compares the 9:16 live preview's pixels with the server's
  render plan (crop rects + zoom / shake samples) for split / crop / fit. The preview's cut and
  zoom math lives in `frontend/src/previewMath.ts`, a copy of `clips.split_rects`,
  `zoom.factor_out` and `fx.shake_at`: change both sides together (`test_preview_math.py`).
- Accessibility check (same CI job, same server): `node frontend/scripts/axe-check.mjs
  http://127.0.0.1:8799 <project-id>` runs axe-core (WCAG 2.1 A/AA + best practices) on the main
  screens and dialogs in both themes and the delete -> undo flow. Re-run one layout case fast with
  `LAYOUT_SIZES=1024x700 LAYOUT_LANGS=tr`.
- Tests never write to real folders: `conftest.py` points `SHARKYCLIPS_DOWNLOADS` and
  `SHARKYCLIPS_QUEUE_HOME` into the throwaway home (`test_isolation.py`).
- Deleting goes through `trash.py` (30-day `<workspace>/_trash`, Restore, Empty): never remove
  project files or originals directly, and never delete posts on the platforms unless the user ticks it.
- Automatic TikTok (1.2.42) = `tiktok_browser.py` driving TikTok Studio in SharkyClips' own
  Playwright profile (`<settings>/browser/tiktok-profile`, headed, off-screen, `--enable-automation`
  dropped). The LOGIN (1.2.43) is never automated: the installed chrome.exe started plain via
  `procs.launch_app` (visible, out of the server's job) on that profile; the automation only checks
  after every process on the profile is gone (TikTok answers an automated login window with
  "too many attempts"; navigator.webdriver stays true under Playwright's --remote-debugging-pipe even
  without --enable-automation). Fake browser for tests: `SHARKYCLIPS_TT_LOGIN_CMD`. Selectors are
  TikTok's `data-e2e` attributes, never texts. On a CAPTCHA / verification / login wall / unknown
  screen it stops and falls back to by hand: never add code that solves or bypasses those. Tests
  run against `backend/tests/fake_tiktok_studio.py` (keep it in step with real TikTok Studio
  changes); env `SHARKYCLIPS_TT_STUDIO`, `SHARKYCLIPS_TT_HEADLESS=1` (tests only), `_TT_PACE`,
  `_TT_TYPE_MS`, `_TT_TIMEOUT_SCALE`.
- Assisted upload (1.2.70, TikTok's default mode "assist", Instagram optional) = `assist.py` (the
  user's own browser started plain on a SharkyClips profile, no debugging port: `--remote-debugging-port`
  alone turns navigator.webdriver on) + the "SharkyClips Helper" extension in `assist_ext/` (written to
  `<settings>/browser/assist-extension` with its own key; Edge/Opera/Brave load it via `--load-extension`,
  Chrome needs the one-time Load unpacked guide) + `web/assist_api.py` (tasks, `/api/assist/ext/*` behind
  that key, the post job). It fills in and STOPS: never add code that clicks Post / Share
  (`test_assisted_upload.py` checks the extension code). Tests: fake extension reports + real headless Edge
  against `fake_tiktok_studio.py` / `fake_instagram.py`; `SHARKYCLIPS_ASSIST_DEFAULT=semi` in conftest.
  Decisions: `docs/assisted-upload.md`.
- Photo slideshow (1.2.72, 1.2.117 "Video from photos", 1.2.118 for small businesses, users over 50) = `slideshow.py` (data v3, undo, timeline, tidy / best 20,
  logo outro) + `slidekinds.py` (5 kinds, their signs and pace) + `photovision.py` (faces / things / `subject()` = what stands out; blurred, dark, double) +
  `slideframes.py` (the video, frame by frame; `overlays()` = every text; tall `c01`, wide `c02`) + `slidebiz.py` (the business once: logo, closing card) +
  `slidewords.py` (local vision model; hand-written craft words, hashtags, one certain title; plain texts as fallback) + `phonelink.py` (its own tiny server on the home
  network: one code = one phone, 25 min, only this video's photos in / video out, never the app's API) + `web/slideshow_api.py`; UI `pages/Slideshow.tsx`,
  `components/Slide*.tsx`. `frontend/src/slideplay.ts` is a copy of `slideframes.moment` / `Painter` / `slideshow.timeline`: change both together. Meta
  `kind: "slideshow"`; the stream lists and "Render all accepted" skip it. No music here (chosen in the app). Arabic signs: ASS Spacing must stay 0. Rules of its
  screens (>= 16 px, buttons >= 48 px, one main button, no technical word, messages stay) and the whole flow with an emulated phone: `backend/tests/e2e/slideshow_check.py`
  (golden path step 8; `--lang tr --ai --photos <dir>`, `SLIDES_VIEW=390x800`; `SHARKYCLIPS_PHONE_LINK_IP=127.0.0.1` in tests, "" = no network). HEIC via `pi-heif`
  (no GPL x265). Decisions: `docs/slideshow-2.md`. Made-up phone photos: `docs/demo/slidephotos.py`. A fixture server must set `SHARKYCLIPS_DOWNLOADS` too.
- Non-kill moments (1.2.77) = `highlights/signals/voice.py` (CPU pitch + loudness vs the speaker's own
  baseline: `voice_excited`, `scream`, `silence_break`), the `funny` / `fail` trigger lists (11 languages,
  `funny_line` / `fail_line`), the "talk" profile inside Gaming mode (`modes.detect_profile`: Just Chatting /
  IRL from category or title), `candidates.smart_window` (pre-roll from the build-up) + `clean_sentence_end` /
  `trim_dead_tail`, `candidates.headline` (the card's one reason, `frontend/src/headline.ts`) and spoken
  markers (`markers.find_spoken`, config `marker_phrases`: found in the transcript afterwards, no live mic).
  Measure engine changes with `docs/phase-d8/compare_picks.py` on shadow copies (never on the real projects).
- Phase D9 (1.2.78): caption words = `vocab.py` (per game, Whisper `hotwords` = your words + game names only,
  never slang: it made Whisper hear "EZ" in "okay"; correction inside `proof.fix_words`, Turkish endings
  "Reyna'yı"); translated burned captions = `clips.prepare_translation` (local LLM, original captions on failure);
  4 new caption styles + "Vary my style" = `edit/captionlook.py` (bundled OFL fonts via `fontsdir`); sample
  project = `sample.py` + `assets/sample/` (never publishable); YouTube errors with codes + browser cookies +
  one-click yt-dlp update = `ytdlp_tool.py`, `web/import_api.py`. Decisions: `docs/phase-d9.md`.
- One clip touches only itself (1.2.87, `test_no_rerender.py`): a clip's bleeps are "current" by
  `bleepcheck.clip_fingerprint` (its own words / voice words / deep-check items / fixes / edits; stored as
  `bleep_fp2`, old clips upgraded lazily while the old whole-project `bleep_fp` still matches), never by a
  file's mtime. A swear check of some clips adds to `swearscan.json` (`run_scan(merge=True)`, checked parts
  are not re-listened), never replaces it. Finished jobs never re-make a clip that has a video
  (`keep_existing=True`), and a shared clip's video is only re-made when the user edits that clip
  (`easy.is_shared`). A setting change applies to new / re-made clips only.
- LoL match data (1.2.89) = `game/lolive.py` (recorder thread started with the server: while "League of
  Legends.exe" runs it polls the game's Live Client Data API on 127.0.0.1, 2999 first, else the match
  process' listening ports; self-signed cert; match file `lol-match_<time>.events.json` into
  `<settings>/lol_matches/` only (1.2.101: never the recording folder; old files there are moved in by
  `lolive.adopt_from`, a deleted project takes the match files only it used into `<project>/match_data`); spectator / replay not recorded; diagnostics
  `/api/lol/status`, `<settings>/lol_matches/recorder.json`, log lines "LoL match data: ...") +
  `game/lolmatch.py` (video start from file name / mtime-length / creation time / OBS record start; only
  "high" / "medium" confidence is used, kept in `<project>/game_events.json`; the "game" signal then skips
  OCR). Tests: `fake_lol_client.py` (openssl makes a throwaway cert); conftest sets
  `SHARKYCLIPS_LOL_EVENTS=0` and `SHARKYCLIPS_LOL_DEFAULT_PORT=0` (never read a real game from a test).
  3 title options = `titles/options.py` (`publish.title_options`); a tap = the Easy clip pref title
  (`/title-pick`), never a highlights.json write.
- Swipe to pick (1.2.90) = `web/deck.py` (`<project>/deck.json`: pick / skip + undo log; skip is only a mark, the
  board's "Skipped" filter) + `components/SwipeDeck.tsx`; Share opens the normal ShareSheet. A swipe never starts a job.
  LoL match end = `game/matchend.py` (recorder GameEnd / API silent, else an idle process). E2E:
  `backend/tests/e2e/swipe_check.py` (fake YouTube; it must NOT keep golden_path's SHARKYCLIPS_NO_GOVERNOR: that
  also stops the publish loop) + `frontend/scripts/swipe-check.mjs`; CI runs it in the golden-path action.
- Live preview + match timeline (1.2.93): `GET .../candidates/{cid}/live` (`studio.live_view`: the plan from
  `platforms_api._render_options`, the renderer's `text_geometry`, `live.gaps` = what the preview can't show) +
  `components/LiveClip.tsx` (Quick pick, board, share sheet; never renders). Timeline = `game/loltimeline.py`
  (every match event in video time, side me / ally / enemy from the recorder's `roster`; stored as
  `game_events.json` "timeline") + `web/timeline_api.py` (events, clips, talk / laugh peaks, markers; POST
  `/timeline/range` = build-up per kind + `smart_end`, 5-180 s) + `components/MatchTimeline.tsx` (clusters,
  N / P, zoom). E2E: `backend/tests/e2e/timeline_check.py` (timeline-check.mjs + live-preview-check.mjs, 3 h /
  500 marks fixture; `--gif` remakes `docs/timeline-live-preview.gif`); CI runs it in the golden-path action.
- "Why this score?" (1.2.94) = `scorewhy.py` + `web/score_api.py` + `components/ScoreWhy.tsx`: the panel's parts are
  `analyze.SCORE_WEIGHTS` / `score_from_parts` (the same function `viral_score` uses; never a second copy, never an
  LLM "why"), points rounded to add up to the card's score (`card_score`: the sum for the clip as cut now). The
  suggestion = a `shaping.nudge` button tried without saving, shown only when it gains >= 1 point. E2E:
  `backend/tests/e2e/score_check.py` (+ `--gif docs/score-panel.gif`); CI runs it in the golden-path action.
- Speed + tray (1.2.98): the import announces its project early (`ingest(on_project=)`, preliminary meta
  `importing: True`), `prefetch.py` starts the game HUD scan next to Whisper (GPU only, never a guess over LoL match
  data; `game.scan` in-flight registry, `exclusive=False`), `compute_hype(on_partial=)` writes a "first look"
  highlights.json (`preliminary: True`, p-ids) before the slow game signal: `state.refuse_first_look` blocks share /
  deck / edit / render on it. The bottleneck left is the per-clip LLM analysis (render waits for all clips). Measure
  with `scripts/pipeline_bench.py` (`--weak --cut`, `--lol-history`). Tray: `close_to_tray` (default on),
  `start_with_windows` (Startup shortcut `launch --tray --hidden`, `SHARKYCLIPS_STARTUP_DIR` in tests); E2E
  `backend/tests/e2e/tray_check.py` (fake LoL exe via `SHARKYCLIPS_LOL_GAME_EXE`; moves real windows, run by hand).
- Simple flow (1.2.102): no Pro switch (`components/Easy.tsx` SimpleViewButton; the full-tools view = ui_mode "pro",
  opened from Settings > Advanced; `easy.ui_mode` moves everyone to easy once, config `ui_simple_flow`). Board ticks =
  deck.json pick / skip (`share.mark_checked`: score >= 70 / manual / else the best one; POST `/api/deck/{p}/check`),
  nothing ticked = Share off (never "all new"). Card = preview, score, title, tick, Edit (`components/ClipEditSheet.tsx`);
  Quick pick / manual clip in the board's "More" menu (`fixture-state.mjs` boardAction / tickAll / restoreDeck). Replay:
  `easy.FX_DEFAULTS` off, clip pref `replay` (Edit), `fx.REPLAY_MIN_PRIORITY` big moments only, limit fallback
  `shortsfmt.clip_max_s()`; the live preview plays it (`studio.live_replays`, `usePreviewPlayback`). Stuck game note =
  `game/stuckgame.py` (VRAM per process, no window / match over, never closes; env `SHARKYCLIPS_STUCK_GAMES=0` / `_FAKE`).
  E2E: `frontend/scripts/simple-flow-check.mjs` (fixture c11 has a big moment) + golden path's tick -> Share step.
- One-click share everywhere (1.2.103) = `official.py` (SharkyClips' own TikTok / Instagram apps: `SWITCH` per platform,
  OFF until the platform approves; public ids only, the secrets are at the relay (1.2.132 below);
  tests: env `SHARKYCLIPS_OFFICIAL_API=tiktok,reels` + `SHARKYCLIPS_OFFICIAL_APPS` = an ids file) + `platforms.official_start` /
  `official_connected` / `simple` / `meta_on()` (every old `META_AUTOMATION` read) / `purge_stats` (30 days, all on
  Disconnect: the privacy policy promises it). Instagram's redirect = the website relay `docs/sitegen/connect/` (port in
  the OAuth state). Instagram defaults to "assist" like TikTok. YouTube signed out = queued (`waiting.reason
  "reconnect"`, `publishing.resume_after_reconnect`), never failed; `youtube.keep_fresh` renews every 6 h. Settings shows
  `components/SimpleAccounts.tsx` only. Approval texts: `docs/platform-approval/`. Tests: `test_one_click_publish.py`.
- Laughter model (1.2.107): an analysis never downloads a model itself. `highlights/signals/laughter.py` `start_download()`
  (import start, the signal's `check`, app start when a `.part` is left) fetches ced-mini in a daemon thread through
  `downloads.fetch` (resume, retries reset on progress); until then the signal is skipped. State: `/api/laugh-model`,
  `components/LaughModel.tsx`. Tests: `SHARKYCLIPS_NO_LAUGH_DOWNLOAD=1` in conftest, `test_laugh_model.py`.
- Sharing goes first (1.2.108): job lane "share" (exports / covers / a shared clip's queued render + swear check,
  `jobs.hurry_clip`) runs next to the "gpu" lane; `gpugate.py` decides who may hold a heavy model (the analysis parks
  at `governor.checkpoint`, its Whisper moves out and back, never restarts). Lock rule: `gpugate._cv` is the LAST lock;
  never call `acquire()` / `room()` / a checkpoint while holding another lock (else `governor.holding_lock()`).
  `jobs.DATA_KINDS` = never two per project across lanes; `memory.py` keeps one heavy model per slot. `shortsfmt.ensure`
  = the only door before a Short's upload (exact 1080x1920, SAR 1:1, no rotation, <= 180 s to the frame, else fixed or
  refused); the full video never goes through it. After the upload `shortscheck.py` asks `youtube.com/shorts/<id>` (200 =
  Short, redirect = normal video; `SHARKYCLIPS_SHORTS_CHECK=0` in tests). Share files in tests are real clips
  (`backend/tests/shortfile.py`). Measure: `scripts/pipeline_bench.py <video> --share-during`.
- Long video (1.2.109) = `longvision.py` (one cheap picture scan: gray screen, shop, loading) -> `longfacts.py` (words, sound,
  match data, settings) -> `longedit.py` (the plan: what stays, why each cut; pure math, no edge inside a word) ->
  `longsound.py` (the whole sound in one pass: bleeps, 30 ms crossfades, -14 LUFS / -1.5 dB) -> `longrender.py` (picture cut to the
  frame, sound by samples; `<project cache>/long/`, kept file = the plan's digest) -> `longchapters.py`; jobs + endpoints
  `web/longedit_api.py` (`go_on()` at start continues a plan / render cut off by a restart), texts from the match's certain
  facts = `titles/longtext.py` + `longmeta.py` (plain titles in 12 languages as the fallback), cover / upload still `fullvideo.py`. Mode `long_video` edited | raw | off. It runs after the
  clips in the "gpu" lane and steps back for a share or a new import; `picked()`: an old project is never ticked by itself.
  UI `components/LongVideo.tsx` (card), `LongSheet.tsx`, `LongSettings.tsx` (Easy Settings > Advanced AND the full Settings).
  Question at the end of a Short = `question.py` (off by default; config `comment_question`, clip prefs `question` /
  `question_text`; written in English first, then put into the content language; last 2.5 s, drawn by `clips.build_ass` and the live preview alike). E2E: golden path step 7
  (`frontend/scripts/long-video-check.mjs`). Tests: `test_long_video.py`, `test_question.py`.
- UI 2.0 (1.2.112): view transitions = `frontend/src/vt.ts` (`viewTransition(kind, update, {from,to})`, one shared name `vt-hero`,
  `html[data-vt]`; pages load through `screen()` in App.tsx, never React `lazy`: it shows an empty frame), slim bar = `scrolled.ts`, all
  looks in `ui2.css` (loaded last). Glass = prefs `glass` (default on), `html[data-glass]`, colours `--glass-*` in themes.css, blur only
  on pseudo elements. Windows' "reduce motion" always wins (`motion.tsx`, `data-calm`). Checks: `ui2-check.mjs` (contrast from pixels),
  `tick-race-check.mjs` (board answers that arrive late and out of order must never undo a newer tick).
- Chapter names + long video share (1.2.113): `titles/chapterbook.py` = hand-written names per situation (12 languages), `titles/chapternames.py`
  = which of them are TRUE for a chapter (`happened` -> `options`), the local AI only picks by feeling; free AI names (checked) only where
  nothing is certain. Never let the small model write game chapters itself (it made nonsense). Your names: `mine`, kept by "write again"
  (`long_chapters` job, `fullvideo.rename_chapters`). The card's "Share to YouTube" asks in one line (`lv-ask`). One recording goes up once:
  `fullvideo.source_key` / `out_before` (registry), `again` = you said yes. The full upload waits between chunks while a clip uploads
  (`fullvideo_api._clips_first`); after a restart `resume_upload` hands it back to the publish loop when it can't go on.
- Instagram sign-in (1.2.114) = Meta's Unified Login (new apps can't have "Instagram Login"): `platforms.official_start` opens
  facebook.com/dialog/oauth with `official.REELS_CONFIG` (no scope: the configuration holds the permissions, `UNIFIED_SCOPES` = what the
  texts and the policy name), relay -> callback -> `_unified_finish` (code exchange on graph.facebook.com with the META app id + secret) ->
  `me/assigned_instagram_accounts` -> a `graph: "facebook"` token. The keys (at the relay since 1.2.132) are the Meta app's, not the Instagram app's.
  The old Instagram Login (`ig_start`, own developer app) stays. Facts and links: `docs/platform-approval/meta.md`, section 3.
- Share everywhere (1.2.116): board button `share-everywhere` -> `ShareSheet everywhere` (no compose; undo -> one result screen) ->
  `/api/share/{p}/publish {"everywhere": true}`: `share._fix_all`, a platform that can't go is left out (`left`: code + params), each
  platform starts in its own try (YouTube first). Facebook = platform `facebook` (`fbpage.py`, Pages only, the Meta sign-in of `reels`:
  `_pending["ig"]["for"]`, access revoked with the last of the two). Owner mode: `official.BEFORE_APPROVAL` (Meta: keys present =
  Connect shows, no switch); `adopt_official` takes over a pasted token of our own app; `connect_failed` / `giveup` = "waiting for
  Meta's approval". No official connection = `web/helped.py` (clipboard + upload page + Explorer in ONE call, only with a ready file;
  `SHARKYCLIPS_HELP_LOG` in tests writes instead of acting) + `HelpSteps` (Handoff.tsx). "assist" only where the Helper really is
  (`assist.has_helper`: Edge / Opera / Brave load it, Chrome only once it has spoken), never open a page nobody fills in. E2E: golden
  path step 6 (`frontend/scripts/share-everywhere-check.mjs`). Tests: `test_share_everywhere.py`.
- Own free key (1.2.119) = `services.py` (the user's OWN Zernio key: Instagram + TikTok; Upload-Post: Facebook; API v2 only, endpoints in
  `findings`-checked docs, key via `secretstore`, never in logs / answers / job params; `keep_fresh_soon` in its own thread) + `web/servicepost.py`
  (post mode "service": every step on disk before the next, one Idempotency-Key, `sent` = only followed, never by hand while unsure;
  `check_first` = "look at your account": only that platform's own Retry posts again, never "Retry all" / Share) + `components/OwnKeys.tsx`.
  Order: official connection > own developer app > service > `hand_mode()`. TikTok via Zernio is public only ("only me" impossible, draft =
  inbox). Fake server `backend/tests/fake_services.py`; E2E `own_keys_check.py`. Never embed the owner's key.
- Easy mode + first start (1.2.119): config `ui_big` -> `html[data-big="on"]`, `big.css` loaded last (16 px / 48 px; off = identical);
  `components/Welcome.tsx` (one question, two cards, `EmptyScreen`), `plainerror.ts` (server errors in plain words, 12 languages; the original
  goes into the report). Turkish texts use "siz" everywhere (app, site, README). E2E `first_start_check.py` (+ `big-check.mjs`). Promise text
  for platforms: "YouTube: one click. TikTok, Instagram, Facebook: ready, last step yours; with your own free Zernio account IG + TikTok go
  by themselves" (never an unconditional "one click everywhere").
- Style bank (1.2.124) = with "My style" on (guide mode, Turkish) no model writes a title: `titles/stylebank.py` + `stylebank_more.py` (hand-written lines: needs / conflicts /
  mood / shape / length) -> `bank.py` (loader) -> `bankfacts.py` (only PROVEN facts of the clip as cut now: match data, transcript, the note) -> `bankpick.py` (combined situation >
  strong event > moment > plain; no repeat in a video or the last 100; learning + your own lines in `<settings>/style/bank.json`; the model may only tag and pick a NUMBER) ->
  `guidewrite.py` (form). A new line: it must say what happened, true whenever its `needs` hold, no suffix on a slot; `test_style_bank.py` opens every line with 5 champions.
  The owner's guide file is private: compare 4-grams before a commit. Off = as before.
- The bank's language (1.2.126, the owner's rules, `test_style_bank.py` checks them): a title / hook is what a player shouts at that moment: hard dominance
  (`p`), rage (`t`) or chaos in the team (`c`); none of the three = delete the line. Short (15-45 characters, one punch is enough, from 14). Never (list:
  `stylebank.FORBIDDEN`): puns and comparisons from outside the game (police, rent, bill, office, cargo, food, tea), a narrator's or poet's sentence, a calm
  sentence. `{c}` first and in >= 40 % of a play's lines, the same verb and shouting at the enemy <= 1/4 of a situation, "BIKTIM / DELİRECEĞİM / KIRACAĞIM" once per
  situation and video, 12 in the bank. Never tell something you did not do as done; about the enemy a player may exaggerate. Events need proof: `{r}` = whom YOU
  killed (match data only), ÇALDIM = your own last hit, FF of the enemy / duo / LP only from the note or the words. 15-25 lines per main situation, 6-12 per combined
  one; read them one under the other. ` =` marks a sentence the owner asked for word for word. Measure on copies of real clips and read the output by hand.
- Right words (1.2.125): what a share really does = `frontend/src/sharetruth.ts` (auto / hand / wait per clip and platform; confirm lines, button, undo note
  and results all read it; never write such a text by hand). A title without the AI = `titles/plain.py` `now()` for EVERY fallback (bank -> template -> game +
  moment -> "Clip 3"), never the spoken words. `project.save_meta` merges under a lock (a dict from `load_meta` writes only its own changes; the import keeps
  `story`). Settings files are read with `config.read_text` (waits out a Windows lock; "can't open" is never "no settings"); `migrate.py` writes down what it could
  not move and tries again. A bank line that says you came out alive never lands on a death clip (`bank.SURVIVED`, else `-death`). Turkish says "siz"
  (`test_turkish_polite.py`). E2E: `share_truth_check.py` (golden-path action), `simple-flow-check.mjs` part 3b (edit window, Back closes it first).
- Browser checks on a shared fixture server set up their own state and put it back (`frontend/scripts/fixture-state.mjs`:
  mode checked after setting, settings / review / clips made by hand restored, also on a crash); prove order
  independence with `node frontend/scripts/run-shuffled.mjs <url> <pid> [rounds] [seed]`.
- Proof of a death + clip loudness (1.2.130): `titles/deathproof.py` = without the style bank a title may tell your death only when
  `facts["died"]` (match data, the game's death screen, or "öldüm" plainly said in the clip; `analyze._with_death`); `claims()` must know every new
  death line in 12 languages (`test_death_titles.py`). Every clip's sound goes through `loudness.level` (-14 LUFS, -1.5 dBTP in the file, +12 dB at
  most, nothing for silence / bare noise; one gain, so bleeps, music and slow motion keep their balance): `audiomix.plain` / `build`; the
  source is read with `decode(on_time=True)` (a late sound track never moves forward). Tests: `test_clip_loudness.py`.
- Smoothness in CI (1.2.130): a runner has no graphics card, frames come in steps of 16.7 ms there and say how busy the machine is. So
  `swipe-check.mjs` judges the page's own processor time per move there (`threadTicks`, <= 12 ms; healthy 4.4-6.7, a slow card 17) and keeps the 60 fps rule for a real card;
  never "fix" such a check by moving a frame limit. `repeat-check.yml` runs it 5x, 5x on a busy machine, and once with a slow card that must fail.
- TikTok drafts (1.2.131): "Send to TikTok as a draft" = `platforms.tiktok_init(file, None)` (inbox upload, `video.upload`, the video only, no text), TikTok setting
  `draft` in `web/multipost.py`, post status `drafted` (= in the inbox, never "shared"; followed for 3 days until TikTok says it was posted). Never through the Zernio
  key, never a half-sent Direct Post finished as a draft or the other way round. Tests: `test_tiktok_draft.py`. The review video:
  `docs/platform-approval/record_real.py record tiktok` (first `--dry-run`), storyboard `screencast.md`, `consent_windows.py` = the owner's key and "Filme al" windows.
- Sign-in relay + TikTok for everybody (1.2.132): no app secret in the app, the repo, CI or the installer (`build_installer.check_secrets` stops the
  build). `relay/worker.js` (Cloudflare Worker, free plan, `relay/README.md`) adds it to five fixed requests (`/v1/meta/check` = is our Meta key right, one word; a made-up code proves no key) and keeps nothing; the app's side is
  `relay.py` (`RelayDown` = "not now", never "signed out"). Only OUR apps use it; a user's own developer app goes to the platform directly.
  `official.SWITCH` = approved (everybody may connect), `official.AUDITED` = may post for everybody to see. While `AUDITED["tiktok"]` is False every
  clip through our connection is a draft (`platforms.tiktok_drafts_only`; last door `tiktok_init`), no `creator_info`, no direct-post choices; when TikTok's
  audit is passed: that one line + a release. A user whose Zernio key posts to TikTok keeps that and sees no Connect. Never send a TikTok clip another way
  by itself. TikTok tokens: 2 h, the refresh token changes every time (`_refresh_lock`). `scripts/relay_check.py` = live relay against `official.IDS`, a gate
  of installer.yml. Tests: `test_relay.py` (the real worker through node, `relay_server.py`), E2E `tiktok_connect_check.py` (golden-path action).
- Bug round (1.2.133): `vodjoin.py` = the only place that joins HLS parts (runs = same init / codec / clock; fMP4, byte ranges, a sound that
  starts late or isn't AAC; `first_cause` = ffmpeg's first real line, a full disk = `disk_full`; every other trouble = `PathFailed`, so the
  next way is tried). Errors the user fixes themselves: `code` in `errors.USER_FIX` or `user_fix=True` -> no Report button
  (`test_user_fix_errors.py` reads every `SharkyClipsError(` that says "first"). TikTok by the browser: "didn't show this post" = `check_first`, Retry
  looks at TikTok's own list before it may post again (`multipost._still_unsure`), nothing found out = nothing posted. Peaks count in the FINISHED
  file: `audiomix.finish(codec=clips.sound_args(spec))` encodes the sound alone, reads it back and holds it lower only where the encoder made it
  louder (one video encode as before). A Library card opens its own clip: `?from=library&clip=` (`library-clip-check.mjs`).
- Only a part of a video (1.2.134, #22): `part.py` = the one place for a part's times (`check`), its offset (`start_of(meta)`: whoever has a time of the
  ORIGINAL takes it away: chat, match data, marks, earlier posts; whoever shows one adds it) and the cut of a file (picture and sound as two inputs, the
  real start is measured, kept in `<project>/part.json` before the video gets its name). The id ends in `Part.key`; a whole video keeps its old id. Twitch /
  Kick = `vodfetch.only_part` (the WHOLE playlist must `fits` first, then only the needed pieces), YouTube = `ytpart.py` (its HLS pieces, H.264 + the original
  sound; any trouble = `PathFailed` -> the whole video, then cut, `part.whole` says so). The full-video upload is off (`part_full`), the shortened long video goes
  only by its own button. UI `frontend/src/part.ts` (the same rules as `part.check`: change both) + `components/PartPick.tsx`. Tests: `test_part.py` with
  `avsync.py` (where picture and sound really are in the original), `frontend/scripts/part-check.mjs`.
- Which ffmpeg (after 1.2.134): never trust the start time ffmpeg works out for a piece. 6.0 - 7.1 (Ubuntu 24.04: 6.1, CI job "Backend (ubuntu-24.04)")
  move a stream of an MPEG-TS that is read alone from the middle by the file's own start (so `part.wrap`: a whole .ts goes into an MKV there); since
  19 Dec 2026 the development version reads an fMP4 part's start from its start section (`vodjoin._wrong_clock`). `part.moved` / `vodjoin._moved` compare
  every cut and joined part with the original's packets: moved, or not measurable = the next way, never a silent success.
- A model is "here" only when its files are WHOLE (1.2.135, #64: a folder without model.bin counted as downloaded): `models.py` = the one door to the
  speech model (`find` = offline check: sizes from `trees/<commit>.json`, else the file's own format; `ensure` / `ready_path` = fetch only what is missing,
  resumed, hash-checked, one download at a time, `refs/main` last; names, version and hashes from the server are checked before they become paths). Never
  `snapshot_download` / "folder exists" as a check, never a model download inside a quick-test process with a time limit (`ready_path` first). It can't be
  opened = `transcribe._load_or_repair` (one repair), then `offline` / `no_space` / `blocked` / `wrong_file` (codes `model_*`, `plainerr.model_*`). Every other
  download: `downloads.is_whole(path, size)` with the size pinned next to its hash; a new model needs both. Tests: `test_model_files.py` (made-up caches, never the real one).
- YouTube without a connection (1.2.136): Google's 100 places are full, so `multipost.youtube_mode()` = "semi" for everybody who isn't connected (signed out
  stays "api": it waits for the reconnect). Share then goes through `manual.py` (file name = the title, cover next to it, `no_account`; ignored once connected),
  `helped.py` and `HelpSteps` with `parts`; the long video through `/long/hand`. Never fill in or change a page of YouTube (its terms, `docs/assisted-upload.md`).
  `ytdoor.py` reads https://sharkyclips.com/status.json (`youtube_connect`: full | open | verified) only when somebody new is about to connect; not reachable = as
  before. When Google approves: change ONLY that file in the repo sharkyclips-web, no release. `SHARKYCLIPS_STATUS_URL=""` in conftest and every fixture server.
  Tests: `test_youtube_by_hand.py`, `frontend/scripts/youtube-hand-check.mjs`.
- Calm screens (1.2.137, owner's order): `EasyHome` = one focus box (gold only there), under it ONE line (`home-row`: language, bleep, closed "Options" with content
  type + "What happened in this match?", what is set stands on the line), one thin line "Video from photos"; the sample only for somebody without a project. `ShareClips` = one
  main button `share-everywhere` ("Share {n} clips": n = ticked CLIPS; the long video is named by `share-long`, alone it gets its own words), small link `share-go` ("Check
  first" = the share window), both in the sticky `.share-act`; a card shows tick, score, play, bleep switch, Edit and `sh-card-more` (`components/ActionMenu.tsx`), nothing else.
  `ShareSheet`: button + what will happen in the fixed foot `.shs-foot`; a platform where nothing can go says why (`shs-stop-<p>`). Must fit 1280x720 in 12 languages, large
  text too: `frontend/scripts/calm-screens-check.mjs` (golden-path action, "simple").
- The opening of sharkyclips.com (1.2.137) = `docs/sitegen/intro.py`, home pages of the site "web" ONLY (never the old address), once per visit, 1.44 s, <= 15 KB, only
  transform / opacity, the same page for everybody (no bot check). Decided in <head> before the first paint; without JS / with "#..." / reduce motion it never comes; the
  stylesheet alone ends it at 2.4 s. The letters are shapes from Archivo 800 / 125 %: a new header font or logo = make them again. Check:
  `frontend/scripts/intro-check.mjs <web folder>` (CI, job "layout-checks", with `check-site.mjs`). The new address also decides its language bar right under the header
  and holds the first paint until the first screen is read (`FIRST_SCREEN`): no layout shift.
- The long video's own "Bleep swears" (after 1.2.138) = `long_edit.json` "bleep" (true / false / missing = the video's setting), POST `/long/bleep`. `replan` puts it
  into the plan and so into the file's digest: another choice = another file, only the sound is made again (`encoded` 0). Off = no deep swear check (`_unchecked`);
  captions, cover and texts stay clean like a clip's. `sound_lock` = why it is locked; `begin_upload` is the upload's first step and refuses a file that was
  changed since Share. `_share_lock` before `longedit.LOCK`, never the other way round. UI: `BleepLine` (one switch for clips and the long video). Tests: `test_long_bleep.py`.
- Titles of the long video (after 1.2.138): with "My style" = `titles/stylebank_long.py` (own file, `bank.long_version()`; `bank.version()` is part of every Short's key and must
  not change because of a long line) -> `bankpick.long_titles` (whole match: biggest event + how it ended; hook <= 50 characters, four builds, one real quote, own memory
  `recent["long"]`, never a title of the match's own Shorts; "general" lines only when nothing of the match is left). Without a style = `titles/longplain.py` (12 languages, by hand, only what
  `bankfacts.of_match` proves; the model picks, never writes); the model writes only when neither an event nor your champion is known (`longplain.unproven` checks it), the fixed
  pattern `longtext.PLAIN` is the last resort. No line tells a feeling or a row in the voice chat nobody proved; no gendered verb. A waiting draft changes only by "Refresh the
  titles" (`fullvideo.new_titles`, POST `/long/titles`, job `long_titles`); a typed title and everything on YouTube stay. Tests: `test_style_bank.py`, `test_long_plain.py`.
- Who a long-video title blames (after 1.2.138): the flag `~team` (own lines) / `stylebank_long.BLAMES` (lines of the first files) marks every title that puts it on your own
  team. `bankpick.long_titles`: at most one of the four, and never the first when the video before had one there (`recent["long_first"]`). A new line about the team needs the flag.
- Writing to us (after 1.2.138): an e-mail first, GitHub second. destek@sharkyclips.com for Turkish, support@ for the rest (one mailbox; the owner's own address stands nowhere).
  `feedback.ts` `supportMail` = one text for the window, mailto, Gmail and "Copy" (the whole link <= 1,900 characters, Windows opens no more), masked by `feedback.mask` + `scrub`
  (the same path rule: change both). The app never sends it. Site: `docs/sitegen/mail.json` + `WEB_WORDS` / `WEB_TERMS`, sharkyclips.com only; the old address stays byte for byte.
  Checks: `test_feedback.py`, `frontend/scripts/support-mail-check.mjs` (CI, job "layout-checks").
- Words of the next version wait for it (after 1.2.138): what only sharkyclips.com says stands in `docs/sitegen/web.json` (12 languages; home sections "long video" and "video from
  photos", its own comparison table), looks in `web.css`, pictures in `web/img`. A text under `next` / `mail_next` -> "x.y.z" shows up only once VERSION is there (`build.released`).
  The READMEs' "What's new" = `docs/readme/news.json` (version -> lines), written between the `<!-- news -->` marks by `release.py readme`, at most five lines: with every bump add that
  version's lines there, never by hand in a README. Pictures of what people can download: `docs/demo/capture_readme.py --app <worktree of the released tag>`.
  Tests: `test_website.py`, `test_readme.py`, `test_release_flow.py`.
- At most one release a week, except for urgent bugs (owner, 2026-12-27).
- Icons/logo come from `installer/make_icons.py` (one geometry; `frontend/src/components/Brand.tsx`
  and `backend/sharkyclips/web/splash.html` copy the same paths).
- Settings folder: `~/.sharkyclips` (`config.config_dir()`); `migrate.py` moves an old `~/.clipforge`
  over on start and renames old Windows shortcuts / the Apps & features entry.
- The dev PC (RTX 5070 Laptop, 8 GB) is a test machine only: never hardcode it. Whisper and the LLM
  never share the GPU. Browser tests: Playwright with `channel: "msedge"`, headless.
- README media (screenshots, GIF, social preview) show only the synthetic demo stream from
  `docs/demo/make_demo.py` (no third-party content); `docs/capture.mjs` retakes them from a server
  on a FRESH settings folder.
- Never make the GitHub repo public; the user does that.
