"""One clip = one video on YouTube, also when the app is closed or the internet goes in the seconds between "the
video is up" and "SharkyClips wrote that down" (found on 2026-12-28 with a real recording: the app closed while the
cover was being set, and the next start uploaded the clip again)."""

from __future__ import annotations

import pytest
import requests

from sharkyclips import youtube
from sharkyclips import publishing as P
from sharkyclips.errors import SharkyClipsError
from sharkyclips.web import state

from test_publishing import _idle, _project, _ready, _wait, cfg, yt  # noqa: F401 - fixtures


class Closed(BaseException):
    """The app is gone at this very moment (nothing after it runs)."""


BODY = {"source": "clip", "title": "One time only", "description": "x", "tags": [], "privacy": "public",
        "thumbnail": "cover"}


def _submit(project, **kw):
    from sharkyclips.web import app as A

    job = A.submit_upload(project.id, "c01", {**BODY, "plan_key": P.key_of(project.id, "c01")}, **kw)
    _wait(_idle, 60)
    return job


def _once(monkeypatch, where, name, exc):
    """`where.name` raises `exc` the first time, then works again."""
    real, left = getattr(where, name), [exc]

    def f(*a, **k):
        if left:
            raise left.pop()
        return real(*a, **k)

    monkeypatch.setattr(where, name, f)


@pytest.fixture
def clip(yt):  # noqa: F811
    project = _project("pub-once", 1)
    BODY["source"] = _ready(project, "c01")
    return project


def test_no_internet_while_the_cover_is_set_is_a_shared_clip(yt, clip, monkeypatch):  # noqa: F811
    _once(monkeypatch, youtube, "set_thumbnail", requests.ConnectionError("wifi off"))
    job = _submit(clip)
    assert job.status == "done", job.error  # the video is up: a missing cover is only a note
    live = state.live_upload(clip, "c01")
    assert live["video_id"] in yt.videos and live["thumbnail_error"] and not live.get("finishing")
    with pytest.raises(SharkyClipsError):
        _submit(clip)
    assert len(yt.videos) == 1


@pytest.mark.parametrize("where, name", [(youtube, "set_thumbnail"), (state, "save_upload")])
def test_closed_after_the_upload_goes_on_without_a_second_one(yt, clip, monkeypatch, where, name):  # noqa: F811
    with monkeypatch.context() as mp:
        _once(mp, where, name, Closed())
        from sharkyclips.web import app as A

        run = []
        mp.setattr(A.jobs, "submit", lambda kind, lane, pid, params, fn, **k: run.append(fn))
        A.submit_upload(clip.id, "c01", {**BODY, "plan_key": P.key_of(clip.id, "c01")})
        with pytest.raises(Closed):
            run[0](A.Job("jx", "upload", "net", clip.id, {}, None))
    assert len(yt.videos) == 1
    vid = next(iter(yt.videos))
    job = _submit(clip)  # what the next start does with the job that was cut off
    assert job.status == "done", job.error
    assert list(yt.videos) == [vid], "uploaded a second time"
    live = state.live_upload(clip, "c01")
    assert live["video_id"] == vid and not live.get("finishing") and not live["thumbnail_error"]
    assert vid in yt.thumbnails and P.get(P.key_of(clip.id, "c01"))["video_id"] == vid
    assert not youtube._sessions()  # nothing left that a later upload could mix up


def test_a_busy_youtube_after_the_restart_is_no_reason_to_start_again(yt, tmp_path, monkeypatch):  # noqa: F811
    """The session of an earlier run is asked how far it is: "not now" (5xx, no internet) isn't "unknown upload"."""
    f = tmp_path / "v.mp4"
    f.write_bytes(b"x" * 5000)
    body = youtube.build_body("T", "", [], "private", None, False)
    vid = youtube.upload(f, body, key="k")["id"]  # (the app closed before it wrote the upload down)
    s = youtube._sessions()
    s["k"].pop("done", None)
    youtube._write("sessions.json", s)

    class Busy:
        status_code, headers, text = 503, {}, ""

        @staticmethod
        def json():
            return {}

    for trouble in (Busy, requests.ConnectionError("wifi off")):
        real = requests.put

        def put(*a, **k):
            if isinstance(trouble, Exception):
                raise trouble
            return trouble

        monkeypatch.setattr(requests, "put", put)
        with pytest.raises(SharkyClipsError) as e:
            youtube.upload(f, body, key="k")
        assert e.value.reason == "network"
        monkeypatch.setattr(requests, "put", real)
    assert youtube.upload(f, body, key="k")["id"] == vid and len(yt.videos) == 1


@pytest.fixture
def whole_recording():
    """Long video: Raw, for these tests only (left on, it changed the settings test of test_long_video.py)."""
    from sharkyclips import config

    old = config.load().get("long_video")
    config.update(long_video="raw")
    yield
    now = config.load()
    now.pop("long_video", None) if old is None else now.__setitem__("long_video", old)
    config.save(now)


@pytest.mark.parametrize("name", ["set_thumbnail", "after_upload"])
def test_the_full_video_goes_up_once_too(yt, whole_recording, monkeypatch, name):  # noqa: F811
    from sharkyclips import fullvideo
    from sharkyclips.web import app as A
    from sharkyclips.web import fullvideo_api
    from test_channel_style import _draft, make_project

    p = make_project("pub-full-once")
    with open(p.source_path, "ab") as f:  # a recording of its own: the same one is never uploaded twice
        f.write(name.encode())
    _draft(p)
    d = fullvideo.load(p)
    cover = p.dir / "cover.jpg"
    cover.write_bytes(b"jpg")
    fullvideo.patch(p, draft={**d["draft"], "thumbnail": str(cover)})
    with monkeypatch.context() as mp:
        _once(mp, youtube if name == "set_thumbnail" else fullvideo, name, Closed())
        run = []
        mp.setattr(A.jobs, "submit", lambda kind, lane, pid, params, fn, **k: run.append(fn))
        fullvideo_api.submit_upload(p.id)
        with pytest.raises(Closed):
            run[0](A.Job("jx", "full_upload", "net", p.id, {}, None))
    assert len(yt.videos) == 1
    vid = next(iter(yt.videos))
    if name == "after_upload":  # not written down yet: the next start asks for the same upload
        fullvideo_api.submit_upload(p.id)
        _wait(_idle, 60)
        assert not fullvideo.load(p).get("thumbnail_error")
    else:  # written down already: the door is closed, the missing cover is told
        with pytest.raises(SharkyClipsError):
            fullvideo_api.submit_upload(p.id)
        assert fullvideo.load(p)["thumbnail_error"]
    d = fullvideo.load(p)
    assert list(yt.videos) == [vid] and d["status"] == "scheduled" and d["upload"]["video_id"] == vid


def test_no_internet_never_leaves_the_full_video_on_uploading(yt, whole_recording, monkeypatch):  # noqa: F811
    from sharkyclips import fullvideo
    from sharkyclips.web import fullvideo_api
    from test_channel_style import _draft, make_project

    p = make_project("pub-full-offline")
    with open(p.source_path, "ab") as f:
        f.write(b"offline")
    _draft(p)

    def off(*a, **k):
        raise requests.ConnectionError("wifi off")

    with monkeypatch.context() as mp:
        mp.setattr(requests, "post", off)
        job = fullvideo_api.submit_upload(p.id)
        _wait(_idle, 60)
    assert job.status == "error" and "HTTPSConnection" not in str(job.error)
    assert fullvideo.load(p)["status"] == "failed" and fullvideo.load(p)["error"]["reason"] == "network"
