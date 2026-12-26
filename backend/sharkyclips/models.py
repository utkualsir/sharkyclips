"""The speech model's files (Whisper): is every file here and whole, and if not, fetch only what is missing.

Issue #64 (1.2.135): a folder was enough to count as "downloaded". A download that was cut off left a folder with the
small files and without the big one (or with half of it), so every start failed with "Unable to open file 'model.bin'",
and the setup said "present" and fetched nothing. Now:

    find(repo)      the folder with a whole model, else None: works without the internet, reads only a few bytes
    ensure(name)    the same folder; what is missing or broken is downloaded first (resumed, checked by its hash)

The files stay in Hugging Face's own cache layout, so models downloaded earlier (by the setup or by faster-whisper) are
used as they are. A file gets its name only when it is complete, and refs/main is written last.
"""

from __future__ import annotations

import functools
import json
import os
import re
import shutil
import struct
import threading
import time
import zipfile
from pathlib import Path
from typing import Callable

from .errors import SharkyClipsError

BAR = "Speech model"  # the progress bar's name -> jobs.STAGES
WHISPER_FILES = ("config.json", "preprocessor_config.json", "model.bin", "tokenizer.json")
WORD_LISTS = ("vocabulary.json", "vocabulary.txt")  # a model has one of them
# these two hear 128 bands: without the file faster-whisper would take 80 and fail later
NEEDS_PREPROCESSOR = ("Systran/faster-whisper-large-v3", "mobiuslabsgmbh/faster-whisper-large-v3-turbo")
SPARE_BYTES = 20 * 1024 * 1024
WAIT_S = 0.5
OnBytes = Callable[[int, int], None]  # (bytes done, bytes to fetch)

_running: dict[str, tuple[int, int]] = {}  # repo -> how far its download is (for whoever waits for the same one)


# ------------------------------------------------------------------ what went wrong, in plain words


def offline() -> SharkyClipsError:
    return SharkyClipsError("The speech model couldn't be downloaded: there is no answer from the internet.",
                            'Check the connection, then press "Try again". The download goes on where it stopped.',
                            code="model_offline")


def no_space(need: int) -> SharkyClipsError:
    return SharkyClipsError("There isn't enough free space on the drive for the speech model.",
                            f'Free up about {max(0.1, need / 1e9):.1f} GB, then press "Try again".', code="model_disk")


def blocked(file_gone: bool = False) -> SharkyClipsError:
    """file_gone: the file was taken away or is locked (an antivirus program). Else every byte is right and the model
    still can't be opened: then "Report" stays."""
    return SharkyClipsError("The speech model can't be opened.",
                            "An antivirus program may have deleted or blocked its file. Allow SharkyClips there, then "
                            'press "Try again".', code="model_blocked", user_fix=file_gone)


def wrong_file() -> SharkyClipsError:
    """Everything arrived, twice, and it is not the file the list promised (a proxy, a mirror, a filter on the way)."""
    return SharkyClipsError("The speech model's file arrived damaged.",
                            'Press "Try again" later, or use another internet connection.', code="model_wrong")


def _plain(exc: BaseException, need: int) -> SharkyClipsError:
    import requests

    from .vodjoin import is_disk_full

    cause = exc.__cause__ if isinstance(exc, SharkyClipsError) and exc.__cause__ is not None else exc
    if is_disk_full(cause):
        return no_space(need)
    if isinstance(cause, OSError) and not isinstance(cause, requests.RequestException):
        return blocked(file_gone=True)
    return offline()  # no connection, a server error, an answer that makes no sense


def is_file_error(exc: BaseException | str) -> bool:
    """The model's own files are the trouble (not the graphics card, not the memory)."""
    text = str(exc).lower()
    return any(k in text for k in ("unable to open file", "model.bin", "is incomplete: failed to read", "weights.npz",
                                   "weights.safetensors", "tokenizer.json"))


# ------------------------------------------------------------------ is a file whole?


def whole(path: Path) -> bool:
    """Is this file complete? Known formats say themselves how long they are. A format we don't know, or a file that
    can't be read right now, is not called broken: opening the model shows it (then it is checked by its hash)."""
    try:
        st = path.stat()
    except OSError:
        return False
    return st.st_size > 0 and _whole(str(path), st.st_size, st.st_mtime_ns)


@functools.lru_cache(maxsize=256)
def _whole(path: str, size: int, _mtime: int) -> bool:
    kind = path.rsplit(".", 1)[-1]
    try:
        if kind == "bin":
            return _ct2_end(path, size) <= size
        if kind == "safetensors":
            with open(path, "rb") as f:
                head = f.read(8)
                n = struct.unpack("<Q", head)[0] if len(head) == 8 else size
                if 8 + n > size:
                    return False
                ends = [v["data_offsets"][1] for k, v in json.loads(f.read(n)).items() if k != "__metadata__"]
            return 8 + n + max(ends, default=0) <= size
        if kind == "npz":
            with zipfile.ZipFile(path):  # its table of contents is at the end
                return True
        if kind == "json":
            json.loads(Path(path).read_bytes())
    except zipfile.BadZipFile:
        return False
    except OSError:
        return True
    except (ValueError, KeyError, TypeError, IndexError):
        return False
    return True


def _ct2_end(path: str, size: int) -> int:
    """Where the last byte of a CTranslate2 model.bin must be (its format, version 6: every variable says how long it
    is). A cut file ends earlier. 0 = another version: can't be told."""
    with open(path, "rb") as f:
        def num(fmt: str) -> int:
            data = f.read(struct.calcsize(fmt))
            if len(data) < struct.calcsize(fmt):
                raise EOFError
            return struct.unpack("<" + fmt, data)[0]

        def text() -> None:
            f.seek(num("H"), os.SEEK_CUR)

        try:
            version = num("I")
            if version != 6:
                return 0 if version else size + 1  # a file full of zeros (a power cut) is no model
            text()
            num("I")
            for _ in range(num("I")):
                text()
                f.seek(4 * num("B") + 1, os.SEEK_CUR)
                f.seek(num("I"), os.SEEK_CUR)
                if f.tell() > size:
                    return f.tell()
            for _ in range(num("I")):
                text()
                text()
            return f.tell()
        except EOFError:
            return size + 1


# ------------------------------------------------------------------ the cache


def cache_dir() -> Path:
    from huggingface_hub import constants

    return Path(constants.HF_HUB_CACHE)


def repo_of(name: str, mlx: bool = False) -> str:
    if mlx or "/" in name:
        return name
    from faster_whisper.utils import _MODELS

    return _MODELS.get(name, name)


def _folder(repo: str) -> Path:
    return cache_dir() / ("models--" + repo.replace("/", "--"))


def _wanted(name: str, mlx: bool) -> bool:
    """The names come from a server and become paths here: only plain names, never a way into another folder."""
    if mlx:
        return re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*\.(json|npz|safetensors)", name) is not None
    return name in WHISPER_FILES or name in WORD_LISTS


def _commits(base: Path) -> list[str]:
    """The versions that are here: the one refs/main names first, then the newest."""
    try:
        here = sorted((d for d in (base / "snapshots").iterdir() if d.is_dir()),
                      key=lambda d: d.stat().st_mtime, reverse=True)
    except OSError:
        return []
    names = [d.name for d in here]
    try:
        main = (base / "refs" / "main").read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        main = ""
    return ([main] if main in names else []) + [n for n in names if n != main]


def _known_sizes(base: Path, commit: str, mlx: bool) -> dict[str, int]:
    """The files of this version with their sizes, when the list was kept (Hugging Face's own trees/<version>.json)."""
    try:
        files = json.loads((base / "trees" / f"{commit}.json").read_text(encoding="utf-8"))["files"]
        return {n: int(f["size"]) for n, f in files.items() if _wanted(n, mlx)}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def _is_whole_model(base: Path, commit: str, repo: str, mlx: bool) -> bool:
    snap = base / "snapshots" / commit
    for name, size in _known_sizes(base, commit, mlx).items():
        try:
            if (snap / name).stat().st_size != size:
                return False
        except OSError:
            return False
    if mlx:
        weights = [p for p in snap.glob("*") if p.suffix in (".npz", ".safetensors")]
        return bool(weights) and all(whole(p) for p in [snap / "config.json", *weights])
    must = [snap / n for n in WHISPER_FILES if n != "preprocessor_config.json" or repo in NEEDS_PREPROCESSOR]
    words = [snap / n for n in WORD_LISTS if (snap / n).is_file()]
    return bool(words) and all(whole(p) for p in must + words)


def find(repo: str, mlx: bool = False) -> Path | None:
    """The folder with a whole model (no internet needed), or None."""
    base = _folder(repo)
    for commit in _commits(base):
        if _is_whole_model(base, commit, repo, mlx):
            return base / "snapshots" / commit
    return None


def is_cached(name_or_repo: str, mlx: bool = False) -> bool:
    try:
        return find(repo_of(name_or_repo, mlx), mlx) is not None
    except Exception:  # noqa: BLE001 - faster-whisper / huggingface_hub isn't installed
        return False


# ------------------------------------------------------------------ fetching what is missing


class _one_at_a_time:
    """Two downloads of the same model (the setup and a video, or a second process) must not write the same file: the
    second one waits, shows how far the first one is, and then finds the model there."""

    def __init__(self, repo: str, on_bytes: OnBytes | None, cancelled: Callable[[], bool]):
        self.repo, self.on_bytes, self.cancelled = repo, on_bytes, cancelled

    def __enter__(self):
        from . import instance
        from .components import _Cancelled

        folder = cache_dir() / ".locks" / _folder(self.repo).name
        folder.mkdir(parents=True, exist_ok=True)
        self.f = open(folder / "sharkyclips.lock", "a+")  # noqa: SIM115 - the OS frees it after a crash
        try:
            while True:
                try:
                    instance.lock_now(self.f)
                    break
                except OSError as exc:
                    if not instance.taken(exc):
                        break  # this drive has no file locks: waiting would never end
                if self.cancelled():
                    raise _Cancelled()
                if self.on_bytes and (far := _running.get(self.repo)):
                    self.on_bytes(*far)
                time.sleep(WAIT_S)
        except BaseException:
            self.f.close()
            raise
        return self

    def __exit__(self, *exc) -> None:
        _running.pop(self.repo, None)
        self.f.close()


def ensure(name: str, mlx: bool = False, on_bytes: OnBytes | None = None,
           cancelled: Callable[[], bool] = lambda: False, again: bool = False) -> Path:
    """The folder with the whole model; whatever is missing or cut off is downloaded first.
    again: the model is here but can't be opened: every file is compared with its hash, wrong ones are fetched again."""
    from . import governor

    repo = repo_of(name, mlx)
    if not again and (found := find(repo, mlx)) is not None:
        return found
    need = [0]
    try:
        with governor.holding_lock(), _one_at_a_time(repo, on_bytes, cancelled):
            if not again and (found := find(repo, mlx)) is not None:
                return found  # somebody else has just downloaded it
            snap = _fetch(repo, mlx, on_bytes, cancelled, again, need)
    except (OSError, ValueError, KeyError, SharkyClipsError) as exc:
        if str(getattr(exc, "code", "")).startswith("model_"):
            raise
        from .ui import console

        console.print(f"Speech model {repo}: {type(exc).__name__}: {str(exc)[:300]}", style="yellow", markup=False)
        raise _plain(exc, need[0]) from exc
    if not _is_whole_model(_folder(repo), snap.name, repo, mlx):
        raise blocked(file_gone=True)  # it was complete a moment ago
    return snap


def _list_files(repo: str, commit: str | None) -> dict:
    """The model's files with sizes and hashes: of the version that is partly here, else (or when it is gone) the newest."""
    from huggingface_hub import constants

    from . import components

    if constants.HF_HUB_OFFLINE:
        raise offline()
    endpoint = os.environ.get("HF_ENDPOINT") or components.HF_ENDPOINT
    components._check_url(endpoint)
    sess = components._session()
    url = f"{endpoint}/api/models/{repo}"
    r = sess.get(f"{url}/revision/{commit}?blobs=true", timeout=30) if commit else None
    if r is None or r.status_code in (400, 404):
        r = sess.get(f"{url}?blobs=true", timeout=30)
    r.raise_for_status()
    components._check_hops(r)  # the hashes come from here
    return {**_checked(r.json()), "endpoint": endpoint}


def _checked(meta: object) -> dict:
    """The version and the hashes become names of folders and files: they must be what they say they are."""
    files = meta.get("siblings") if isinstance(meta, dict) else None
    if not isinstance(files, list) or not all(isinstance(s, dict) and isinstance(s.get("rfilename"), str) for s in files):
        raise ValueError("The list of the model's files makes no sense.")
    hashes = [(str(meta.get("sha")), 40)]
    for s in files:
        lfs = s.get("lfs") or {}
        if not isinstance(lfs, dict):
            raise ValueError("The list of the model's files makes no sense.")
        hashes.append((str(lfs.get("sha256")), 64) if lfs else (str(s.get("blobId")), 40))
    if any(re.fullmatch(f"[0-9a-f]{{{n}}}", h) is None for h, n in hashes):
        raise ValueError("The list of the model's files has a wrong version or hash.")
    return meta


def _right(path: Path, size: int, sha256: str | None, blob_id: str | None, deep: bool) -> bool:
    from . import components

    try:
        if path.stat().st_size != size:
            return False
    except OSError:
        return False
    if deep or not sha256:  # the small files always, the big one only when it couldn't be opened
        return components._hash_ok(path, sha256, None if sha256 else blob_id)
    return whole(path)


def _fetch(repo: str, mlx: bool, on_bytes: OnBytes | None, cancelled: Callable[[], bool], again: bool,
           need: list[int]) -> Path:
    from . import components
    from .ui import console

    base = _folder(repo)
    here = _commits(base)
    meta = _list_files(repo, here[0] if here else None)
    commit = str(meta["sha"])
    snap = base / "snapshots" / commit
    files = []
    for s in meta.get("siblings", []):
        if not _wanted(s["rfilename"], mlx):
            continue
        lfs = s.get("lfs") or {}
        files.append((s["rfilename"], int(s.get("size") or lfs.get("size") or 0), lfs.get("sha256"), s.get("blobId")))
    if not any(n.endswith((".bin", ".npz", ".safetensors")) for n, *_ in files):
        raise ValueError(f"The model repository {repo} has no model file.")
    todo = [f for f in files if not _right(snap / f[0], f[1], f[2], f[3], again)]
    need[0] = total = sum(f[1] for f in todo)
    base.mkdir(parents=True, exist_ok=True)
    parts = sum(_already_here(_blob(base, f), f[1]) for f in todo)
    if todo and shutil.disk_usage(base).free < total - parts + SPARE_BYTES:
        raise no_space(total - parts)
    done = 0

    def note(n: int) -> None:
        _running[repo] = (n, total)
        if on_bytes:
            on_bytes(n, total)

    for f in todo:
        fname, size, sha256, blob_id = f
        blob = _blob(base, f)
        for last in (False, True):
            try:
                components.download(f"{meta['endpoint']}/{repo}/resolve/{commit}/{fname}", blob, sha256=sha256,
                                    sha1_blob=None if sha256 else blob_id, size=size,
                                    on_bytes=lambda n, _t, before=done: note(before + n), cancelled=cancelled)
                break
            except components.Damaged:  # the first half was wrong (an older, broken download): once from the start
                console.print(f"Speech model {repo}: {fname} is not the expected file (hash {sha256 or blob_id})",
                              style="yellow", markup=False)
                if last:
                    raise wrong_file() from None
        _place(blob, snap / fname)
        done += size
        note(done)
    tree = base / "trees" / f"{commit}.json"  # with it, a cut-off file is found later without the internet
    if not tree.is_file():
        _write(tree, json.dumps({"format_version": 1, "files": {s["rfilename"]: _entry(s) for s in meta["siblings"]}}))
    if todo or not here:
        _write(base / "refs" / "main", commit)  # last: from here on the model counts as downloaded
    return snap


def _entry(s: dict) -> dict:
    lfs = s.get("lfs") or {}
    size = int(s.get("size") or lfs.get("size") or 0)
    return {"size": size, "blob_id": s.get("blobId"), **({"lfs_sha256": lfs["sha256"], "lfs_size": size} if lfs else {})}


def _blob(base: Path, f: tuple) -> Path:
    return base / "blobs" / str(f[2] or f[3])


def _already_here(blob: Path, size: int) -> int:
    """How much of this file needs no more space: all of it (only its name was removed) or the part that came."""
    if blob.is_file() and blob.stat().st_size == size:
        return size
    part = blob.with_name(blob.name + ".part")
    return min(size, part.stat().st_size) if part.is_file() else 0


def _place(blob: Path, target: Path) -> None:
    """The finished file under its real name, in one step: a hard link (no extra space), else a copy that gets the
    name only when it is complete."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".new")
    tmp.unlink(missing_ok=True)
    try:
        os.link(blob, tmp)
    except OSError:
        try:
            shutil.copyfile(blob, tmp)
        except OSError:
            tmp.unlink(missing_ok=True)
            raise
    move_into_place(tmp, target)
    tmp.unlink(missing_ok=True)  # both names were the same file already: nothing was moved


def move_into_place(tmp: Path, target: Path) -> None:
    """os.replace; a virus scanner holds a new file for a moment on Windows."""
    for wait in (0.2, 0.5, 1.0, 2.0, None):
        try:
            os.replace(tmp, target)
            return
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".new")
    tmp.write_text(text, encoding="utf-8")
    move_into_place(tmp, path)


# ------------------------------------------------------------------ for the pipeline: with a progress bar


def ready_path(name: str, mlx: bool = False, again: bool = False) -> str:
    """ensure() with the download on the screen (a job's step in the app, a bar in the terminal). Cancel stops it."""
    from . import gpugate, governor
    from .components import _Cancelled
    from .ui import download_progress, progress_sink

    def cancelled() -> bool:
        return bool(getattr(gpugate.current(), "cancel_requested", False))

    if not again and (found := find(repo_of(name, mlx), mlx)) is not None:
        return str(found)
    try:
        if progress_sink() is None and threading.current_thread() is not threading.main_thread():
            return str(ensure(name, mlx, None, cancelled, again))  # a helper thread: no second bar over the first one
        with download_progress() as prog:
            task = prog.add_task(BAR, total=None)
            return str(ensure(name, mlx, lambda n, t: prog.update(task, completed=n, total=t), cancelled, again))
    except _Cancelled:
        raise governor.JobCancelled() from None


def faster_whisper_model_path(name: str) -> str:
    return ready_path(name)


def mlx_model_path(repo: str) -> str:
    return ready_path(repo, mlx=True)
