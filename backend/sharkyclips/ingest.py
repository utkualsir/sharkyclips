"""Ingest: local path OR URL (YouTube, Twitch, Kick, ...) -> workspace/<id>/.

Creates source.<ext>, audio.wav and meta.json. Re-running on the same source
reuses what is already there.
"""

from __future__ import annotations

import os
import re
import shutil
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from . import __version__, audio, config, kick
from . import part as P
from .errors import SharkyClipsError, pip_hint, require_module, require_tool
from .project import MODES, Project, make_project_id, project_for_id, write_json_atomic
from .ui import console, download_progress, fmt_time, time_progress


def is_url(text: str) -> bool:
    parsed = urlparse(text.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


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
            part = dest.with_name(dest.name + ".part")  # a full disk half way never leaves half a video as the source
            try:
                with open(src, "rb") as fi, open(part, "wb") as fo:
                    while chunk := fi.read(8 * 1024 * 1024):
                        fo.write(chunk)
                        prog.advance(task, len(chunk))
                shutil.copystat(src, part)
                part.replace(dest)
            except BaseException:
                part.unlink(missing_ok=True)
                raise
        return "copy"


UPLOAD_BOX = "in-"  # every dropped video waits in its own folder: <workspace>/_uploads/in-xxxx/<its name>


def is_upload(src: Path) -> bool:
    """A dropped video's waiting copy in SharkyClips' own folder (never a file of yours)?"""
    if not src.parent.name.startswith(UPLOAD_BOX):
        return False
    try:
        return src.parent.parent.resolve() == (config.workspace_dir() / "_uploads").resolve()
    except OSError:
        return False


def _source_key(src: Path) -> str:
    """What a file's project id is made from: its path. A dropped video counts by its name, not by its waiting folder,
    so the same video dropped again still opens the same project."""
    if is_upload(src):
        return str(src.parent.parent / src.name)
    return str(src)


def _ingest_file(path_text: str, part: P.Part | None = None) -> tuple[Project, dict]:
    src = Path(path_text).expanduser()
    if not src.is_file():
        raise SharkyClipsError(f"File not found: {src}",
                               "Check the path. Wrap paths that contain spaces in quotes.", user_fix=True)
    src = src.resolve()
    st = src.stat()
    own = Project(src.parent.name, src.parent) if src.parent.parent == config.workspace_dir().resolve() else None
    if own is not None and own.source_path is not None and own.source_path.name == src.name and own.load_meta().get("importing"):
        meta = own.load_meta()  # 1.2.127: a video that was cut off while it was added goes on from its own file
        return own, {**(meta.get("source") or {"type": "file", "value": str(src)}), "title": meta.get("title") or own.id}
    media = audio.probe(src) if part is not None else {}
    full = media.get("duration")
    part = P.check(part, full)
    project = project_for_id(make_project_id(src.stem, f"file:{_source_key(src)}:{st.st_size}{part.key if part else ''}"))
    project.dir.mkdir(parents=True, exist_ok=True)
    existing = project.source_path
    if existing is None and part is not None:
        _cut(project, src, part, full, bool(media.get("width")))
    elif existing is None and P.needs_wrap(src) and _wrapped(project, src):  # 1.2.135: this ffmpeg reads it wrongly from the middle
        console.print("Source copied into an MKV.")
    elif existing is None:
        dest = project.dir / f"source{src.suffix.lower() or '.mp4'}"
        method = _link_or_copy(src, dest)
        console.print(f"Source {'linked' if method == 'hardlink' else 'copied'} -> {dest}")
    else:
        console.print(f"Source already in workspace: {existing.name}")
    from .game.lolmatch import file_times

    more = {}
    kept = project.source_path
    if part is not None or (kept is not None and kept.suffix.lower() != (src.suffix.lower() or ".mp4")):
        # which recording it is (what was shared from it before), not which piece of it or how it is wrapped
        from . import history

        more["source_fp"] = history.fingerprint(src)
    # 1.2.89: the original's times (when the recording started / ended) find its LoL match data
    return project, {"type": "file", "value": str(src), "title": src.stem, "file_times": file_times(src), **more}


def _wrapped(project: Project, src: Path) -> bool:
    try:
        with download_progress() as prog:
            task = prog.add_task("Preparing your video", total=None)
            P.wrap(src, project.dir / "source.mkv", lambda: prog.update(task))
        return True
    except SharkyClipsError as exc:
        if exc.code == "disk_full":
            raise
        console.print(f"[yellow]This video couldn't be prepared ({exc.hint or exc.message}): it is used as it is. With this version of "
                      "ffmpeg the sound of its clips can come late; ffmpeg 8 doesn't do that.[/]", soft_wrap=True)
        return False


def _cut(project: Project, src: Path, part: P.Part, full: float | None, video: bool = True, whole: bool = False) -> None:
    """1.2.134: the part of a video that is already here -> the project's own video (the original is only read)."""
    console.print(f"Cutting out {fmt_time(part.start)} - {fmt_time(part.end if part.end is not None else full)} ...")
    dest = project.dir / f"source{P.suffix_for(src)}"
    with download_progress() as prog:
        task = prog.add_task("Cutting out your part", total=None)
        ready = dest.with_name(f"ready-{dest.name}")
        try:
            start, end = P.cut(src, P.aim(project, part), ready, full, video, lambda done, total: prog.update(task))
            P.settle(project, part, ready, start, end, full, whole)
            ready.replace(dest)
        finally:
            ready.unlink(missing_ok=True)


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

        if "impersonat" in msg or "Ignoring subtitle tracks" in msg:  # notes that only worry people
            return

        console.print(f"[dim]yt-dlp: {escape(msg)}[/]")

    def error(self, msg: str) -> None:
        pass


_ANSI = re.compile("\\x1b\\[[0-9;]*[A-Za-z]")
_GONE_MARKERS = ("video is unavailable", "video unavailable", "does not exist", "has been removed",
                 "video has been deleted")  # never a bare HTTP 404: a changed site API answers that too


def _download_error(exc: Exception, url: str, used_cookies: bool = False) -> SharkyClipsError:
    from . import ytdlp_tool

    # 1.2.83: yt-dlp colours its "ERROR:" on a console; the escape codes showed up as "[0;31m" in the app
    text = _ANSI.sub("", str(exc)).replace("ERROR:", "").strip()
    first = text.split(". Use --cookies")[0][:300]
    yt = ytdlp_tool.classify(text, url, used_cookies)  # 1.2.78: bot check / old tool / sign-in, each with a fix
    if yt is not None:
        return yt
    if any(m in text.lower() for m in _LOGIN_MARKERS):
        return SharkyClipsError(
            f"This video needs a signed-in account (age-restricted, private or members-only): {first}",
            "SharkyClips doesn't log in to sites. Download the video yourself, then run: "
            'python cli.py ingest "path/to/video.mp4"', code="login_required")
    if any(m in text.lower() for m in _GONE_MARKERS):  # 1.2.83: not a tool problem, no "update yt-dlp" advice
        return SharkyClipsError(f"This video can't be found: {first}",
                                "Check the link: the video may be deleted or private, or the link has a typo.",
                                code="video_unavailable")
    hint = "Update yt-dlp (sites change often): " + pip_hint("yt-dlp[default]")
    if kick.is_kick(url):
        hint = ("Kick may have changed its site: " + hint[0].lower() + hint[1:]
                + "\nSubscriber-only VODs can't be downloaded (SharkyClips doesn't log in).")
    if "youtu" in url and not js_runtimes():
        hint += "\nYouTube also needs a JavaScript runtime: install Deno or Node.js."
    return SharkyClipsError(f"Download failed: {text[:500]}", hint, code="download_failed")


def _ingest_vod(url: str, vod, max_height: int, part: P.Part | None = None) -> tuple[Project, dict]:
    """1.2.95 (#37): a Kick / Twitch VOD through vodfetch (length checked before and after the
    download, ads removed, other ways tried, resumable)."""
    from . import vodfetch

    info = vod.info
    if info.get("is_live"):
        raise SharkyClipsError("This stream is live right now.",
                               "Wait until the stream ends and use the VOD/replay URL.", code="vod_live")
    title = info.get("title") or info.get("id") or "video"
    part = P.check(part, vod.expected)
    project = project_for_id(make_project_id(title, f"url:{info.get('extractor_key')}:{info.get('id')}{part.key if part else ''}"))
    project.dir.mkdir(parents=True, exist_ok=True)
    _announce(project, title, _part_length(part, vod.expected), part=_asked(part, vod.expected))
    way: dict = {}
    if project.source_path is None:
        console.print(f"Downloading [bold]{title}[/] (up to {max_height}p, {fmt_time(vod.expected)}) ...")
        with download_progress() as prog:
            task = prog.add_task("Downloading", total=None)

            def status(kind: str) -> None:
                prog.update(task, description="Trying another way" if kind == "other_way" else "Downloading")

            res = vodfetch.fetch(vod, project.dir, max_height, status=status, part=P.aim(project, part) if part else None,
                                 on_progress=lambda done, total: prog.update(task, completed=done, total=total),
                                 on_part=lambda file, a, b: P.settle(project, part, file, a, b, vod.expected))
        way = {"download_way": res.way, "download_attempts": res.attempts,
               **({"ads_removed_s": round(res.ads_removed_s, 1)} if res.ads_removed_s else {})}
    else:
        console.print(f"Already downloaded: {project.source_path.name}")
    return project, {
        "type": "url", "value": url, "webpage_url": info.get("webpage_url") or url,
        "extractor": info.get("extractor_key"), "video_id": info.get("id"),
        "uploader": info.get("uploader"), "upload_date": info.get("upload_date"),
        "category": next((c for c in info.get("categories") or [] if c), None),
        "title": title, "expected_duration": _own_length(project, part, vod.expected), **way,
    }


def _asked(part: P.Part | None, full: float | None) -> dict | None:
    """What the project's page shows of a part before its real start is known."""
    if part is None:
        return None
    return {"start": part.start, "end": part.end if part.end is not None else full, "asked": [part.start, part.end], "full": full}


def _part_length(part: P.Part | None, full: float | None) -> float | None:
    if part is None:
        return full
    end = part.end if part.end is not None else full
    return None if end is None else end - part.start


def _own_length(project: Project, part: P.Part | None, full: float | None) -> float | None:
    """How long the project's video has to be: the whole video, or its part as it was really cut."""
    cut = P.saved(project) if part is not None else None
    return cut["end"] - cut["start"] if cut else _part_length(part, full)


def _youtube_part(project: Project, info: dict, part: P.Part, max_height: int, look: Callable[[], dict]) -> bool:
    """1.2.134: only the needed parts of a YouTube video (ytpart.py). False: this video doesn't allow it."""
    from . import ytpart
    from .vodjoin import PathFailed

    with download_progress() as prog:
        task = prog.add_task("Downloading", total=None)
        try:
            ytpart.fetch(info, P.aim(project, part), project.dir, max_height, reload=look,
                         on_progress=lambda done, total: prog.update(task, completed=done, total=total),
                         on_part=lambda file, a, b: P.settle(project, part, file, a, b, info.get("duration")))
        except PathFailed as exc:
            console.print(f"[yellow]Only the part couldn't be downloaded ({exc}): the whole video is downloaded, then cut.[/]",
                          soft_wrap=True)
            return False
    return True


def _ingest_url(url: str, part: P.Part | None = None) -> tuple[Project, dict]:
    from . import netguard, vodfetch

    netguard.check_public_url(url)  # 1.2.52: no imports from this PC / the local network (SSRF)
    if vodfetch.handles(url):
        with download_progress() as prog:
            prog.add_task("Checking the video", total=None)
            try:
                vod = vodfetch.lookup(kick.canonical(url) if kick.is_kick(url) else url)
            except vodfetch.PathFailed as exc:  # the site's own data didn't answer: the old way below
                console.print(f"[dim]Couldn't read the VOD's details ({exc}); using yt-dlp.[/]")
                vod = None
        if vod is not None:
            return _ingest_vod(url, vod, int(config.get("download_max_height") or 1080), part)
    console.print(f"Looking up [cyan]{url}[/] ...")
    lookup = kick.canonical(url) if kick.is_kick(url) else url  # channel links get a clear message
    yt_dlp = require_module("yt_dlp", "yt-dlp[default]")
    from . import ytdlp_tool

    max_height = int(config.get("download_max_height") or 1080)
    cookies = ytdlp_tool.cookie_opts(url)  # 1.2.78: the user's own browser sign-in, YouTube only, if chosen
    if cookies:
        console.print("[dim]Using your browser's YouTube sign-in for this link.[/]")
    def look() -> dict:
        with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True, "skip_download": True,
                               "socket_timeout": 30, "retries": 5, "logger": _YdlLogger(),
                               **({"source_address": "0.0.0.0"} if _ipv4_only() else {}),
                               **({"js_runtimes": js_runtimes()} if js_runtimes() else {}), **cookies}) as ydl:
            return ydl.extract_info(lookup, download=False)

    try:
        info = look()
    except Exception as exc:
        if not kick.parse(lookup):
            raise _download_error(exc, url, bool(cookies)) from exc
        # yt-dlp's Kick extractor breaks now and then when the site changes: Kick's public
        # endpoints give the same VOD / clip (raises its own clear message, e.g. subscriber-only)
        console.print("[dim]yt-dlp couldn't read this Kick link; asking Kick directly.[/]")
        info = kick.resolve(lookup)
    if info.get("_type") == "playlist":
        raise SharkyClipsError("That URL is a playlist/channel.", "Pass a single video or VOD URL.", user_fix=True)
    if info.get("is_live"):
        raise SharkyClipsError("This stream is live right now.",
                               "Wait until the stream ends and use the VOD/replay URL.", user_fix=True)
    title = info.get("title") or info.get("id") or "video"
    canonical = info.get("webpage_url") or lookup
    media = info.get("media_url") or canonical  # the Kick fallback downloads its HLS playlist
    for found in {canonical, media, info.get("url") if info.get("extractor_key") == "Generic" else None}:
        if found and is_url(str(found)):
            netguard.check_public_url(str(found))  # a redirect to a local address
    full = info.get("duration")
    part = P.check(part, full)
    project = project_for_id(make_project_id(
        title, f"url:{info.get('extractor_key')}:{info.get('id') or canonical}{part.key if part else ''}"))
    project.dir.mkdir(parents=True, exist_ok=True)
    _announce(project, title, _part_length(part, full), part=_asked(part, full))

    if project.source_path is None and not (part is not None and info.get("extractor_key") == "Youtube"
                                            and _youtube_part(project, info, part, max_height, look)):
        console.print(f"Downloading [bold]{title}[/] (up to {max_height}p) ...")
        home = project.dir if part is None else project.dir / WHOLE
        home.mkdir(exist_ok=True)
        with download_progress() as prog:
            task = prog.add_task("Downloading" if part is None else "Downloading the whole video first", total=None)

            def hook(d: dict) -> None:
                if d.get("status") == "downloading":
                    total = d.get("total_bytes") or d.get("total_bytes_estimate")
                    prog.update(task, completed=d.get("downloaded_bytes") or 0, total=total)
                elif d.get("status") == "finished":
                    prog.update(task, description="Merging")

            opts = _ydl_opts(home, max_height) | {"progress_hooks": [hook]} | cookies
            try:
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([media])
            except Exception as exc:
                raise _download_error(exc, url, bool(cookies)) from exc
        if part is not None:
            _cut_from_whole(project, home, part, full)
        if project.source_path is None:
            raise SharkyClipsError("Download finished but no video file was found.",
                                   f"Look inside {project.dir}")
    elif part is None:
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
        "expected_duration": _own_length(project, part, full),  # not stored: only checks the download (#16)
    }


def length_of(source: str) -> float | None:
    """How long this video is (None: it can't be said now; never an error)."""
    try:
        if not is_url(source):
            return audio.probe(Path(source).expanduser()).get("duration")
        from . import vodfetch

        if vodfetch.handles(source):
            return vodfetch.lookup(kick.canonical(source) if kick.is_kick(source) else source).expected
        yt_dlp = require_module("yt_dlp", "yt-dlp[default]")
        from . import ytdlp_tool

        with yt_dlp.YoutubeDL({"quiet": True, "noplaylist": True, "skip_download": True, "socket_timeout": 15, "logger": _YdlLogger(),
                               # only sites yt-dlp knows: its "any page" way follows redirects wherever they lead
                               "allowed_extractors": ["default", "-generic"],
                               **({"source_address": "0.0.0.0"} if _ipv4_only() else {}),
                               **({"js_runtimes": js_runtimes()} if js_runtimes() else {}), **ytdlp_tool.cookie_opts(source)}) as ydl:
            got = ydl.extract_info(source, download=False).get("duration")
        return float(got) if got else None
    except Exception as exc:  # noqa: BLE001 - only a help while typing
        console.print(f"[dim]The video's length isn't known yet: {type(exc).__name__}[/]")
        return None


WHOLE = "whole-video"  # a project's own waiting place for a video that is cut right after its download


def _cut_from_whole(project: Project, home: Path, part: P.Part, full: float | None) -> None:
    """The site doesn't give a part: the whole video was downloaded, only the part of it stays."""
    got = Project(project.id, home).source_path
    if got is None:
        return
    media = audio.probe(got)
    if wrong_video(media["duration"], full):
        got.unlink()  # (what the site sent instead of the video, nothing of yours)
        raise _not_the_video(media["duration"], full)
    if short_download(media["duration"], full):  # parts are missing somewhere: every time after them would be wrong
        got.unlink()
        raise _not_the_video(media["duration"], full)
    P.check(part, media["duration"])  # (a site that doesn't say how long its video is)
    _cut(project, got, part, media["duration"], bool(media.get("width")), whole=True)
    shutil.rmtree(home, ignore_errors=True)  # this download's own folder


def short_download(got: float | None, expected: float | None) -> bool:
    """The file is clearly shorter than the site says (missing HLS fragments, issue #16).
    Short videos and a few seconds of difference (intros, rounding) don't count."""
    try:
        exp = float(expected or 0)
    except (TypeError, ValueError):
        return False
    return exp >= 120 and float(got or 0) < 0.9 * exp


def wrong_video(got: float | None, expected: float | None) -> bool:
    """Issue #37: the file is only a small part of what the site says (a 30 s ad instead of a
    3 hour VOD). Clips made from it would be clips of something else, so the import stops."""
    try:
        exp = float(expected or 0)
    except (TypeError, ValueError):
        return False
    return exp >= 600 and float(got or 0) < 0.25 * exp


def _not_the_video(got: float | None, expected: float | None) -> SharkyClipsError:
    return SharkyClipsError(
        f"The download is only {fmt_time(got or 0)} long, but the video on the site is "
        f"{fmt_time(float(expected or 0))}. The site probably sent something else (for example an ad), "
        "so SharkyClips made no clips from it.",
        "Try the link again later, or download the video yourself and drop the file into SharkyClips.")


def _set_aside(project: Project, src: Path) -> None:
    """Keep the wrong file out of the way (renamed, not deleted): the next import downloads again
    instead of reusing it ("Already downloaded")."""
    src.replace(project.dir / f"rejected-download{src.suffix.lower()}")


# ----------------------------------------------------------------------- main


_early = threading.local()


def _announce(project: Project, title: str, duration: float | None = None, media: dict | None = None,
              source: dict | None = None, part: dict | None = None) -> None:
    """1.2.98: tell the import job its project as soon as it exists (a dropped file: right after
    it is linked and probed; a link: before the download), so the project page opens at once. A
    first import gets a small preliminary meta.json ("importing"); the full one replaces it."""
    fn = getattr(_early, "fn", None)
    if fn is None:
        return
    _early.fn = None  # once per import
    try:
        if not project.load_meta():
            m = media or {}
            write_json_atomic(project.meta_path, {
                "id": project.id, "title": title, "mode": getattr(_early, "mode", "gaming"),
                "duration": duration or m.get("duration"), "width": m.get("width"), "height": m.get("height"),
                "importing": True, **({"source": source} if source else {}), **({"part": part} if part else {}),
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
        fn(project)
    except Exception as exc:  # noqa: BLE001 - never stops the import
        console.print(f"[dim]early project notice failed: {exc}[/]")


def ingest(source: str, mode: str = "gaming", on_project: Callable[[Project], None] | None = None,
           part: object = None) -> Project:
    """on_project (1.2.98): called once, early, with the project (see _announce). part (1.2.134): only a part of the video
    ({"start", "end"}, see part.py)."""
    if mode not in MODES:
        raise SharkyClipsError(f"Unknown mode '{mode}'.", f"Use one of: {', '.join(MODES)}")
    if not config.config_path().is_file():  # 1.2.125: a new user's language is kept before the first video exists
        config.update()
    _early.fn, _early.mode = on_project, mode
    try:
        want = P.of(part)
        return _ingest(source, mode) if want is None else _ingest(source, mode, want)
    finally:
        _early.fn = None


def _ingest(source: str, mode: str, part: P.Part | None = None) -> Project:
    of_it = () if part is None else (part,)
    project, src_info = _ingest_url(source, *of_it) if is_url(source) else _ingest_file(source, *of_it)
    src_path = project.source_path
    assert src_path is not None
    cut = P.saved(project)

    media = audio.probe(src_path)
    _announce(project, str(src_info.get("title") or project.id), media=media, source=src_info, part=cut)
    if not media["has_audio"]:
        raise SharkyClipsError("This video has no audio track, so it can't be transcribed.")
    expected = src_info.pop("expected_duration", None)
    if wrong_video(media["duration"], expected):
        _set_aside(project, src_path)
        raise _not_the_video(media["duration"], expected)
    if cut:  # the video is here: what another way of downloading left behind (this project's own waiting places)
        for d in [*project.dir.glob(".vodparts-*"), project.dir / WHOLE]:
            shutil.rmtree(d, ignore_errors=True)
    incomplete = short_download(media["duration"], expected)
    if incomplete:
        console.print(f"[yellow]The downloaded video is {media['duration'] or 0:.0f} s long, but the site says "
                      f"{expected:.0f} s: parts of it may be missing. Import the link again to try once more.[/]")

    old = project.load_meta()
    fp = src_info.pop("source_fp", None) or (old.get("source_fp") if cut else None)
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
        **({"part": cut} if cut else {}), **({"source_fp": fp} if fp else {}),
        "files": {"source": src_path.name, "audio": project.audio_path.name},
        "source_size_bytes": src_path.stat().st_size,
        **({"download_incomplete": {"got": media["duration"], "expected": expected}} if incomplete else {}),
        "created_at": old.get("created_at") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "sharkyclips_version": __version__,
    }
    project.save_meta(meta, keep=("story", "story_at", "restored_at"))  # 1.2.125: "What happened?" typed meanwhile
    if src_info.get("type") == "file":
        from .game import lolmatch

        lolmatch.attach(project)  # 1.2.89: the LoL match events of this recording (when there are)
    return project
