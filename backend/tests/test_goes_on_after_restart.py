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
