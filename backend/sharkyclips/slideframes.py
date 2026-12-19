"""The picture and the sound of a photo slideshow (1.2.117, see slideshow.py).

  compose()   one photo as a 9:16 picture: cropped or whole over its blurred copy (photovision.layout), a light, careful
              correction of light and color, sharpened a little after the resize
  Painter     any frame of the video: two pictures, the slow zoom, the transition, the texts, the logo at the end.
              frontend/src/slideplay.ts draws the same thing in the browser with the same numbers (change both together;
              the golden path compares them)
  render()    the frames go to ffmpeg (NVENC / QSV / AMF / VideoToolbox, else x264 on the CPU). The picture is kept, so
              another song or no song at all only takes a moment
  song_track() the user's own song: its strongest part, as long as the video, -14 LUFS, soft start and end
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import shutil
import subprocess
import tempfile
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

import numpy as np

from . import slideshow as S
from .errors import SharkyClipsError, require_tool
from .procs import no_window
from .project import Project, replace_retry

OVER = 1.0667  # the stills are this much bigger than the video: zoomed in they are still sharp
PREVIEW_W, PREVIEW_H = 360, 640  # render(preview=True): small and fast, for checks
FADE = 8  # frames a text needs to come and go
SPRITE = {"w": 360, "h": 640, "cols": 9}  # the logo at the end, all frames on one picture, for the live preview
ZOOM_OUT = 0.22  # "zoom" transition: how much closer the old photo comes while it leaves


# ===================================================================== one photo


def _correct(a: np.ndarray) -> np.ndarray:
    """Light and color, carefully: a flat or dark photo gets a bit more range, a good one stays as it is."""
    luma = (a[::4, ::4, :3] @ np.array([0.299, 0.587, 0.114], np.float32)).ravel()
    if luma.size < 16:
        return a
    lo, mid, hi = (float(v) for v in np.percentile(luma, (0.6, 50, 99.4)))
    if hi - lo < 24:  # a plain surface: nothing to correct
        return a
    black = min(lo, 14.0) * 0.8
    gain = min(1.14, 250.0 / max(1.0, hi - black)) if hi < 250 else 1.0
    gamma = 1.0
    if mid < 84:
        gamma = max(0.82, 1 - (84 - mid) / 260)
    elif mid > 190:
        gamma = min(1.1, 1 + (mid - 190) / 400)
    if black < 1 and gain < 1.01 and gamma == 1.0:
        return a
    x = np.clip((np.arange(256, dtype=np.float32) - black) * gain, 0, 255) / 255
    lut = np.clip(np.power(x, gamma) * 255 + 0.5, 0, 255).astype(np.uint8)
    return lut[a]


def _resize(a: np.ndarray, w: int, h: int) -> np.ndarray:
    import cv2

    ih, iw = a.shape[:2]
    if (iw, ih) == (w, h):
        return a
    small = w < iw
    if small and iw / w > 2.2:
        a = cv2.resize(a, (w, h), interpolation=cv2.INTER_AREA)
    else:
        a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LANCZOS4)
    amount = 0.25 if small else 0.55
    soft = cv2.GaussianBlur(a, (0, 0), 1.0 if small else min(2.4, 1.0 * w / iw))
    return cv2.addWeighted(a, 1 + amount, soft, -amount, 0)


def compose(img, look: dict, w: int, h: int) -> np.ndarray:
    """One 9:16 picture (RGB array). Never stretched, never a black bar."""
    import cv2

    a = np.asarray(img)
    ih, iw = a.shape[:2]
    c, p = look["crop"], look["place"]
    x0, y0, x1, y1 = round(c[0] * iw), round(c[1] * ih), round(c[2] * iw), round(c[3] * ih)
    cut = _correct(np.ascontiguousarray(a[y0:max(y0 + 1, y1), x0:max(x0 + 1, x1)]))
    if look["mode"] == "fill":
        return _resize(cut, w, h)
    # the blurred copy: the middle of the photo, big and dark
    ch, cw = cut.shape[:2]
    s = max(w / cw, h / ch)
    bw, bh = min(cw, max(1, round(w / s))), min(ch, max(1, round(h / s)))
    mid = np.ascontiguousarray(cut[(ch - bh) // 2:(ch - bh) // 2 + bh, (cw - bw) // 2:(cw - bw) // 2 + bw])
    tiny = cv2.resize(mid, (max(9, w // 12), max(16, h // 12)), interpolation=cv2.INTER_AREA)
    tiny = cv2.GaussianBlur(tiny, (0, 0), 3.2)
    frame = cv2.GaussianBlur(cv2.resize(tiny, (w, h), interpolation=cv2.INTER_CUBIC), (0, 0), w / 110)
    frame = np.clip(frame.astype(np.float32) * 0.5, 0, 255)
    fw, fh = min(w, max(1, round(p[2] * w))), min(h, max(1, round(p[3] * h)))
    x, y = (w - fw) // 2, (h - fh) // 2
    shade = np.zeros((h, w), np.float32)  # a soft shadow lifts the photo off the blurred copy
    pad = max(2, w // 90)
    shade[max(0, y - pad // 2):min(h, y + fh + 2 * pad), max(0, x - pad):min(w, x + fw + pad)] = 0.55
    shade = cv2.GaussianBlur(shade, (0, 0), pad * 1.4)
    frame = (frame * (1 - shade[:, :, None]) + 0.5).astype(np.uint8)
    frame[y:y + fh, x:x + fw] = _resize(cut, fw, fh)
    return frame


def _save_jpg(a: np.ndarray, dest: Path, quality: int) -> None:
    from PIL import Image

    tmp = dest.with_name(dest.stem + ".part.jpg")
    Image.fromarray(a).save(tmp, "JPEG", quality=quality, subsampling=0 if quality > 92 else 2)
    replace_retry(tmp, dest)


def write_small(img, dest: Path) -> None:
    """The thumbnail: the whole photo."""
    small = img.copy()
    small.thumbnail((S.THUMB, S.THUMB))
    _save_jpg(np.asarray(small), dest, 84)


def write_view(img, look: dict, dest: Path) -> None:
    """The picture the live preview shows."""
    _save_jpg(compose(img, look, S.VIEW_W, S.VIEW_H), dest, 88)


# ===================================================================== the logo at the end


def _outro_dir(w: int, h: int) -> Path:
    from . import config

    return config.config_dir() / "cache" / "slideshow" / f"outro{S.VERSION}_{w}x{h}"


_outro_lock = threading.Lock()


def outro_frames(w: int, h: int) -> list[Path]:
    """The logo's frames in this size: drawn once per computer, then kept."""
    n = int(round(S.OUTRO_S * S.FPS))
    d = _outro_dir(w, h)
    files = [d / f"o{i:03d}.png" for i in range(n)]
    with _outro_lock:
        missing = [i for i in range(n) if not files[i].is_file()]
        if missing:
            d.mkdir(parents=True, exist_ok=True)

            def one(i: int) -> None:
                tmp = d / f"o{i:03d}.part.png"
                S.outro_frame(i / S.FPS, w, h).save(tmp, compress_level=1)
                replace_retry(tmp, files[i])

            one(missing[0])  # the background is drawn once and shared
            with ThreadPoolExecutor(min(8, os.cpu_count() or 2)) as pool:
                list(pool.map(one, missing[1:]))
    return files


def outro_sprite() -> Path:
    """All frames of the logo on one picture (the live preview shows one after the other)."""
    from PIL import Image

    w, h, cols = SPRITE["w"], SPRITE["h"], SPRITE["cols"]
    dest = _outro_dir(w, h) / "all.jpg"
    if not dest.is_file():
        files = outro_frames(w, h)
        sheet = Image.new("RGB", (w * cols, h * math.ceil(len(files) / cols)))
        for i, f in enumerate(files):
            with Image.open(f) as im:
                sheet.paste(im, (i % cols * w, i // cols * h))
        _save_jpg(np.asarray(sheet), dest, 90)
    return dest


# ===================================================================== the texts


def font_for(lang: str) -> str:
    """The app's font for Latin scripts; scripts it has no letters for use a system font
    (libass shapes Arabic and joins it right to left)."""
    import platform

    system = platform.system()
    if lang == "zh":
        return {"Windows": "Microsoft YaHei", "Darwin": "PingFang SC"}.get(system, "Noto Sans CJK SC")
    if lang == "ja":
        return {"Windows": "Yu Gothic", "Darwin": "Hiragino Sans"}.get(system, "Noto Sans CJK JP")
    if lang == "ar":
        return {"Darwin": "Geeza Pro"}.get(system, "Arial")
    if lang == "ru":
        return {"Windows": "Arial", "Darwin": "Helvetica Neue"}.get(system, "DejaVu Sans")
    return S.FONT_NAME


SIDE = S.SAFE["right"]  # the texts are centred, so both sides keep the wider margin
TOP_Y, LOW_Y = S.SAFE["top"] + 40, 1380  # a text at the top starts here, one further down ends here (of 1920)


def _hook_size(text: str, lang: str) -> tuple[int, int]:
    """(font size, lines) of the text at the start."""
    n = len(text) * (1.7 if lang in ("zh", "ja") else 1.0)
    size = 150 if n <= 14 else 124 if n <= 30 else 98
    return size, max(1, math.ceil(n * size * 0.42 / (S.W - 2 * SIDE)))


def _covers(p: dict, y0: float, y1: float) -> float:
    """The share of this photo's faces that a text between y0 and y1 would cover."""
    part = whole = 0.0
    for b in (p.get("look") or {}).get("boxes") or []:
        if b[4] != "face":
            continue
        wide = max(0.0, min(b[2], 1 - SIDE / S.W) - max(b[0], SIDE / S.W))
        part += wide * max(0.0, min(b[3], y1 / S.H) - max(b[1], y0 / S.H))
        whole += (b[2] - b[0]) * (b[3] - b[1])
    return part / whole if whole else 0.0


def overlays(data: dict, tl: dict, lang: str) -> list[dict]:
    """Every text of the video: {"key", "kind", "text", "place", "start", "end"} (frames)."""
    live = S.active(data)
    segs = tl["segments"]
    out = []
    words = S.texts(data, lang)
    for k, text in enumerate(words):
        if text:
            end = segs[k]["start"] + segs[k]["len"] + (segs[k]["tail"] // 3)
            out.append({"kind": "label", "text": text, "place": "top",
                        "start": segs[k]["start"] + (tl["xfade"] // 2 if k else 5), "end": min(end, tl["outro_at"] or end)})
    hook = S.hook_of(data)
    if hook and segs:
        start = 9
        end = min(96, (tl["outro_at"] or tl["frames"]) - 4)
        size, lines = _hook_size(hook, lang)
        tall = size * 1.15 * lines
        first = live[0]
        low, top = _covers(first, LOW_Y - tall, LOW_Y), _covers(first, TOP_Y, TOP_Y + tall)
        place = "top" if low > 0.08 and top < low * 0.6 and not words[0] else "low"
        out.append({"kind": "hook", "text": hook, "place": place, "start": start, "end": end})
    for o in out:
        o["key"] = hashlib.sha1(json.dumps([S.VERSION, 7, o["kind"], o["text"], o["place"], lang]).encode()).hexdigest()[:16]
    return out


def _ass(o: dict, lang: str) -> str:
    from .clips import _ass_escape

    font, text = font_for(lang), _ass_escape(o["text"])
    wide = lang in ("zh", "ja")
    if o["kind"] == "label":  # dark letters on a sign-yellow box, one line
        room = S.W - 2 * SIDE - 40
        size = min(92, max(46, int(room / max(1, len(o["text"]) * (1.0 if wide else 0.62)))))
        style = f"{font},{size},&H00302A0E,&H00302A0E,&H003FD2FF,&H64000000,1,0,0,0,100,100,2,0,3,20,0,8,{SIDE},{SIDE},{TOP_Y},1"
        lines = [f"Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,{text}"]
    else:  # white letters with a soft dark glow, up to three lines
        size = _hook_size(o["text"], lang)[0]
        if wide:  # no spaces to break a line at: every line gets as many signs as fit
            k = max(1, int((S.W - 2 * SIDE) / (size * 0.8)))
            text = "\\N".join(_ass_escape(o["text"][i:i + k]) for i in range(0, len(o["text"]), k))
        align, y = (8, TOP_Y) if o["place"] == "top" else (2, S.H - LOW_Y)
        style = f"{font},{size},&H00FFFFFF,&H00FFFFFF,&H00201008,&H00000000,1,0,0,0,100,100,0,0,1,3,0,{align},{SIDE},{SIDE},{y},1"
        lines = [f"Dialogue: 0,0:00:00.00,0:00:05.00,T,,0,0,0,,{{\\bord14\\blur16\\1a&HFF&\\3a&H50&}}{text}",
                 f"Dialogue: 1,0:00:00.00,0:00:05.00,T,,0,0,0,,{{\\blur0.8}}{text}"]
    return "\n".join([
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {S.W}", f"PlayResY: {S.H}", "WrapStyle: 0",
        "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
        "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: T,{style}", "", "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text", *lines]) + "\n"


def overlay_png(project: Project, o: dict, lang: str) -> Path:
    """The text as a see-through 1080 x 1920 picture (libass writes every script of the app right)."""
    d = project.cache_dir / "slideshow" / "texts"
    dest = d / f"{o['key']}.png"
    if dest.is_file():
        return dest
    d.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="sharkyclips-slidetext-"))
    try:
        (work / "t.ass").write_text(_ass(o, lang), encoding="utf-8", newline="\n")
        (work / "fonts").mkdir()
        shutil.copyfile(S.FONT_FILE, work / "fonts" / S.FONT_FILE.name)
        r = subprocess.run([require_tool("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                            f"color=c=black@0.0:s={S.W}x{S.H}:d=1:r=1,format=rgba", "-vf", "ass=t.ass:alpha=1:fontsdir=fonts",
                            "-frames:v", "1", "-update", "1", "t.png"], cwd=work, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=60, **no_window())
        if r.returncode != 0 or not (work / "t.png").is_file():
            raise SharkyClipsError("The text couldn't be drawn.", (r.stderr or "").strip()[-300:] or None)
        tmp = d / f"{o['key']}.{threading.get_ident()}.part.png"
        shutil.copyfile(work / "t.png", tmp)
        replace_retry(tmp, dest)
    finally:
        shutil.rmtree(work, ignore_errors=True)  # our own mkdtemp folder
    return dest


# ===================================================================== any frame of the video


def smooth(a: float) -> float:
    a = min(1.0, max(0.0, a))
    return a * a * (3 - 2 * a)


def moment(tl: dict, i: int) -> dict:
    """What frame i shows: {"a": photo, "ap": its zoom progress, "b": the photo coming in, "bp", "mix": 0..1, "logo": frame}."""
    segs = tl["segments"]
    k = 0
    while k + 1 < len(segs) and segs[k + 1]["start"] <= i:
        k += 1

    def progress(j: int) -> float:
        s = segs[j]
        return (i - s["start"]) / max(1, s["len"] + s["tail"] - 1)

    out = {"a": k, "ap": progress(k), "b": None, "bp": 0.0, "mix": 0.0, "logo": None}
    x = tl["xfade"]
    if k > 0 and i - segs[k]["start"] < x:
        out = {"a": k - 1, "ap": progress(k - 1), "b": k, "bp": progress(k), "mix": (i - segs[k]["start"] + 1) / (x + 1), "logo": None}
    if tl["outro_at"] is not None and i >= tl["outro_at"]:
        out["logo"] = i - tl["outro_at"]
        out["mix"] = min(1.0, (out["logo"] + 1) / (tl["outro_xfade"] + 1))
        out["b"] = None
    return out


class Painter:
    """Draws the frames. `stills[k]` = a function that gives the still of photo k (BGR, OVER times the size)."""

    def __init__(self, data: dict, tl: dict, w: int, h: int, still: Callable[[int], np.ndarray], texts: list[tuple[dict, Path]],
                 logo: list[Path]):
        self.tl, self.w, self.h, self.still, self.logo = tl, w, h, still, logo
        self.kind = data["transition"]
        self.zoom = [(p.get("look") or {}).get("zoom") or {"z": 1.0, "fx": 0.5, "fy": 0.5} for p in S.active(data)]
        self.texts = [(o, *self._text(p)) for o, p in texts]

    def _text(self, path: Path) -> tuple[int, int, np.ndarray, np.ndarray]:
        """The part of the picture that has letters: x, y, colour (premultiplied), what stays of the photo."""
        import cv2
        from PIL import Image

        with Image.open(path) as im:
            a = np.asarray(im.convert("RGBA")).astype(np.float32)
        if a.shape[1] != self.w:
            a[:, :, :3] *= a[:, :, 3:] / 255
            a = cv2.resize(a, (self.w, self.h), interpolation=cv2.INTER_AREA)
        else:
            a[:, :, :3] *= a[:, :, 3:] / 255
        ys, xs = np.where(a[:, :, 3] > 0.5)
        if not len(ys):
            return 0, 0, np.zeros((1, 1, 3), np.float32), np.zeros((1, 1, 1), np.float32)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        a = a[y0:y1, x0:x1]
        return int(x0), int(y0), a[:, :, 2::-1].copy(), a[:, :, 3:] / 255

    def photo(self, k: int, p: float, extra: float = 1.0) -> np.ndarray:
        import cv2

        im = self.still(k)
        m = self.zoom[k]
        z = S.zoom_at(k, p, m["z"])
        s = self.w / im.shape[1]
        # still -> frame: to the frame's size, the slow zoom around its point, the transition's zoom around the middle
        fx, fy = m["fx"] * self.w, m["fy"] * self.h
        sc = s * z * extra
        tx = (fx - z * fx) * extra + (1 - extra) * self.w / 2
        ty = (fy - z * fy) * extra + (1 - extra) * self.h / 2
        # pixel centres: +0.5 before, -0.5 after
        mat = np.array([[sc, 0, 0.5 * sc + tx - 0.5], [0, sc, 0.5 * sc + ty - 0.5]], np.float64)
        return cv2.warpAffine(im, mat, (self.w, self.h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    def frame(self, i: int) -> np.ndarray:
        import cv2

        m = moment(self.tl, i)
        s = smooth(m["mix"])
        if m["logo"] is not None:
            logo = cv2.imread(str(self.logo[m["logo"]])) if str(self.logo[0]).isascii() else _read(self.logo[m["logo"]])
            out = logo if s >= 1 else cv2.addWeighted(self.photo(m["a"], m["ap"]), 1 - s, logo, s, 0)
        elif m["b"] is None:
            out = self.photo(m["a"], m["ap"])
        elif self.kind == "slide":
            dx = int(round(s * self.w))
            a, b = self.photo(m["a"], m["ap"]), self.photo(m["b"], m["bp"])
            out = np.concatenate([a[:, dx:], b[:, :dx]], axis=1)
        elif self.kind == "dip":
            out = self.photo(m["a"], m["ap"]) if m["mix"] < 0.5 else self.photo(m["b"], m["bp"])
            out = cv2.convertScaleAbs(out, alpha=abs(1 - 2 * s))
        else:
            extra = 1 + ZOOM_OUT * s if self.kind == "zoom" else 1.0
            out = cv2.addWeighted(self.photo(m["a"], m["ap"], extra), 1 - s, self.photo(m["b"], m["bp"]), s, 0)
        for o, x, y, col, alpha in self.texts:
            if o["start"] <= i < o["end"]:
                v = min(1.0, (i - o["start"] + 1) / FADE, (o["end"] - i) / FADE)
                if not out.flags.writeable:
                    out = out.copy()
                h, w = col.shape[:2]
                part = out[y:y + h, x:x + w]
                part[:] = np.clip(part * (1 - alpha * v) + col * v + 0.5, 0, 255).astype(np.uint8)
        return out


def _read(path: Path) -> np.ndarray:
    """An image as BGR (OpenCV can't open a path with Turkish letters on Windows)."""
    import cv2

    img = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise SharkyClipsError(f"{path.name} can't be read.")
    return img


# ===================================================================== the video


def fingerprint(data: dict, lang: str, w: int, sound: bool = True) -> str:
    tl = S.timeline_of(data)
    parts = [S.VERSION, 3, w, tl["frames"], data["transition"], bool(data.get("outro")), lang,
             [(o["key"], o["start"], o["end"]) for o in overlays(data, tl, lang)],
             [(p["id"], p["file"], (p.get("look") or {}).get("crop")) for p in S.active(data)]]
    if sound:
        parts.append((data.get("song") or {}).get("digest") if data.get("music") == "song" else None)
    return hashlib.sha1(repr(parts).encode()).hexdigest()[:12]


# Better quality than the clip preset: photos are full of fine detail (faces, leaves, hair).
QUALITY = {
    "h264_nvenc": ("-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0",
                   "-maxrate", "20M", "-bufsize", "40M", "-spatial-aq", "1", "-profile:v", "high"),
    "h264_videotoolbox": ("-b:v", "14M", "-allow_sw", "0", "-profile:v", "high"),
    "h264_qsv": ("-preset", "medium", "-global_quality", "20", "-profile:v", "high"),
    "h264_amf": ("-quality", "balanced", "-rc", "cqp", "-qp_i", "20", "-qp_p", "20", "-profile:v", "high"),
    "libx264": ("-preset", "veryfast", "-crf", "19", "-profile:v", "high"),
}


def _encoder_args(enc, preview: bool) -> tuple[str, ...]:
    if preview:
        return ("-c:v", "libx264", "-preset", "ultrafast", "-crf", "24")
    args = QUALITY.get(enc.name, enc.args)
    if enc.name == "libx264":
        from . import perf

        if perf.light():  # a slow CPU: the faster preset (a bit bigger file, same look)
            args = ("-preset", "superfast", "-crf", "20", "-profile:v", "high")
    return ("-c:v", enc.name, *args)


def _still(project: Project, p: dict, w: int, h: int) -> Path:
    """The photo as a finished 9:16 picture in this size (kept: an order or a length change needs no new one)."""
    look = p["look"]
    sig = hashlib.sha1(repr((3, look["crop"], look["place"], w, h)).encode()).hexdigest()[:8]
    d = project.cache_dir / "slideshow"
    dest = d / f"{p['id']}_{sig}.jpg"
    if not dest.is_file():
        src = S.photos_dir(project) / p["file"]
        if not src.is_file():
            raise SharkyClipsError("A photo of this video is missing.", "Remove it and add it again.")
        d.mkdir(parents=True, exist_ok=True)
        _save_jpg(compose(S.open_image(src, 3000), look, w, h), dest, 96)
    return dest


def _run(cmd: list[str], painter: Painter, frames: int, on_frame: Callable[[int], None]) -> tuple[int, str]:
    """The frames into ffmpeg's stdin, drawn a few ahead on several threads. Cancel and a pause (a game starts) work
    like in render.run_ffmpeg: ffmpeg is tracked, so a paused ffmpeg stops taking frames."""
    from . import governor, procs
    from .render import CPU_ENCODERS, _drop_partial, _stop_if_cancelled

    if any(e in cmd for e in CPU_ENCODERS):
        cmd = [*cmd[:-1], "-threads", str(governor.cpu_threads()), cmd[-1]]
    _stop_if_cancelled(cmd)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **no_window())
    procs.track(proc)
    err: list[bytes] = []
    reader = threading.Thread(target=lambda: err.append(proc.stderr.read() if proc.stderr else b""), daemon=True)
    reader.start()
    workers = max(2, min(8, governor.cpu_threads()))
    pool = ThreadPoolExecutor(workers)
    try:
        ahead: deque = deque()
        nxt = 0
        for i in range(frames):
            while nxt < frames and len(ahead) < workers * 2:
                ahead.append(pool.submit(painter.frame, nxt))
                nxt += 1
            if i % 15 == 0:
                _stop_if_cancelled(cmd)
            f = ahead.popleft().result()
            try:
                proc.stdin.write(f if f.flags.c_contiguous else np.ascontiguousarray(f))
            except OSError:  # ffmpeg is gone: its message says why
                break
            on_frame(i + 1)
        with_close = proc.stdin
        try:
            with_close.close()
        except OSError:
            pass
        code = proc.wait()
    except BaseException:
        proc.kill()
        proc.wait()
        _drop_partial(cmd)
        raise
    finally:
        pool.shutdown(wait=True, cancel_futures=True)
        procs.untrack(proc)
        reader.join(5)
    _stop_if_cancelled(cmd)
    return code, b"".join(err).decode("utf-8", "replace")


def picture(project: Project, data: dict, lang: str, w: int, h: int, stage: Callable[[float], None], *,
            preview: bool = False, encoder=None) -> tuple[Path, str]:
    """The video without sound (kept while nothing in the picture changes): (file, encoder's name)."""
    from .render import ENCODERS, pick_encoder

    tl = S.timeline_of(data)
    folder = project.cache_dir / "slideshow"
    folder.mkdir(parents=True, exist_ok=True)
    key = fingerprint(data, lang, w, sound=False)
    dest, info = folder / f"picture_{w}.mp4", folder / f"picture_{w}.json"
    try:
        kept = json.loads(info.read_text(encoding="utf-8"))
        if kept.get("key") == key and dest.is_file() and encoder is None:
            return dest, kept.get("encoder") or ""
    except (OSError, ValueError):
        pass
    live = S.active(data)
    sw, sh = round(w * OVER / 2) * 2, round(h * OVER / 2) * 2
    done = 0
    cpu = max(2, min(8, (os.cpu_count() or 4) // 2))
    with ThreadPoolExecutor(cpu) as pool:
        stills = []
        for f in [pool.submit(_still, project, p, sw, sh) for p in live]:
            stills.append(f.result())
            done += 1
            stage(0.12 * done / len(live))
    texts = [(o, overlay_png(project, o, lang)) for o in overlays(data, tl, lang)]
    logo = outro_frames(w, h) if data.get("outro") else []
    kept_stills: dict[int, np.ndarray] = {}
    guard = threading.Lock()

    def still(k: int) -> np.ndarray:
        with guard:
            im = kept_stills.get(k)
            if im is None:
                im = kept_stills[k] = _read(stills[k])
                for old in [j for j in kept_stills if j < k - 2]:
                    del kept_stills[old]
            return im

    painter = Painter(data, tl, w, h, still, texts, logo)
    ff = require_tool("ffmpeg")
    tmp = folder / f"picture_{w}.partial.mp4"

    def build(enc) -> list[str]:
        return [ff, "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}",
                "-r", str(S.FPS), "-i", "pipe:0", "-vf",
                "scale=out_color_matrix=bt709:out_range=tv:flags=bicubic+accurate_rnd,format=yuv420p,setsar=1",
                *_encoder_args(enc, preview), "-pix_fmt", "yuv420p", "-color_range", "tv", "-colorspace", "bt709",
                "-color_primaries", "bt709", "-color_trc", "bt709", "-g", str(S.FPS * 2), "-movflags", "+faststart",
                str(tmp)]

    enc = ENCODERS["libx264"] if preview else (encoder or pick_encoder()[0])
    on = lambda i: stage(0.12 + 0.86 * i / tl["frames"]) if i % 6 == 0 else None  # noqa: E731
    code, err = _run(build(enc), painter, tl["frames"], on)
    if code != 0 and enc.hardware:
        from .ui import console

        console.print(f"[yellow]{enc.label} failed for the slideshow, using the CPU: {err.strip()[-200:]}[/]")
        enc = ENCODERS["libx264"]
        code, err = _run(build(enc), painter, tl["frames"], on)
    if code != 0 or not tmp.is_file():
        tmp.unlink(missing_ok=True)  # our own half-written file
        raise SharkyClipsError("The video couldn't be made.", (err or "").strip()[-400:] or None)
    info.unlink(missing_ok=True)
    replace_retry(tmp, dest)
    info.write_text(json.dumps({"key": key, "encoder": enc.label}), encoding="utf-8")
    return dest, enc.label


def render(project: Project, dest: Path, *, preview: bool = False,
           on_progress: Callable[[str, float], None] | None = None, encoder=None) -> dict:
    """Make the video. preview: a third of the size, on the CPU (the same picture, for checks)."""
    data = S.complete(project)
    live = S.active(data)
    if not live:
        raise SharkyClipsError("Add at least one photo.", code="no_photos")
    data = {**data, "photos": live[:S.MAX_PHOTOS]}
    lang = S.language_of(project, data)
    w, h = (PREVIEW_W, PREVIEW_H) if preview else (S.W, S.H)
    tl = S.timeline_of(data)

    def stage(frac: float) -> None:
        if on_progress:
            on_progress("slideshow_rendering", min(1.0, max(0.0, frac)))

    t0 = time.time()
    stage(0.0)
    video, enc = picture(project, data, lang, w, h, stage, preview=preview, encoder=encoder)
    total = tl["frames"] / S.FPS
    sound = song_track(project, data) if data.get("music") == "song" and data.get("song") else None
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.stem + ".partial" + dest.suffix)
    audio = ["-i", str(sound), "-map", "0:v", "-map", "1:a", "-c:a", "copy"] if sound else \
        ["-f", "lavfi", "-t", f"{total - 0.03:.3f}", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000", "-map", "0:v",
         "-map", "1:a", "-c:a", "aac", "-b:a", "96k"]
    r = subprocess.run([require_tool("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), *audio,
                        "-c:v", "copy", "-movflags", "+faststart", str(tmp)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300, **no_window())
    if r.returncode != 0 or not tmp.is_file():
        tmp.unlink(missing_ok=True)  # our own half-written file
        raise SharkyClipsError("The video couldn't be made.", (r.stderr or "").strip()[-400:] or None)
    replace_retry(tmp, dest)
    stage(1.0)
    return {"file": dest.name, "path": str(dest), "duration": round(total, 3), "width": w, "height": h,
            "photos": len(live), "encoder": enc, "seconds": round(time.time() - t0, 1),
            "size_bytes": dest.stat().st_size, "fingerprint": fingerprint(data, lang, w)}


# ===================================================================== the song


def song_dir(project: Project) -> Path:
    return project.dir / "music"


def set_song(project: Project, name: str, part: Path) -> dict:
    """The uploaded file becomes the slideshow's song (it has to have sound)."""
    from .audio import probe
    from .edit import music

    try:
        seconds = probe(part)["duration"] or 0.0
        heard = music.decode(part, 0.0, 3.0)
    except SharkyClipsError:
        seconds, heard = 0.0, np.zeros(0)
    if seconds < 3 or not len(heard):
        raise SharkyClipsError("This file isn't a song SharkyClips can play.", "Use an MP3, WAV or M4A file.", code="song_bad")
    digest = S._digest(part)
    dest = song_dir(project) / f"song_{digest}{Path(name).suffix.lower()}"
    replace_retry(part, dest)
    song = {"file": dest.name, "name": Path(name).name[:160], "seconds": round(seconds, 1), "digest": digest}
    with S.lock(project):
        data = S.load(project)
        data.update(song=song, music="song")
        S.save(project, data)
    return song


def song_track(project: Project, data: dict) -> Path:
    """The song as long as the video (AAC). Kept while song and length stay the same."""
    from .edit import loudness, music

    total = S.timeline_of(data)["frames"] / S.FPS
    song = data["song"]
    d = project.cache_dir / "slideshow"
    dest = d / f"song_{song['digest']}_{int(round(total * 1000))}.m4a"
    if dest.is_file():
        return dest
    src = song_dir(project) / song["file"]
    if not src.is_file():
        raise SharkyClipsError("The song of this video is missing.", "Choose the song again.", code="song_bad")
    sr = loudness.SR
    x = music.decode(src, 0.0, 900.0, sr, 2)
    loud = np.abs(x).max(axis=1) > 0.004
    if loud.any():  # no silence at the start and the end of the file
        heard = x[int(np.argmax(loud)):len(x) - int(np.argmax(loud[::-1]))]
        x = heard if len(heard) > sr else x
    need = int((total - 0.03) * sr)
    if len(x) > need + 10 * sr:  # its strongest part (the chorus), never past the end
        hop = sr // 2
        n = len(x) // hop
        e = 10 * np.log10((x[:n * hop].reshape(n, -1) ** 2).mean(axis=1) + 1e-9)
        at = int(min(music.best_start(e, 0.5) * sr, len(x) - need))
        x = x[at:at + need]
    elif len(x) < need:  # a short song plays again, the seam is soft
        k = min(sr // 2, len(x) // 3)
        ramp = np.linspace(0, 1, k, dtype=np.float32)[:, None]
        y = x.copy()
        while len(y) < need:
            y = np.concatenate([y[:-k], y[-k:] * (1 - ramp) + x[:k] * ramp, x[k:]])
        x = y
    x = x[:need]
    x, _ = loudness.normalize(x, -14.0, -1.5)
    a, b = min(int(0.6 * sr), need // 6), min(int(2.0 * sr), need // 3)
    x = x.copy()
    x[:a] *= np.sin(np.linspace(0, np.pi / 2, a, dtype=np.float32))[:, None]
    x[-b:] *= np.cos(np.linspace(0, np.pi / 2, b, dtype=np.float32))[:, None]
    d.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.stem + f".{threading.get_ident()}.part.m4a")
    r = subprocess.run([require_tool("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-f", "f32le", "-ar", str(sr), "-ac", "2",
                        "-i", "pipe:0", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)],
                       input=x.astype("<f4").tobytes(), capture_output=True, timeout=300, **no_window())
    if r.returncode != 0:
        tmp.unlink(missing_ok=True)  # our own half-written file
        raise SharkyClipsError("The song couldn't be prepared.", r.stderr.decode("utf-8", "replace")[-300:] or None)
    replace_retry(tmp, dest)
    return dest
