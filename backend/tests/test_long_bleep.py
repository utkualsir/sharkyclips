"""The long video's own "Bleep swears" switch: only its sound changes, no clip does; the file with the old sound never
goes up; without bleeps the swear check holds nothing up; locked once it is on YouTube or on its way there."""

from __future__ import annotations

import re
import subprocess
import threading
import time
from pathlib import Path

import pytest

from sharkyclips import easy as E
from sharkyclips import fullvideo, longedit, longrender, longsound
from sharkyclips.project import read_json, write_json_atomic
from sharkyclips.voices import swearscan
from sharkyclips.web import longedit_api

from test_bleep_switch import _band, _sound
from test_long_video import _moving, _ready, _until, _view, app_project, yt  # noqa: F401 - fixtures

SWEAR = (41.2, 41.8)  # inside a kept part, away from the recording's own 1 kHz blips (every full second)
CLIP_FILES = ("easy.json", "review.json", "highlights.json", "clips.json", "deck.json")


@pytest.fixture
def swearing(app_project):  # noqa: F811
    """The recording of test_long_video.py with one swear in it, and one clip over that swear."""
    p, c, A = app_project
    tr = read_json(p.dir / "transcript.json")
    seg = min(tr["segments"], key=lambda s: abs(s["start"] - SWEAR[0]))
    seg.update(start=SWEAR[0], end=SWEAR[1], text="fuck",
               words=[{"start": SWEAR[0], "end": SWEAR[1], "word": "fuck", "probability": 0.95}])
    write_json_atomic(p.dir / "transcript.json", tr)
    write_json_atomic(p.dir / "highlights.json", {"created_at": "x", "candidates": [
        {"id": "c01", "start": 38.0, "end": 46.0, "peak": 41.5, "rank": 1, "reasons": [], "hype_score": 60}]})
    return p, c, A


def _bleep(c, p, on):
    return c.post(f"/api/projects/{p.id}/long/bleep", json={"on": on})


def _tone(p) -> float:
    """How much of the sound at the swear is the bleep's 1 kHz (in the file that would go up)."""
    f, plan = longedit_api.ready_file(p), longedit.load(p)["plan"]
    a = longedit.to_out(plan, SWEAR[0] + 0.15)
    assert f is not None and a is not None
    return _band(_sound(f, a, a + 0.3), 1000)


def _picture(path: Path) -> str:
    return subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"],
                          capture_output=True, text=True, check=True).stdout


def _clips(p) -> dict:
    return {n: (p.dir / n).read_bytes() if (p.dir / n).is_file() else None for n in CLIP_FILES}


def _make(c, p) -> dict:
    assert c.post(f"/api/projects/{p.id}/long/make", json={}).status_code == 200
    return _ready(c, p)


def test_off_and_on_again_only_the_sound_of_the_long_video(swearing):
    p, c, A = swearing
    v = _make(c, p)
    assert v["bleep"] == {"on": True, "lock": None} and _tone(p) > 0.5
    first, texts, pic = v["file"]["url"], v["texts"], _picture(longedit_api.ready_file(p))
    before, heard, jobs = _clips(p), len(c.heard), {j.id for j in A.jobs.for_project(p.id)}

    v = _bleep(c, p, False).json()
    assert v["bleep"]["on"] is False and v["file"] is None  # the old sound isn't "the video" any more
    assert c.get(f"/api/projects/{p.id}/long/video.mp4").status_code >= 400
    v = _ready(c, p)
    file = longedit.load(p)["file"]
    assert v["file"]["url"] != first and _tone(p) < 0.05  # the swear is heard
    assert file["encoded"] == 0 and file["reused"] > 0  # no picture was made again
    assert _picture(longedit_api.ready_file(p)) == pic and file["bleeps"] == []
    assert len(c.heard) == heard  # no swear check for a video without bleeps
    # the clips: nothing written, nothing started; title, description, cover, chapters as they were
    assert _clips(p) == before and E.bleep_on(E.load(p), "c01") is True
    assert {j.kind for j in A.jobs.for_project(p.id) if j.id not in jobs} == {"long_video"}
    assert v["texts"] == texts and "fuck" not in str(texts).casefold()

    assert _bleep(c, p, True).status_code == 200
    v = _ready(c, p)
    assert v["file"]["url"] == first and v["bleep"]["on"] and _tone(p) > 0.5 and longedit.load(p)["file"]["encoded"] == 0
    assert _clips(p) == before
    assert _bleep(c, p, "yes").status_code >= 400


def test_not_touched_it_follows_the_video_and_its_own_choice_wins(swearing):
    p, c, _A = swearing
    E.save(p, bleep=False)
    assert _view(c, p)["bleep"]["on"] is False  # the add-video screen's choice, as before
    v = _bleep(c, p, True).json()  # before it is made: kept, nothing starts by itself
    assert v["bleep"]["on"] and v["job"] is None and not v.get("plan")
    v = _make(c, p)
    assert _tone(p) > 0.5 and E.load(p)["bleep"] is False and E.bleep_on(E.load(p), "c01") is False
    c.post(f"/api/projects/{p.id}/long/make", json={"fresh": True})  # "Cut it again" keeps it too
    _ready(c, p)
    assert _view(c, p)["bleep"]["on"] and _tone(p) > 0.5
    # options without any bleeps (the full tools): the switch says so, and "on" is another file
    write_json_atomic(p.dir / "review.json", {"options": {"profanity": "off"}})
    E.save(p, bleep=None)
    longedit_api.patch(p, bleep=None)
    with longedit.LOCK:
        off = longedit_api.replan(p)
    assert _view(c, p)["bleep"]["on"] is False
    assert _bleep(c, p, True).json()["bleep"]["on"] and longedit.load(p)["digest"] != off["digest"]
    assert longsound.options(p, True).profanity == "bleep"


def _uploaded(monkeypatch) -> list[bytes]:
    """The bytes of every file that is handed to YouTube."""
    from sharkyclips import youtube

    sent, real = [], youtube.upload

    def up(path, *a, **k):
        sent.append(Path(path).read_bytes())
        return real(path, *a, **k)

    monkeypatch.setattr(youtube, "upload", up)
    return sent


def test_the_share_waits_for_the_new_sound(swearing, yt, monkeypatch):  # noqa: F811
    p, c, _A = swearing
    sent = _uploaded(monkeypatch)
    _make(c, p)
    old = longedit_api.ready_file(p).read_bytes()
    assert c.post(f"/api/projects/{p.id}/long/share", json={"undo_s": 1}).status_code == 200
    v = _bleep(c, p, False).json()  # changed in the 10 seconds of Undo
    assert v["upload"]["share"] and v["file"] is None
    _moving(c, p, lambda x: x["upload"]["status"] == "scheduled")
    assert len(sent) == 1 and sent[0] != old and sent[0] == longedit_api.ready_file(p).read_bytes() and _tone(p) < 0.05


def test_a_waiting_upload_never_takes_a_file_that_was_changed_since(swearing, yt, monkeypatch):  # noqa: F811
    p, c, _A = swearing
    sent = _uploaded(monkeypatch)
    _make(c, p)
    old = longedit_api.ready_file(p).read_bytes()
    go = threading.Event()
    begin = longedit_api.begin_upload
    monkeypatch.setattr(longedit_api, "begin_upload", lambda *x: go.wait(60) and begin(*x))  # (it waits for its turn)
    try:
        c.post(f"/api/projects/{p.id}/long/share", json={})
        _until(lambda: longedit_api.upload_job(p.id) is not None)
        r = _bleep(c, p, False)  # on its way: the switch is locked, with the reason
        assert r.status_code >= 400 and _view(c, p)["bleep"] == {"on": True, "lock": "uploading"}
        with longedit.LOCK:  # (however it was changed: the door of the upload looks again)
            longedit_api.replan(p, {**longedit.load(p), "bleep": False, "checked": False, "status": "rendering"})
        longedit_api.submit_long(p.id)
    finally:
        go.set()
    _moving(c, p, lambda x: x["upload"]["status"] == "scheduled")
    assert len(sent) == 1 and sent[0] != old and _tone(p) < 0.05


def test_locked_once_it_is_on_youtube(swearing, yt):  # noqa: F811
    p, c, _A = swearing
    _make(c, p)
    before = longedit.load(p)
    for full, why in (({"status": "uploading"}, "uploading"), ({"status": "scheduled"}, "out"), ({"status": "published"}, "out"),
                      ({"status": "review", "hand_at": "2026-12-31T10:00:00Z", "hand_file": longedit_api.ready_file(p).name}, "out")):
        fullvideo.save(p, {**(fullvideo.load(p) or {}), **full})
        assert _view(c, p)["bleep"] == {"on": True, "lock": why}, full
        r = _bleep(c, p, False)
        assert r.status_code >= 400 and "YouTube" in r.text or "uploaded" in r.text, full
        assert longedit.load(p) == before
    fullvideo.patch(p, hand_at=None)
    assert _view(c, p)["bleep"]["lock"] is None


def test_without_bleeps_the_swear_check_holds_nothing_up(swearing, monkeypatch):
    p, c, _A = swearing
    listening, fake, stopped = threading.Event(), swearscan.run_scan, []

    def slow(project, ranges=None, merge=False, on_progress=None, **kw):
        listening.set()
        end = time.time() + 30
        while time.time() < end:  # (a check that takes minutes)
            try:
                on_progress("rechecking", 0.1)
            except longrender.Yielded:
                stopped.append(1)
                raise
            time.sleep(0.05)
        return fake(project, ranges=ranges, merge=merge)

    monkeypatch.setattr(swearscan, "run_scan", slow)
    c.post(f"/api/projects/{p.id}/long/make", json={})
    _until(listening.is_set)
    assert _bleep(c, p, False).status_code == 200
    v = _ready(c, p)  # (no clock: a slow Mac needs a minute for the encode alone)
    assert stopped and not v["bleep"]["on"] and c.heard == [] and _tone(p) < 0.05
    # bleeps on again: now the parts nobody listened to are checked first
    monkeypatch.setattr(swearscan, "run_scan", fake)
    _bleep(c, p, True)
    _ready(c, p)
    assert c.heard and _tone(p) > 0.5


def test_a_restart_goes_on_with_the_new_sound(swearing, monkeypatch):
    p, c, A = swearing
    v = _make(c, p)
    first = v["file"]["url"]
    with monkeypatch.context() as mp:  # the app closes right after the switch
        mp.setattr(longedit_api, "submit_long", lambda *a, **k: None)
        v = _bleep(c, p, False).json()
    assert v["file"] is None and v["job"] is None and longedit.load(p)["status"] == "rendering"
    monkeypatch.setattr(A, "list_projects", lambda: [p])
    assert longedit_api.go_on() == [p.id]
    v = _ready(c, p)
    assert v["file"]["url"] != first and not v["bleep"]["on"] and _tone(p) < 0.05


def test_changed_while_the_texts_are_written(swearing, monkeypatch):
    """The job was past the file: "ready" without a file would have kept a share waiting for ever."""
    p, c, _A = swearing
    real, done = longedit_api._texts, []

    def texts(project, job):
        real(project, job)
        if not done:
            done.append(1)
            assert _bleep(c, p, False).status_code == 200

    monkeypatch.setattr(longedit_api, "_texts", texts)
    c.post(f"/api/projects/{p.id}/long/make", json={})
    _until(lambda: done)
    v = _ready(c, p)
    assert done and not v["bleep"]["on"] and v["status"] == "ready" and _tone(p) < 0.05


def test_old_long_videos_keep_their_file(swearing):
    """A project from before the switch: the same digest, so nothing is made again."""
    p, c, _A = swearing
    plan = longedit.finish({"keep": [[0.0, 10.0]], "open": None, "gone": [], "moment": None}, None,
                           longedit_api.longfacts.light(p))
    assert longedit.digest(plan) == longedit.digest({**plan, "bleep": None})
    assert len({longedit.digest({**plan, "bleep": x}) for x in (None, False, True)}) == 3
    assert longrender.out_path(p, "x").name == "long_x.mp4"


def test_the_reason_is_one_sentence_in_every_language():
    folder = Path(__file__).resolve().parents[2] / "frontend" / "src" / "i18n" / "locales"
    files = sorted(folder.glob("*.ts"))
    assert len(files) == 12
    seen = set()
    for f in files:
        text = f.read_text(encoding="utf-8")
        for key in ("long.bleep_out", "long.bleep_uploading"):
            got = re.findall(rf'^  "{re.escape(key)}": "(.+)",$', text, re.M)
            assert len(got) == 1, (f.name, key)
            assert "YouTube" in got[0] and len(re.findall(r"[.。]", got[0])) == 1, (f.name, got[0])
            seen.add(got[0])
    assert len(seen) == 24  # (no language shows another one's text)
