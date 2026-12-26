"""1.2.134 (#22): only a part of a video.

One place for what a part is and where it starts. A project made from a part has its own video, which starts at 0; `start_of(meta)`
is where that 0 is in the original video. Whoever has a time of the original (chat, match data, marks, earlier posts) takes
`start_of` away, whoever shows one adds it. A project of a whole video has no "part" and its offset is 0.

    meta["part"] = {"start": real start, "end": real end, "asked": [start, end | null], "full": the original's length | null,
                    "whole": true when the whole video had to be downloaded first}

A cut can only begin at a full picture (keyframe), so the real start is a little before the one asked for. It is measured, never
assumed, and written to <project>/part.json before the video gets its final name: an import that is stopped knows it again.
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .errors import SharkyClipsError, require_tool
from .procs import no_window
from .project import Project, read_json, write_json_atomic
from .ui import fmt_time

MIN_S = 60.0


@dataclass(frozen=True)
class Part:
    start: float = 0.0
    end: float | None = None  # None: to the end of the video

    @property
    def key(self) -> str:
        """What a project's id is made from, next to the video itself."""
        return f"#part:{self.start:g}-{'' if self.end is None else format(self.end, 'g')}"

    def params(self) -> dict:
        return {"start": self.start, "end": self.end}


def parse_time(text: object) -> float | None:
    """"1:30:00", "90:00" or "5400" in seconds; empty = None."""
    if isinstance(text, int | float) and not isinstance(text, bool):
        if text >= 0 and text == text and text != float("inf"):
            return float(text)
        raise _format()
    s = str(text or "").strip()
    if not s:
        return None
    m = re.fullmatch(r"(?:(\d{1,3}):([0-5]?\d)|(\d{1,4})):([0-5]?\d)|(\d{1,6})", s)
    if not m:
        raise _format()
    h, mi, long_mi, sec, only = m.groups()
    return float(only) if only else int(h or 0) * 3600.0 + int(mi or long_mi or 0) * 60 + int(sec)


def _format() -> SharkyClipsError:
    return SharkyClipsError("This time can't be read.", "Write it like 1:30:00, 90:00 or 5400 (seconds).", code="part_format")


def of(value: object) -> Part | None:
    """The part somebody asked for ({"start", "end"}: numbers or text), checked as far as that goes without the video."""
    if isinstance(value, Part):
        return value
    if not isinstance(value, dict):
        return None
    start, end = parse_time(value.get("start")) or 0.0, parse_time(value.get("end"))
    if start == 0 and end is None:
        return None
    return check(Part(start, end), None)


def check(part: Part | None, full: float | None) -> Part | None:
    """The part inside a video of `full` seconds (None: not known yet); None = that is the whole video."""
    if part is None:
        return None
    start, end = part.start, part.end
    if end is not None and end <= start:
        raise SharkyClipsError("The end comes before the start.",
                               "Type a later end, or leave it empty to go on to the end of the video.", code="part_order")
    if full:
        if start >= full or (end is not None and end > full + 1.0):  # (sites round their lengths)
            raise SharkyClipsError(f"This video is only {fmt_time(full)} long.", "Choose times inside the video.",
                                   code="part_past_end")
        if end is not None and end >= full - 0.5:
            end = None
    last = end if end is not None else full
    if last is not None and last - start < MIN_S - 0.5:
        raise SharkyClipsError("This part is shorter than 1 minute.", "Choose a longer part of the video.", code="part_short")
    return None if start == 0 and end is None else Part(start, end)


# ------------------------------------------------------------------ the offset


def info(meta: dict | None) -> dict | None:
    p = (meta or {}).get("part")
    return p if isinstance(p, dict) else None


def start_of(meta: dict | None) -> float:
    """Where this project's 0:00 is in the original video."""
    try:
        return float((info(meta) or {}).get("start") or 0.0)
    except (TypeError, ValueError):
        return 0.0


def full_of(meta: dict | None) -> float:
    """The original video's length (a project of a whole video: its own)."""
    p = info(meta)
    return float((p or {}).get("full") or (p or {}).get("end") or (meta or {}).get("duration") or 0)


# ------------------------------------------------------------------ what an import keeps on disk


def saved(project: Project) -> dict | None:
    try:
        d = read_json(project.dir / "part.json")
        return d if isinstance(d, dict) and "start" in d else None
    except (OSError, ValueError):
        return None


def keep(project: Project, part: Part, start: float, end: float, full: float | None, whole: bool = False) -> dict:
    d = {"start": round(start, 3), "end": round(end, 3), "asked": [part.start, part.end], "full": round(full, 3) if full else None,
         **({"whole": True} if whole else {})}
    write_json_atomic(project.dir / "part.json", d)
    return d


def aim(project: Project, part: Part) -> Part:
    """What to fetch. A part that was here before (its video was deleted to free space, its clips weren't) has to begin where it
    did: not later than that."""
    was = saved(project)
    return part if was is None else Part(min(part.start, float(was["start"]) + 0.05), part.end)


def settle(project: Project, part: Part, file: Path, start: float, end: float, full: float | None, whole: bool = False) -> None:
    """The piece is ready: its start is written down, before the video gets its name. Another way of downloading can begin at
    another keyframe: then the piece gets the old start, so the clips and texts made from it stay right."""
    start, was = max(0.0, start), saved(project)
    if was is not None and file.suffix.lower() in (".mp4", ".mov", ".m4v") and float(was["start"]) - start > 0.05:
        _trim(file, float(was["start"]) - start)
        start = float(was["start"])
    keep(project, part, start, end, full, whole)


def _trim(file: Path, seconds: float) -> None:
    """The file begins `seconds` later, without encoding: MP4 notes where to begin showing (what comes before stays hidden)."""
    from .vodjoin import _run_ffmpeg, disk_full, first_cause

    tmp = file.with_name(f"trimming-{file.name}")
    try:
        rc, said = _run_ffmpeg([require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-ss", f"{seconds:.6f}", "-i", str(file),
                                "-map", "0:v:0?", "-map", "0:a?", "-c", "copy", "-movflags", "+faststart", str(tmp)], None, lambda: None)
        if any("no space left" in x.lower() for x in said):
            raise disk_full()
        if rc != 0 or not tmp.is_file():
            raise SharkyClipsError("This part of the video couldn't be cut out.", first_cause(said))
        now, was = starts(tmp), starts(file)
        why = moved(now, None if was["audio"] is None else max(0.0, was["audio"] - seconds))
        if now["video"] is not None and why:
            raise SharkyClipsError("This part of the video couldn't be cut out.", why)
        tmp.replace(file)
    finally:
        tmp.unlink(missing_ok=True)


# ------------------------------------------------------------------ cutting a file


def _ffprobe(*args: str) -> dict:
    res = subprocess.run([require_tool("ffprobe", "ffmpeg"), "-v", "error", "-of", "json", *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=300, **no_window())
    try:
        return json.loads(res.stdout or "{}")
    except ValueError:
        return {}


def _begin(path: Path) -> float:
    return float((_ffprobe("-show_entries", "format=start_time", str(path)).get("format") or {}).get("start_time") or 0)


def _ts(path: Path) -> bool:
    """MPEG: a file whose clock starts anywhere (1.4 s as a rule), whatever it is called."""
    return (_ffprobe("-show_entries", "format=format_name", str(path)).get("format") or {}).get("format_name") in ("mpegts", "mpeg")


# ------------------------------------------------------------------ picture and sound together

APART = 0.1  # s; what the copies really differ by is under 0.03 (one packet of sound)


def _times(streams: list[dict], kind: str) -> list[float | None]:
    out: list[float | None] = []
    for s in streams:
        if s.get("codec_type") == kind:
            try:
                out.append(float(s.get("start_time")))
            except (TypeError, ValueError):
                out.append(None)
    return out


def starts(file: Path) -> dict:
    """When picture and sound begin in a finished file (None: there is none); "sounds" = every sound track."""
    streams = _ffprobe("-show_entries", "stream=codec_type,start_time", str(file)).get("streams") or []
    video, sounds = _times(streams, "video"), _times(streams, "audio")
    return {"video": video[0] if video else None, "audio": sounds[0] if sounds else None, "sounds": sounds}


def moved(now: dict, sound: float | None, picture: float = 0.0) -> str | None:
    """Is the picture not at `picture`, or the sound not `sound` seconds after 0:00 as in the original? Then why; None = all right.
    ffmpeg says "fine" for such files too (6.0 - 7.1: MPEG-TS, December 2026: fMP4), and nobody would see it before the clips."""
    v, a = now["video"], now["audio"]
    if v is None or abs(v - picture) > APART:
        return "the picture starts somewhere else"
    if sound is not None and (a is None or abs(a - sound) > APART):
        return "picture and sound don't belong together"
    return None


def _sounds_after(src: Path, at: float) -> tuple[list[float | None], float]:
    """Every sound track's first packet at or after `at` (the file's own clock), counted from there; None = none that soon.
    And how far was looked."""
    far = 12.0
    ids = [s.get("index") for s in _ffprobe("-select_streams", "a", "-show_entries", "stream=index", str(src)).get("streams") or []]
    first: dict = {}
    if ids:
        for p in _ffprobe("-select_streams", "a", "-read_intervals", f"{max(0.0, at - 2):.3f}%{at + far:.3f}",
                          "-show_entries", "packet=stream_index,pts_time,dts_time", str(src)).get("packets") or []:
            t = p.get("pts_time") or p.get("dts_time")
            if t not in (None, "N/A") and float(t) >= at - 0.002:
                k = p.get("stream_index")
                first[k] = min(first.get(k, float("inf")), float(t) - at)
    return [first.get(i) for i in ids], far


def _sounds_right(now: list[float | None], want: list[float | None], far: float) -> bool:
    late = float("inf")  # (none that soon; one just before or after the place where looking ended is the same)
    pairs = [(late if n is None else n, late if w is None else w) for n, w in zip(now, want)]
    return len(now) == len(want) and all(abs(n - w) <= APART or min(n, w) > far - 1.0 for n, w in pairs)


def _ffmpeg_moves_ts() -> bool:
    """ffmpeg 6.0 - 7.1 (Ubuntu 24.04 has 6.1): from the middle of an MPEG-TS, picture or sound read alone comes with a clock that
    is wrong by the file's own start (1.4 s). Right in 5.1 and since 8.0."""
    try:
        out = subprocess.run([require_tool("ffmpeg"), "-version"], capture_output=True, text=True, encoding="utf-8", errors="replace",
                             timeout=30, **no_window()).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    m = re.match(r"ffmpeg version n?(\d+)\.", out or "")
    return bool(m) and m.group(1) in ("6", "7")


def needs_wrap(src: Path) -> bool:
    """A whole video this ffmpeg can't read rightly from the middle: the project gets it in an MKV instead of a link."""
    return src.suffix.lower() in (".ts", ".mts", ".m2ts") and _ffmpeg_moves_ts() and _ts(src)


def wrap(src: Path, dest: Path, on_progress: Callable[[], None] = lambda: None) -> None:
    """The whole of `src` in an MKV, nothing encoded again (read from its beginning, every ffmpeg gets the clock right)."""
    from .vodjoin import _run_ffmpeg, disk_full, first_cause

    tmp = dest.with_name(f"cutting-{dest.name}")
    try:
        rc, said = _run_ffmpeg([require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-probesize", "200M",
                                "-analyzeduration", "60M", "-i", str(src), "-map", "0:v:0?",
                                "-map", "0:a?", "-c", "copy", "-f", "matroska", str(tmp)], None, on_progress)
        if any("no space left" in x.lower() for x in said):
            raise disk_full()
        if rc != 0 or not tmp.is_file():
            raise SharkyClipsError("This video couldn't be read.", first_cause(said))
        was, now = starts(src), starts(tmp)
        if None not in (was["video"], was["audio"], now["video"], now["audio"]) \
                and abs((now["audio"] - now["video"]) - (was["audio"] - was["video"])) > APART:
            raise SharkyClipsError("This video couldn't be read.", "picture and sound don't belong together")
        tmp.replace(dest)
    finally:
        tmp.unlink(missing_ok=True)


def keyframe_before(path: Path, t: float) -> float:
    """The last full picture at or before `t` (seconds from the video's own beginning)."""
    zero = _begin(path)
    for back in (0.0, 5.0, 30.0, 120.0, 600.0):  # some files seek a little too far
        at = max(0.0, t - back)
        found = _ffprobe("-select_streams", "v:0", "-read_intervals", f"{at + zero:.3f}%{t + zero + 0.05:.3f}",
                         "-show_entries", "packet=pts_time,dts_time,flags", str(path)).get("packets") or []
        times = [(p.get("pts_time") or p.get("dts_time")) for p in found if "K" in str(p.get("flags"))]  # (AVI has no pts)
        keys = [float(x) - zero for x in times if x not in (None, "N/A")]
        keys = [k for k in keys if k <= t + 0.001]
        if keys:
            return max(0.0, max(keys))
        if at == 0.0:
            break
    return 0.0


def first_picture(path: Path) -> float | None:
    """When the picture starts in a file, by the file's own clock."""
    return starts(path)["video"]


def suffix_for(src: Path) -> str:
    s = src.suffix.lower()
    return s if s in (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".mp3", ".m4a", ".wav") else ".mkv"  # (Matroska takes everything)


def _length(path: Path) -> float:
    return float((_ffprobe("-show_entries", "format=duration", str(path)).get("format") or {}).get("duration") or 0)


def cut(src: Path, part: Part, dest: Path, full: float | None, video: bool = True,
        on_progress: Callable[[float, float], None] = lambda done, total: None) -> tuple[float, float]:
    """The part of `src` -> `dest`, without encoding anything again; (real start, real end) in `src`. `src` is only read.

    Picture and sound are read apart: the picture from the keyframe on, the sound from that same moment on (a packet that
    begins before it is left out). ffmpeg looks 0.13 s too early in most formats when a video has B-frames, so the seek goes a
    little behind the keyframe, and the length of the result says whether it landed on the right one. Where picture and sound
    begin is compared with the original: a file in which one of them moved is never taken.

    An MPEG-TS keeps its own clock (-copyts) and gets one fixed offset: ffmpeg 6.0 - 7.1 worked it out wrongly for a stream
    that is read alone (`_ffmpeg_moves_ts`)."""
    from .vodjoin import _run_ffmpeg, disk_full, first_cause

    start = keyframe_before(src, part.start) if video else part.start
    end = part.end if part.end is not None else full
    tmp = dest.with_name(f"cutting-{dest.name}")  # (never "source.*": half a cut is no source)
    form = {".mkv": "matroska", ".webm": "webm", ".mov": "mov", ".mp3": "mp3", ".wav": "wav", ".m4a": "ipod"}.get(dest.suffix.lower(), "mp4")
    length = max(0.0, (end or 0) - start)
    exact = src.suffix.lower() in (".mp4", ".mov", ".m4v", ".m4a")
    gen = ["-fflags", "+genpts"] if src.suffix.lower() in (".avi", ".divx") else []
    why = "the picture starts somewhere else"
    zero = _begin(src)
    want, far = _sounds_after(src, zero + start) if video else ([], 0.0)
    picture = max(0.0, (first_picture(src) or 0.0) - zero) if video and start == 0 else 0.0  # (a video can begin with sound alone)
    own = video and _ts(src)
    # (-0.4: an MPEG-TS has no index, so it looks before the keyframe and drops what comes before it)
    tries = [(b, False) for b in ((0.005, 0.14, -0.4) if exact else (0.14, 0.005, -0.4))] if video else [(0.0, False)]
    if own:
        tries = [(0.005, True), (-0.4, True), *tries]
    # at last without the pictures before the keyframe: a WMV begins up to a second earlier than it was told to
    again = [(b, f, "0") for b, f in tries if not f][:1] if video else []
    try:
        for behind, fixed, early in [*((b, f, "1") for b, f in tries), *again]:
            behind = max(behind, -start)
            shift = [-(zero + start)] * 2 if fixed else [behind, 0.005]
            look = [start + behind, start + 0.005]
            if start == 0 and video:  # from the very beginning nothing has to be looked for
                shift, look = [-zero if fixed else 0.0] * 2, []
            seek = [["-itsoffset", f"{shift[i]:.6f}", *(["-ss", f"{max(0.0, look[i]):.6f}"] if look else [])] for i in (0, 1)]
            inputs = [*gen, *seek[0], "-i", str(src)] if video else []
            rc, said = _run_ffmpeg([
                require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *(["-copyts"] if fixed else []), *inputs,
                *seek[1], "-i", str(src), *(["-map", "0:v:0?", "-map", "1:a?", "-copypriorss:v", early] if video else ["-map", "0:a?"]), "-copypriorss:a", "0",
                *(["-t", f"{length:.6f}"] if part.end is not None else []), "-c", "copy",
                *(["-movflags", "+faststart"] if form in ("mp4", "mov", "ipod") else []), "-f", form, str(tmp)],
                None, lambda: on_progress(0.0, length))
            if any("no space left" in x.lower() for x in said):
                raise disk_full()
            if rc != 0 or not tmp.is_file():
                raise SharkyClipsError("This part of the video couldn't be cut out.", first_cause(said))
            now = starts(tmp) if video else None
            wrong = moved(now, None, picture) if now else None
            if now and not wrong and not _sounds_right(_sounds_after(tmp, 0.0)[0], want, far):
                wrong = "picture and sound don't belong together"
            if not wrong and end and abs(_length(tmp) - length) > 1.0:
                wrong = "it has another length"
            why = wrong or why
            if not wrong:
                tmp.replace(dest)
                return start, float(end) if end is not None else start + _length(dest)
        raise SharkyClipsError("This part of the video couldn't be cut out.", why)
    finally:
        tmp.unlink(missing_ok=True)
