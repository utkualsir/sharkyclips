"""Jobs + API of the long video (1.2.109): longfacts (what is known) -> longedit (what stays) -> longrender (the
file) -> fullvideo (title, description, chapters, cover, the upload to YouTube).

One job ("long_video", gpu lane) that never gets in the way: it is queued when the project's clips are ready, a share
stops it at its next safe point like every analysis (governor.checkpoint), and when any other work waits in the
lane it steps back to the end of the queue. Nothing is lost then: the picture scan, the plan and every encoded part
are kept. A change you make while it runs does the same: it starts again with your change and encodes only what is
new. The swears of the parts no clip covers are checked by the normal "swearscan" job, a few minutes at a time.

What you see is what goes up: the card plays the finished file, and only that file can be uploaded.
"""

from __future__ import annotations

import os
import shutil
import threading
import time
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from .. import easy as E
from .. import fullvideo, longedit, longfacts, longrender, longsound, part
from ..errors import SharkyClipsError
from ..project import Project
from .jobs import ACTIVE, Job, JobCancelled

router = APIRouter()

AUTO_MIN_S = 180.0  # a shorter recording gets no long video by itself
SCAN_BATCH_S = 150.0  # how much of it one swear check listens to
SETTLE_S = 3.0  # several changes in a row are one new video
_lock = longedit.LOCK
patch = longedit.patch


def _app():
    from . import app as appmod  # lazy: app.py imports this module

    return appmod


# ===================================================================== state


def _raw_part(project: Project) -> bool:
    """1.2.134: "Raw" sends the whole recording up, and this project has only a part of it."""
    return longfacts.mode() == "raw" and bool(part.info(project.load_meta()))


def possible(project: Project) -> bool:
    meta = project.load_meta()
    if _raw_part(project):
        return False
    src = project.source_path
    return (meta.get("kind") != "slideshow" and bool(meta.get("width")) and float(meta.get("duration") or 0) >= 30
            and src is not None and Path(src).is_file() and Path(src).suffix.lower() not in (".mp3", ".m4a", ".wav"))


def ready_file(project: Project, d: dict | None = None) -> Path | None:
    """The finished file of the plan as it is now (None = not made yet, or something was changed since)."""
    d = longedit.load(project) if d is None else d
    f = d.get("file") or {}
    if not f or f.get("digest") != d.get("digest"):
        return None
    p = longrender.out_path(project, f["digest"])
    return p if p.is_file() else None


def job_of(project_id: str) -> Job | None:
    """The job that works on the long video now (its swear check and its chapter names count)."""
    jobs = [j for j in _app().jobs.for_project(project_id) if j.status in ACTIVE
            and (j.kind in ("long_video", "long_chapters", "long_titles") or (j.kind == "swearscan" and j.params.get("long")))]
    return min(jobs, key=lambda j: (j.status != "running", j.created), default=None)


# ===================================================================== the job


def submit_long(project_id: str, *, fresh: bool = False, job_id: str | None = None, attempt: int = 1) -> Job:
    """fresh: cut it again from the start (your changes are kept)."""
    A = _app()
    key = f"long_video:{project_id}"

    def again(job: Job) -> None:
        res = job.result or {}
        if res.get("check"):
            submit_check(project_id, res["check"])
        elif not res.get("skipped") and (res.get("later")
                                         or longedit.load(A.get_project(project_id)).get("status") == "rendering"):
            submit_long(project_id)  # (also what you changed in the job's very last moment: it was still "running" then)

    return A.jobs.submit("long_video", "gpu", project_id, {"fresh": fresh}, lambda job: _run(job, project_id), again,
                         key=key, persist=True, job_id=job_id, attempt=attempt)


def submit_check(project_id: str, ranges: list) -> Job:
    """The deep swear check of parts no clip covers, then the long video goes on."""
    A = _app()

    def run(job: Job):
        from ..voices import swearscan

        def note(stage: str, f: float | None) -> None:
            # the clips of a new video never wait for it: stop here, it is asked again after them. And without bleeps
            # nobody needs to know where the swears are.
            if _urgent(job) or not _bleeped(A.get_project(project_id)):
                raise longrender.Yielded
            A.jobs.update(job, stage=f"swears_{stage}", progress=f)

        try:
            if not _bleeped(A.get_project(project_id)):  # switched off while it waited
                raise longrender.Yielded
            data = swearscan.run_scan(A.get_project(project_id), ranges=[(float(a), float(b)) for a, b in ranges],
                                      merge=True, on_progress=note)
        except longrender.Yielded:
            return {"later": True}
        return {"items": len(data["items"]), "seconds": data["seconds"]}

    return A.jobs.submit("swearscan", "gpu", project_id, {"long": True, "clip_ids": []}, run,
                         key=f"swearscan:{project_id}:long")


def on_job_finished(job: Job) -> None:
    """After its swear check (worked or not) the long video goes on."""
    if job.status == "cancelled" and (job.kind == "long_video" or job.kind == "swearscan" and job.params.get("long")):
        try:  # it stays stopped, after a restart too (go_on)
            patch(_app().get_project(job.project_id), status="stopped")
        except SharkyClipsError:
            pass
        return
    if job.kind == "swearscan" and job.params.get("long") and job.status in ("done", "error"):
        try:
            p = _app().get_project(job.project_id)
        except SharkyClipsError:
            return
        if job.status != "done":
            patch(p, checked=True)  # (a check that can't run never blocks the video: the transcript's bleeps stay)
        submit_long(job.project_id)


def submit_chapters(project_id: str) -> Job:
    """"Write the names again": every chapter stays where it is, only names you typed yourself stay too."""
    A = _app()

    def run(job: Job):
        A.jobs.update(job, stage="long_chapters", progress=None)
        chap = fullvideo.rename_chapters(A.get_project(project_id))
        return {"chapters": len(chap)}

    return A.jobs.submit("long_chapters", "gpu", project_id, {}, run, lambda job: upload_when_ready(A.get_project(project_id)),
                         key=f"long_chapters:{project_id}")


def go_on() -> list[str]:
    """After a restart: a long video that was between two of its steps (its swear check is no queued job of its own)
    goes on. One you stopped, or that failed, stays as it is."""
    out = []
    for p in _app().list_projects():
        try:
            if longedit.load(p).get("status") in ("planning", "rendering") and job_of(p.id) is None and not is_out(p):
                submit_long(p.id)
                out.append(p.id)
        except Exception:  # noqa: BLE001 - one broken project never stops the others
            continue
    return out


def _urgent(job: Job) -> bool:
    """Something else waits for this lane: the clips of another video, a title, a re-made clip. Never another long video
    or its swear check (1.2.127: two of them stopped each other again and again, and neither was ever ready)."""
    jobs = _app().jobs
    return any(j.status == "queued" and j.lane == "gpu" and j.kind != "long_video" and not j.params.get("long")
               and j is not job for j in jobs.jobs())


def _facts(project: Project, job: Job, d: dict) -> longfacts.Facts:
    from .. import longvision

    A = _app()
    vision = None
    if longfacts.needs_picture(project):
        A.jobs.update(job, stage="long_looking", progress=0.0)
        vision = longvision.scan(project, lambda f: A.jobs.update(job, progress=f))
    return longfacts.gather(project, vision)


def replan(project: Project, d: dict | None = None) -> dict:
    """Your changes on the automatic cut (no ffmpeg, a moment). Saves and returns the state."""
    with _lock:
        d = longedit.load(project) if d is None else d
        plan = longedit.finish(d["auto"], d.get("user"), longfacts.light(project))
        own = d.get("bleep") if isinstance(d.get("bleep"), bool) else None  # the long video's own switch wins
        if own is False or (own is None and E.load(project).get("bleep") is False):  # 1.2.122: the video's switch
            plan["bleep"] = False
        elif own and not longsound.bleeped(project):
            plan["bleep"] = True
        d = {**d, "plan": plan, "digest": longedit.digest(plan)}
        if d.get("chapters"):
            from .. import longchapters

            d["chapters"] = longchapters.moved(plan, d["chapters"])
        return longedit.save(project, d)


def _bleeped(project: Project, plan: dict | None = None) -> bool:
    plan = longedit.load(project).get("plan") or {} if plan is None else plan
    return longsound.bleeped(project, plan.get("bleep"))


def _unchecked(project: Project, plan: dict) -> list[tuple[float, float]]:
    """Kept parts the deep swear check never heard (Strict only; without bleeps there is nothing to check)."""
    from .. import sample
    from ..easy import extras_settings
    from ..voices import swearscan

    if (extras_settings()["swear_strict"] != "auto" or sample.is_sample(project) or not project.transcript_path.is_file()
            or not _bleeped(project, plan)):
        return []
    fps = plan["fps"][0] / plan["fps"][1]
    kept = [(max(0.0, s["fa"] / fps - 0.3), min(plan["source_duration"], s["fb"] / fps + 0.3)) for s in plan["segments"]]
    seen = [(float(a), float(b)) for a, b in (swearscan.keep_of(project) or {}).get("ranges") or []]
    return [(round(a, 2), round(b, 2)) for a, b in longedit.subtract(kept, seen) if b - a > 0.8]


def _batch(ranges: list[tuple[float, float]]) -> list[list[float]]:
    out: list[list[float]] = []
    left = SCAN_BATCH_S
    for a, b in ranges:
        b = min(b, a + left)
        out.append([a, b])
        left -= b - a
        if left < 5:
            break
    return out


def _run(job: Job, project_id: str) -> dict:
    A = _app()
    project = A.get_project(project_id)
    mode = longfacts.mode()
    if mode == "off" and not job.explicit:
        return {"skipped": "off"}
    try:
        if mode != "raw":
            res = _edit(job, project)
            if res is not None:
                return res
        A.jobs.update(job, stage="long_writing", progress=None)
        _texts(project, job)
    except SharkyClipsError as exc:
        patch(project, status="failed", error={"message": exc.message, "hint": exc.hint})
        raise
    except longrender.Yielded:
        return {"later": True}
    except JobCancelled:
        patch(project, status="stopped")
        raise
    with _lock:
        if mode != "raw" and ready_file(project) is None:  # changed while the texts were written: that file first
            return {"later": True}
        patch(project, status="ready", error=None)
    upload_when_ready(project)
    return {"duration": (longedit.load(project).get("plan") or {}).get("duration")}


def _edit(job: Job, project: Project) -> dict | None:
    """Plan + file. Returns a result when the job ends here for now (it goes on later)."""
    A = _app()
    s = longfacts.settings()
    d = longedit.load(project)
    stamp = [longedit.RULES, s, longfacts.clips_stamp(project)]
    if not d.get("auto") or job.params.get("fresh") or (d.get("stamp") != stamp and not d.get("user") and not is_out(project)):
        patch(project, status="planning", error=None)
        f = _facts(project, job, d)
        auto = longedit.make(f, s)
        if not auto["keep"]:
            raise SharkyClipsError("Nothing to keep was found in this video.", "Pick \"Raw\" in Settings > Long video.")
        with _lock:
            d = replan(project, {**longedit.load(project), "auto": auto, "stamp": stamp, "checked": False, "chapters": []})
        job.params["fresh"] = False
    if ready_file(project, d) is None:
        patch(project, status="rendering")
        if not d.get("checked"):
            todo = _unchecked(project, d["plan"])
            if todo:
                return {"check": _batch(todo)}
            d = patch(project, checked=True)
        A.jobs.update(job, stage="long_render", progress=0.0)
        while time.time() - float(d.get("edited_at") or 0) < SETTLE_S:
            time.sleep(0.3)
            d = longedit.load(project)
        digest = d["digest"]

        def stop() -> bool:
            return _urgent(job) or longedit.load(project).get("digest") != digest

        res = longrender.render(project, d["plan"], digest, should_yield=stop,
                                on_progress=lambda stage, f: A.jobs.update(job, stage=stage, progress=f))
        with _lock:
            old = longedit.load(project).get("file") or {}
            d = patch(project, file=res, made_at=time.time())
        if old.get("digest") not in (None, digest) and not is_out(project):
            try:
                longrender.out_path(project, old["digest"]).unlink(missing_ok=True)  # (a copy made here, never a source)
            except OSError:
                pass  # (it is being played: the next one takes it along)
        if d["digest"] != digest:
            return {"later": True}
    return None


def _texts(project: Project, job: Job) -> None:
    """Title, description, chapters, cover: written once, later only the chapters' times follow your cuts."""
    A = _app()
    d = fullvideo.load(project) or {}
    if d.get("status") in ("uploading", "scheduled", "published"):
        return
    if d.get("draft") and d.get("made_for") == longfacts.mode() and (longfacts.mode() == "raw" or
                                                                     longedit.load(project).get("chapters")):
        fullvideo.refresh_chapters(project)
        return
    fullvideo.prepare(project, on_stage=lambda s: A.jobs.update(job, stage=s))


# ===================================================================== when


def is_out(project: Project) -> bool:
    return (fullvideo.load(project) or {}).get("status") in ("uploading", "scheduled", "published")


def long_enough(project: Project) -> bool:
    """Is the recording long enough to get a long video by itself? (A shorter one: "Make it" on the card.)"""
    return float(project.load_meta().get("duration") or 0) >= AUTO_MIN_S


def after_clips(project: Project) -> Job | None:
    """The project's clips are ready: now the long video (when the import asked for it)."""
    d = fullvideo.load(project) or {}
    if longfacts.mode() == "off" or d.get("status") != "wanted" or not possible(project):
        return None
    if not long_enough(project):
        return None
    return submit_long(project.id)


def upload_when_ready(project: Project) -> bool:
    """"Share" was pressed: up it goes once it is made, its 10 seconds of Undo are over and YouTube is signed in
    (the publish loop asks again: fullvideo_api.tick). Your clips come first: it never takes the day's last uploads."""
    from .. import youtube
    from .fullvideo_api import clips_waiting, submit_upload

    with _share_lock:
        d = fullvideo.load(project) or {}
        if not d.get("share") or d.get("status") != "review" or not youtube.connected():
            return False
        if time.time() < float(d.get("share_at") or 0) or job_of(project.id) is not None and not _finishing(project.id):
            return False
        if longfacts.mode() != "raw" and ready_file(project) is None:
            return False
        if 0 < youtube.uploads_left() <= clips_waiting():
            return False
        try:
            fullvideo.refresh_time(project)
            submit_upload(project.id)
            fullvideo.patch(project, share=False)
            return True
        except SharkyClipsError as exc:
            fullvideo.patch(project, share=False, error={"message": exc.message, "hint": exc.hint, "step": "upload"})
            return False


_share_lock = threading.Lock()  # (taken before longedit.LOCK, never while holding it)


def upload_job(project_id: str) -> Job | None:
    return next((j for j in _app().jobs.for_project(project_id) if j.kind == "full_upload" and j.status in ACTIVE), None)


def submit_titles(project_id: str) -> Job:
    """"Refresh the titles": new ones to choose from; a title you typed yourself stays."""
    A = _app()

    def run(job: Job):
        A.jobs.update(job, stage="long_writing", progress=None)
        d = fullvideo.new_titles(A.get_project(project_id), on_stage=lambda s: A.jobs.update(job, stage=s))
        return {"titles": len((d.get("draft") or {}).get("titles") or [])}

    return A.jobs.submit("long_titles", "gpu", project_id, {}, run, lambda job: upload_when_ready(A.get_project(project_id)),
                         key=f"long_titles:{project_id}")


def hand_at(project: Project, full: dict) -> str | None:
    """1.2.136: "I shared it" (posted by the user on YouTube's own page): that video, not one made after a new cut."""
    made = project.source_path if longfacts.mode() == "raw" else ready_file(project)
    return full.get("hand_at") if made and full.get("hand_file") == made.name else None


def sound_lock(project: Project) -> str | None:
    """Why "Bleep swears" of the long video can't be changed: "uploading" | "out" (on YouTube) | None."""
    full = fullvideo.load(project) or {}
    if full.get("status") in ("scheduled", "published") or hand_at(project, full):
        return "out"
    return "uploading" if full.get("status") == "uploading" or upload_job(project.id) is not None else None


def begin_upload(project: Project, path: Path) -> bool:
    """The upload's first step. False: the long video was changed after "Share" was pressed, so `path` is an old file:
    it never goes up, the new one does as soon as it is made."""
    with _share_lock:
        try:
            same = fullvideo.source_file(project) == path
        except SharkyClipsError:
            same = False
        if same:
            fullvideo.patch(project, status="uploading", error=None)
        else:
            fullvideo.patch(project, status="review", share=True, share_at=0)
        return same


def _finishing(project_id: str) -> bool:
    """Asked from inside the long video's own job (its last step)."""
    from .. import governor

    return governor.current_job() is not None and governor.current_job() is job_of(project_id)


def share(project: Project, undo_s: float = 0.0) -> None:
    """Part of "Share": up it goes when it is ready (scheduled for the next free evening, like before)."""
    if is_out(project):
        return
    undo_s = min(60.0, max(0.0, undo_s))
    fullvideo.patch(project, share=True, share_at=time.time() + undo_s, error=None)
    cur = fullvideo.load(project) or {}
    made = cur.get("status") == "review" and (longfacts.mode() == "raw" or ready_file(project) is not None)
    if not made:
        if job_of(project.id) is None:
            submit_long(project.id)
    elif undo_s:
        t = threading.Timer(undo_s + 0.2, upload_when_ready, (project,))
        t.daemon = True
        t.start()
    else:
        upload_when_ready(project)


def unshare(project: Project) -> None:
    """Undo: not asked any more; an upload that runs is stopped (YouTube drops what is not finished)."""
    with _share_lock:
        d = fullvideo.load(project) or {}
        if d.get("status") in ("scheduled", "published"):
            raise SharkyClipsError("This long video is already on YouTube.", "Take it down in YouTube Studio.",
                user_fix=True)
        jobs = _app().jobs
        for j in jobs.for_project(project.id):
            if j.kind == "full_upload" and j.status in ACTIVE:
                jobs.cancel(j.id)
        jobs.clear_tombstones(project.id, ("full_upload",))
        # (a yes to "share it a second time?" that is taken back is asked for again)
        fullvideo.patch(project, share=False, again_ok=False, status="review" if d.get("status") == "uploading" else d.get("status"))


WANTED_S = 48 * 3600.0


def picked(project: Project, full: dict, planned: bool) -> bool:
    """The tick on the card: on by itself for a video whose import asked for it (an old project is never sent up by a
    surprise), your own tick or untick wins."""
    if isinstance(full.get("picked"), bool):
        return full["picked"]
    if full.get("status") in ("preparing", "review"):
        return True
    if full.get("status") != "wanted":
        return False
    if not planned and not long_enough(project):
        return False  # (after_clips makes none for it either: a tick would keep Share on with nothing to share)
    asked = fullvideo._parse(full.get("requested_at"))
    return planned or (asked is not None and (fullvideo._now() - asked).total_seconds() < WANTED_S)


# ===================================================================== API


def view(project: Project) -> dict:
    d, full = longedit.load(project), fullvideo.load(project) or {}
    plan = d.get("plan") or None
    mode = longfacts.mode()
    job = job_of(project.id)
    out: dict = {"mode": mode, "possible": possible(project), "raw_part": _raw_part(project), "settings": longfacts.settings(),
                 "status": d.get("status"), "error": d.get("error"),
                 "job": None if job is None else {"id": job.id, "stage": job.stage, "status": job.status,
                                                  "progress": job.progress, "kind": job.kind},
                 "source_duration": float(project.load_meta().get("duration") or 0)}
    if plan:
        fps = plan["fps"][0] / plan["fps"][1]
        f = ready_file(project, d)
        out["plan"] = {
            "duration": plan["duration"], "stats": plan["stats"], "cuts": [{k: c[k] for k in ("a", "b", "kind")} for c in plan["cuts"]],
            "kept": [{"a": round(s["fa"] / fps, 3), "b": round(s["fb"] / fps, 3), "out": round(s["out"] / fps, 3)}
                     for s in plan["segments"] if not s.get("open")],
            "open": plan["open"], "cold_open": (d.get("user") or {}).get("cold_open") is not False and bool((d.get("auto") or {}).get("open")),
            "can_open": bool((d.get("auto") or {}).get("open")), "edits": len((d.get("user") or {}).get("edits") or []),
            "deaths": (d.get("auto") or {}).get("deaths", 0), "match_data": bool((d.get("auto") or {}).get("match_data"))}
        out["chapters"] = [{"t": c["t"], "label": c["label"], "mine": bool(c.get("mine"))} for c in d.get("chapters") or []]
        out["file"] = None if f is None else {
            "url": f"/api/projects/{project.id}/long/video.mp4?v={d['digest']}", "size": d["file"].get("size"),
            "width": d["file"].get("width"), "height": d["file"].get("height"), "lufs": d["file"].get("lufs"),
            "duration": d["file"].get("duration")}
    draft = full.get("draft") or None
    up = upload_job(project.id)
    from .. import youtube

    when = (full.get("upload") or draft or {}).get("publish_at")
    if draft and not is_out(project) and ((x := fullvideo._parse(when)) is None or x - fullvideo._now() < fullvideo.MIN_LEAD):
        when = fullvideo._iso(fullvideo.next_free_evening(skip_project=project.id))  # (what Share would really pick)
    out["connected"] = youtube.connected()
    out["hand_at"] = hand_at(project, full)
    if mode == "edited":  # its own "Bleep swears" (never a clip's)
        own = d.get("bleep") if isinstance(d.get("bleep"), bool) else None
        out["bleep"] = {"on": longsound.bleeped(project, own), "lock": sound_lock(project)}
    again = None if is_out(project) or full.get("again_ok") else fullvideo.out_before(project)
    out["picked"] = (out["possible"] and mode != "off" and not is_out(project) and again is None
                     and picked(project, full, bool(plan)))
    status = full.get("status")
    if up is not None and status == "review":
        status = "uploading"  # (asked just now: the upload starts in a moment)
    if status == "wanted" and job is None and not plan and not full.get("share") and not long_enough(project):
        status = None  # nothing comes by itself: the card offers "Make it", not "after the clips"
    out["upload"] = {"status": status, "share": bool(full.get("share")), "error": full.get("error"),
                     "progress": None if up is None else up.progress, "again": again,
                     "waits": up is not None and up.stage == "clips_first", "studio_url": (full.get("upload") or {}).get("studio_url"),
                     "locked": bool((full.get("upload") or {}).get("locked")),
                     "url": (full.get("upload") or {}).get("url"), "publish_at": when}
    if draft:
        thumb = draft.get("thumbnail")
        stamp = int(Path(thumb).stat().st_mtime) if thumb and Path(thumb).is_file() else 0
        out["texts"] = {"title": draft.get("title"), "titles": draft.get("titles") or [], "description": draft.get("description"),
                        "cover": f"/api/projects/{project.id}/full-upload/thumbnail.jpg?v={stamp}" if stamp else None,
                        "cover_text": draft.get("cover_text") or ""}
    return out


@router.get("/api/projects/{project_id}/long")
def api_long(project_id: str) -> dict:
    return view(_app()._project(project_id))


@router.post("/api/projects/{project_id}/long/make")
def api_long_make(project_id: str, body: dict | None = None) -> dict:
    """"Make the long video" / "Cut it again"."""
    from .jobs import explicit

    project = _app()._project(project_id)
    if not possible(project):
        raise SharkyClipsError("This project has no video to make a long video from.")
    if is_out(project):
        raise SharkyClipsError("This long video is already on YouTube.", user_fix=True)
    if (fullvideo.load(project) or {}).get("status") in (None, "skipped", "failed"):
        fullvideo.patch(project, status="wanted", error=None)
    if (body or {}).get("fresh"):
        patch(project, user=None)
    patch(project, error=None)
    with explicit():
        submit_long(project_id, fresh=bool((body or {}).get("fresh")))
    return view(project)


@router.post("/api/projects/{project_id}/long/edit")
def api_long_edit(project_id: str, body: dict) -> dict:
    """{"do": "restore" | "cut", "a", "b"} | {"do": "undo"} | {"do": "reset"} | {"cold_open": bool}."""
    from .jobs import explicit

    project = _app()._project(project_id)
    if is_out(project):
        raise SharkyClipsError("This long video is already on YouTube.", user_fix=True)
    with _lock:
        d = longedit.load(project)
        if not d.get("auto"):
            raise SharkyClipsError("Make the long video first.", user_fix=True)
        user = dict(d.get("user") or {})
        edits = list(user.get("edits") or [])
        do = body.get("do")
        if do in ("restore", "cut"):
            try:
                a, b = float(body["a"]), float(body["b"])
            except (KeyError, TypeError, ValueError):
                raise SharkyClipsError("Pick a part first.", user_fix=True) from None
            if not b - a >= 0.2:
                raise SharkyClipsError("Pick a part first.", user_fix=True)
            edits.append({"do": do, "a": round(a, 3), "b": round(b, 3)})
        elif do == "undo":
            edits = edits[:-1]
        elif do == "reset":
            edits = []
        elif "cold_open" not in body:
            raise SharkyClipsError("Unknown change.")
        if "cold_open" in body:
            user["cold_open"] = bool(body["cold_open"])
        user["edits"] = edits
        new = {**d, "user": user, "edited_at": time.time(), "checked": False, "status": "rendering", "error": None}
        old_digest = d.get("digest")
        plan = longedit.finish(d["auto"], user, longfacts.light(project))
        if not plan["segments"]:
            raise SharkyClipsError("Nothing would be left in the long video.", "Leave at least one part in.")
        d = replan(project, new)
        if d["digest"] == old_digest:
            patch(project, status="ready" if ready_file(project) is not None else d["status"], checked=True)
    if ready_file(project) is not None:
        fullvideo.refresh_chapters(project)
    else:
        with explicit():
            submit_long(project_id)
    return view(project)


@router.post("/api/projects/{project_id}/long/bleep")
def api_long_bleep(project_id: str, body: dict) -> dict:
    """"Bleep swears" of the long video alone ({"on": bool}): the same cut with another sound (the encoded parts are used
    again), no clip changes. The file with the old sound is not "ready" from this moment on, so nothing sends it."""
    from .jobs import explicit

    project = _app()._project(project_id)
    on = body.get("on")
    if not isinstance(on, bool):
        raise SharkyClipsError("Bleep must be on or off.")
    if longfacts.mode() != "edited":
        raise SharkyClipsError("Only the edited long video has its own bleep switch.", user_fix=True)
    with _share_lock, _lock:  # (an upload can't begin between the look and the change)
        lock = sound_lock(project)
        if lock:
            raise SharkyClipsError("This long video is already on YouTube." if lock == "out" else
                                   "This long video is being uploaded, so its sound can't change now.", user_fix=True)
        d = longedit.load(project)
        if not d.get("auto"):  # not made yet: it is made with this sound
            patch(project, bleep=on)
            return view(project)
        d = replan(project, {**d, "bleep": on, "edited_at": time.time(), "checked": False, "error": None})
        ready = ready_file(project, d) is not None
        if ready:
            patch(project, status="ready", checked=True)
        else:
            patch(project, status="rendering")
    if not ready:
        with explicit():
            submit_long(project_id)
    return view(project)


@router.post("/api/projects/{project_id}/long/pick")
def api_long_pick(project_id: str, body: dict) -> dict:
    """The tick on the card: part of the next "Share"?"""
    project = _app()._project(project_id)
    on = bool(body.get("on"))
    fullvideo.patch(project, picked=on)
    if on and (fullvideo.load(project) or {}).get("status") in (None, "skipped"):
        fullvideo.patch(project, status="wanted", requested_at=fullvideo._iso(fullvideo._now()))
    return view(project)


@router.post("/api/projects/{project_id}/long/share")
def api_long_share(project_id: str, body: dict | None = None) -> dict:
    """"Share" with the long video ticked: now, or by itself as soon as it is made ({"undo_s"})."""
    from .. import sample, youtube
    from .jobs import explicit

    project = _app()._project(project_id)
    sample.refuse_publish(project)
    if not possible(project):
        raise SharkyClipsError("This project has no video to make a long video from.")
    if is_out(project):
        raise SharkyClipsError("This long video is already on YouTube.", user_fix=True)
    if not youtube.connected():
        raise SharkyClipsError("Connect YouTube first (Settings > YouTube).", code="not_connected")
    if (body or {}).get("again"):  # "Share it a second time?" - yes
        fullvideo.patch(project, again_ok=True)
    elif not (fullvideo.load(project) or {}).get("again_ok"):
        before = fullvideo.out_before(project)
        if before:
            raise SharkyClipsError("This recording is already on YouTube.", before["url"], user_fix=True)
    if (fullvideo.load(project) or {}).get("status") in (None, "skipped", "failed"):
        d = fullvideo.load(project) or {}
        fullvideo.patch(project, status="review" if d.get("draft") and d.get("made_for") == longfacts.mode() else "wanted")
    with explicit():
        share(project, float((body or {}).get("undo_s") or 0))
    return view(project)


@router.post("/api/projects/{project_id}/long/hand")
def api_long_hand(project_id: str, request: Request) -> dict:
    """1.2.136, no YouTube account connected: the finished long video for YouTube's own upload page. The title goes to the
    clipboard, the page opens and the video is shown in its folder; the user does the rest (web/helped.py)."""
    from .. import sample
    from .helped import help_out
    from .manual import UPLOAD_PAGE

    A = _app()
    project = A._project(project_id)
    sample.refuse_publish(project)
    if not A._is_local(request):
        raise SharkyClipsError("Do this step on the computer running SharkyClips.", user_fix=True)
    if is_out(project):
        raise SharkyClipsError("This long video is already on YouTube.", user_fix=True)
    src = fullvideo.source_file(project)
    draft = (fullvideo.load(project) or {}).get("draft") or {}
    title = str(draft.get("title") or project.load_meta().get("title") or project_id)
    file, cover = src, draft.get("thumbnail") if draft.get("use_thumbnail", True) else None
    folder = E.downloads_root() / E.safe_name(project.load_meta().get("title") or project.id, 60)
    if longfacts.mode() != "raw":  # out of the app's own folder, under its title: a second name for it, no second copy
        dest = folder / f"{E.safe_name(title, 90)}.mp4"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            n = 2
            while dest.exists() and not os.path.samefile(dest, src):
                dest = folder / f"{E.safe_name(title, 80)} ({n}).mp4"
                n += 1
            if not dest.exists():
                os.link(src, dest)
            file = dest
        except OSError:  # another drive or a file system without links: the video where it is
            file = src
    try:
        if cover:
            folder.mkdir(parents=True, exist_ok=True)
            cover = shutil.copyfile(cover, folder / f"{E.safe_name(title, 90)}{Path(cover).suffix}")
    except OSError:
        cover = None
    out = help_out(file, title, UPLOAD_PAGE["youtube"])
    return {**out, "file": str(file), "page": UPLOAD_PAGE["youtube"], "caption": title,
            "parts": {"title": title, "description": draft.get("description") or "", "tags": ", ".join(draft.get("tags") or [])},
            "cover": str(cover) if cover else None}


@router.post("/api/projects/{project_id}/long/hand/done")
def api_long_hand_done(project_id: str) -> dict:
    """"I shared it": unticked, so a later connection never sends it up a second time by itself."""
    project = _app()._project(project_id)
    fullvideo.patch(project, hand_at=fullvideo._iso(fullvideo._now()), hand_file=fullvideo.source_file(project).name, picked=False)
    return view(project)


@router.post("/api/projects/{project_id}/long/chapters")
def api_long_chapters(project_id: str, body: dict) -> dict:
    """{"t": a chapter's time, "label": your name for it} | {"rewrite": true} (the others; yours stay)."""
    from .jobs import explicit

    project = _app()._project(project_id)
    if is_out(project):
        raise SharkyClipsError("This long video is already on YouTube: change it in YouTube Studio.", user_fix=True)
    if not longedit.load(project).get("chapters"):
        raise SharkyClipsError("This long video has no chapters yet.")
    if body.get("rewrite"):
        with explicit():
            submit_chapters(project_id)
        return view(project)
    label = " ".join(str(body.get("label") or "").replace("<", "").replace(">", "").split())[:60]
    if not label:
        raise SharkyClipsError("A chapter needs a name.", user_fix=True)
    with _lock:
        chaps = [dict(c) for c in longedit.load(project).get("chapters") or []]
        hit = next((c for c in chaps if abs(float(c["t"]) - float(body.get("t") or 0)) < 0.05), None)
        if hit is None:
            raise SharkyClipsError("This chapter has moved. Try again.")
        hit.update(label=label, mine=True)
        patch(project, chapters=chaps)
    fullvideo.refresh_chapters(project)
    return view(project)


@router.post("/api/projects/{project_id}/long/titles")
def api_long_titles(project_id: str) -> dict:
    """"Refresh the titles": never for a video that is on YouTube (or on its way), by itself or by hand."""
    from .jobs import explicit

    project = _app()._project(project_id)
    if sound_lock(project) is not None:
        raise SharkyClipsError("This long video is already on YouTube: change it in YouTube Studio.", user_fix=True)
    if not (fullvideo.load(project) or {}).get("draft"):
        raise SharkyClipsError("This long video has no title yet. It gets one when it is ready.", user_fix=True)
    with explicit():
        submit_titles(project_id)
    return view(project)


@router.post("/api/projects/{project_id}/long/unshare")
def api_long_unshare(project_id: str) -> dict:
    project = _app()._project(project_id)
    unshare(project)
    return view(project)


@router.get("/api/projects/{project_id}/long/video.mp4")
def api_long_video(project_id: str, download: bool = False) -> FileResponse:
    project = _app()._project(project_id)
    p = ready_file(project)
    if p is None:
        raise SharkyClipsError("The long video isn't ready yet.", user_fix=True)
    title = str(project.load_meta().get("title") or project_id)[:60]
    return FileResponse(p, media_type="video/mp4", filename=f"{title}.mp4" if download else None)


@router.post("/api/projects/{project_id}/long/cover")
def api_long_cover(project_id: str, body: dict) -> dict:
    """Another cover text, or the frame you are looking at ({"text"?, "t"? (seconds in the long video)})."""
    project = _app()._project(project_id)
    fullvideo.change_cover(project, text=body.get("text"), t=body.get("t"))
    return view(project)


@router.get("/api/settings/long-video")
def api_settings() -> dict:
    return longfacts.shown_settings()


@router.put("/api/settings/long-video")
def api_save_settings(body: dict) -> dict:
    return longfacts.save_settings(body or {})


def install(jobs) -> None:
    if on_job_finished not in jobs.on_finished:
        jobs.on_finished.append(on_job_finished)
