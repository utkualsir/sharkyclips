"""Ingest: local path OR URL (YouTube, Twitch, Kick, ...) -> workspace/<id>/.

Creates source.<ext>, audio.wav and meta.json. Re-running on the same source
reuses what is already there.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory, TemporaryFile
from urllib.parse import urlparse

from . import __version__, audio, config, kick, procs
from .errors import SharkyClipsError, pip_hint, require_module, require_tool
from .project import MODES, Project, make_project_id, project_for_id
from .ui import console, download_progress, time_progress


def is_url(text: str) -> bool:
    parsed = urlparse(text.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def parse_range(start: object, end: object) -> dict[str, float | None] | None:
    """Parse an optional pair of timestamps in seconds, M:SS or H:MM:SS."""
    start, end = (str(value).strip() if value is not None else "" for value in (start, end))
    if not start and not end:
        return None

    def seconds(value: str) -> float:
        if not re.fullmatch(r"(?:[0-9]+:)?(?:[0-9]+:)?[0-9]+(?:\.[0-9]{1,3})?", value):
            raise SharkyClipsError("Enter timestamps as seconds, M:SS, or H:MM:SS.")
        fields = [float(part) for part in value.split(":")]
        if not all(math.isfinite(part) for part in fields) or any(part >= 60 for part in fields[1:]):
            raise SharkyClipsError("Enter valid timestamps. Minutes and seconds after a colon must be below 60.")
        result = sum(part * 60**i for i, part in enumerate(reversed(fields)))
        if not math.isfinite(result):
            raise SharkyClipsError("The timestamp is too large.")
        return round(result, 3)

    a = seconds(start) if start else 0.0
    b = seconds(end) if end else None
    if b is not None and b <= a:
        raise SharkyClipsError("The end timestamp must be after the start.")
    return {"start": a, "end": b}


def _resolve_range(request: dict[str, float | None], duration: float | None) -> dict[str, float]:
    duration = float(duration or 0)
    start, end = request["start"], request["end"]
    assert start is not None
    if end is None:
        if not math.isfinite(duration) or duration <= 0:
            raise SharkyClipsError("The video duration is unavailable.",
                                   "Enter an end timestamp or import a local copy.")
        end = duration
    if end <= start or (0 < duration < math.inf and end > duration):
        raise SharkyClipsError(f"The selected range exceeds the video duration ({duration:g} seconds).")
    return {"start": start, "end": end}


def _check_segment(path: Path, segment: dict[str, float]) -> None:
    media = audio.probe(path)
    requested = segment["end"] - segment["start"]
    actual = media["duration"] or 0
    tolerance = min(0.5, requested / 2)
    if (not media["has_video"] or not media["has_audio"] or not math.isfinite(actual)
            or abs(actual - requested) > tolerance):
        raise SharkyClipsError("Could not produce a video with audio for the selected range.",
                               "Check the timestamps or try a local copy of the video.")


def _trim_file(src: Path, dest: Path, segment: dict[str, float]) -> None:
    ffmpeg = require_tool("ffmpeg")
    with TemporaryDirectory(dir=dest.parent) as folder:
        output = Path(folder) / dest.name
        cmd = [ffmpeg, "-nostdin", "-loglevel", "error", "-ss", str(segment["start"]),
               "-i", str(src), "-t", f'{segment["end"] - segment["start"]:.3f}',
               "-map", "0:V:0", "-map", "0:a:0", "-c:v", "libx264", "-preset", "veryfast",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-movflags", "+faststart", str(output)]
        with subprocess.Popen(cmd, stderr=subprocess.PIPE, text=True, **procs.no_window()) as proc:
            procs.track(proc)
            try:
                _, error = proc.communicate()
            except BaseException:
                proc.kill()
                raise
            finally:
                procs.untrack(proc)
            if proc.returncode:
                raise SharkyClipsError(f"FFmpeg could not trim the video: {error.strip()[-400:]}")
        _check_segment(output, segment)
        output.replace(dest)


def js_runtimes() -> dict[str, dict]:
    """JavaScript runtimes yt-dlp can use (needed for full YouTube support)."""
    found = {}
    for name in ("deno", "node", "bun"):
        path = shutil.which(name)
        if path:
            found[name] = {"path": path}
    return found


# ------------------------------------------------------------------ local file


def _link_or_copy(src: Path, dest: Path) -> str:
    """Hard-link when possible (instant, no extra disk space), else copy."""
    try:
        os.link(src, dest)
        return "hardlink"
    except OSError:
        size = src.stat().st_size
        with download_progress() as prog:
            task = prog.add_task("Copying video", total=size)
            with open(src, "rb") as fi, open(dest, "wb") as fo:
                while chunk := fi.read(8 * 1024 * 1024):
                    fo.write(chunk)
                    prog.advance(task, len(chunk))
        shutil.copystat(src, dest)
        return "copy"


def _ingest_file(path_text: str, requested: dict[str, float | None] | None = None) -> tuple[Project, dict]:
    src = Path(path_text).expanduser()
    if not src.is_file():
        raise SharkyClipsError(f"File not found: {src}",
                               "Check the path. Wrap paths that contain spaces in quotes.")
    src = src.resolve()
    st = src.stat()
    identity = f"file:{src}:{st.st_size}"
    segment = None
    if requested:
        media = audio.probe(src)
        segment = _resolve_range(requested, media["duration"])
        if not media["has_video"] or not media["has_audio"]:
            raise SharkyClipsError("A timestamp range requires a video with an audio track.")
        identity += f':{st.st_mtime_ns}:{segment["start"]}:{segment["end"]}'
    project = project_for_id(make_project_id(src.stem, identity))
    project.dir.mkdir(parents=True, exist_ok=True)
    existing = project.source_path
    if existing is None and segment:
        _trim_file(src, project.dir / "source.mp4", segment)
    elif existing is None:
        dest = project.dir / f"source{src.suffix.lower() or '.mp4'}"
        method = _link_or_copy(src, dest)
        console.print(f"Source {'linked' if method == 'hardlink' else 'copied'} -> {dest}")
    else:
        console.print(f"Source already in workspace: {existing.name}")
    info = {"type": "file", "value": str(src), "title": src.stem}
    if segment:
        info["range"] = segment
    return project, info


# ------------------------------------------------------------------------ URL


def _ydl_opts(project_dir: Path, max_height: int) -> dict:
    ffmpeg = require_tool("ffmpeg")
    opts = {
        "outtmpl": str(project_dir / "source.%(ext)s"),
        "format": (f"bv*[height<={max_height}]+ba/b[height<={max_height}]/bv*+ba/b"),
        "merge_output_format": "mp4",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": False,
        "noprogress": True,
        "ffmpeg_location": str(Path(ffmpeg).parent),
        "socket_timeout": 30,  # a stalled connection raises and is retried instead of hanging
        "logger": _YdlLogger(),
        "retries": 10,
        "fragment_retries": 10,
        "continuedl": True,
        "concurrent_fragment_downloads": 4,
    }
    runtimes = js_runtimes()
    if runtimes:
        opts["js_runtimes"] = runtimes
    if _ipv4_only():
        opts["source_address"] = "0.0.0.0"
    return opts


def _ipv4_only() -> bool:
    """1.2.57: the channel monitor found a broken IPv6 route (every connection waited for the
    IPv6 timeout first): yt-dlp uses IPv4 too."""
    from . import channels

    return channels.ipv4_only()


_LOGIN_MARKERS = ("sign in", "your age", "age-restricted", "login", "log in", "private video", "members-only",
                  "subscriber", "cookies")


class _YdlLogger:
    """Keep yt-dlp quiet: SharkyClips reports errors itself (once, with a fix hint)."""

    def debug(self, msg: str) -> None:
        pass

    def info(self, msg: str) -> None:
        pass

    def warning(self, msg: str) -> None:
        from rich.markup import escape

        if "impersonat" in msg:  # Kick works without curl_cffi; the note only worries people
            return

        console.print(f"[dim]yt-dlp: {escape(msg)}[/]")

    def error(self, msg: str) -> None:
        pass


def _download_error(exc: Exception, url: str) -> SharkyClipsError:
    text = str(exc).replace("ERROR:", "").strip()
    first = text.split(". Use --cookies")[0][:300]
    if any(m in text.lower() for m in _LOGIN_MARKERS):
        return SharkyClipsError(
            f"This video needs a signed-in account (age-restricted, private or members-only): {first}",
            "SharkyClips doesn't log in to sites. Download the video yourself, then run: "
            'python cli.py ingest "path/to/video.mp4"')
    hint = "Update yt-dlp (sites change often): " + pip_hint("yt-dlp[default]")
    if kick.is_kick(url):
        hint = ("Kick may have changed its site: " + hint[0].lower() + hint[1:]
                + "\nSubscriber-only VODs can't be downloaded (SharkyClips doesn't log in).")
    if "youtu" in url and not js_runtimes():
        hint += "\nYouTube also needs a JavaScript runtime: install Deno or Node.js."
    return SharkyClipsError(f"Download failed: {text[:500]}", hint)


def _download_range(media: str, dest: Path, max_height: int, segment: dict[str, float]) -> None:
    """Track the downloader and forward FFmpeg's output time to the import job."""
    opts = _ydl_opts(dest, max_height)
    del opts["logger"]
    opts.update(force_keyframes_at_cuts=True, external_downloader_args={
        "ffmpeg_i": ["-rw_timeout", "30000000"],
        "ffmpeg_o": ["-loglevel", "error", "-progress", "pipe:1", "-nostats"],
    })
    # yt-dlp's external FFmpeg downloader reports only completion to Python hooks.
    # Keep yt-dlp and its child FFmpeg cancellable and read FFmpeg's progress directly.
    worker = """
import json
import sys

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError, download_range_func

opts, media, start, end = json.load(sys.stdin)
opts["download_ranges"] = download_range_func(None, [(start, end)])
try:
    with YoutubeDL(opts) as ydl:
        raise SystemExit(ydl.download([media]))
except DownloadError:
    raise SystemExit(1)
"""
    duration = segment["end"] - segment["start"]
    payload = json.dumps([opts, media, segment["start"], segment["end"]])
    with time_progress() as progress, TemporaryFile() as errors:
        task = progress.add_task("Downloading", total=None)
        with subprocess.Popen([sys.executable, "-c", worker], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, stderr=errors, text=True, encoding="utf-8",
                              errors="replace", **procs.no_window()) as proc:
            procs.track(proc)
            assert proc.stdin is not None and proc.stdout is not None
            try:
                with proc.stdin:
                    proc.stdin.write(payload)
                completed = 0.0
                for line in proc.stdout:
                    key, _, value = line.strip().partition("=")
                    if key == "out_time_us" and value.lstrip("-").isdigit():
                        seconds = int(value) / 1_000_000
                        if seconds > completed:
                            completed = seconds
                            progress.update(task, completed=min(completed, duration), total=duration)
                code = proc.wait()
            except BaseException:
                procs._kill_tree(proc)
                raise
            finally:
                procs.untrack(proc)
        if code:
            errors.seek(max(0, errors.tell() - 1500))
            detail = errors.read().decode("utf-8", errors="replace").strip()
            raise SharkyClipsError("Could not download the selected range.",
                                   f"{detail[-800:] or f'Downloader exited with code {code}.'} "
                                   "Try importing a local copy with the same timestamps.")
        progress.update(task, completed=duration, total=duration)


def _ingest_url(url: str, requested: dict[str, float | None] | None = None) -> tuple[Project, dict]:
    from . import netguard

    netguard.check_public_url(url)  # 1.2.52: no imports from this PC / the local network (SSRF)
    console.print(f"Looking up [cyan]{url}[/] ...")
    lookup = kick.canonical(url) if kick.is_kick(url) else url  # channel links get a clear message
    yt_dlp = require_module("yt_dlp", "yt-dlp[default]")
    max_height = int(config.get("download_max_height") or 1080)
    try:
        with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True, "skip_download": True,
                               "socket_timeout": 30, "retries": 5, "logger": _YdlLogger(),
                               **({"source_address": "0.0.0.0"} if _ipv4_only() else {}),
                               **({"js_runtimes": js_runtimes()} if js_runtimes() else {})}) as ydl:
            info = ydl.extract_info(lookup, download=False)
    except Exception as exc:
        if not kick.parse(lookup):
            raise _download_error(exc, url) from exc
        # yt-dlp's Kick extractor breaks now and then when the site changes: Kick's public
        # endpoints give the same VOD / clip (raises its own clear message, e.g. subscriber-only)
        console.print("[dim]yt-dlp couldn't read this Kick link; asking Kick directly.[/]")
        info = kick.resolve(lookup)
    if info.get("_type") == "playlist":
        raise SharkyClipsError("That URL is a playlist/channel.", "Pass a single video or VOD URL.")
    if info.get("is_live"):
        raise SharkyClipsError("This stream is live right now.",
                               "Wait until the stream ends and use the VOD/replay URL.")
    if requested and info.get("_type") == "multi_video":
        raise SharkyClipsError("Timestamp ranges require a single video.")
    if requested and info.get("live_status") in {"is_live", "is_upcoming"}:
        raise SharkyClipsError("Use the replay URL after the livestream ends.")
    title = info.get("title") or info.get("id") or "video"
    canonical = info.get("webpage_url") or lookup
    # Range imports keep the original URL's clip boundaries if the extractor supplies them.
    media = info.get("media_url") or (lookup if requested else canonical)
    for found in {canonical, media, info.get("url") if info.get("extractor_key") == "Generic" else None}:
        if found and is_url(str(found)):
            netguard.check_public_url(str(found))  # a redirect to a local address
    identity = f"url:{info.get('extractor_key')}:{info.get('id') or canonical}"
    segment = _resolve_range(requested, info.get("duration")) if requested else None
    source_offset = float(info.get("section_start") or 0) if segment else 0
    if segment:
        link = kick.parse(url)
        if link and link.kind == "vod":
            identity = f"kick:{link.id}"
        elif info.get("extractor_key") == "Generic":
            identity = f"url:Generic:{canonical}"
        identity += f':range:{source_offset}:{segment["start"]}:{segment["end"]}'
    project = project_for_id(make_project_id(title, identity))
    project.dir.mkdir(parents=True, exist_ok=True)

    if project.source_path is None:
        console.print(f"Downloading [bold]{title}[/] (up to {max_height}p) ...")
        if segment:
            with TemporaryDirectory(dir=project.dir) as folder:
                dest = Path(folder)
                _download_range(media, dest, max_height, segment)
                output = Project(project.id, dest).source_path
                if output is None:
                    raise SharkyClipsError("No video file was returned for the selected range.")
                _check_segment(output, segment)
                output.replace(project.dir / output.name)
        else:
            with download_progress() as prog:
                task = prog.add_task("Downloading", total=None)

                def hook(d: dict) -> None:
                    if d.get("status") == "downloading":
                        total = d.get("total_bytes") or d.get("total_bytes_estimate")
                        prog.update(task, completed=d.get("downloaded_bytes") or 0, total=total)
                    elif d.get("status") == "finished":
                        prog.update(task, description="Merging")

                opts = _ydl_opts(project.dir, max_height) | {"progress_hooks": [hook]}
                try:
                    with yt_dlp.YoutubeDL(opts) as ydl:
                        ydl.download([media])
                except SharkyClipsError:
                    raise
                except Exception as exc:
                    raise _download_error(exc, url) from exc
            if project.source_path is None:
                raise SharkyClipsError("Download finished but no video file was found.",
                                       f"Look inside {project.dir}")
    else:
        console.print(f"Already downloaded: {project.source_path.name}")

    return project, {
        "type": "url",
        "value": url,
        "webpage_url": canonical,
        "extractor": info.get("extractor_key"),
        "video_id": info.get("id"),
        "uploader": info.get("uploader") or info.get("channel"),
        "upload_date": info.get("upload_date"),
        "category": next((c for c in info.get("categories") or [] if c), None),  # Kick: the game
        "title": title,
        **({"range": {**segment, "source_start": source_offset + segment["start"]}} if segment else
           {"expected_duration": info.get("duration")}),  # full downloads only (issue #16)
    }


def short_download(got: float | None, expected: float | None) -> bool:
    """The file is clearly shorter than the site says (missing HLS fragments, issue #16).
    Short videos and a few seconds of difference (intros, rounding) don't count."""
    try:
        exp = float(expected or 0)
    except (TypeError, ValueError):
        return False
    return exp >= 120 and float(got or 0) < 0.9 * exp


# ----------------------------------------------------------------------- main


def ingest(source: str, mode: str = "gaming", segment: dict[str, float | None] | None = None) -> Project:
    if mode not in MODES:
        raise SharkyClipsError(f"Unknown mode '{mode}'.", f"Use one of: {', '.join(MODES)}")
    project, src_info = _ingest_url(source, segment) if is_url(source) else _ingest_file(source, segment)
    src_path = project.source_path
    assert src_path is not None

    media = audio.probe(src_path)
    if not media["has_audio"]:
        raise SharkyClipsError("This video has no audio track, so it can't be transcribed.")
    expected = src_info.pop("expected_duration", None)
    incomplete = short_download(media["duration"], expected)
    if incomplete:
        console.print(f"[yellow]The downloaded video is {media['duration'] or 0:.0f} s long, but the site says "
                      f"{expected:.0f} s: parts of it may be missing. Import the link again to try once more.[/]")

    old = project.load_meta()
    # issue #16: an earlier run used a download fragment as the source. Its audio.wav and
    # transcript belong to that fragment: take the audio again from the real video.
    changed = bool(old) and ((old.get("files") or {}).get("source") != src_path.name
                             or old.get("source_size_bytes") != src_path.stat().st_size)
    if changed or not (project.audio_path.is_file() and audio.wav_is_valid(project.audio_path)):
        with time_progress() as prog:
            task = prog.add_task("Extracting audio", total=media["duration"] or None)
            audio.extract_audio(src_path, project.audio_path, media["duration"],
                                lambda t: prog.update(task, completed=t), force=changed)
            prog.update(task, completed=media["duration"] or 0)
    else:
        console.print("audio.wav already extracted.")

    meta = {
        "id": project.id,
        "title": src_info.pop("title"),
        "mode": mode,
        "duration": media["duration"],
        "resolution": (f"{media['width']}x{media['height']}" if media["width"] else None),
        "width": media["width"],
        "height": media["height"],
        "fps": media["fps"],
        "video_codec": media["video_codec"],
        "audio_codec": media["audio_codec"],
        "source": src_info,
        "files": {"source": src_path.name, "audio": project.audio_path.name},
        "source_size_bytes": src_path.stat().st_size,
        **({"download_incomplete": {"got": media["duration"], "expected": expected}} if incomplete else {}),
        "created_at": old.get("created_at") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sharkyclips_version": __version__,
    }
    project.save_meta(meta)
    return project
