"""1.2.134 (#22): a part of a YouTube video, without downloading the whole video.

yt-dlp's own range download lets ffmpeg read the big file from the middle: 5 minutes of an 8 hour video took 194 s, a longer
part takes longer than the whole video. YouTube also offers every video as HLS, in small parts of about 5 seconds, picture and
sound apart but cut at the same places: the same 5 minutes took 16 s. So the parts that are needed are fetched here
(vodfetch: retries, goes on after a stop) and put together again.

Picture and sound carry the same clock (MPEG-TS times / the ID3 tag Apple defines for packed AAC), so they are laid on each
other by those times, never by guessing. Whatever does not work here is a PathFailed: ingest then takes the whole video.
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

from . import part as P
from . import vodfetch as V
from .errors import require_tool
from .vodjoin import PathFailed, _run_ffmpeg, disk_full, first_cause

_CLOCK = b"com.apple.streaming.transportStreamTimestamp\x00"
_WRAP = 2 ** 33 / 90000.0
_RATES = (96000, 88200, 64000, 48000, 44100, 32000, 24000, 22050, 16000, 12000, 11025, 8000, 7350)


def pick(formats: list[dict], max_height: int) -> tuple[dict, dict]:
    """(the picture, the sound): the best H.264 stream up to max_height and the original sound (never a translated one)."""
    hls = [f for f in formats if str(f.get("protocol") or "").startswith("m3u8") and f.get("url")]
    video = [f for f in hls if str(f.get("vcodec") or "").startswith("avc1") and f.get("acodec") in (None, "none") and f.get("height")]
    sound = [f for f in hls if f.get("vcodec") in (None, "none") and not f.get("height")]
    if not video or not sound:
        raise PathFailed("YouTube offers this video in one piece only")
    fit = [f for f in video if f["height"] <= max_height] or [min(video, key=lambda f: f["height"])]
    original = max(f.get("language_preference") or -1 for f in sound)
    sound = [f for f in sound if (f.get("language_preference") or -1) == original]
    return (max(fit, key=lambda f: (f["height"], f.get("fps") or 0, f.get("tbr") or 0)),
            max(sound, key=lambda f: (f.get("quality") or 0, f.get("abr") or f.get("tbr") or 0, str(f.get("format_id")))))


def _playlist(http, vid: str, f: dict, expected: float | None) -> V.Playlist:
    pl = V.load(http, f["url"], headers=f.get("http_headers"))
    if any(s.init is not None or s.span for s in pl.segments):
        raise PathFailed("this kind of parts isn't known here")
    if not V.fits(pl.content_s, expected):
        raise PathFailed(f"playlist is {V.describe(pl)}")
    for i, s in enumerate(pl.segments):  # the links are signed anew every time: a stopped download goes on by these names
        s.name = f"yt/{vid}/{f.get('format_id')}/{i}"
    return pl


def _frames(data: bytes) -> tuple[float | None, list[tuple[bytes, int]]]:
    """One sound part: when it starts by the stream's clock, and its AAC frames with their sample rate."""
    at, i, out = None, 0, []
    while data[i:i + 3] == b"ID3" and len(data) >= i + 10:
        size = 10 + ((data[i + 6] & 127) << 21 | (data[i + 7] & 127) << 14 | (data[i + 8] & 127) << 7 | data[i + 9] & 127)
        k = data.find(_CLOCK, i, i + size)
        if k >= 0:
            at = (int.from_bytes(data[k + len(_CLOCK):k + len(_CLOCK) + 8], "big") & (2 ** 33 - 1)) / 90000.0
        i += size
    while i + 7 <= len(data):
        if data[i] != 0xFF or data[i + 1] & 0xF6 != 0xF0:
            raise PathFailed("the sound isn't AAC")
        size = (data[i + 3] & 3) << 11 | data[i + 4] << 3 | data[i + 5] >> 5
        rate = (data[i + 2] >> 2) & 15
        if size < 7 or i + size > len(data) or rate >= len(_RATES):
            raise PathFailed("a part of the sound is damaged")
        out.append((data[i:i + size], _RATES[rate]))
        i += size
    return at, out


def _sound(files: list[Path], dest: Path, picture_at: float) -> float:
    """The sound parts in one file; when it starts, counted from the first picture (never before it: 0 to 1 frame)."""
    first, _ = _frames(files[0].read_bytes())
    if first is None:
        raise PathFailed("the sound has no clock")
    late = (first - picture_at + _WRAP / 2) % _WRAP - _WRAP / 2
    if abs(late) > 1.0:
        raise PathFailed("picture and sound don't start together")
    with open(dest, "wb") as out:
        for f in files:
            for frame, rate in _frames(f.read_bytes())[1]:
                if late < -0.0005:  # before the first picture
                    late += 1024 / rate
                    continue
                out.write(frame)
    return max(0.0, late)


def fetch(info: dict, part: P.Part, project_dir: Path, max_height: int = 1080, http=None,
          on_progress: Callable[[float, float], None] = lambda done, total: None,
          reload: Callable[[], dict] | None = None,
          on_part: Callable[[Path, float, float], None] = lambda file, start, end: None) -> tuple[Path, float, float]:
    """The part -> project_dir/source.mp4; (the file, its real start, its real end)."""
    http = http or V._http()
    vid, expected = str(info.get("id")), info.get("duration")
    picture, sound = pick(info.get("formats") or [], max_height)
    pv, start, end = V.only_part(_playlist(http, vid, picture, expected), part.start, part.end)
    pa, a_start, a_end = V.only_part(_playlist(http, vid, sound, expected), part.start, part.end)
    if abs(start - a_start) > 0.05 or abs(end - a_end) > 0.05:
        raise PathFailed("picture and sound are cut at different places")
    length = end - start

    def again(f: dict) -> Callable[[], V.Playlist]:
        def fresh() -> V.Playlist:
            new = next(x for x in (reload or dict)().get("formats") or [] if x.get("format_id") == f.get("format_id"))
            return V.only_part(_playlist(http, vid, new, expected), part.start, part.end)[0]
        return fresh

    # (progress in seconds of video; the sound is a small share of the download)
    a_dir, a_files, _ = V.get_parts(pa, project_dir, http, lambda d, t: on_progress(0.05 * d, length), again(sound) if reload else None)
    v_dir, v_files, v_init = V.get_parts(pv, project_dir, http, lambda d, t: on_progress(0.05 * length + 0.95 * d, length),
                                         again(picture) if reload else None)
    check = lambda: on_progress(length, length)  # noqa: E731 - raises when cancelled
    clock = P.first_picture(v_files[0])
    if clock is None:
        raise PathFailed("the first part has no picture")
    dest, tmp = project_dir / "source.mp4", project_dir / "joining-source.mp4"
    try:
        from .vodjoin import join

        only_picture, only_sound = v_dir / "picture.mp4", a_dir / "sound.aac"
        join(V._runs(pv, v_files, v_init), only_picture, v_dir, check, compare=True)
        late = _sound(a_files, only_sound, clock)
        rc, said = _run_ffmpeg([
            require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", str(only_picture), "-itsoffset", f"{late:.6f}",
            "-f", "aac", "-i", str(only_sound), "-map", "0:v:0", "-map", "1:a:0", "-c", "copy", "-movflags", "+faststart",
            "-f", "mp4", str(tmp)], None, check)
        if any("no space left" in x.lower() for x in said):
            raise disk_full()
        if rc != 0 or not tmp.is_file():
            raise PathFailed(f"picture and sound couldn't be put together ({first_cause(said)})")
        if why := P.moved(P.starts(tmp), late):
            raise PathFailed(why)
        got = V._probe_duration(tmp)
        if not V.fits(float(got or 0), length):
            raise PathFailed(f"the part is {got or 0:.0f} s instead of {length:.0f} s")
        on_part(tmp, start, end)
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)
    for d in (a_dir, v_dir):  # the download's own parts folders, never user files
        shutil.rmtree(d, ignore_errors=True)
    return dest, start, end
