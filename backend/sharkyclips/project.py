"""Project folders (workspace/<id>/) and meta.json helpers."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import threading
import time
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import config
from .errors import SharkyClipsError

MODES = ("gaming", "study", "music")
_PARTIAL_SUFFIXES = {".part", ".ytdl", ".tmp", ".temp"}
_FORMAT_PART = re.compile(r"\.f\d+(-\d+)?$")  # yt-dlp's video-only / audio-only parts before the merge


def is_partial_download(path: Path) -> bool:
    """A file yt-dlp is still writing or left behind: `source.mp4.part`, an HLS / DASH fragment
    (`source.mp4.part-Frag100`, issue #16: a 10 s fragment became the whole project), its
    `.ytdl` resume file, or a `source.f137.mp4` stream not merged yet. Never a project's source."""
    for s in (s.lower() for s in path.suffixes):
        if s in _PARTIAL_SUFFIXES or s.startswith(".part") or _FORMAT_PART.match(s):
            return True
    return False


def write_json_atomic(path: Path, data: Any, compact: bool = False) -> None:
    """Write JSON so a crash never leaves a half-written file behind.

    compact=True for files the web UI loads (no indentation, smaller/faster)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        if compact:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        else:
            json.dump(data, f, ensure_ascii=False, indent=2)
    # Windows: the replace fails for a moment while someone reads the file. Retry briefly.
    try:
        replace_retry(tmp, path, seconds=2.0)
    except PermissionError:
        tmp.unlink(missing_ok=True)
        raise


def replace_retry(src: Path, dest: Path, seconds: float = 15.0) -> None:
    """os.replace that waits out a short lock on Windows (WinError 5 / 32): an antivirus or the
    search indexer scanning a file that was just written, or a preview player reading `dest`."""
    import time

    end = time.monotonic() + seconds
    delay = 0.025
    while True:
        try:
            os.replace(src, dest)
            return
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(delay)
            delay = min(0.5, delay * 2)


def read_json(path: Path) -> Any:
    """1.2.83: on Windows, opening a file fails for a moment while write_json_atomic replaces it
    (PermissionError). Wait that out (up to 2 s) instead of failing the request: a meta.json read
    during a rewrite gave the Easy project page a 500 (golden path, phase 11 test)."""
    end = time.monotonic() + 2.0
    while True:
        try:
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.02)


def read_json_shared(path: Path, default: Any = None, seconds: float = 2.0) -> Any:
    """read_json for files other threads rewrite with write_json_atomic: on Windows, opening a
    file fails for a moment while it is being replaced (WinError 5 / 32). Waits that out instead
    of answering "no data" (which made a published post look unposted, and a read-modify-write
    lose everything). Missing or unreadable JSON -> `default`."""
    import time

    end = time.monotonic() + seconds
    while True:
        try:
            return read_json(path)
        except FileNotFoundError:
            return default
        except PermissionError:
            if time.monotonic() >= end:
                return default
            time.sleep(0.02)
        except (OSError, ValueError):
            return default


_TR_MAP = str.maketrans({"ı": "i", "İ": "I", "ş": "s", "Ş": "S", "ğ": "g", "Ğ": "G",
                         "ß": "ss", "ø": "o", "Ø": "O", "æ": "ae", "Æ": "AE"})


def slugify(text: str, max_len: int = 40) -> str:
    text = unicodedata.normalize("NFKD", text.translate(_TR_MAP))
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:max_len].strip("-") or "video"


def make_project_id(title: str, source_key: str) -> str:
    """Readable, filesystem-safe and stable: same source -> same id."""
    digest = hashlib.sha1(source_key.encode("utf-8")).hexdigest()[:8]
    return f"{slugify(title)}-{digest}"


_meta_lock = threading.RLock()


class Meta(dict):
    """meta.json as it was read, with a copy of that state: save_meta() finds out what the caller changed."""

    def __init__(self, data: dict) -> None:
        super().__init__(data)
        self.base = copy.deepcopy(data)


@dataclass
class Project:
    id: str
    dir: Path

    @property
    def meta_path(self) -> Path:
        return self.dir / "meta.json"

    @property
    def audio_path(self) -> Path:
        return self.dir / "audio.wav"

    @property
    def transcript_path(self) -> Path:
        return self.dir / "transcript.json"

    def load_transcript(self) -> dict[str, Any]:
        """transcript.json with Whisper's junk words cleaned (textutil.clean_transcript)."""
        from .textutil import clean_transcript

        return clean_transcript(read_json(self.transcript_path))

    @property
    def cache_dir(self) -> Path:
        return self.dir / "cache"

    @property
    def source_path(self) -> Path | None:
        for p in sorted(self.dir.glob("source.*")):
            if p.is_file() and not is_partial_download(p):
                return p
        return None

    @property
    def posts_only(self) -> bool:
        """1.2.47: the rest of a deleted project kept for its planned posts (trash.keep_posts):
        hidden from the project lists, only the publish loop and the Library use it."""
        try:
            return bool(self.load_meta().get("posts_only"))
        except Exception:  # noqa: BLE001
            return False

    def load_meta(self) -> dict[str, Any]:
        if not self.meta_path.is_file():
            return {}
        return Meta(read_json(self.meta_path))

    def save_meta(self, meta: dict[str, Any], keep: tuple[str, ...] = ()) -> None:
        """1.2.125: one writer at a time, and only what THIS writer changed since its load_meta() is written over
        the file as it is now. Two jobs that end together each wrote the whole file before, so the second one
        undid the first (the sample project lost its "sample" mark, a video its "What happened" note).
        keep: for a writer that starts a new meta.json (the import): these stay as they are in the file now."""
        base = meta.base if isinstance(meta, Meta) else None
        with _meta_lock:
            now = read_json_shared(self.meta_path) if base is not None or keep else None
            if base is None and isinstance(now, dict):
                meta = {**meta, **{k: now[k] for k in keep if k in now}}
                now = None
            if isinstance(now, dict) and now != base:
                for k, v in meta.items():
                    if k not in base or base[k] != v:
                        now[k] = v
                for k in base:
                    if k not in meta:
                        now.pop(k, None)
                merged = now
            else:
                merged = dict(meta)
            write_json_atomic(self.meta_path, merged)
        if base is not None:
            meta.base = copy.deepcopy(merged)  # a second save of the same dict writes only its newer changes
            meta.clear()
            meta.update(merged)


def project_for_id(project_id: str) -> Project:
    return Project(project_id, config.workspace_dir() / project_id)


def list_projects() -> list[Project]:
    root = config.workspace_dir()
    return [Project(p.name, p) for p in sorted(root.iterdir())
            if p.is_dir() and (p / "meta.json").is_file()]


def get_project(project_id: str) -> Project:
    """Find a project by id (a unique prefix is enough)."""
    projects = list_projects()
    exact = [p for p in projects if p.id == project_id]
    matches = exact or [p for p in projects if p.id.startswith(project_id)]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        # Issue #25: this text reaches the app too, so it is said for people (the CLI adds its
        # own "python cli.py list" hint, see cli.py)
        raise SharkyClipsError("This video isn't in your projects any more. It may have been deleted or moved.",
                               "Open your projects to see what is there.", code="project_gone")
    raise SharkyClipsError(f"'{project_id}' matches several projects: "
                           + ", ".join(p.id for p in matches), "Use the full id.")
