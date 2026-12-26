"""1.2.133: the downloaded parts of a Kick / Twitch VOD -> one MP4 (stream copy).

A run = parts that follow each other without a break: MPEG-TS parts as they are, fMP4 parts behind their start
section (#EXT-X-MAP). ffmpeg reads a run through a pipe; several runs (the start section changed, a break in an fMP4
stream, an ad was cut out) are joined one by one and then put behind each other, so each keeps its own clock.

Sound: parts whose first seconds are silent name a sound without saying what it is ("sample rate not set"), or don't
name one at all (then the file came out "fine" without sound). So the first part with real sound is looked up, ffmpeg
reads that far before it starts, and only when that isn't enough the sound alone is encoded again (AAC). A file that
lost its sound is never a success.
"""

from __future__ import annotations

import errno
import json
import re
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from .errors import SharkyClipsError, require_tool
from .procs import no_window

MB = 1024 * 1024
PROBE_MAX = 1024 * MB  # ffmpeg keeps what it reads ahead in memory


class PathFailed(Exception):
    """This path can't give the right video (the next one is tried)."""


@dataclass
class Run:
    init: Path | None  # fMP4: the start section
    parts: list[Path]
    durs: list[float]

    @property
    def files(self) -> list[Path]:
        return ([self.init] if self.init else []) + self.parts


# ======================================================================= what went wrong


def is_disk_full(exc: BaseException) -> bool:
    return isinstance(exc, OSError) and (exc.errno in (errno.ENOSPC, getattr(errno, "EDQUOT", -1))
                                         or getattr(exc, "winerror", None) in (39, 112))


def disk_full() -> SharkyClipsError:
    return SharkyClipsError("The disk is full, so this video can't be saved.",
                            "Free up some space, then add the video again. The parts that are already here are kept.",
                            code="disk_full")


_PREFIX = re.compile(r"^(\[[^\]]* @ (?:0x)?[0-9a-fA-F]+\]\s*)+")
# lines that only follow from the real cause, and picture noise that doesn't stop a join
_FOLLOWS = re.compile(r"^(error opening output file|conversion failed|error writing trailer|error while (filtering|closing)"
                      r"|task finished with error|terminating thread|nothing was written)", re.I)
_NOISE = re.compile(r"non-existing (pps|sps)|decode_slice_header|no frame!|missing picture|corrupt|non.?monoton|"
                    r"timestamps are unset|error while decoding|concealing|last message repeated", re.I)


def first_cause(lines: list[str]) -> str:
    """The first line of ffmpeg's output that says why (not the ones that only follow from it)."""
    said = [x for x in (_PREFIX.sub("", raw.strip()).strip() for raw in lines) if x]
    for skip in ((_FOLLOWS, _NOISE), (_FOLLOWS,), ()):
        for x in said:
            if not any(p.search(x) for p in skip):
                return x[:160]
    return "ffmpeg gave no reason"


def _run_ffmpeg(cmd: list[str], feed: Iterable[Path] | None, check: Callable[[], None]) -> tuple[int, list[str]]:
    """ffmpeg with the files written into it one after the other -> (exit code, its complaints)."""
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if feed is not None else subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, **no_window())
    said: list[str] = []

    def listen() -> None:  # next to the writing: a full error pipe would stop ffmpeg, and with it the write
        assert proc.stderr is not None
        for raw in proc.stderr:
            if len(said) < 400:
                said.append(raw.decode("utf-8", "replace"))

    ear = threading.Thread(target=listen, daemon=True)
    ear.start()
    broke = False
    try:
        if feed is not None:
            assert proc.stdin is not None
            for path in feed:
                check()
                with open(path, "rb") as f:  # reading errors are real errors, only the write may break
                    while chunk := f.read(MB):
                        try:
                            proc.stdin.write(chunk)
                        except (OSError, ValueError):  # ffmpeg is gone: it says why below
                            broke = True
                            break
                if broke:
                    break
            try:
                proc.stdin.close()
            except (OSError, ValueError):
                broke = True
        while proc.poll() is None:
            check()
            try:
                proc.wait(0.5)
            except subprocess.TimeoutExpired:
                pass
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    ear.join(10)
    return (proc.returncode or (1 if broke else 0)), said


# ======================================================================= sound


def _streams(path: Path, init: Path | None = None) -> list[dict]:
    """ffprobe's streams of a part (behind its start section) or a file; [] when it can't be read."""
    cmd = [require_tool("ffprobe", "ffmpeg"), "-v", "error", "-print_format", "json", "-show_entries",
           "stream=codec_type,codec_name,sample_rate,channels,start_time,duration"]
    src = f"concat:{init}|{path}" if init else str(path)
    # what a site sent is only ever read as what it should be, and never opens anything else
    kind = ["-f", "mpegts" if path.suffix == ".ts" else "mp4", "-protocol_whitelist", "file,concat"]
    try:
        res = subprocess.run([*cmd, *kind, "-i", src], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
                             **no_window())
    except subprocess.TimeoutExpired:
        return []
    try:
        return json.loads(res.stdout or "{}").get("streams") or []
    except ValueError:
        return []


def _heard(path: Path, init: Path | None = None) -> bool:
    """This part really has sound (not only the name of a sound track)."""
    return any(s.get("codec_type") == "audio" and int(s.get("sample_rate") or 0) > 0 for s in _streams(path, init))


def _first_sound(run: Run) -> int | None:
    """The first part of the run with sound; far away: only whether there is any (the number is then a later one)."""
    read = 0
    for i, p in enumerate(run.parts):
        if _heard(p, run.init):
            return i
        if run.init:  # the start section names the sound of all its parts
            return None
        read += p.stat().st_size
        if read > PROBE_MAX:
            rest = range(i + 1, len(run.parts))
            step = max(1, len(rest) // 24)
            return next((k for k in [*rest[::step], *rest[-1:]] if _heard(run.parts[k])), None)
    return None


def _keeps_sound(out: Path, run: Run, first: int | None) -> bool:
    if first is None:
        return True  # the parts have none either
    st = {s.get("codec_type"): s for s in _streams(out)}
    a, v = st.get("audio"), st.get("video") or {}
    if a is None or float(a.get("duration") or 0) <= 0:
        return False
    end = float(a.get("start_time") or 0) + float(a["duration"])
    length = float(v.get("start_time") or 0) + float(v.get("duration") or 0)
    # it ends early: fine when the parts there are silent too, else some of it was dropped on the way
    return end >= length - max(5.0, 2 * max(run.durs, default=0)) or not _heard(run.parts[-1], run.init)


# ======================================================================= the clock


def _firsts(path: Path, init: Path | None = None) -> dict[str, float]:
    """When a part begins by its packets, not by what ffmpeg makes of its start section: {"video": the first full picture,
    "audio": the first sound, "zero": whatever comes first}; what isn't there is left out."""
    cmd = [require_tool("ffprobe", "ffmpeg"), "-v", "error", "-print_format", "json", "-show_entries",
           "packet=codec_type,pts_time,flags", "-f", "mpegts" if path.suffix == ".ts" else "mp4", "-protocol_whitelist", "file,concat",
           "-i", f"concat:{init}|{path}" if init else str(path)]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, **no_window())
        packets = json.loads(res.stdout or "{}").get("packets") or []
    except (subprocess.TimeoutExpired, ValueError):
        return {}
    out: dict[str, float] = {}
    for p in packets:
        kind, t = p.get("codec_type"), p.get("pts_time")
        if kind not in ("video", "audio") or t in (None, "N/A"):
            continue
        out["zero"] = min(out.get("zero", float("inf")), float(t))
        if kind == "audio" or "K" in str(p.get("flags")):
            out.setdefault(kind, float(t))
    return out


def _wrong_clock(run: Run) -> float | None:
    """ffmpeg since December 2026 takes the start of an fMP4 stream from its start section: parts from the middle of a video
    would come out as many seconds late as they are away from its beginning. Then: where they really begin."""
    if run.init is None or not run.parts:
        return None
    says = [float(s["start_time"]) for s in _streams(run.parts[0], run.init)
            if s.get("codec_type") in ("video", "audio") and s.get("start_time") not in (None, "N/A")]
    real = _firsts(run.parts[0], run.init).get("zero")
    return real if says and real is not None and abs(min(says) - real) > 0.1 else None


def _moved(out: Path, run: Run, first: int | None) -> str | None:
    """Picture and sound of the joined file begin where the parts say (None), or why not."""
    from .part import APART, starts

    at, now = _firsts(run.parts[0], run.init), starts(out)
    if now["video"] is None and "video" not in at:
        return None  # (sound alone)
    for p in run.parts[1:5]:  # a stream can begin between two full pictures: what comes before the first one is left out
        if "video" in at:
            break
        at = {**_firsts(p, run.init), **at}
    if "video" not in at:
        return "the times of the parts can't be read"
    if now["video"] is None or abs(now["video"] - (at["video"] - at["zero"])) > 1.0:
        return "the picture starts somewhere else"
    early = at.get("audio")
    if first is None or (first == 0 and early is None):
        return None
    late = early if first == 0 else _firsts(run.parts[first], run.init).get("audio")
    if late is None:
        return None
    # (sound that is only named at first: its first packets may or may not have been usable)
    if now["audio"] is None or not (min(late, early if early is not None else late) - at["video"] - APART
                                    <= now["audio"] - now["video"] <= late - at["video"] + APART):
        return "picture and sound don't belong together"
    return None


# ======================================================================= joining


def _join_run(run: Run, out: Path, check: Callable[[], None], ahead: tuple[int, float] | None = None,
              sound: str = "copy", clock: float | None = None) -> str | None:
    """One run -> out. None = done, else why not. `sound`: copy | aac | drop. `clock`: where it begins, when ffmpeg gets that wrong."""
    cmd = [require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y"]
    if ahead:
        cmd += ["-probesize", str(ahead[0]), "-analyzeduration", str(int(ahead[1] * 1e6))]
    if clock is not None:
        cmd += ["-copyts", "-itsoffset", f"{-clock:.6f}"]
    cmd += ["-f", "mp4" if run.init else "mpegts", "-i", "pipe:0", "-map", "0:v:0?"]
    if sound != "drop":
        cmd += ["-map", "0:a:0?"]
    # No forced "-bsf:a aac_adtstoasc": it fails on sound that isn't AAC (#58, "Invalid argument");
    # the MP4 muxer inserts it by itself when the sound is ADTS AAC.
    cmd += ["-c", "copy"]
    if sound == "aac":  # async: a hole in the sound stays a hole, what follows is not pulled forward
        cmd += ["-c:a", "aac", "-b:a", "192k", "-af", "aresample=async=1", "-max_muxing_queue_size", "100000"]
    rc, said = _run_ffmpeg([*cmd, "-f", "mp4", str(out)], run.files, check)
    if rc == 0 and out.is_file():
        return None
    if any("no space left" in x.lower() for x in said):
        raise disk_full()
    return first_cause(said)


def _join_whole(run: Run, out: Path, check: Callable[[], None], compare: bool = False) -> None:
    first, clock = _first_sound(run), _wrong_clock(run)
    ahead = None
    if first:  # not None, not the first part: read up to there before starting
        size = sum(p.stat().st_size for p in run.parts[:first + 1]) + 5 * MB
        ahead = (min(size, PROBE_MAX), sum(run.durs[:first + 1]) + 10.0)
    why = None
    for sound in ("copy", "aac") if first is not None else ("copy",):
        said = _join_run(run, out, check, ahead=ahead, sound=sound, **({} if clock is None else {"clock": clock}))
        if said is None:
            said = _moved(out, run, first) if compare else None
            if said is None and _keeps_sound(out, run, first):
                return
            said = said or "the sound was lost"
        why = why or said
        out.unlink(missing_ok=True)
    raise PathFailed(f"the parts couldn't be joined ({why})")


def _one_sound(files: list[Path], check: Callable[[], None]) -> None:
    """A copy takes the sound of the first piece for all: a later one with another rate would play too fast, and after a
    silent one all sound would be gone. When they differ, every piece gets the same sound (48 kHz stereo, silence where
    there was none); the picture stays as it is."""
    probed = [{s.get("codec_type"): s for s in reversed(_streams(p))} for p in files]
    kinds = [tuple(str(st["audio"].get(k)) for k in ("codec_name", "sample_rate", "channels")) if "audio" in st else None for st in probed]
    if len(set(kinds)) < 2:
        return
    for p, st, kind in zip(files, probed, kinds):
        new = p.with_name(f"{p.stem}-s.mp4")
        cmd = [require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-i", str(p)]
        if kind is None:
            v = st.get("video") or {}
            length = float(v.get("start_time") or 0) + float(v.get("duration") or 0)
            cmd += ["-f", "lavfi", "-t", f"{length:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
        try:
            rc, said = _run_ffmpeg([*cmd, "-map", "0:v:0?", "-map", "0:a:0" if kind else "1:a:0", "-c:v", "copy", "-c:a", "aac",
                                    "-b:a", "192k", "-ar", "48000", "-ac", "2", *(("-af", "aresample=async=1") if kind else ()),
                                    "-f", "mp4", str(new)], None, check)
            if any("no space left" in x.lower() for x in said):
                raise disk_full()
            if rc != 0:
                raise PathFailed(f"the parts couldn't be joined ({first_cause(said)})")
            new.replace(p)
        finally:
            new.unlink(missing_ok=True)


def join(runs: list[Run], dest: Path, work: Path, check: Callable[[], None] = lambda: None, compare: bool = False) -> Path:
    """All runs -> dest (written next to it first). `work` = the parts folder. `check` raises when cancelled. `compare`: a part
    of a video, so where picture and sound begin is compared with the downloaded parts; moved = this way failed."""
    tmp = dest.with_name(dest.name + ".part")
    done: list[Path] = []
    try:
        if len(runs) == 1:
            _join_whole(runs[0], tmp, check, compare)
        else:
            for i, run in enumerate(runs):
                done.append(work / f"run-{i:04d}.mp4")
                _join_whole(run, done[-1], check, compare)
            _one_sound(done, check)
            listing = work / "runs.txt"
            listing.write_text("ffconcat version 1.0\n" + "".join(f"file '{p.name}'\n" for p in done), encoding="utf-8")
            rc, said = _run_ffmpeg([require_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-i",
                                    str(listing), "-map", "0:v:0?", "-map", "0:a:0?", "-c", "copy", "-f", "mp4", str(tmp)],
                                   None, check)
            if any("no space left" in x.lower() for x in said):
                raise disk_full()
            if rc != 0 or not tmp.is_file():
                raise PathFailed(f"the parts couldn't be joined ({first_cause(said)})")
        tmp.replace(dest)
    except OSError as exc:
        tmp.unlink(missing_ok=True)
        if is_disk_full(exc):
            raise disk_full() from exc
        raise PathFailed(f"the parts couldn't be joined ({type(exc).__name__})") from exc
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    finally:
        for p in done:  # only the joined pieces made above; the parts themselves stay for the next try
            p.unlink(missing_ok=True)
    return dest
