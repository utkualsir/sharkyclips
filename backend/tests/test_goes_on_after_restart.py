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
    A.jobs.bump()
    A.jobs._save()  # the broken file is written over: the next start doesn't know it was broken
    restart()
    A._sweep_uploads()
    assert f.is_file()


def test_only_our_own_waiting_folder_counts(tmp_path):
    from sharkyclips.ingest import is_upload

    assert is_upload(config.workspace_dir() / "_uploads" / "in-a" / "v.mp4")
    assert not is_upload(tmp_path / "_uploads" / "in-a" / "v.mp4")


# ------------------------------------------------------------------ the checks before a clip's video


def test_the_voice_pass_and_the_swear_check_come_back_after_a_restart(restart, monkeypatch):
    """Closed during the AI analysis: the voice pass and the strict swear check (started by the clip search's end) were
    lost, and the clips' videos were made without them."""
    from sharkyclips import easy as E

    monkeypatch.delenv("SHARKYCLIPS_LOST_CHECKS")  # (conftest: off, the test projects never had these checks)
    monkeypatch.setattr(EZ, "_voices_ok", lambda: True)
    monkeypatch.setattr(E, "extras_settings", lambda *_a: {"swear_strict": "auto"})
    p = project("chk-a", highlights={**HL, "candidates": [CLIP, {**CLIP, "id": "c02", "rank": 2, "start": 100.0, "end": 130.0}]})
    p.transcript_path.write_text(json.dumps({"segments": [], "language": "tr"}), encoding="utf-8")
    E.save(p, easy=True, v2=False, created_at="2026-12-24T10:00:00")

    def step():
        return sorted((j.kind, tuple(j.params.get("clip_ids") or ())) for j in A.jobs.jobs() if j.status == "queued")

    def finish(status):
        for j in A.jobs.jobs():
            if j.status == "queued":
                j.status = status
                A.jobs._remove_from_lane(j)

    EZ.api_prepare(p.id)
    assert step() == [("voices", ("c01", "c02"))]
    voices = next(j for j in A.jobs.jobs() if j.kind == "voices")
    finish("error")
    EZ.on_job_finished(voices)  # it failed: the swear check runs all the same
    assert step() == [("swearscan", ("c01", "c02"))]
    check = next(j for j in A.jobs.jobs() if j.kind == "swearscan")
    finish("error")
    EZ.on_job_finished(check)  # that one failed too: once is enough, the videos are made
    assert [k for k, _ in step()] == ["render", "render"]


def test_clips_with_a_video_are_not_checked_again(restart, monkeypatch):
    from sharkyclips import easy as E

    monkeypatch.delenv("SHARKYCLIPS_LOST_CHECKS")  # (conftest: off, the test projects never had these checks)
    monkeypatch.setattr(EZ, "_voices_ok", lambda: True)
    monkeypatch.setattr(E, "extras_settings", lambda *_a: {"swear_strict": "auto"})
    p = project("chk-b", highlights=HL)
    E.save(p, easy=True, v2=False, created_at="2026-12-24T10:00:00")
    (p.dir / "clips").mkdir()
    (p.dir / "clips" / "01_c01.mp4").write_bytes(b"x")
    (p.dir / "clips.json").write_text(json.dumps({"version": 1, "clips": {"c01": {
        "file": "01_c01.mp4", "start": 10.0, "end": 40.0, "options": {}, "rendered_at": "2026-12-24T10:00:00"}}}), encoding="utf-8")
    EZ.api_prepare(p.id)
    assert kinds(A.jobs) == []


# ------------------------------------------------------------------ more ways a restored video could have gone out


def ticks(monkeypatch):
    """What the publish loop would start for the platforms right now."""
    from sharkyclips import platforms as PF, services, trash, youtube
    from sharkyclips.web import multipost as M
    from sharkyclips.web.jobs import automatic

    for mod, name in ((PF, "keep_fresh"), (youtube, "keep_fresh"), (services, "keep_fresh_soon")):
        monkeypatch.setattr(mod, name, lambda *_a, **_k: [])
    monkeypatch.setattr(trash, "purge_soon", lambda *_a: 0)
    monkeypatch.setattr(PF, "meta_on", lambda *_a: True)
    with automatic():
        return [a for a in M.tick() if a.split(":")[0] in ("retry", "resume", "due", "late")]


@pytest.mark.parametrize("mode", ["api", "service"])
def test_a_failed_post_is_not_tried_again_after_a_restore(restart, monkeypatch, mode):
    from sharkyclips import platforms as PF, trash

    p = project(f"try-{mode}", highlights=HL)
    PF.record(p, "c01", "tiktok", status="failed", mode=mode, attempts=1, next_try_at=time.time() - 5)
    PF.record(p, "c01", "reels", status="uploading", mode="api")
    trash.restore(trash.delete_project(p.id)["id"])
    assert ticks(monkeypatch) == []
    r = PF.records(p)["c01"]
    assert r["tiktok"]["status"] == "failed" and r["reels"]["status"] == "cancelled"  # Share / Retry still work by hand


def test_a_post_that_may_be_out_asks_you_to_look(restart, monkeypatch):
    from sharkyclips import platforms as PF, trash

    p = project("try-sent", highlights=HL)
    PF.record(p, "c01", "tiktok", status="uploading", mode="service", service={"name": "zernio", "sent": time.time() - 5})
    trash.restore(trash.delete_project(p.id)["id"])
    r = PF.records(p)["c01"]["tiktok"]
    assert r["status"] == "failed" and r["error"]["code"] == "check_first" and r["service"]["sent"]
    assert ticks(monkeypatch) == []


def test_an_upload_put_off_until_tomorrow_is_gone_after_a_restore(restart):
    from sharkyclips import trash, youtube

    p = project("defer-a", highlights=HL)
    youtube.defer_upload(p.id, "c01", {})
    youtube.defer_upload("another-video", "c01", {})
    trash.restore(trash.delete_project(p.id)["id"])
    assert [d["project_id"] for d in youtube.deferred_list()] == ["another-video"]
    youtube.cancel_deferred("another-video", "c01")


def test_a_restored_clip_is_not_posted_and_its_video_goes_on(restart, monkeypatch):
    from sharkyclips import platforms as PF, trash

    two = {**HL, "candidates": [CLIP, {**CLIP, "id": "c02", "rank": 2, "start": 100.0, "end": 130.0}]}
    p = project("one-clip", highlights=two)
    PF.record(p, "c01", "tiktok", status="failed", mode="api", attempts=1, next_try_at=time.time() - 5)
    A.submit_render_clip(p.id, "c01", {}, "", {"easy": True})
    trash.restore(trash.delete_clips(p.id, ["c01"])["id"])
    assert ticks(monkeypatch) == []
    assert kinds(A.jobs) == [("render", p.id)]


def test_keeping_the_planned_posts_keeps_only_those(restart, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from sharkyclips import fullvideo, platforms as PF, trash
    from sharkyclips.web import multipost as M

    p = project("keep-a", highlights=HL)
    (p.dir / "clips").mkdir()
    f = p.dir / "clips" / "x.mp4"
    f.write_bytes(b"x")
    monkeypatch.setattr(M, "_file_for", lambda *_a, **_k: f)
    fullvideo.patch(p, status="review", share=True, share_at=0)
    at = (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()
    PF.record(p, "c01", "reels", status="scheduled", mode="api", publish_at=at, file=str(f))
    A.submit_transcribe(p.id)
    rec = trash.delete_project(p.id, pending="keep")
    trash.restore(rec["id"])
    assert not fullvideo.load(p)["share"] and p.load_meta()["restored_at"]
    r = PF.records(p)["c01"]
    assert r["reels"]["status"] == "scheduled" and r["reels"]["publish_at"] == at
    assert kinds(A.jobs) == [("transcribe", p.id)]


def test_a_delete_that_fails_changes_nothing(restart, monkeypatch):
    """A file was in use: nothing is deleted, so the share on its way and the running work are still there."""
    from sharkyclips import easy as E, publishing as P, trash
    from sharkyclips.errors import SharkyClipsError

    p = project("in-use", highlights=HL)
    key = P.key_of(p.id, "c01")
    P.put({**P.unschedule(EZ._plan_meta(p, CLIP, E.clip_prefs(E.load(p), "c01"))), "now": True})
    A.submit_transcribe(p.id)

    def busy(*_a, **_k):
        raise SharkyClipsError("in use")

    monkeypatch.setattr(trash, "_move_dir", busy)
    with pytest.raises(SharkyClipsError):
        trash.delete_project(p.id)
    assert P.get(key)["now"] is True and kinds(A.jobs) == [("transcribe", p.id)] and "restored_at" not in p.load_meta()
    P.remove(key)


def test_try_again_keeps_a_restored_video_from_posting_by_itself(restart, monkeypatch):
    from sharkyclips import ingest, trash

    p = project("again-a")
    p.save_meta({**p.load_meta(), "importing": True, "source": {"type": "file", "value": "x.mp4", "file_times": {"mtime": 5}}})
    (p.dir / "source.mp4").write_bytes(b"x")
    trash.restore(trash.delete_project(p.id)["id"])
    monkeypatch.setattr(ingest.audio, "probe", lambda _f: {"duration": 60.0, "width": 1, "height": 1, "fps": 30, "video_codec": "h",
                                                           "audio_codec": "a", "has_audio": True})
    monkeypatch.setattr(ingest.audio, "extract_audio", lambda _s, dst, *_a, **_k: Path(dst).write_bytes(b"x"))
    ingest.ingest(str(p.dir / "source.mp4"))
    meta = p.load_meta()
    assert meta["restored_at"] and not meta.get("importing") and meta["source"]["file_times"] == {"mtime": 5}


def test_a_platform_that_failed_before_the_app_closed_says_why(restart, monkeypatch):
    from sharkyclips.web import share

    p = project("cut-k")
    monkeypatch.setattr(share.M, "clip_states", lambda *_a, **_k: {"youtube": {"status": "failed"}})
    r = share._cut_off(p, {"clip_id": "c01", "state": "starting", "platforms": ["youtube"], "left": {},
                           "results": {"youtube": {"status": "failed", "error": {"message": "No room", "hint": None}}}})
    assert r["state"] == "failed" and r["left"]["youtube"]["message"] == "No room"


@pytest.mark.parametrize("plat,extra,after", [
    ("reels", {"container_id": "C1", "bytes_sent": True, "publish_sent": False}, "cancelled"),  # Instagram has the file, not posted yet
    ("reels", {"container_id": "C1", "publish_sent": True}, "failed"),  # may be out: you look
    ("facebook", {"video_id": "V1", "publish_sent": False}, "cancelled"),
    ("facebook", {"video_id": "V1", "publish_sent": True}, "failed"),  # may be out: you look
    ("tiktok", {"publish_id": "T1"}, "failed")])  # (TikTok saying "failed" later would have posted it again)
def test_a_half_way_post_is_not_finished_after_a_restore(restart, monkeypatch, plat, extra, after):
    from sharkyclips import platforms as PF, trash

    p = project(f"half-{plat}-{after}", highlights=HL)
    PF.record(p, "c01", plat, status="processing", mode="api", checked_at=time.time(), **extra)
    trash.restore(trash.delete_project(p.id)["id"])
    r = PF.records(p)["c01"][plat]
    assert r["status"] == after and (after != "cancelled" or not (r.get("container_id") or r.get("video_id")))
    assert after != "failed" or r["error"]["code"] == "check_first"
    assert ticks(monkeypatch) == [] and kinds(A.jobs) == []


def test_a_restore_never_frees_another_videos_cancelled_upload(restart):
    """Job numbers start again after a restart: another video's cancelled upload had the number of a stopped job."""
    from sharkyclips import trash

    p, other = project("nr-a", highlights=HL), project("nr-b", highlights=HL)
    A.submit_facecam(p.id)
    rec = trash.delete_project(p.id)
    up = A.jobs.submit("upload", "net", other.id, {"clip_id": "c01"}, lambda _j: None, key="up:nr-b:c01")
    A.jobs.cancel(up.id)
    for t in A.jobs._tombs.values():
        t["job"] = "j1"
    saved = trash.load(rec["id"])
    saved["stopped_jobs"] = [{**s, "id": "j1"} for s in saved["stopped_jobs"]]
    trash._save(saved)
    trash.restore(rec["id"])
    assert A.jobs.is_cancelled("upload", other.id, "up:nr-b:c01") and kinds(A.jobs) == [("facecam", p.id)]


def test_a_planned_post_that_comes_back_can_go_out_at_its_time(restart):
    from datetime import datetime, timedelta, timezone

    from sharkyclips import easy as E, publishing as P, trash

    p = project("plan-a", highlights=HL)
    key = P.key_of(p.id, "c01")
    P.put({**P.unschedule(EZ._plan_meta(p, CLIP, E.clip_prefs(E.load(p), "c01"))),
           "publish_at": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat()})
    A.jobs.submit("export", "share", p.id, {"clip_id": "c01", "plan_key": key}, lambda _j: None, key="export:plan-a:c01")
    trash.restore(trash.delete_project(p.id)["id"])
    assert P.get(key)["publish_at"] and not A.jobs.blocks_clip(p.id, "c01", key)
    P.remove(key)


def test_keeping_posts_that_fails_leaves_the_work_running(restart, monkeypatch):
    from datetime import datetime, timedelta, timezone

    from sharkyclips import platforms as PF, trash
    from sharkyclips.errors import SharkyClipsError
    from sharkyclips.web import multipost as M

    p = project("keep-b", highlights=HL)
    A.submit_transcribe(p.id)
    PF.record(p, "c01", "reels", status="scheduled", mode="api", publish_at=(datetime.now(timezone.utc) + timedelta(days=3)).isoformat())

    def busy(*_a, **_k):
        raise SharkyClipsError("no room")

    monkeypatch.setattr(M, "_file_for", busy)
    with pytest.raises(SharkyClipsError):
        trash.delete_project(p.id, pending="keep")
    assert kinds(A.jobs) == [("transcribe", p.id)]


def test_a_restore_that_is_refused_leaves_the_other_project_alone(restart):
    from sharkyclips import trash, youtube
    from sharkyclips.errors import SharkyClipsError

    rec = trash.delete_project(project("clash-a", highlights=HL).id)
    project("clash-a", highlights=HL)
    youtube.defer_upload("clash-a", "c01", {})
    with pytest.raises(SharkyClipsError):
        trash.restore(rec["id"])
    assert youtube.cancel_deferred("clash-a", "c01") is True


def test_a_voice_pass_you_cancelled_stays_cancelled(restart, monkeypatch):
    from sharkyclips import easy as E
    from sharkyclips.web import longedit_api, voices_api

    monkeypatch.delenv("SHARKYCLIPS_LOST_CHECKS")  # (conftest: off, the test projects never had these checks)
    monkeypatch.setattr(EZ, "_voices_ok", lambda: True)
    monkeypatch.setattr(E, "extras_settings", lambda *_a: {"swear_strict": "normal"})
    p = project("chk-c", highlights=HL)
    E.save(p, easy=True, v2=False, created_at="2026-12-24T10:00:00")
    A.jobs.cancel(voices_api.submit_voices(p.id, clip_ids=["c09"], first=True).id)
    longedit_api.submit_check(p.id, [[1, 2]])
    A.jobs.cancel(next(j.id for j in A.jobs.jobs() if j.kind == "swearscan"))
    assert A.jobs.cancelled_kind(p.id, "voices") and not A.jobs.cancelled_kind(p.id, "swearscan")
    restart()
    EZ.api_prepare(p.id)
    assert [k for k, _ in kinds(A.jobs)] == ["render"]


def test_two_long_videos_never_stop_each_other(restart):
    from sharkyclips.web import longedit_api as L

    project("two-a", highlights=HL)
    project("two-b", highlights=HL)
    mine = L.submit_check("two-a", [[1, 2]])
    L.submit_check("two-b", [[1, 2]])
    L.submit_long("two-b")
    assert not L._urgent(mine)
    A.submit_render_clip("two-b", "c01", {}, "", {})  # a clip still goes first
    assert L._urgent(mine)
