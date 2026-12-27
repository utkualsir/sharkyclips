"""1.2.136: a new user can always share to YouTube. Google lets only 100 people connect until it has checked SharkyClips:

* no account connected = the by-hand way by itself (video, texts, cover, YouTube's page); a share never ends in nothing
* connected (or signed out by Google) = exactly as before
* the website's small status file says when the 100 are reached; no file = as before, and nothing about the user is sent
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from sharkyclips import platforms as PF, publishing as P, youtube, ytdoor
from sharkyclips.web import manual, multipost as M
from test_multipost import _client, _rendered
from test_publishing import _idle, _project, _wait, cfg  # noqa: F401
from test_share_everywhere import _everywhere, helped  # noqa: F401
from test_share_now import _last, _notices, now_env  # noqa: F401 - fixture


@pytest.fixture
def site(monkeypatch):
    """The website's status file, on this computer. site.body = bytes | None (404); site.asked = the requests."""

    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            srv.asked.append((self.path, dict(self.headers)))
            if srv.body is None:
                self.send_error(srv.code)
                return
            self.send_response(200)
            self.end_headers()
            self.wfile.write(srv.body)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    srv.asked, srv.body, srv.code = [], b'{"youtube_connect": "full"}', 404
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    monkeypatch.setenv("SHARKYCLIPS_STATUS_URL", f"http://127.0.0.1:{srv.server_port}/status.json")
    monkeypatch.setattr(youtube, "client_mode", lambda: "shared")
    ytdoor.forget()
    yield srv
    srv.shutdown()
    srv.server_close()
    ytdoor.forget()


def _card(p, cid="c01"):
    return next(x for x in _client().get(f"/api/share/{p.id}").json()["clips"] if x["id"] == cid)


# ===================================================================== the door (status file)


@pytest.mark.parametrize("body, want", [
    (b'{"youtube_connect": "full"}', "full"), (b'\xef\xbb\xbf{"youtube_connect": "open"}', "open"),
    (b'{"youtube_connect": "verified"}', "verified"), (b'{"youtube_connect": "nonsense"}', None), (b"[]", None),
    (b"<html>not json", None), (b" " * 5000 + b'{"youtube_connect": "full"}', None), (None, None)])
def test_what_the_status_file_says(site, body, want):
    site.body = body
    assert _client().get("/api/youtube/door").json() == {"state": want}


def test_only_a_plain_question_goes_out_and_not_again_at_once(site, monkeypatch, tmp_path):
    rc = tmp_path / "netrc"
    rc.write_text("machine 127.0.0.1 login me password secret\n", encoding="utf-8")
    monkeypatch.setenv("NETRC", str(rc))
    for _ in range(3):
        assert ytdoor.state() == "full"
    ((path, headers),) = site.asked
    assert path == "/status.json"
    assert {k.lower() for k in headers} <= {"host", "user-agent", "accept", "accept-encoding", "connection"}
    assert headers["User-Agent"] == "SharkyClips"


def test_not_asked_for_anyone_it_does_not_concern(site, monkeypatch):
    monkeypatch.setattr(youtube, "connected", lambda: True)
    assert ytdoor.state() is None
    monkeypatch.setattr(youtube, "connected", lambda: False)
    monkeypatch.setattr(youtube, "signed_out", lambda: {"at": "x"})
    assert ytdoor.state() is None
    monkeypatch.setattr(youtube, "signed_out", lambda: None)
    monkeypatch.setattr(youtube, "client_mode", lambda: "own")
    assert ytdoor.state() is None
    assert site.asked == []


def test_full_means_no_google_page_and_before_means_yes(site, monkeypatch):
    from sharkyclips import ytconnect

    started = []
    monkeypatch.setattr(ytconnect, "start", lambda open_browser=True: started.append(1) or {"id": "x", "url": "u", "opened": False, "port": 1})
    c = _client()
    r = c.post("/api/youtube/connect", json={"open": False})
    assert r.status_code == 400 and not started
    assert "yt_full" in r.text
    assert c.post("/api/youtube/connect", json={"open": False, "before": True}).status_code == 200 and started == [1]
    # Google has said yes: one changed file opens it for everybody, without a new version
    site.body = b'{"youtube_connect": "verified"}'
    ytdoor.forget()
    assert c.post("/api/youtube/connect", json={"open": False}).status_code == 200 and started == [1, 1]
    assert youtube.status()["shared"]["verification"] == "verified"


def test_no_file_and_no_site_are_as_before(site, monkeypatch):
    from sharkyclips import ytconnect

    monkeypatch.setattr(ytconnect, "start", lambda open_browser=True: {"id": "x", "url": "u", "opened": False, "port": 1})
    site.body = None
    assert _client().post("/api/youtube/connect", json={"open": False}).status_code == 200
    ytdoor.forget()
    monkeypatch.setenv("SHARKYCLIPS_STATUS_URL", "http://127.0.0.1:9/status.json")  # nobody there
    assert _client().post("/api/youtube/connect", json={"open": False}).status_code == 200
    ytdoor.forget()
    monkeypatch.setenv("SHARKYCLIPS_STATUS_URL", "https://example.com/x")  # only this computer may be named
    assert ytdoor.state() is None


# ===================================================================== sharing without an account


def test_share_without_an_account_makes_everything_ready(now_env, helped):  # noqa: F811
    p = _project("pub-hand-yt", 2)
    _rendered(p, "c01")
    c = _client()
    board = c.get(f"/api/share/{p.id}").json()
    yt = board["platforms"]["youtube"]
    assert yt["usable"] and yt["by_hand"] and not yt["connected"]
    before = _last()
    r = _everywhere(c, p)
    assert "youtube" in r["batch"]["rows"][0]["platforms"]
    _wait(_idle, 90)
    card = _card(p)
    assert card["posts"]["youtube"]["status"] == "ready" and card["posts"]["youtube"]["mode"] == "semi"
    h = c.get(f"/api/publish/{p.id}/c01/handoff", params={"platforms": "youtube"}).json()["platforms"]["youtube"]
    title = h["parts"]["title"]
    assert title and h["parts"]["description"] and h["parts"]["tags"]
    assert Path(h["file"]).is_file() and Path(h["file"]).stem in title + " (01)"  # YouTube takes the title from it
    assert h["cover"] and Path(h["cover"]).is_file()
    assert any(n["kind"] == "manual_ready" for n in _notices(after=before))
    # one call: the title in the clipboard, the page, the file
    r = c.post(f"/api/publish/{p.id}/c01/help/youtube")
    assert r.status_code == 200, r.text
    one = [x for x in helped() if "youtube" in x["page"]]
    assert one[-1]["page"] == "https://www.youtube.com/upload" and one[-1]["text"] == title and one[-1]["file_there"]
    # "I shared it": out, and never prepared a second time
    got = c.post(f"/api/publish/{p.id}/c01/shared/youtube", json={}).json()
    assert got["platforms"]["youtube"]["status"] == "published"
    assert _card(p)["posts"]["youtube"]["status"] == "published"
    r = c.post(f"/api/share/{p.id}/publish", json={"clips": ["c01"], "platforms": [], "everywhere": True, "undo_s": 0})
    if r.status_code == 200:  # the other platforms may still be open; YouTube isn't
        assert "youtube" not in r.json()["batch"]["rows"][0]["platforms"]
    assert manual.get(p, "c01", "youtube")["status"] == "shared"


def test_no_browser_is_told(now_env, monkeypatch):  # noqa: F811
    from sharkyclips.web import helped as H

    p = _project("pub-hand-nobrowser", 2)
    _rendered(p, "c01")
    _everywhere(_client(), p)
    _wait(_idle, 90)
    monkeypatch.setattr(H, "help_out", lambda f, text, page: {"copied": True, "opened": False, "stalls": False})
    r = _client().post(f"/api/publish/{p.id}/c01/help/youtube").json()
    assert r["opened"] is False and r["page"] == "https://www.youtube.com/upload"  # the window shows it as a link


def test_a_failed_or_stopped_file_says_so_and_can_be_made_again(now_env, monkeypatch):  # noqa: F811
    p = _project("pub-hand-fail", 2)
    _rendered(p, "c01")
    manual._put(p, "c01", "youtube", status="preparing", no_account=True)
    d = manual.load(p)
    d["c01"]["youtube"]["at"] = 1.0  # SharkyClips was closed meanwhile
    manual._path(p).write_text(json.dumps(d), encoding="utf-8")
    y = _card(p)["posts"]["youtube"]
    assert y["status"] == "failed" and y["error"]["message"]
    assert _client().post(f"/api/publish/{p.id}/c01/retry/youtube", json={}).status_code == 200
    _wait(_idle, 90)
    assert _card(p)["posts"]["youtube"]["status"] == "ready"


def test_taken_back_and_shared_again(now_env):  # noqa: F811
    p = _project("pub-hand-back", 2)
    _rendered(p, "c01")
    c = _client()
    _everywhere(c, p)
    _wait(_idle, 90)
    r = c.post(f"/api/share/{p.id}/unschedule", json={"clips": ["c01"]})
    assert r.status_code == 200, r.text
    assert _card(p)["posts"]["youtube"]["status"] == "idle"
    _everywhere(c, p)
    _wait(_idle, 90)
    assert _card(p)["posts"]["youtube"]["status"] == "ready"


def test_connected_later_share_uploads_by_itself(now_env, monkeypatch):  # noqa: F811
    p = _project("pub-hand-later", 2)
    _rendered(p, "c01")
    _everywhere(_client(), p)
    _wait(_idle, 90)
    monkeypatch.setattr(youtube, "connected", lambda: True)
    assert M.modes_now()["youtube"] == "api"
    assert M.clip_states(p, "c01")["youtube"]["status"] == "idle"  # not waiting for the user any more


def test_a_clip_made_by_hand_shares_no_file_with_it(now_env):  # noqa: F811
    """manual.json belongs to edit/manual.py: the loop stopped for everybody at such a project, and a new clip wiped
    what was prepared."""
    import time

    from sharkyclips.edit import manual as made

    p = _project("pub-hand-own-file", 2)
    (p.dir / "manual.json").write_text('{"version": 1, "clips": [], "last": 3}', encoding="utf-8")
    assert manual.load(p) == {} and manual.tick(p, time.time()) == []
    M.tick()
    manual._put(p, "c01", "youtube", status="ready", file=None)
    made._save(p, made.load(p)) if hasattr(made, "_save") else None
    assert manual.get(p, "c01", "youtube")["status"] == "ready"
    assert json.loads((p.dir / "manual.json").read_text(encoding="utf-8"))["last"] == 3
    # what an older version wrote there is still read
    old = _project("pub-hand-old-file", 1)
    (old.dir / "manual.json").write_text('{"c01": {"youtube": {"status": "shared", "url": null}}}', encoding="utf-8")
    assert manual.get(old, "c01", "youtube")["status"] == "shared"


def test_posted_by_hand_never_goes_up_again_after_connecting(now_env, monkeypatch):  # noqa: F811
    """A clip that waited for the connection, posted by hand meanwhile."""
    from sharkyclips.web import publishing as pub

    p = _project("pub-hand-twice", 2)
    _rendered(p, "c01")
    key = P.key_of(p.id, "c01")
    P.put({**pub._item_for(p, "c01"), "now": True, "attention": True, "error": {"message": "x", "fix": "reconnect", "at": M._iso(M._now())}})
    c = _client()
    _everywhere(c, p)
    _wait(_idle, 90)
    c.post(f"/api/publish/{p.id}/c01/shared/youtube", json={})
    monkeypatch.setattr(youtube, "connected", lambda: True)
    assert pub.resume_after_reconnect() == [] and not (P.get(key) or {}).get("now")
    assert _card(p)["posts"]["youtube"]["status"] == "published"


def test_opened_on_youtube_or_planned_stays_after_connecting(now_env, helped, monkeypatch):  # noqa: F811
    p = _project("pub-hand-opened", 2)
    for cid in ("c01", "c02"):
        _rendered(p, cid)
    c = _client()
    _everywhere(c, p, ("c01",))
    manual.prepare(p, "c02", "youtube", fresh=True, no_account=True, remind_at="2027-06-01T10:00:00+00:00")
    _wait(_idle, 90)
    assert c.post(f"/api/publish/{p.id}/c01/help/youtube").status_code == 200
    monkeypatch.setattr(youtube, "connected", lambda: True)
    assert M.clip_states(p, "c01")["youtube"]["status"] == "ready"  # it may be posted: asked, never sent by itself
    assert M.clip_states(p, "c02")["youtube"]["status"] == "scheduled"
    assert manual.forget(p, "c01") and M.clip_states(p, "c01")["youtube"]["status"] == "idle"


def test_a_clip_edited_after_it_was_prepared_is_made_anew(now_env, monkeypatch):  # noqa: F811
    p = _project("pub-hand-edited", 2)
    _rendered(p, "c01")
    _everywhere(_client(), p)
    _wait(_idle, 90)
    assert M.clip_states(p, "c01")["youtube"]["status"] == "ready"
    monkeypatch.setattr(manual, "_look", lambda *a: "another cut")
    assert M.clip_states(p, "c01")["youtube"]["status"] == "idle"
    made = manual.get(p, "c01", "youtube")["made_at"]
    manual._put(p, "c01", "youtube", helped_at=1.0)
    M.handoff(p, "c01", ["youtube"])  # opening the steps makes the new file first
    _wait(_idle, 90)
    st = manual.get(p, "c01", "youtube")
    assert st["status"] == "ready" and st["made_at"] > made and st["helped_at"] == 1.0


def test_signed_out_still_waits_for_the_reconnect(monkeypatch):
    monkeypatch.setattr(youtube, "connected", lambda: False)
    monkeypatch.setattr(youtube, "signed_out", lambda: {"at": "x"})
    assert M.youtube_mode() == "api"


def test_a_later_time_is_told_at_that_time(now_env):  # noqa: F811
    import time

    p = _project("pub-hand-time", 2)
    _rendered(p, "c01")
    when = M._iso(P.parse("2027-06-01T10:00:00+00:00"))
    before = _last()
    manual.prepare(p, "c01", "youtube", fresh=True, no_account=True, remind_at=when)
    _wait(_idle, 90)
    assert _card(p)["posts"]["youtube"]["status"] == "scheduled"
    assert not [n for n in _notices(after=before) if n["kind"] == "manual_ready"]
    assert manual.tick(p, time.time()) == []
    assert manual.tick(p, P.parse(when).timestamp() + 1)
    assert [n for n in _notices(after=before) if n["kind"] == "manual_ready"]
    assert manual.tick(p, P.parse(when).timestamp() + 2) == []  # once


def test_two_clips_with_one_title_get_two_files(now_env, monkeypatch):  # noqa: F811
    monkeypatch.setattr(manual, "texts", lambda *a: {"title": "Same title", "description": "", "hashtags": ""})
    p = _project("pub-hand-two", 2)
    a = manual._dest(p, "c01", "youtube")
    manual._put(p, "c01", "youtube", status="ready", file=str(a))
    b = manual._dest(p, "c02", "youtube")
    assert a.name == "Same title.mp4" and b != a
    assert manual._dest(p, "c01", "youtube") == a  # made again: its own file
    # another project of the same stream, and any other file with that name: left alone
    other = _project("pub-hand-two-b", 1)
    monkeypatch.setattr(type(p), "load_meta", lambda self: {"title": "Stream one"})
    x = manual._dest(p, "c01", "youtube")
    x.parent.mkdir(parents=True, exist_ok=True)
    x.write_bytes(b"first")
    assert manual._dest(other, "c01", "youtube") != x


def test_a_clip_never_writes_into_the_long_video(now_env):  # noqa: F811
    """The long video's file in Downloads is a second name of the project's own file (a hard link)."""
    import os

    from sharkyclips import easy as E

    p = _project("pub-hand-link", 2)
    _rendered(p, "c01")
    title = manual.texts(p, "c01", "youtube")["title"]
    long = p.dir / "long.mp4"
    long.write_bytes(b"the long video")
    folder = E.downloads_root() / E.safe_name(p.load_meta()["title"], 80)
    folder.mkdir(parents=True, exist_ok=True)
    os.link(long, folder / f"{E.safe_name(title, 90)}.mp4")
    manual.prepare(p, "c01", "youtube", fresh=True, no_account=True)
    _wait(_idle, 90)
    st = manual.get(p, "c01", "youtube")
    assert st["status"] == "ready" and Path(st["file"]).stat().st_size > 1000
    assert long.read_bytes() == b"the long video"


def test_a_site_that_answers_slowly_holds_nobody(site, monkeypatch):
    import time

    monkeypatch.setattr(ytdoor, "LIMIT_S", 0.3)
    monkeypatch.setattr(ytdoor, "_fetch", lambda url: time.sleep(3) or (True, "full"))
    t0 = time.monotonic()
    assert ytdoor.state() is None and time.monotonic() - t0 < 1.5


def test_instagram_keeps_its_own_steps():
    """Instagram's answer has `parts` too: the YouTube steps are only for YouTube."""
    src = (Path(__file__).resolve().parents[2] / "frontend/src/components/Handoff.tsx").read_text(encoding="utf-8")
    assert 'const yt = p === "youtube" ? s.parts : undefined' in src and "{s.parts ?" not in src


def test_the_long_video_by_hand(now_env, helped, monkeypatch, tmp_path):  # noqa: F811
    from sharkyclips import fullvideo
    from sharkyclips.web import longedit_api as L

    p = _project("pub-hand-long", 1)
    src = p.dir / "long.mp4"
    src.write_bytes(b"video" * 1000)
    fullvideo.save(p, {"status": "wanted", "picked": True, "draft": {"title": 'My: "long" one', "description": "D", "tags": ["a", "b"]}})
    monkeypatch.setattr(fullvideo, "source_file", lambda project: src)
    c = _client()
    r = c.post(f"/api/projects/{p.id}/long/hand")
    assert r.status_code == 200, r.text
    r = r.json()
    assert r["caption"] == 'My: "long" one' and r["parts"]["tags"] == "a, b"
    assert Path(r["file"]).read_bytes() == src.read_bytes()
    assert helped()[-1]["page"] == "https://www.youtube.com/upload"
    again = c.post(f"/api/projects/{p.id}/long/hand").json()
    assert again["file"] == r["file"]  # not a second copy
    v = c.post(f"/api/projects/{p.id}/long/hand/done").json()
    assert not fullvideo.load(p)["picked"] and "picked" in v  # a later connection never sends it up by itself
    monkeypatch.setattr(L, "ready_file", lambda project, d=None: src)
    assert L.view(p)["hand_at"]
    monkeypatch.setattr(L, "ready_file", lambda project, d=None: p.dir / "cut-again.mp4")
    assert L.view(p)["hand_at"] is None  # another cut is another video


def test_the_extension_never_works_on_youtube():
    """docs/assisted-upload.md: YouTube's terms forbid automated access, so nothing is filled in there."""
    ext = Path(manual.__file__).resolve().parents[1] / "assist_ext"
    text = "".join(f.read_text(encoding="utf-8", errors="ignore") for f in ext.rglob("*") if f.suffix in (".js", ".json"))
    assert "youtube.com" not in text
    assert "youtube" not in PF.UPLOAD_PAGE
