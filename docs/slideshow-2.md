# Video from photos 2.0 (1.2.117): decisions

Made for somebody over 50 who can copy photos to the computer and nothing more. Three steps, no setting needed:
choose the photos, watch the video, share it everywhere. Replaces the editor of `docs/phase-d3.md`.

- **Screens** (`pages/Slideshow.tsx`, `SlideEdit`, `SlideShare`, `SlideParts`, `slideshow.css`): letters >= 16 px, headings >= 22 px,
  buttons >= 48 px, one main button per screen, everything else under "Other settings". No technical word. Messages stay until
  closed. `slideshow-check.mjs` measures all of this on every screen and drives it with clicks only.
- **Live preview = video.** `slideplay.ts` draws on a canvas with the same numbers as `slideframes.Painter` (`slideshow.timeline`,
  `moment`, `zoom`): change both sides together; the check compares 7 frames with the finished MP4.
- **Length**: one total for the whole video, 2 s a photo by itself, at least 1 s a photo, never over `shortsfmt.clip_max_s()`.
- **Nobody is cut** (`photovision.py`): YuNet (faces) + NanoDet (people, animals, things), both shipped (4 MB, CPU). An upright photo fills
  the frame only when all faces fit, any other is shown whole over its blurred, darker copy. The zoom (<= 6 %) keeps every box inside.
- **Words** (`slidewords.py`): the local Ollama model looks at the photos when it can see; else a small free one is fetched once. Every
  title is read a second time by the model (`judge`). Plain titles from dates and file names are always there first.
- **The video is made when step 3 opens** (share lane), waits at most 5 s for the text at the start, then takes the plain one; the text a video was made with stays (`hook_kept`), so texts written later never make it again. Picture and sound are kept
  apart: another song only joins them again.
- **Music**: none (default), "I add it myself" = `by_hand` for Instagram / TikTok in the share plan, or an own MP3 / WAV / M4A (cut, -14 LUFS,
  soft start and end).
- **Never twice**: another slideshow of exactly the same photos that is already out counts as shared (`slideshow.twins`).
