"""A clip you just made longer (or cut by hand) goes out only after the strict swear check heard its new part, and always
with the cut you chose. Found on 2026-12-28 with a real recording: "longer", then Share at once: YouTube, Instagram and
Facebook got a file made next to the waiting check, so nobody had listened to the new seconds. After a restart the check
was forgotten, and the video from before the edit could go out."""

from __future__ import annotations

import json

import pytest

from sharkyclips import easy as E
from sharkyclips import publishing as P
from sharkyclips.web import app as A
from sharkyclips.web import easy as EZ
from sharkyclips.web import multipost as M
from sharkyclips.web import publishing as pub
from sharkyclips.web import state

from test_goes_on_after_restart import project, restart  # noqa: F401 - fixture

CLIPS = [{"id": "c01", "rank": 1, "start": 10.0, "end": 30.0, "duration": 20.0, "score": 0.9, "peak": 20.0, "text": "", "reasons": [],
          "publish": {"available": True, "titles": ["T"], "viral_score": 80, "language": "en", "description": "", "hashtags": []}},
         {"id": "m01", "rank": 2, "start": 40.0, "end": 50.0, "duration": 10.0, "score": 0.5, "peak": 45.0, "text": "", "reasons": [],
          "manual": True, "publish": {"available": True, "titles": ["M"], "viral_score": 1, "language": "en", "description": "", "hashtags": []}}]


@pytest.fixture
def clip(restart, monkeypatch):  # noqa: F811
    """c01 has a video and was checked; then you made it 8 s longer. m01 was cut by hand and has nothing yet."""
    from sharkyclips.voices import swearscan

    monkeypatch.delenv("SHARKYCLIPS_LOST_CHECKS")
    monkeypatch.setattr(EZ, "_voices_ok", lambda: False)
    monkeypatch.setattr(E, "extras_settings", lambda *_a: {**REAL(), "swear_strict": "auto"})
    p = project("wait-check", highlights={"created_at": "2026-12-28T10:00:00+00:00", "candidates": CLIPS})
    p.transcript_path.write_text(json.dumps({"segments": [], "language": "tr"}), encoding="utf-8")
    (p.dir / "review.json").unlink(missing_ok=True)
    E.save(p, easy=True, v2=False, created_at="2026-12-28T10:00:00")
    (p.dir / "clips").mkdir(exist_ok=True)
    (p.dir / "clips" / "01_c01.mp4").write_bytes(b"x")
    (p.dir / "clips.json").write_text(json.dumps({"version": 1, "clips": {"c01": {
        "file": "01_c01.mp4", "start": 10.0, "end": 30.0, "options": {}, "rendered_at": "2026-12-28T10:00:00"}}}), encoding="utf-8")
    monkeypatch.setattr(swearscan, "keep_of", lambda _p: {"ranges": [[8.0, 32.0]]})
    EZ._own_pending.pop(p.id, None)
    yield p
    EZ._own_pending.pop(p.id, None)


REAL = E.extras_settings


def waiting():
    return sorted((j.kind, j.params.get("clip_id") or tuple(j.params.get("clip_ids") or ())) for j in A.jobs.jobs() if j.status == "queued")


def end(kind: str, status: str = "done"):
    for j in [j for j in A.jobs.jobs() if j.kind == kind and j.status == "queued"]:
        j.status = status
        A.jobs._remove_from_lane(j)


def youtube_step(p):
    cand = A._cand(p, "c01")
    return pub.next_step(p, cand, {"key": P.key_of(p.id, "c01"), "project_id": p.id, "clip_id": "c01",
                                   "meta": {"source": "clip"}, "prep": {}})


def longer(p):
    EZ.api_edit(p.id, "c01", {"end": 38.0})
    assert waiting() == [("swearscan", ("c01",))]


def test_shared_right_after_the_edit_waits_for_the_check(clip):
    longer(clip)
    assert M._source_info(clip, "c01")["kind"] == "rendering"  # not "export": a file nobody listened to
    assert youtube_step(clip) == ("wait", {"reason": "render"})
    end("swearscan")
    assert youtube_step(clip) == ("wait", {"reason": "render"})
    assert waiting() == [("render", "c01")]


def test_the_check_comes_back_after_a_restart_and_the_old_cut_never_goes_out(clip, restart):  # noqa: F811
    longer(clip)
    EZ._own_pending.clear()
    restart()
    assert waiting() == []
    assert youtube_step(clip) == ("wait", {"reason": "render"})  # (it was "upload": the video from before the edit)
    assert waiting() == [("swearscan", ("c01",))]
    end("swearscan", "error")  # a check that fails holds a clip back once, not for ever
    assert youtube_step(clip) == ("wait", {"reason": "render"})
    assert waiting() == [("render", "c01")]


def test_the_other_platforms_ask_for_the_lost_check_too(clip, restart, monkeypatch):  # noqa: F811
    longer(clip)
    EZ._own_pending.clear()
    restart()

    class Stop(Exception):
        pass

    def wait(*_a):
        raise Stop

    monkeypatch.setattr(M, "_wait", wait)
    with pytest.raises(Stop):  # it waits instead of making a file of its own
        M._file_for(clip, "c01", "reels", {}, None)
    assert waiting() == [("swearscan", ("c01",))]


def test_a_clip_cut_by_hand_keeps_its_check_after_a_restart(clip):
    EZ.api_prepare(clip.id)  # (you open the video again)
    assert waiting() == [("swearscan", ("m01",))]
    end("swearscan")
    EZ.api_prepare(clip.id)
    assert ("render", "m01") in waiting()


def test_a_checked_clip_goes_out_at_once(clip):
    assert youtube_step(clip)[0] == "upload" and waiting() == []
    assert state.load_clips(clip)["c01"]["end"] == 30.0


def test_platforms_that_ask_at_the_same_moment_start_one_check(clip, restart):  # noqa: F811
    from concurrent.futures import ThreadPoolExecutor

    longer(clip)
    for _ in range(5):
        EZ._own_pending.clear()
        restart()
        for j in list(A.jobs.jobs()):  # (the queue file is shared by the rounds)
            A.jobs._jobs.pop(j.id)
        with ThreadPoolExecutor(8) as ex:
            assert all(ex.map(lambda _i: EZ.hold_for_check(clip, "c01"), range(8)))
        assert waiting() == [("swearscan", ("c01",))]
