"""1.2.127: the app closed in the middle of a video (crash, power cut, update): the next start goes on with it.

Found on a real recording: a hard stop while one video was being transcribed and another one waited for it lost both
jobs. The videos stayed there for ever, and their page said "no clips found" although nobody had looked yet."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

from sharkyclips import config
from sharkyclips.project import Project
from sharkyclips.web import app as A
from sharkyclips.web import easy as EZ
from sharkyclips.web.jobs import JobManager


@pytest.fixture
def restart(tmp_path, monkeypatch):
    """A queue of its own whose jobs never start; restart() = a new app reads what the old one left on disk."""
    def fresh() -> JobManager:
        jm = JobManager(store=tmp_path / "_queue.json")
        jm.paused = True  # nothing runs in this test
        monkeypatch.setattr(jm, "_run", lambda job: time.sleep(0), raising=False)
        monkeypatch.setattr(A, "jobs", jm)
        return jm

    def go() -> JobManager:
        jm = fresh()
        jm.restore(A.rebuild_job)
        return jm

    fresh()
    return go


def project(pid: str, **files) -> Project:
    p = Project(pid, config.workspace_dir() / pid)
    p.dir.mkdir(parents=True, exist_ok=True)
    p.save_meta({"id": pid, "title": pid, "mode": "gaming", "duration": 60.0})
    for name, data in files.items():
        (p.dir / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    return p


def kinds(jm: JobManager) -> list[tuple]:
    return sorted((j.kind, j.project_id) for j in jm.jobs() if j.status in ("queued", "running"))


def test_transcribing_and_searching_go_on(restart):
    project("cut-a"), project("cut-b"), project("cut-c")
    A.submit_transcribe("cut-a", "tr")
    A.submit_transcribe("cut-b", chain=False)
    A.submit_highlights("cut-c", mode="study", force=True)
    jm = restart()
    assert kinds(jm) == [("highlights", "cut-c"), ("transcribe", "cut-a"), ("transcribe", "cut-b")]
    by = {j.project_id: j for j in jm.jobs()}
    assert by["cut-a"].params["language"] == "tr" and by["cut-a"].then is not None
    assert by["cut-b"].then is None  # captions only: no clip search behind it
    assert by["cut-c"].params == {"mode": "study", "force": True}


def test_a_cancelled_video_stays_cancelled(restart):
    project("cut-d")
    job = A.submit_transcribe("cut-d")
    A.jobs.cancel(job.id)
    assert kinds(restart()) == []


def test_a_dropped_video_goes_on_with_its_settings(restart, tmp_path):
    box = config.workspace_dir() / "_uploads" / "in-abc"
    box.mkdir(parents=True, exist_ok=True)
    src = box / "maç.mp4"
    src.write_bytes(b"x" * 100)
    A.submit_import(str(src), "gaming", "auto", "maç.mp4", cleanup=src, persist=True,
                    extra={"easy": True, "bleep": False, "story": "last fight"})
    (first,) = A.jobs.jobs()
    first.project_id = "mac-1"  # its page was open already
    A.jobs.bump(first)
    gone = tmp_path / "deleted.mp4"
    A.submit_import(str(gone), "gaming", "auto", "deleted.mp4", persist=True)
    jm = restart()
    (job,) = [j for j in jm.jobs() if j.kind == "import" and j.status in ("queued", "running")]
    assert job.params["source"] == str(src) and job.params["easy"] is True
    assert job.project_id == "mac-1"
    assert job.params["bleep"] is False and job.params["story"] == "last fight"


def test_waiting_copies_nobody_needs_are_removed(restart):
    up = config.workspace_dir() / "_uploads"
    paths = {}
    for name in ("needed", "left", "new"):
        box = up / f"in-{name}"
        box.mkdir(parents=True, exist_ok=True)
        paths[name] = box / "v.mp4"
        paths[name].write_bytes(b"x")
    own = up / "yours"
    own.mkdir(exist_ok=True)
    (own / "v.mp4").write_bytes(b"x")
    A.submit_import(str(paths["needed"]), "gaming", "auto", "v.mp4", cleanup=paths["needed"], persist=True)
    old = time.time() - 7200
    for d in (up / "in-needed", up / "in-left", own):
        os.utime(d, (old, old))
    A._sweep_uploads()
    assert paths["needed"].is_file() and paths["new"].is_file() and (own / "v.mp4").is_file()
    assert not paths["left"].parent.exists()


def test_no_clips_found_only_after_a_search(restart):
    words = {"language": "tr", "segments": [], "stats": {"words": 0}}
    v = EZ.view(project("cut-e"))
    assert v["state"] == "error" and v["error"]["code"] == "stopped" and v["error"]["kind"] == "transcribe"
    p = project("cut-f")
    Path(p.transcript_path).write_text(json.dumps(words), encoding="utf-8")
    assert EZ.view(p)["error"]["kind"] == "highlights"
    p = project("cut-g", highlights={"mode": "gaming", "candidates": [], "created_at": "2026-12-24T10:00:00"})
    Path(p.transcript_path).write_text(json.dumps(words), encoding="utf-8")
    v = EZ.view(p)
    assert v["state"] == "empty" and v["error"] is None


def test_a_share_cut_off_in_its_undo_seconds_says_so(restart):
    """Share pressed, the app closed within the 10 Undo seconds: nothing was sent, and the window waited for ever."""
    from sharkyclips.web import share

    p = project("cut-h")
    rows = [{"clip_id": "c01", "state": "done", "platforms": ["youtube"], "results": {"youtube": {"status": "uploading"}}, "left": {}, "error": None},
            {"clip_id": "c02", "state": "starting", "platforms": ["youtube", "tiktok"], "results": {"youtube": {}}, "left": {}, "error": None},
            {"clip_id": "c03", "state": "queued", "platforms": ["youtube"], "results": {}, "left": {"reels": {"code": "not_connected"}}, "error": None}]
    share._save_batch(p, {"id": "b1", "state": "waiting", "go_at": time.time() + 5, "rows": rows})
    v = share.batch_view(p)
    assert v["state"] == "stopped"
    done, half, never = v["rows"]
    assert done["state"] == "done" and done["left"] == {}
    assert set(half["left"]) == {"tiktok"} and half["left"]["tiktok"]["code"] == "failed"  # YouTube had started: its own job goes on
    assert never["state"] == "failed" and "closed before" in never["error"]["message"]
    assert never["left"]["reels"]["code"] == "not_connected" and never["left"]["youtube"]["code"] == "failed"


def test_a_share_that_did_start_is_not_called_unshared(restart, monkeypatch):
    """The app closed between the platform's start and the note about it: "Try again" would have posted it twice."""
    from sharkyclips.web import share

    p = project("cut-j")
    row = {"clip_id": "c01", "state": "starting", "platforms": ["youtube", "tiktok"], "results": {}, "left": {}, "error": None}
    share._save_batch(p, {"id": "b1", "state": "running", "go_at": time.time() - 5, "rows": [row]})
    states = {"youtube": {"status": "uploading"}, "tiktok": {"status": "idle"}}
    monkeypatch.setattr(share.M, "clip_states", lambda *_a, **_k: states)
    (r,) = share.batch_view(p)["rows"]
    assert set(r["left"]) == {"tiktok"}
    states["tiktok"] = {"status": "published"}
    (r,) = share.batch_view(p)["rows"]
    assert r["state"] == "done" and r["left"] == {}


def test_undo_of_a_delete_goes_on_with_the_work(restart):
    """Deleted while its captions / clip search / long video waited, then Undo: the cancelled work stayed cancelled."""
    from sharkyclips import trash
    from sharkyclips.web import longedit_api

    project("cut-i")
    A.submit_transcribe("cut-i", "tr")
    longedit_api.submit_long("cut-i")
    A.jobs.submit("upload", "net", "cut-i", {"clip_id": "c01"}, lambda j: None, key="up:cut-i:c01")
    rec = trash.delete_project("cut-i")
    assert kinds(A.jobs) == []
    trash.restore(rec["id"])
    assert kinds(A.jobs) == [("long_video", "cut-i"), ("transcribe", "cut-i")]  # an upload never starts again by itself
    assert next(j for j in A.jobs.jobs() if j.kind == "transcribe" and j.status == "queued").params["language"] == "tr"


# ------------------------------------------------------------------ back from the trash: nothing is posted by itself

CLIP = {"id": "c01", "rank": 1, "start": 10.0, "end": 40.0, "duration": 30.0, "score": 0.9, "text": "hi", "reasons": [], "signals": {}}
HL = {"mode": "gaming", "candidates": [CLIP], "created_at": "2026-12-24T10:00:00"}


def test_a_share_on_its_way_is_not_picked_up_again_after_a_restore(restart, monkeypatch):
    """Shared, then deleted before its video was made, then restored: the finished render used to send it out."""
    from sharkyclips import easy as E, fullvideo, governor, publishing as P, trash, youtube
    from sharkyclips.web import fullvideo_api, longedit_api, publishing as pub, share, state

    p = project("back-a", highlights=HL)
    E.save(p, easy=True, v2=False, auto=True)
    A.submit_render_clip(p.id, "c01", {}, "", {"easy": True})
    item = EZ._plan_meta(p, CLIP, E.clip_prefs(E.load(p), "c01"))
    P.put({**P.unschedule(item), "meta": item["meta"], "now": True})
    fullvideo.patch(p, status="review", share=True, share_at=0)
    share._save_batch(p, {"id": "b", "state": "waiting", "go_at": time.time() + 5, "rows": []})
    trash.restore(trash.delete_project(p.id)["id"])

    assert [k for k, _ in kinds(A.jobs)] == ["render"]  # the work goes on
    for j in A.jobs.jobs():  # ... and gets done
        if j.kind == "render" and j.status == "queued":
            j.status = "done"
            A.jobs._remove_from_lane(j)
    (p.dir / "clips").mkdir(exist_ok=True)
    (p.dir / "clips" / "01_c01.mp4").write_bytes(b"x")
    (p.dir / "clips.json").write_text(json.dumps({"version": 1, "clips": {"c01": {
        "file": "01_c01.mp4", "start": 10.0, "end": 40.0, "options": {}, "rendered_at": "2026-12-24T10:00:00"}}}), encoding="utf-8")
    sent = []
    monkeypatch.setattr(youtube, "connected", lambda: True)
    monkeypatch.setattr(youtube, "uploads_left", lambda *a: 5)
    monkeypatch.setattr(governor, "may_upload", lambda: True)
    monkeypatch.setattr(A, "submit_upload", lambda pid, cid, body, **k: sent.append((pid, cid)))
    monkeypatch.setattr(fullvideo_api, "submit_upload", lambda pid, **k: sent.append((pid, "long")))
    monkeypatch.setattr(longedit_api, "ready_file", lambda *a: p.dir / "clips" / "01_c01.mp4")
    monkeypatch.setattr(pub.Scheduler, "_sync", lambda s, n: [])
    monkeypatch.setattr(EZ, "bleep_stale", lambda *a: False)
    monkeypatch.setattr(state, "bleep_hold", lambda *a: 0)
    from datetime import datetime, timezone

    pub.Scheduler()._tick(datetime.now(timezone.utc).astimezone())
    fullvideo_api.tick()
    from sharkyclips import autopilot

    counts = autopilot.on_clips_ready(p, [CLIP], lambda cid, when: sent.append((p.id, cid)) or {}, "now")
    assert sent == [] and counts["planned"] == 0
    assert share.batch_view(p)["state"] == "undone"


def test_undo_of_a_delete_brings_back_every_kind_of_work(restart):
    from sharkyclips import easy as E, trash
    from sharkyclips.web import longedit_api, voices_api

    p = project("back-b", highlights=HL)
    E.save(p, easy=True, v2=True, created_at="2026-12-24T10:00:00")
    EZ.submit_shape(p.id, ["c01"])
    longedit_api.submit_check(p.id, [[1, 2]])
    voices_api.submit_voices(p.id, clip_ids=["c01"], first=True)
    yours = A.submit_facecam(p.id)
    A.jobs.cancel(yours.id)  # cancelled by you before the delete: it stays so
    trash.restore(trash.delete_project(p.id)["id"])
    assert [k for k, _ in kinds(A.jobs)] == ["long_video", "voices"]  # (shaping follows the voices, as always)
    v = next(j for j in A.jobs.jobs() if j.kind == "voices" and j.status == "queued")
    assert v.params["clip_ids"] == ["c01"] and v.params["first"] is True
    assert not A.jobs.is_cancelled("shape", p.id, f"shape:{p.id}") and A.jobs.is_cancelled("facecam", p.id)


# ------------------------------------------------------------------ Try again


def test_try_again_adds_a_video_that_was_stopped_while_it_was_added(restart, tmp_path):
    from sharkyclips.web.jobs import explicit

    p = project("add-a")
    p.save_meta({**p.load_meta(), "importing": True})
    job = A.submit_import("https://example.com/watch?v=1", "gaming", "tr", "a link", extra={"easy": True, "bleep": False}, persist=True)
    job.project_id = p.id
    A.jobs.cancel(job.id)
    assert EZ.view(p)["error"]["code"] == "stopped"
    with explicit():
        EZ.api_retry(p.id)
    (again,) = [j for j in A.jobs.jobs() if j.status == "queued"]
    assert again.kind == "import" and again.params["source"].startswith("https://") and again.params["bleep"] is False
    assert again.params["language"] == "tr" and again.project_id == p.id


def test_try_again_uses_the_videos_own_file_or_says_it_is_gone(restart, monkeypatch):
    from sharkyclips import ingest
    from sharkyclips.errors import SharkyClipsError

    p = project("add-b")
    p.save_meta({**p.load_meta(), "importing": True, "title": "Maç"})
    with pytest.raises(SharkyClipsError, match="missing"):
        EZ.api_retry(p.id)
    (p.dir / "source.mp4").write_bytes(b"x")
    EZ.api_retry(p.id)
    (again,) = [j for j in A.jobs.jobs() if j.status == "queued"]
    assert again.kind == "import"
    same, info = ingest._ingest_file(again.params["source"])  # the same project, never a second one called "source"
    assert same.id == p.id and info["title"] == "Maç"


def test_a_video_that_ends_the_app_every_time_waits_for_you(restart):
    project("bad-a")
    A.submit_transcribe("bad-a")
    for _ in range(3):
        data = json.loads(A.jobs.store.read_text(encoding="utf-8"))
        data["jobs"][0]["status"] = "running"
        A.jobs.store.write_text(json.dumps(data), encoding="utf-8")
        assert kinds(restart()) == [("transcribe", "bad-a")]
    data = json.loads(A.jobs.store.read_text(encoding="utf-8"))
    data["jobs"][0]["status"] = "running"
    A.jobs.store.write_text(json.dumps(data), encoding="utf-8")
    assert kinds(restart()) == []
    v = EZ.view(Project("bad-a", config.workspace_dir() / "bad-a"))
    assert v["state"] == "error" and "several times" in v["error"]["message"]


def test_an_unreadable_queue_never_costs_a_waiting_video(restart):
    box = config.workspace_dir() / "_uploads" / "in-zz"
    box.mkdir(parents=True, exist_ok=True)
    f = box / "v.mp4"
    f.write_bytes(b"x")
    A.submit_import(str(f), "gaming", "auto", "v.mp4", cleanup=f, persist=True)
    os.utime(box, (time.time() - 7200,) * 2)
    good = A.jobs.store.read_text(encoding="utf-8")
    A.jobs.store.write_text(good[: len(good) // 2], encoding="utf-8")
    restart()
    A._sweep_uploads()
    assert f.is_file()


def test_only_our_own_waiting_folder_counts(tmp_path):
    from sharkyclips.ingest import is_upload

    assert is_upload(config.workspace_dir() / "_uploads" / "in-a" / "v.mp4")
    assert not is_upload(tmp_path / "_uploads" / "in-a" / "v.mp4")
