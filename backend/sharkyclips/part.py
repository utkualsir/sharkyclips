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
    for s in _ffprobe("-select_streams", "v:0", "-show_entries", "stream=start_time", str(path)).get("streams") or []:
        try:
            return float(s.get("start_time"))
        except (TypeError, ValueError):
            return None
    return None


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
    little behind the keyframe, and the length of the result says whether it landed on the right one."""
    from .vodjoin import _run_ffmpeg, disk_full, first_cause

    start = keyframe_before(src, part.start) if video else part.start
    end = part.end if part.end is not None else full
    tmp = dest.with_name(f"cutting-{dest.name}")  # (never "source.*": half a cut is no source)
    form = {".mkv": "matroska", ".webm": "webm", ".mov": "mov", ".mp3": "mp3", ".wav": "wav", ".m4a": "ipod"}.get(dest.suffix.lower(), "mp4")
    length = max(0.0, (end or 0) - start)
    exact = src.suffix.lower() in (".mp4", ".mov", ".m4v", ".m4a")
    gen = ["-fflags", "+genpts"] if src.suffix.lower() in (".avi", ".divx") else []
    why = "the picture starts somewhere else"
    try:
        # (-0.4: an MPEG-TS has no index, so it looks before the keyframe and drops what comes before it)
        for behind in ((0.005, 0.14, -0.4) if exact else (0.14, 0.005, -0.4)) if video else (0.0,):
            behind = max(behind, -start)
            inputs = [*gen, "-itsoffset", f"{behind:.3f}", "-ss", f"{max(0.0, start + behind):.6f}", "-i", str(src)] if video else []
            rc, said = _run_ffmpeg([
                require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", *inputs, "-itsoffset", "0.005", "-ss", f"{start + 0.005:.6f}",
                "-i", str(src), *(["-map", "0:v:0?", "-map", "1:a?", "-copypriorss:v", "1"] if video else ["-map", "0:a?"]), "-copypriorss:a", "0",
                *(["-t", f"{length:.6f}"] if part.end is not None else []), "-c", "copy",
                *(["-movflags", "+faststart"] if form in ("mp4", "mov", "ipod") else []), "-f", form, str(tmp)],
                None, lambda: on_progress(0.0, length))
            if any("no space left" in x.lower() for x in said):
                raise disk_full()
            if rc != 0 or not tmp.is_file():
                raise SharkyClipsError("This part of the video couldn't be cut out.", first_cause(said))
            late = (first_picture(tmp) or 0.0) - _begin(tmp) if video else 0.0
            if late <= 0.1 and (not end or abs(_length(tmp) - length) <= 1.0):
                tmp.replace(dest)
                return start, float(end) if end is not None else start + _length(dest)
        raise SharkyClipsError("This part of the video couldn't be cut out.", why)
    finally:
        tmp.unlink(missing_ok=True)
