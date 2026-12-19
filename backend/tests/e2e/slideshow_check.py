"""Photo slideshow, end to end (1.2.117): frontend/scripts/slideshow-check.mjs on a real server with a fake YouTube /
Instagram / Facebook, then the checks that need the files.

    python backend/tests/e2e/slideshow_check.py [--port 8193] [--lang tr] [--photos folder] [--shots folder] [--ai] [--keep]

The golden path runs the same as its step 8 (run()). --photos: 10 photos of your own instead of the drawn ones;
--ai: with the local model that looks at the photos (else the plain texts).
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import golden_path as G  # noqa: E402 - adds the paths of the app and the fakes


def _photo(i: int, w: int, h: int):
    """A drawn "photo": a landscape with a number, every one different."""
    from PIL import Image, ImageDraw, ImageFont

    from sharkyclips.slideshow import FONT_FILE

    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    top, low = ((40 + i * 37 % 160, 120 + i * 53 % 100, 220 - i * 29 % 120), (250 - i * 17 % 90, 190, 120 + i * 31 % 100))
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(a * (1 - k) + b * k) for a, b in zip(top, low, strict=True)))
    d.polygon([(0, h), (w * 0.3, h * 0.45), (w * 0.55, h * 0.8), (w * 0.8, h * 0.5), (w, h * 0.75), (w, h)], fill=(30, 70 + i * 12, 60))
    size = min(w, h) // 3
    d.text((w / 2, h * 0.35), str(i + 1), font=ImageFont.truetype(str(FONT_FILE), size), fill="white", anchor="mm")
    return img


def make_photos(root: Path, own: Path | None = None) -> None:
    """good/ (10: upright, wide, square, small, turned by the camera, PNG, WebP, AVIF), bad/, few/, song/."""
    for n in ("good", "bad", "few", "song"):
        (root / n).mkdir(parents=True, exist_ok=True)
    shapes = [(1200, 1600), (1600, 1067), (1200, 1200), (320, 240), (1080, 1920), (2400, 1600), (1500, 1125), (900, 1600), (4000, 3000), (1600, 900)]
    for i, (w, h) in enumerate(shapes):
        if own:
            break
        img = _photo(i, w, h)
        name = f"holiday {i + 1:02d}"
        from PIL import Image

        exif = Image.Exif()
        exif.get_ifd(0x8769)[36867] = f"2026:08:{i + 1:02d} 10:00:00"
        if i == 6:  # the camera was held sideways
            exif[274] = 6
            img = img.transpose(Image.Transpose.ROTATE_90)
        if i == 2:
            img.save(root / "good" / f"{name}.png", exif=exif.tobytes())
        elif i == 5:
            img.save(root / "good" / f"{name}.webp", quality=88, exif=exif.tobytes())
        else:
            img.save(root / "good" / f"{name}.jpg", quality=90, exif=exif.tobytes())
    if own:
        for f in sorted(own.iterdir())[:10]:
            (root / "good" / f.name).write_bytes(f.read_bytes())
    for i in range(3):
        _photo(20 + i, 1200, 1500).save(root / "few" / f"garden {i + 1}.jpg", quality=90)
    (root / "bad" / "broken.jpg").write_bytes(b"this is not a photo")
    sr = 44100
    wav = io.BytesIO()
    with wave.open(wav, "wb") as f:  # 40 s, louder in its second half
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        import numpy as np

        t = np.arange(sr * 40) / sr
        x = np.sin(2 * math.pi * 220 * t) * (0.15 + 0.45 * (t > 20)) * (0.6 + 0.4 * np.sign(np.sin(2 * math.pi * 2 * t)))
        f.writeframes((x * 32000).astype("<i2").tobytes())
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", "pipe:0", str(root / "song" / "my song.mp3")], input=wav.getvalue(), check=True)


def _frames(video: Path, at: list[int]) -> list:
    import numpy as np

    expr = "+".join(f"eq(n\\,{i})" for i in at)
    out = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"select='{expr}',scale=180:320:flags=area", "-fps_mode", "passthrough",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], capture_output=True, check=True).stdout
    return list(np.frombuffer(out, np.uint8).reshape(-1, 320, 180, 3).astype(float))


def run(app: str, ws: Path, home: Path, fake, meta, work: Path, shots: Path, budget: float, *, lang: str = "en",
        own: Path | None = None) -> dict:
    import numpy as np
    from PIL import Image

    make_photos(work, own)
    before, ig0 = len(fake.videos), len(meta.state["ig_posts"])
    helped0 = (home / "helped.jsonl").read_text(encoding="utf-8").count("\n") if (home / "helped.jsonl").is_file() else 0
    node = subprocess.run(["node", str(G.REPO / "frontend/scripts/slideshow-check.mjs"), app, str(work), str(shots), str(int(budget)), lang],
                          cwd=str(G.REPO / "frontend"), capture_output=True, text=True, encoding="utf-8", timeout=budget + 60)
    lines = node.stdout.strip().splitlines()
    if node.returncode != 0:
        print("\n".join(x[:1500] for x in lines), node.stderr[-3000:], flush=True)
        raise RuntimeError("the photo slideshow part failed (see above)")
    print("\n".join(lines[:-1]), flush=True)
    r = json.loads(lines[-1])
    project = ws / r["id"]
    video = project / "clips" / "slideshow.mp4"
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,avg_frame_rate,nb_frames:format=duration",
                                      "-of", "json", str(video)], capture_output=True, text=True, check=True).stdout)
    v, a = info["streams"]
    assert (v["codec_name"], v["width"], v["height"], v["avg_frame_rate"], v["nb_frames"]) == ("h264", 1080, 1920, "30/1", "600"), v
    assert a["codec_name"] == "aac" and 19.9 <= float(info["format"]["duration"]) <= 20.0, info
    assert r["max"] <= 180
    # what was seen before is what was made: the live preview and the video, frame by frame (and so in the new order)
    made = _frames(video, [f["frame"] for f in r["frames"]])
    diffs = []
    for f, frame in zip(r["frames"], made, strict=True):
        seen = np.asarray(Image.open(io.BytesIO(base64.b64decode(f["png"]))).convert("RGB").resize((180, 320), Image.Resampling.BOX), float)
        diffs.append(round(float(np.abs(seen - frame).mean()), 2))
    assert max(diffs) < 6, f"the preview and the video differ: {diffs}"
    # YouTube once for the first one, once for the few; Instagram once (the second by hand)
    ups = list(fake.videos.values())[before:]
    titles = [u["snippet"]["title"] for u in ups]
    assert len(ups) == 2 and titles[0].startswith(r["title"]), (titles, r["title"])
    assert r["words"]["description"].split("\n")[0] in ups[0]["snippet"]["description"], ups[0]["snippet"]
    assert len(meta.state["ig_posts"]) == ig0 + 1, meta.state["ig_posts"]
    helped = (home / "helped.jsonl").read_text(encoding="utf-8").splitlines()[helped0:]
    assert len(helped) == 1 and "instagram" in json.loads(helped[0])["page"], helped
    from sharkyclips.titles import locales

    assert r["language"] == lang and not any(locales.wrong_language(t, lang) for t in r["titles"]), (r["language"], r["titles"])
    G.log(f"slideshow: preview = video (difference {max(diffs)} of 255), {titles}, times in ms {r['times']}")
    r.pop("frames")
    return r


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8193)
    ap.add_argument("--lang", default="en")
    ap.add_argument("--photos", type=Path)
    ap.add_argument("--shots", type=Path)
    ap.add_argument("--ai", action="store_true")
    ap.add_argument("--keep", action="store_true")
    ap.add_argument("--timeout", type=float, default=600)
    args = ap.parse_args()
    sys.path.insert(0, str(G.REPO / "scripts"))
    import game_guard

    if game_guard.check("the slideshow check (renders)") != 0:
        return 3
    from fake_platforms import FakePlatforms
    from fake_youtube import FakeYouTube
    from safe_delete import safe_rmtree

    root = Path(tempfile.mkdtemp(prefix="sharkyclips-slides-"))
    home, ws, shots = root / "home", root / "workspace", args.shots or root / "shots"
    for d in (home, ws, shots):
        d.mkdir(parents=True, exist_ok=True)
    version = (G.REPO / "VERSION").read_text(encoding="utf-8").strip()
    (home / "config.json").write_text(json.dumps({
        "workspace_dir": str(ws), "onboarding_done": True, "llm_enabled": args.ai, "ui_mode": "easy", "ui_language": args.lang,
        "seen_version": version, "updates_seen": [version], "easy_tour_done": True, "platform_modes": {"tiktok": "semi"}}), encoding="utf-8")
    fake, meta = FakeYouTube(), FakePlatforms()
    google = fake.start()
    meta.state.update(fb_pages="pages", fb_page_post=True, fb_codes={"GOLDEN": True})
    env = G.env_for(home, google, meta.url)
    proc = None
    log = root / "server.log"
    try:
        r = subprocess.run([sys.executable, str(HERE / "golden_path.py"), "--connect"], env=env, cwd=str(G.BACKEND), capture_output=True,
                           text=True, encoding="utf-8", timeout=120)
        if r.returncode:
            raise RuntimeError(f"connecting the fake accounts failed:\n{r.stdout}\n{r.stderr}")
        with open(log, "w", encoding="utf-8") as out:
            proc = subprocess.Popen([sys.executable, str(G.BACKEND / "cli.py"), "serve", "--no-browser", "--port", str(args.port)], env=env,
                                    cwd=str(G.BACKEND), stdout=out, stderr=subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        app = f"http://127.0.0.1:{args.port}"
        G.wait_for("server up", lambda: G.get(app, "/api/app").get("version"), 120, 0.5)
        urllib.request.urlopen(app + "/", timeout=10).read()
        t0 = time.time()
        res = run(app, ws, home, fake, meta, root / "in", shots, args.timeout, lang=args.lang, own=args.photos)
        G.log(f"PASS in {time.time() - t0:.0f} s: {json.dumps(res, ensure_ascii=False)[:1500]}")
        return 0
    except Exception as exc:  # noqa: BLE001
        G.log(f"FAIL: {type(exc).__name__}: {exc}")
        if log.is_file():
            print("----- server log (tail) -----\n" + log.read_text(encoding="utf-8", errors="replace")[-5000:])
        return 2
    finally:
        if proc is not None:
            if proc.poll() is None:  # our own server, by its PID
                if os.name == "nt":
                    subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True)
                else:
                    proc.kill()
            proc.wait(timeout=30)
        fake.stop()
        meta.close()
        if args.keep:
            G.log(f"kept {root}")
        else:
            safe_rmtree(root)


if __name__ == "__main__":
    sys.exit(main())
