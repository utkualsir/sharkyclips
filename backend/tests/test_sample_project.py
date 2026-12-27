"""1.2.78: the built-in sample project (a result without a video of your own) is quick and never posted."""

from __future__ import annotations

import json

import pytest
from safe_delete import safe_rmtree

from sharkyclips import sample
from sharkyclips.errors import SharkyClipsError


def test_sample_assets_ship_with_the_app():
    assert sample.VIDEO.is_file() and sample.VIDEO.stat().st_size < 4_000_000  # small: it is in the installer
    t = json.loads(sample.TRANSCRIPT.read_text(encoding="utf-8"))
    assert t["language"] == "en" and t["request"] == {"language": "auto", "model": "auto"}
    words = " ".join(s["text"] for s in t["segments"])
    assert "Clutch" in words and "EZ" not in words  # transcribed without slang hints (they made "okay" -> "EZ")
    assert 100 <= t["duration"] <= 110


def test_api_prepares_the_transcript_and_starts_a_quick_import(monkeypatch):
    from fastapi.testclient import TestClient

    from sharkyclips.web import app as A

    seen = {}

    class FakeJob:
        id = "j1"

        def to_dict(self):
            return {"id": "j1", "kind": "import"}

    def fake_submit(source, mode, language, title, cleanup=None, extra=None, **_kw):
        seen.update(source=source, mode=mode, title=title, extra=extra)
        return FakeJob()

    monkeypatch.setattr(A, "submit_import", fake_submit)
    c = TestClient(A.app)
    r = c.post("/api/easy/sample").json()
    assert r["job"]["id"] == "j1" and r["project_id"] is None
    assert seen["extra"]["sample"] is True and seen["extra"]["full_upload"] is False  # never the full-video upload
    p = sample.prepare()
    assert p.transcript_path.is_file() and json.loads(p.transcript_path.read_text(encoding="utf-8"))["project_id"] == p.id
    # once it has clips it just opens
    (p.dir / "highlights.json").write_text("{}", encoding="utf-8")
    (p.dir / "source.mp4").write_bytes(b"x")
    assert c.post("/api/easy/sample").json() == {"project_id": p.id, "job": None}


def test_the_sample_is_never_posted():
    p = sample.prepare()
    meta = p.load_meta()
    p.save_meta({**meta, "title": "x"})
    sample.refuse_publish(p)  # not marked yet: fine
    sample.mark(p)
    assert p.load_meta()["title"] == sample.TITLE and sample.is_sample(p)
    with pytest.raises(SharkyClipsError) as ei:
        sample.refuse_publish(p)
    assert ei.value.code == "sample"
    from sharkyclips.web import easy, multipost

    with pytest.raises(SharkyClipsError):
        easy.upload(p, "c01", "now")
    with pytest.raises(SharkyClipsError):
        multipost.start(p, "c01", {"platforms": ["youtube"]})


DOORS = [  # every request that sends a video out, plans it, or makes it ready for an upload page
    ("/api/projects/{p}/long/share", {"undo_s": 10}),
    ("/api/projects/{p}/long/share", {"again": True}),
    ("/api/projects/{p}/long/hand", {}),
    ("/api/projects/{p}/full-upload", {}),
    ("/api/projects/{p}/clips/c01/upload", {"title": "x"}),
    ("/api/share/{p}/publish", {"clips": ["c01"], "platforms": ["youtube"]}),
    ("/api/share/{p}/publish", {"clips": ["c01"], "platforms": [], "everywhere": True}),
    ("/api/publish/{p}/c01", {"platforms": ["youtube"]}),
    ("/api/publish/{p}/c01/retry/youtube", {}),
    ("/api/platforms/tiktok/clips/{p}/c01", {}),
    ("/api/manual/{p}/c01/youtube", {}),
    ("/api/easy/clips/{p}/c01/upload", {}),
    ("/api/library/{p}/c01/publish-now", {}),
    ("/api/library/{p}/c01/reschedule", {"publish_at": "2099-01-01T18:00:00Z"}),
    ("/api/library/{p}/c01/retry", {}),
]


@pytest.fixture()
def ready_sample(monkeypatch):
    """The sample with two clips and a finished long video, YouTube connected: without the rule it would go up."""
    from sharkyclips import fullvideo, youtube
    from sharkyclips.web import app as A

    p = sample.prepare()
    (p.dir / "source.mp4").write_bytes(b"x")
    p.save_meta({**p.load_meta(), "duration": 104.0})
    sample.mark(p)
    _hl(p)
    fullvideo.patch(p, status="review", draft={"title": "Neon Drift", "description": "", "tags": []}, share=False)
    monkeypatch.setattr(youtube, "connected", lambda: True)
    before = {j.id for j in A.jobs.for_project(p.id)}
    yield p, lambda: [j.kind for j in A.jobs.for_project(p.id) if j.id not in before]
    safe_rmtree(p.dir)  # the next test makes it again


@pytest.mark.parametrize("url,body", DOORS, ids=[f"{u.split('/', 3)[2]}:{u.rsplit('/', 1)[1]}:{'-'.join(b)}" for u, b in DOORS])
def test_the_server_never_uploads_the_sample(ready_sample, url, body):
    """After 1.2.137: the screens don't offer it, and the server says no to every request too (the long video had no such check)."""
    from fastapi.testclient import TestClient

    from sharkyclips import fullvideo, publishing as P
    from sharkyclips.web import app as A

    p, started = ready_sample
    r = TestClient(A.app).post(url.format(p=p.id), json=body)
    assert r.status_code == 400 and r.json()["code"] == "sample", r.text
    assert started() == []
    d = fullvideo.load(p)
    assert d["status"] == "review" and not d.get("share")  # nothing is left behind that a later tick would send
    assert not [k for k in P.load() if k.startswith(p.id)]


def test_the_library_plans_other_clips_but_not_the_sample(ready_sample):
    from fastapi.testclient import TestClient

    from sharkyclips.web import app as A

    p, _started = ready_sample
    r = TestClient(A.app).post("/api/library/schedule", json={"mode": "auto", "clips": [{"project_id": p.id, "clip_id": "c01"}]}).json()
    assert r["planned"] == [] and [x["reason"] for x in r["skipped"]] == ["sample"]


def test_a_kept_or_repeated_upload_job_of_the_sample_is_refused(ready_sample):
    """A job that is started again after a restart, or by the publish loop, doesn't pass the screens' requests."""
    from sharkyclips.web import app as A, fullvideo_api, platforms_api

    p, started = ready_sample
    for go in (lambda: A.submit_upload(p.id, "c01", {"title": "x"}), lambda: fullvideo_api.submit_upload(p.id),
               lambda: platforms_api.submit_upload(p.id, "c01", "tiktok", str(p.dir / "source.mp4"), "x")):
        with pytest.raises(SharkyClipsError) as ei:
            go()
        assert ei.value.code == "sample"
    assert started() == []


# ---------------------------------------------------------------- 1.2.125

LANGS = ["en", "tr", "es", "pt", "de", "fr", "hu", "ru", "ar", "zh", "ja", "pl"]


def _hl(p):
    (p.dir / "highlights.json").write_text(json.dumps({"mode": "gaming", "candidates": [
        {"id": "c01", "rank": 1, "start": 62.0, "end": 89.0, "duration": 27.0, "peak": 69.0, "hype_score": 100, "reasons": [], "signal_scores": {},
         "text": "One versus three. Just trust me. No way. No way. That's one. That's two. Three. Clutch. Honestly, I did not"},
        {"id": "c02", "rank": 2, "start": 11.0, "end": 37.0, "duration": 26.0, "peak": 20.0, "hype_score": 45, "reasons": [], "signal_scores": {},
         "text": "Okay, quiet. I hear footsteps. Somebody is right below us. Oh, oh my god, double. Did you see that?"}]}), encoding="utf-8")


@pytest.mark.parametrize("lang", LANGS)
def test_the_samples_titles_are_ready_in_every_language(lang):
    from sharkyclips import config
    from sharkyclips.web import easy, share

    p = sample.prepare()
    sample.mark(p)
    _hl(p)
    config.update(ui_language=lang)
    try:
        b = share.board(p)
        view = easy.view(p)
    finally:
        config.update(ui_language="en")
    name, clutch, double, _other = sample.TITLES[lang]
    assert b["sample"] is True and b["title"] == name  # follows the language of the app
    assert [c["title"] for c in b["clips"]] == [clutch, double]
    assert [c["title"] for c in view["clips"]] == [clutch, double]


def test_the_sample_titles_are_all_there():
    assert sorted(sample.TITLES) == sorted(LANGS)
    for texts in sample.TITLES.values():
        assert len(set(texts)) == 4 and all(8 <= len(t) <= 60 for t in texts)


def test_the_vertical_clip_keeps_the_camera_and_the_counter_whole():
    from sharkyclips.clips import Facecam, resolve_layout, split_rects
    from sharkyclips.web import state

    p = sample.prepare()
    sample.mark(p)
    review = state.load_review(p)
    assert review["facecam_checked"] is True  # no search needed
    fc = Facecam.from_dict(review["facecam"])
    assert resolve_layout("auto", fc) == "split"
    (cx, cy, cw, ch), (gx, _gy, gw, _gh) = split_rects(854, 480, fc)
    f = sample.FACECAM
    assert cx <= f["x"] * 854 + 2 and cx + cw >= (f["x"] + f["w"]) * 854 - 3  # the whole box, within its border
    assert cy <= f["y"] * 480 + 2 and cy + ch >= (f["y"] + f["h"]) * 480 - 3
    # the round line is the widest text of the game: 378 of 1280 px, centred (docs/demo/make_sample.py)
    assert gx <= (640 - 189) / 1280 * 854 and gx + gw >= (640 + 189) / 1280 * 854
    assert gx + gw <= f["x"] * 854 + 2  # the camera isn't cut into the game picture
