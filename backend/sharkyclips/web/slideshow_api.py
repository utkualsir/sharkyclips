"""Photo slideshow API (1.2.72, rebuilt in 1.2.117), see slideshow.py.

  GET    /api/slideshow                         {rows: the slideshows (newest first), guide: show the first-time help?}
  POST   /api/slideshow                         a new, empty one {title?}
  POST   /api/slideshow/guide                   {hidden: bool} "don't show again"
  GET    /api/slideshow/{id}                    everything the screens show (timeline, pictures, texts, music, jobs)
  PUT    /api/slideshow/{id}                    {order, sort: "date", length (null = by itself), per_photo, transition, labels,
                                                outro, hook, hook_text, subject, title, texts: {photo: text}, cover, music, step,
                                                pick: a title, own: {title, description, hashtags, tags}}
  PUT    /api/slideshow/{id}/photos?filename=&modified=&batch=&twice=   one photo (raw body, written to disk as it comes)
  POST   /api/slideshow/{id}/photos/{pid}/remove | restore
  POST   /api/slideshow/{id}/undo | redo
  GET    /api/slideshow/{id}/photos/{pid}/thumb | view    the whole photo, small | its 9:16 picture for the live preview
  GET    /api/slideshow/{id}/text/{key}.png     a text of the video (see-through, 1080 x 1920)
  GET    /api/slideshow/{id}/outro.jpg          the logo's frames on one picture
  POST   /api/slideshow/{id}/words              job: look at the photos, write the texts {again: other titles}
  PUT    /api/slideshow/{id}/song?filename=     the user's own song (raw body)
  GET    /api/slideshow/{id}/song.m4a           the song as it sounds in the video
  POST   /api/slideshow/{id}/export             job: make the video
  GET    /api/slideshow/{id}/video.mp4
  POST   /api/slideshow/{id}/save               MP4 + a .txt (title, description, hashtags) into Downloads/SharkyClips/<title>/
  POST   /api/slideshow/{id}/open-folder        that folder in Explorer / Finder (this PC only)
"""

from __future__ import annotations

import shutil
import threading
import time
from pathlib import Path

from fastapi import APIRouter, Body, HTTPException, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from .. import config, easy as E, slideframes as F, slideshow as S, slidewords as W
from ..errors import SharkyClipsError
from ..project import Project, get_project

router = APIRouter()

SONG_EXTS = {".mp3", ".wav", ".m4a"}
SONG_MAX_BYTES = 300 * 1024 * 1024
KINDS = ("slideshow_texts", "slideshow_export")
WAIT_FOR_WORDS_S = 5.0  # the text at the start comes from the photos: the video waits this long for it, then takes a plain one


def _app():
    from . import app as appmod  # lazy: app.py imports this module

    return appmod


def _project(pid: str) -> Project:
    if not S.file_url_safe(pid):
        raise HTTPException(404, "No such slideshow")
    try:
        project = get_project(pid)
    except SharkyClipsError:
        raise HTTPException(404, "No such slideshow") from None
    if project.id != pid or not S.is_slideshow(project):
        raise HTTPException(404, "No such slideshow")
    return project


def _jobs(project: Project) -> dict:
    A = _app()
    out = {}
    for j in sorted(A.jobs.list(), key=lambda j: j.get("created") or 0):
        if j.get("project_id") == project.id and j.get("kind") in KINDS:
            out[j["kind"]] = j  # the newest one of each kind
    return out


def _clip(project: Project) -> dict | None:
    from . import state

    clip = state.load_clips(project).get(S.CID)
    return clip if clip and (project.dir / "clips" / clip["file"]).is_file() else None


def _share_status(project: Project) -> dict | None:
    try:
        from . import multipost as M, share

        return share._status(M.clip_states(project, S.CID))
    except Exception:  # noqa: BLE001 - extra information only
        return None


_names_lock = threading.Lock()
_names: dict[tuple[str, str], tuple[dict, str]] = {}  # (project, key) -> (overlay, language): what text/<key>.png draws


def _texts(project: Project, data: dict, tl: dict, lang: str) -> list[dict]:
    out = F.overlays(data, tl, lang)
    with _names_lock:
        if len(_names) > 4000:
            _names.clear()
        for o in out:
            _names[(project.id, o["key"])] = (o, lang)
    return [{k: o[k] for k in ("key", "kind", "text", "start", "end")} for o in out]


def view(project: Project) -> dict:
    data = S.complete(project)
    meta = project.load_meta()
    lang = S.language_of(project, data)
    live = S.active(data)
    n = len(live)
    labels = S.label_texts(n, lang)
    tl = S.timeline_of(data)
    h = S.history(project)
    photos = [{"id": p["id"], "name": p.get("name"), "width": p.get("width"), "height": p.get("height"),
               "taken_at": p.get("taken_at"), "text": p.get("text") or "", "label": labels[i],
               "low": bool((p.get("look") or {}).get("low")),
               "zoom": (p.get("look") or {}).get("zoom") or {"z": 1.0, "fx": 0.5, "fy": 0.5}} for i, p in enumerate(live)]
    clip = _clip(project)
    song = data.get("song")
    words = W.final(project, data)
    jobs = _jobs(project)
    return {
        "id": project.id, "title": meta.get("title") or project.id, "created_at": meta.get("created_at"), "language": lang,
        "settings": {k: data.get(k) for k in ("transition", "labels", "outro", "hook", "order_mode", "subject", "music", "step")},
        "hook_text": S.hook_of(data), "photos": photos, "timeline": tl, "overlays": _texts(project, data, tl, lang),
        "length": {"total": S.length_of(data), "auto": S.auto_length(n), "own": data.get("length") is not None,
                   "min": S.min_length(n, bool(data.get("outro"))), "max": S.max_length(), "per_photo": tl["per_photo"]},
        "limits": {"min_photos": S.MIN_PHOTOS, "max_photos": S.MAX_PHOTOS, "text_max": S.TEXT_MAX, "hook_max": S.HOOK_MAX,
                   "max_bytes": S.MAX_PHOTO_BYTES},
        "transitions": list(S.TRANSITIONS), "labels_words": list(S.LABELS.get(lang) or S.LABELS["en"]),
        "undo": len(h["undo"]), "redo": len(h["redo"]), "sprite": F.SPRITE,
        "words": {**words, "cover": S.cover_photo(data), "fresh": W.fresh(project, data)},
        "song": {"name": song["name"], "seconds": song["seconds"], "digest": song["digest"]} if song else None,
        "export": {"stamp": clip.get("rendered_at"), "size_bytes": (project.dir / "clips" / clip["file"]).stat().st_size,
                   "duration": clip.get("duration"), "fresh": clip.get("fingerprint") == F.fingerprint(data, lang, S.W),
                   "folder": meta.get("saved_folder")} if clip else None,
        "share": _share_status(project) if clip else None, "jobs": jobs,
    }


def row(project: Project) -> dict:
    data = S.load(project)
    meta = project.load_meta()
    live = S.active(data)
    clip = _clip(project)
    title = meta.get("title") or project.id
    if not meta.get("named") and live:  # its name is a date and a time: the title of the video says more
        title = W.final(project, data)["title"]
    return {"id": project.id, "title": title, "created_at": meta.get("created_at"), "photos": len(live),
            "first": live[0]["id"] if live else None, "duration": S.timeline_of(data)["total"] if live else 0.0,
            "exported": bool(clip), "share": _share_status(project) if clip else None}


# ===================================================================== list + guide


@router.get("/api/slideshow")
def api_list() -> dict:
    rows = [row(p) for p in S.list_slideshows()]
    rows.sort(key=lambda r: r.get("created_at") or "", reverse=True)
    threading.Thread(target=_warm, name="slideshow-logo", daemon=True).start()
    return {"rows": rows, "guide": not config.get("slideshow_guide_hidden")}


def _warm() -> None:
    """The logo at the end is drawn once per computer: before anybody waits for it."""
    try:
        F.outro_sprite()
        F.outro_frames(S.W, S.H)
    except Exception:  # noqa: BLE001 - it is made later, when it is needed
        pass


@router.post("/api/slideshow/guide")
def api_guide(body: dict | None = Body(default=None)) -> dict:
    config.update(slideshow_guide_hidden=bool((body or {}).get("hidden")))
    return {"guide": not config.get("slideshow_guide_hidden")}


@router.post("/api/slideshow")
def api_create(body: dict | None = Body(default=None)) -> dict:
    return view(S.create(str((body or {}).get("title") or "")))


@router.get("/api/slideshow/{pid}")
def api_view(pid: str) -> dict:
    return view(_project(pid))


# ===================================================================== changes


def _own(data: dict, own: dict) -> None:
    mine = dict(data.get("own") or {})
    for k, limit in (("title", 100), ("description", 4000)):
        if k in own:
            v = own[k]
            text = (" ".join(str(v).split()) if k == "title" else str(v).strip())[:limit] if v is not None else None
            if text is None or (k == "title" and not text):
                mine.pop(k, None)
            else:
                mine[k] = text
    for k in ("hashtags", "tags"):
        if k in own:
            if isinstance(own[k], list):
                mine[k] = [x for x in (" ".join(str(v).lstrip("#").split())[:60] for v in own[k][:30]) if x]
            else:
                mine.pop(k, None)
    data["own"] = mine


@router.put("/api/slideshow/{pid}")
def api_settings(pid: str, body: dict | None = Body(default=None)) -> dict:
    project = _project(pid)
    body = body or {}
    tag = None
    if set(body) == {"texts"} and isinstance(body["texts"], dict) and len(body["texts"]) == 1:
        tag = "text:" + next(iter(body["texts"]))  # the letters of one text are one step for Undo
    elif set(body) == {"hook_text"}:
        tag = "hook"
    with S.edit(project, tag) as data:
        n = len(S.active(data))
        if isinstance(body.get("order"), list):
            S.apply_order(data, [str(x) for x in body["order"]])
        if body.get("sort") == "date":
            S.sort_by_date(data)
        if body.get("transition") in S.TRANSITIONS:
            data["transition"] = body["transition"]
        for k in ("labels", "outro", "hook"):
            if k in body:
                data[k] = bool(body[k])
        if "length" in body:
            data["length"] = None if body["length"] is None else S.clean_length(body["length"], n, bool(data.get("outro")))
        elif "per_photo" in body:
            try:
                total = float(body["per_photo"]) * n + (S.OUTRO_S if data.get("outro") else 0.0)
            except (TypeError, ValueError):
                total = None
            data["length"] = S.clean_length(total, n, bool(data.get("outro")))
        if "hook_text" in body:
            data["hook_text"] = None if body["hook_text"] is None else S.clean_text(body["hook_text"], S.HOOK_MAX)
        if "subject" in body:
            data["subject"] = S.clean_text(body["subject"], 60)
        if body.get("cover") in {p["id"] for p in S.active(data)}:
            data["cover"] = body["cover"]
        if body.get("music") in S.MUSIC and (body["music"] != "song" or data.get("song")):
            data["music"] = body["music"]
        if body.get("step") in ("edit", "share"):
            data["step"] = body["step"]
        if isinstance(body.get("pick"), str):  # a tap on a title: it stays, also when other titles come later
            _own(data, {"title": body["pick"]})
        if isinstance(body.get("own"), dict):
            _own(data, body["own"])
        if isinstance(body.get("texts"), dict):
            for p in data["photos"]:
                if p["id"] in body["texts"]:
                    p["text"] = S.clean_text(body["texts"][p["id"]])
    if isinstance(body.get("title"), str) and body["title"].strip():
        meta = project.load_meta()
        meta.update(title=" ".join(body["title"].split())[:80], named=True)
        project.save_meta(meta)
    if {"pick", "own", "cover", "subject"} & set(body):
        S.sync_texts(project)
    return view(project)


async def _receive(request: Request, part: Path, limit: int, message: str, hint: str, code: str) -> None:
    """The upload goes to disk piece by piece: a big file never fills the memory."""
    size = 0
    with open(part, "wb") as f:
        async for chunk in request.stream():
            size += len(chunk)
            if size > limit:
                raise SharkyClipsError(message, hint, code=code)
            await run_in_threadpool(f.write, chunk)


@router.put("/api/slideshow/{pid}/photos")
async def api_add_photo(pid: str, request: Request, filename: str = Query(...), modified: float | None = Query(None),
                        batch: str | None = Query(None), twice: bool = Query(False)) -> dict:
    project = await run_in_threadpool(_project, pid)
    part = S.new_part(project, filename)
    try:
        await _receive(request, part, S.MAX_PHOTO_BYTES, "This photo is too big.", "Use a photo under 200 MB.", "photo_big")
        photo = await run_in_threadpool(S.add_photo, project, filename, part, modified, batch=(batch or "")[:40] or None, twice=twice)
    finally:
        part.unlink(missing_ok=True)  # this upload's own part file
    return {"photo": photo["id"]}


@router.post("/api/slideshow/{pid}/photos/{photo}/remove")
def api_remove(pid: str, photo: str) -> dict:
    project = _project(pid)
    S.remove_photo(project, photo, True)
    return view(project)


@router.post("/api/slideshow/{pid}/photos/{photo}/restore")
def api_restore(pid: str, photo: str) -> dict:
    project = _project(pid)
    S.remove_photo(project, photo, False)
    return view(project)


@router.post("/api/slideshow/{pid}/undo")
def api_undo(pid: str) -> dict:
    project = _project(pid)
    S.step_back(project)
    return view(project)


@router.post("/api/slideshow/{pid}/redo")
def api_redo(pid: str) -> dict:
    project = _project(pid)
    S.step_back(project, redo=True)
    return view(project)


# ===================================================================== pictures


def _picture(path: Path, media: str = "image/jpeg", seconds: int = 86400):
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type=media, headers={"Cache-Control": f"private, max-age={seconds}"})


@router.get("/api/slideshow/{pid}/photos/{photo}/{what}")
def api_photo(pid: str, photo: str, what: str):
    if not S.file_url_safe(photo) or what not in ("thumb", "view"):
        raise HTTPException(404)
    return _picture(S.photos_dir(_project(pid)) / f"{photo}.{what}.jpg")


@router.get("/api/slideshow/{pid}/text/{key}.png")
def api_text(pid: str, key: str):
    project = _project(pid)
    with _names_lock:
        known = _names.get((project.id, key))
    if known is None:  # the app was started again in between
        data = S.load(project)
        _texts(project, data, S.timeline_of(data), S.language_of(project, data))
        with _names_lock:
            known = _names.get((project.id, key))
    if known is None:
        raise HTTPException(404)
    return _picture(F.overlay_png(project, *known), "image/png")


@router.get("/api/slideshow/{pid}/outro.jpg")
def api_outro(pid: str):
    _project(pid)
    return _picture(F.outro_sprite())


# ===================================================================== the words


@router.post("/api/slideshow/{pid}/words")
def api_words(pid: str, body: dict | None = Body(default=None)) -> dict:
    """Start looking at the photos (nothing to do: no job). {again}: other titles, at once when some are left."""
    project = _project(pid)
    data = S.load(project)
    again = bool((body or {}).get("again"))
    if not S.active(data):
        raise SharkyClipsError("Add at least one photo.", code="no_photos")
    fresh = W.fresh(project, data)
    if again and fresh and W.more_titles(project):
        S.sync_texts(project)
        return {"job": None, "view": view(project)}
    if fresh and not again:
        return {"job": None, "view": view(project)}
    if config.get("llm_enabled") is False:
        return {"job": None, "view": view(project)}
    A = _app()
    from .. import gpugate
    from . import jobs as J

    def run(job):
        project = get_project(pid)

        def prog(stage: str, frac: float | None) -> None:
            if getattr(job, "cancel_requested", False):
                from ..governor import JobCancelled

                raise JobCancelled()
            A.jobs.update(job, stage=stage, progress=frac)

        try:
            out = W.write(project, again=again, on_stage=prog)
            S.sync_texts(project)
            return {"titles": len(out["titles"])}
        except SharkyClipsError as exc:  # no AI, no internet, a tired model: the plain texts are there, nothing is wrong
            return {"titles": 0, "reason": exc.message}
        finally:
            gpugate.done(job)

    with J.explicit():
        job = A.jobs.submit("slideshow_texts", "net", project.id, {"again": again}, run, key=f"slideshow_texts:{project.id}")
    return {"job": job.to_dict(), "view": view(project)}


# ===================================================================== the song


@router.put("/api/slideshow/{pid}/song")
async def api_song(pid: str, request: Request, filename: str = Query(...)) -> dict:
    project = await run_in_threadpool(_project, pid)
    suffix = Path(filename).suffix.lower()
    if suffix not in SONG_EXTS:
        raise SharkyClipsError("This file isn't a song SharkyClips can play.", "Use an MP3, WAV or M4A file.", code="song_bad")
    d = F.song_dir(project)
    d.mkdir(parents=True, exist_ok=True)
    part = d / f"upload_{time.time_ns()}.part{suffix}"
    try:
        await _receive(request, part, SONG_MAX_BYTES, "This song file is too big.", "Use a file under 300 MB.", "song_bad")
        await run_in_threadpool(F.set_song, project, filename, part)
    finally:
        part.unlink(missing_ok=True)  # this upload's own part file
    return await run_in_threadpool(view, project)


@router.get("/api/slideshow/{pid}/song.m4a")
def api_song_file(pid: str):
    project = _project(pid)
    data = S.load(project)
    if not data.get("song"):
        raise HTTPException(404)
    return _picture(F.song_track(project, data), "audio/mp4")


# ===================================================================== the video


def _hook_open(data: dict) -> bool:
    """The text at the start is still to be written (not off, not the user's own, not in a video already)."""
    return bool(data.get("hook")) and data.get("hook_text") is None and (data.get("hook_kept") or {}).get("for") != S.hook_key(data)


@router.post("/api/slideshow/{pid}/export")
def api_export(pid: str) -> dict:
    project = _project(pid)
    A = _app()
    from . import jobs as J

    live = S.active(S.load(project))
    if not live:
        raise SharkyClipsError("Add at least one photo.", code="no_photos")

    def words_running() -> bool:
        return any(j.get("project_id") == pid and j.get("kind") == "slideshow_texts" and j.get("status") in ("queued", "running")
                   and j.get("stage") != "slideshow_model" for j in A.jobs.list())

    def run(job):
        project = get_project(pid)
        from ..governor import JobCancelled

        def prog(stage: str, frac: float) -> None:
            A.jobs.update(job, stage=stage, progress=frac)

        end = time.monotonic() + WAIT_FOR_WORDS_S
        while _hook_open(S.load(project)) and words_running() and time.monotonic() < end:
            if getattr(job, "cancel_requested", False):
                raise JobCancelled()
            A.jobs.update(job, stage="slideshow_looking", progress=None)
            time.sleep(0.3)
        data = S.load(project)
        S.keep_hook(project, W.plain(data, S.language_of(project, data))["hook"])
        res = F.render(project, project.dir / "clips" / S.export_name(project), on_progress=prog)
        S.write_clip(project, res)
        return {k: res[k] for k in ("duration", "encoder", "seconds", "size_bytes")}

    with J.explicit():  # asked for by the user: a cancelled one may start again
        return A.jobs.submit("slideshow_export", "share", pid, {"photos": len(live)}, run,
                             key=f"slideshow_export:{pid}").to_dict()


@router.get("/api/slideshow/{pid}/video.mp4")
def api_video(pid: str):
    project = _project(pid)
    clip = _clip(project)
    if not clip:
        raise HTTPException(404)
    return FileResponse(project.dir / "clips" / clip["file"], media_type="video/mp4", headers={"Cache-Control": "no-store"})


def _folder(project: Project) -> Path:
    return E.downloads_root() / E.safe_name(project.load_meta().get("title") or project.id, 80)


def save_copy(project: Project) -> dict:
    """The MP4 + a .txt with the title, description and hashtags, in Downloads/SharkyClips/<title>/."""
    clip = _clip(project)
    if not clip:
        raise SharkyClipsError("Make the video first.")
    from ..edit import brand
    from ..project import replace_retry

    data = S.load(project)
    t = W.final(project, data)
    folder = _folder(project)
    folder.mkdir(parents=True, exist_ok=True)
    stem = E.safe_name(t["title"], 60)
    mp4 = folder / f"{stem}.mp4"
    tmp = mp4.with_name(mp4.name + ".part")
    shutil.copyfile(project.dir / "clips" / clip["file"], tmp)
    replace_retry(tmp, mp4)
    txt = folder / f"{stem}.txt"
    txt.write_text(E.post_text(t["title"], t["description"], [h.lstrip("#") for h in t["hashtags"]],
                               brand.socials_block(t["language"])), encoding="utf-8")
    meta = project.load_meta()
    meta["saved_folder"] = str(folder)
    project.save_meta(meta)
    return {"folder": str(folder), "files": [mp4.name, txt.name]}


@router.post("/api/slideshow/{pid}/save")
def api_save(pid: str) -> dict:
    return save_copy(_project(pid))


@router.post("/api/slideshow/{pid}/open-folder")
def api_open_folder(pid: str, request: Request) -> dict:
    project = _project(pid)
    folder = _folder(project)
    if not folder.is_dir():
        folder = Path(save_copy(project)["folder"])
    opened = E.open_folder(folder) if _app()._is_local(request) else False
    return {"folder": str(folder), "opened": opened}
