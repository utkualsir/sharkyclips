"""1.2.80 core-flow fix (docs/core-flow-fix.md): a dropped video is never lost silently.

Server side: the single-job lookup the Easy screen falls back on, the page log, one clear log
line per import step, and the WinError 10054 noise filter. The browser side is covered end to
end by frontend/scripts/golden-path.mjs (CI job "Golden path").
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from sharkyclips.web import app as A
from sharkyclips.web import quietlog, security

REPO = Path(__file__).resolve().parents[2]


def tc() -> TestClient:
    return TestClient(A.app, headers={security.TOKEN_HEADER: security.token()})


# ------------------------------------------------------------------ single job lookup


def test_job_lookup_known_and_unknown():
    job = A.jobs.submit("probe", "io", None, {"title": "x"}, lambda j: {"ok": True})
    for _ in range(200):
        if A.jobs.get(job.id).status == "done":
            break
        asyncio.run(asyncio.sleep(0.01))
    r = tc().get(f"/api/jobs/{job.id}")
    assert r.status_code == 200 and r.json()["id"] == job.id and r.json()["status"] == "done"
    assert tc().get("/api/jobs/j999999").status_code == 404


# ------------------------------------------------------------------ logging


def test_client_log_writes_a_line_and_is_rate_limited(capsys):
    A._client_log_times.clear()
    r = tc().post("/api/client-log", json={"event": "import.picked", "detail": {"name": "kısa klip.mp4", "mb": 3}})
    assert r.json() == {"ok": True}
    out = capsys.readouterr().out
    assert "Page:" in out and "import.picked" in out and "kısa klip.mp4" in out
    for _ in range(80):
        tc().post("/api/client-log", json={"event": "spam"})
    assert tc().post("/api/client-log", json={"event": "spam"}).json() == {"ok": False}
    A._client_log_times.clear()


def test_client_log_needs_the_token():
    c = TestClient(A.app)
    c.headers.pop(security.TOKEN_HEADER, None)
    assert c.post("/api/client-log", json={"event": "x"}).status_code == 403


def test_upload_logs_every_step(capsys, tmp_path, monkeypatch):
    seen = {}

    def fake_submit(source, mode, language, title, cleanup=None, extra=None, **_kw):
        seen.update(source=source, title=title, extra=extra)
        return A.jobs.submit("probe", "io", None, {"title": title}, lambda j: None)

    monkeypatch.setattr(A, "submit_import", fake_submit)
    r = tc().put("/api/uploads", params={"filename": "Yayın ğüşiöç İ.mp4", "mode": "auto", "easy": "true"},
                 content=b"\x00" * 2048, headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 200, r.text
    out = capsys.readouterr().out
    assert "Import: receiving Yayın ğüşiöç İ.mp4" in out
    assert "Import: received Yayın ğüşiöç İ.mp4" in out
    assert seen["title"] == "Yayın ğüşiöç İ.mp4" and seen["extra"]["easy"] is True
    Path(seen["source"]).unlink(missing_ok=True)


def test_empty_upload_is_an_error_and_logged(capsys):
    r = tc().put("/api/uploads", params={"filename": "empty.mp4"}, content=b"",
                 headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 400 and "empty" in r.json()["error"].lower()
    assert "upload of empty.mp4 was empty" in capsys.readouterr().out


def test_failed_job_always_leaves_a_log_line(capsys):
    from sharkyclips.errors import SharkyClipsError

    def boom(job):
        raise SharkyClipsError("The video can't be read.", "Try another file.")

    job = A.jobs.submit("import", "io", None, {"title": "bad.mp4"}, boom, dedupe=False)
    for _ in range(300):
        if A.jobs.get(job.id).status == "error":
            break
        asyncio.run(asyncio.sleep(0.01))
    assert A.jobs.get(job.id).status == "error"
    for _ in range(100):  # the line is written right after the status changes
        out = capsys.readouterr().out
        if "Job failed" in out:
            break
        asyncio.run(asyncio.sleep(0.01))
    assert f"Job failed: import {job.id}" in out and "can't be read" in out


# ------------------------------------------------------------------ WinError 10054 noise


def _ctx(exc):
    return {"message": "Exception in callback _ProactorBasePipeTransport._call_connection_lost(None)",
            "exception": exc, "handle": "<Handle _ProactorBasePipeTransport._call_connection_lost(None)>"}


def test_quietlog_drops_exactly_the_connection_lost_noise():
    reset = ConnectionResetError(10054, "Varolan bir bağlantı uzaktaki bir ana bilgisayar tarafından zorla kapatıldı")
    assert quietlog.is_connection_lost_noise(_ctx(reset))
    # anything else still reaches the log
    assert not quietlog.is_connection_lost_noise(_ctx(RuntimeError("real bug")))
    assert not quietlog.is_connection_lost_noise({"message": "Task exception was never retrieved", "exception": reset})
    assert not quietlog.is_connection_lost_noise({"message": "x"})


def test_quietlog_handler_passes_real_errors_on():
    calls = []

    class Loop:
        def default_exception_handler(self, ctx):
            calls.append(ctx)

    quietlog.handler(Loop(), _ctx(ConnectionResetError(10054, "reset")))
    assert calls == []
    quietlog.handler(Loop(), _ctx(ValueError("boom")))
    assert len(calls) == 1


def test_server_installs_the_filter_at_startup():
    with TestClient(A.app) as c:  # runs the startup hooks
        c.get("/api/meta")
    src = (REPO / "backend/sharkyclips/web/app.py").read_text(encoding="utf-8")
    assert "quietlog.install()" in src


# ------------------------------------------------------------------ the Easy screen keeps its job


def test_easy_home_never_forgets_a_job_just_because_the_list_is_behind():
    """The 1.2.16-1.2.79 bug: `if (pending && jobs.length && !job) forget()` ran right after the
    upload answered, before the live list had the new job. Only a 404 from the server may end it."""
    src = (REPO / "frontend/src/pages/EasyHome.tsx").read_text(encoding="utf-8")
    assert "jobs.length && !job" not in src
    assert "api.job(id)" in src and "e.status !== 404" in src
    guard = (REPO / "frontend/src/components/CoreFlowGuard.tsx").read_text(encoding="utf-8")
    assert "handOverDrop" in guard and "e.defaultPrevented" in guard


# ------------------------------------------------------------------ OBS recording folder


def test_never_skip_short_recordings_means_zero():
    """1.2.80: "Never skip" (0 minutes) was read as `or 2`, so recordings under 2 minutes were skipped."""
    from sharkyclips import config, watch

    old = config.get("watch_min_minutes")
    try:
        config.update(watch_min_minutes=0)
        assert watch.settings()["min_minutes"] == 0
        config.update(watch_min_minutes=None)
        assert watch.settings()["min_minutes"] == 2
        config.update(watch_min_minutes=5)
        assert watch.settings()["min_minutes"] == 5
    finally:
        config.update(watch_min_minutes=old)


# ------------------------------------------------------------------ two videos, one name


def _drop(monkeypatch, name: str, data: bytes) -> dict:
    """What the page does with a dropped file; the import itself waits (its job is only written down)."""
    waiting: list[dict] = []

    def fake_submit(source, mode, language, title, cleanup=None, extra=None, **_kw):
        waiting.append({"source": Path(source), "cleanup": cleanup})
        return A.jobs.submit("probe", "io", None, {"title": title}, lambda j: None)

    monkeypatch.setattr(A, "submit_import", fake_submit)
    r = tc().put("/api/uploads", params={"filename": name, "easy": "true"}, content=data,
                 headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 200, r.text
    return waiting[0]


def test_two_videos_with_the_same_name_never_mix(monkeypatch):
    """1.2.127: "recording.mp4" from two folders: the second one overwrote the first while that one still waited, so the
    first project opened with the wrong video and the second one had none."""
    from sharkyclips import ingest

    a, b = _drop(monkeypatch, "recording.mp4", b"A" * 3000), _drop(monkeypatch, "recording.mp4", b"B" * 5000)
    assert a["source"].read_bytes() == b"A" * 3000 and b["source"].read_bytes() == b"B" * 5000
    pa, pb = ingest._ingest_file(str(a["source"]))[0], ingest._ingest_file(str(b["source"]))[0]
    assert pa.id != pb.id and pa.source_path.read_bytes()[:1] == b"A" and pb.source_path.read_bytes()[:1] == b"B"
    again = _drop(monkeypatch, "recording.mp4", b"A" * 3000)  # the very same video again: the same project, no second one
    assert ingest._ingest_file(str(again["source"]))[0].id == pa.id
    for x in (a, b, again):
        A._drop_upload(x["cleanup"])
        assert not x["source"].exists() and not x["source"].parent.exists()
    assert pa.source_path.read_bytes() == b"A" * 3000  # the project keeps its own copy


def test_a_failed_drop_leaves_nothing_behind():
    up = A.config.workspace_dir() / "_uploads"
    before = sorted(up.iterdir()) if up.is_dir() else []
    assert tc().put("/api/uploads", params={"filename": "empty2.mp4"}, content=b"").status_code >= 400
    assert (sorted(up.iterdir()) if up.is_dir() else []) == before


def test_a_full_disk_never_leaves_half_a_video(tmp_path, monkeypatch):
    from sharkyclips import ingest

    src, dest = tmp_path / "v.mp4", tmp_path / "p" / "source.mp4"
    src.write_bytes(b"x" * 100)
    dest.parent.mkdir()

    def no_link(*_a):
        raise OSError("another drive")

    def full(*_a):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(ingest.os, "link", no_link)
    assert ingest._link_or_copy(src, dest) == "copy" and dest.read_bytes() == src.read_bytes()
    dest.unlink()
    monkeypatch.setattr(ingest.shutil, "copystat", full)
    try:
        ingest._link_or_copy(src, dest)
        raise AssertionError("the error has to be told")
    except OSError:
        pass
    assert list(dest.parent.iterdir()) == []
