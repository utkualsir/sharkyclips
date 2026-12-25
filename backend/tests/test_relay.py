"""1.2.132: no app secret in SharkyClips any more (relay.py + relay/worker.js), and TikTok for everybody as drafts only
until TikTok's audit. The real worker.js answers here; the platforms behind it are fake."""

from __future__ import annotations

import json
import re
import subprocess
import threading
import time

import pytest
import requests

from relay_server import ROOT, RelayServer  # noqa: F401
from sharkyclips import config, official, platforms as PF, procs, relay, services
from sharkyclips.errors import SharkyClipsError
from sharkyclips.web import multipost as MP
from test_multipost import _client, _rec, _rendered
from test_one_click_publish import _connect_tiktok, _q, platforms_fake  # noqa: F401
from test_publishing import _idle, _project, _wait, cfg  # noqa: F401

LANGS = ("en", "tr", "es", "pt", "de", "fr", "hu", "ru", "ar", "zh", "ja", "pl")


@pytest.fixture
def tt(platforms_fake, monkeypatch):  # noqa: F811
    """As it is for every user: approved, not audited."""
    monkeypatch.delenv("SHARKYCLIPS_OFFICIAL_API", raising=False)
    monkeypatch.delenv("SHARKYCLIPS_OFFICIAL_AUDITED", raising=False)
    platforms_fake.state["privacy_options"] = ["PUBLIC_TO_EVERYONE", "SELF_ONLY"]
    config.update(ui_language="en")
    yield _client(), platforms_fake
    config.update(ui_language=None)


def _done(project, cid="c01"):
    _wait(lambda: _rec(project, cid, "tiktok").get("status") in ("drafted", "published", "failed", "ready", "processing"), 60)
    _wait(_idle, 30)
    return _rec(project, cid, "tiktok")


def _share(c, project, cid="c01", **body):
    return c.post(f"/api/publish/{project.id}/{cid}", json={"platforms": ["tiktok"], "when": "now", **body})


def _age(**kw):
    PF.save_token("tiktok", {**PF.load_token("tiktok"), **kw})


def test_the_worker_itself():
    r = subprocess.run(["node", "--test", str(ROOT / "relay/test/worker.test.mjs")], capture_output=True, text=True,
                       encoding="utf-8", timeout=60, **procs.no_window())
    assert r.returncode == 0, r.stdout[-3000:]


def test_connect_renew_and_disconnect_without_a_secret_on_this_computer(tt):
    c, fake = tt
    a = c.get("/api/accounts/simple").json()["tiktok"]
    assert a["can_connect"] and a["drafts_only"] and not a["connected"]
    _connect_tiktok(c, fake)
    app = PF.secretstore.load(PF.folder("tiktok") / "app.enc")
    assert app == {"client_key": "sc-official-ck", "official": True}
    assert PF.load_app("tiktok")["audited"] is False  # approved is not audited
    assert c.get("/api/accounts/simple").json()["tiktok"]["connected"]
    # renewed only near its end, and TikTok's new refresh token replaces the old one each time
    assert not [x for x in PF.keep_fresh() if "tiktok" in x]
    for n in (1, 2):
        _age(expires_at=time.time() + 600)
        assert "refresh:tiktok" in PF.keep_fresh()
        assert PF.load_token("tiktok")["refresh_token"] == f"TT-REFRESH-{n}"
    PF.forget("tiktok", everything=False)
    assert fake.state["tt_revoked"] == ["TT-ACCESS"] and not PF.connected("tiktok")


def test_two_renewals_at_once_never_burn_the_refresh_token(tt):
    c, fake = tt
    _connect_tiktok(c, fake)
    _age(expires_at=time.time() - 1)
    out = []
    ts = [threading.Thread(target=lambda: out.append(PF._tiktok_access())) for _ in range(5)]
    [t.start() for t in ts]
    [t.join(30) for t in ts]
    assert out == ["TT-ACCESS"] * 5 and fake.state["refreshes"] == 1 and PF.problem("tiktok") is None


def test_disconnected_while_it_is_renewed_stays_disconnected(tt, monkeypatch):
    c, fake = tt
    _connect_tiktok(c, fake)
    real = relay.ask

    def ask(platform, action, **kw):
        r = real(platform, action, **kw)
        if action.endswith("refresh"):
            PF._token_path("tiktok").unlink()
        return r

    monkeypatch.setattr(relay, "ask", ask)
    PF.refresh_tiktok()
    assert not PF.connected("tiktok")


def test_every_share_is_a_draft_before_the_audit(tt):
    c, fake = tt
    _connect_tiktok(c, fake)
    project = _project("pub-relay-draft", 3)
    for cid in ("c01", "c02", "c03"):
        _rendered(project, cid)
    v = MP.view(project, "c01", ["tiktok"])["tiktok"]
    assert v["draft_only"] and v["draft"] and not v["privacy_options"] and not v["audited"]
    # whatever is asked for: "public", with the consent, or an old choice saved on the clip
    r = _share(c, project, consent=True, tiktok={"privacy": "PUBLIC_TO_EVERYONE", "draft": False})
    assert r.status_code == 200, r.text
    assert _done(project)["status"] == "drafted"
    # the share board says it too, without TikTok's posting questions
    plan = c.post(f"/api/share/{project.id}/plan", json={"clips": ["c02"], "platforms": ["tiktok"]}).json()
    assert plan["rows"][0]["platforms"][0]["draft"] and not plan["needs_consent"] and plan["problems"] == 0
    # a post planned or failed under another connection
    PF.record(project, "c02", "tiktok", mode="api", status="failed", caption="x", error={"message": "x"},
              settings={"privacy": "PUBLIC_TO_EVERYONE", "draft": False}, consent_at=1.0)
    MP.retry(project, "c02", "tiktok")
    assert _done(project, "c02")["status"] == "drafted"
    # the per-platform tool (Advanced)
    res = PF.tiktok_post(__import__("pathlib").Path(_rec(project, "c01", "tiktok")["file"]), "text")
    assert res["status"] == "drafted"
    assert fake.state["tiktok_posts"] == [] and len(fake.state["tt_drafts"]) == 3


def test_a_direct_post_is_impossible_before_the_audit(tt, tmp_path, monkeypatch):
    c, fake = tt
    _connect_tiktok(c, fake)
    f = tmp_path / "x.mp4"
    f.write_bytes(b"x" * 100)
    with pytest.raises(PF.PlatformError) as exc:
        PF.tiktok_init(f, {"title": "t", "privacy_level": "SELF_ONLY"})
    assert exc.value.code == "drafts_only" and fake.state["tiktok_posts"] == []
    with pytest.raises(SharkyClipsError):
        PF.set_audited("tiktok", True)
    assert c.put("/api/platforms/tiktok/audited", json={"audited": True}).status_code == 400
    # 1.2.131 wrote "audited" next to the sign-in, with the secret
    PF.secretstore.save(PF.folder("tiktok") / "app.enc", {"client_key": "sc-official-ck", "client_secret": "OLD", "official": True, "audited": True})
    assert PF.tiktok_drafts_only() and PF.load_app("tiktok")["audited"] is False and "client_secret" not in PF.load_app("tiktok")
    PF.drop_old_secrets()
    assert "client_secret" not in PF.secretstore.load(PF.folder("tiktok") / "app.enc")
    # the test switch counts for a fake TikTok only
    monkeypatch.setenv("SHARKYCLIPS_OFFICIAL_AUDITED", "tiktok")
    monkeypatch.delenv("SHARKYCLIPS_TIKTOK_ENDPOINT")
    assert not official.audited("tiktok") and PF.tiktok_drafts_only()


def test_five_waiting_drafts(tt):
    c, fake = tt
    _connect_tiktok(c, fake)
    project = _project("pub-relay-five", 2)
    _rendered(project, "c01")
    fake.state["tt_drafts"] = [{"id": f"old{i}"} for i in range(5)]
    _share(c, project)
    r = _done(project)
    assert r["status"] == "failed" and r["error"]["message"] == PF.DRAFTS_FULL[0] and not r.get("next_try_at")


def test_a_sign_in_that_may_not_send_drafts_is_not_kept(tt):
    c, fake = tt
    fake.state["tt_scope"] = "user.info.basic,video.publish"
    q = _q(c.post("/api/platforms/tiktok/official/connect", json={"open": False}).json()["url"])
    fake.state["codes"]["OK2"] = q["code_challenge"]
    page = c.get("/api/platforms/tiktok/callback", params={"code": "OK2", "state": q["state"]})
    assert "may send drafts" in page.text and not PF.connected("tiktok") and fake.state["tt_revoked"] == ["TT-ACCESS"]
    assert "drafts" in c.get("/api/accounts/simple").json()["tiktok"]["note"]["message"]


def test_the_relay_is_down(tt):
    c, fake = tt
    # a new connection: said before TikTok's page opens
    fake.relay.down()
    r = c.post("/api/platforms/tiktok/official/connect", json={"open": False})
    assert r.status_code == 400 and "sign-in service isn't answering" in json.dumps(r.json()) and PF.mode("tiktok") in ("semi", "assist")
    fake.relay.up()
    _connect_tiktok(c, fake)
    project = _project("pub-relay-down", 3)
    for cid in ("c01", "c02", "c03"):
        _rendered(project, cid)
    fake.relay.down()
    # connected: works on as long as the token lasts, also in its last seconds
    _age(expires_at=time.time() + 60)
    _share(c, project)
    assert _done(project)["status"] == "drafted" and PF.official_connected("tiktok")
    # ran out: prepared for the upload page, nobody is signed out, nothing went anywhere else
    _age(expires_at=time.time() - 1)
    _share(c, project, "c02")
    r = _done(project, "c02")
    assert r["status"] == "ready" and r["mode"] == "semi" and r["service_note"]["code"] == "relay" and r["file"], r
    assert PF.official_connected("tiktok") and len(fake.state["tt_drafts"]) == 1 and not fake.state["tiktok_posts"]
    assert "refresh_failed:tiktok" in PF.keep_fresh() and not [x for x in PF.keep_fresh() if "tiktok" in x]  # not every minute
    # a draft that is at TikTok already: asked about later, never called failed
    PF.record(project, "c03", "tiktok", mode="api", status="uploading", publish_id="p1", upload_done=True, ours=True, settings={"draft": True})
    assert MP.run_post(project.id, "c03", "tiktok") == {"status": "processing"}
    # back again: the next one goes by itself
    fake.relay.up()
    PF.record(project, "c03", "tiktok", status="idle", publish_id=None, upload=None, upload_done=False)
    _share(c, project, "c03")
    assert _done(project, "c03")["status"] == "drafted"


def test_the_relay_never_touches_youtube():
    import inspect

    from sharkyclips import youtube

    assert "relay" not in inspect.getsource(youtube)


def test_an_own_key_keeps_posting_tiktok(tt, monkeypatch):
    c, fake = tt
    monkeypatch.setattr(services, "ready", lambda p: p == "tiktok")
    monkeypatch.setattr(services, "account", lambda p: {"name": "@me"})
    a = c.get("/api/accounts/simple").json()["tiktok"]
    assert PF.mode("tiktok") == "service" and a["service"] == "Zernio" and not a["can_connect"] and not a["drafts_only"]
    _connect_tiktok(c, fake)  # connected all the same: the key still does it
    assert PF.mode("tiktok") == "service" and c.get("/api/accounts/simple").json()["tiktok"]["service"] == "Zernio"
    config.update(platform_modes={"tiktok": "api"})
    assert PF.mode("tiktok") == "service"


def test_a_lost_sign_in_never_sends_the_clip_through_the_key(tt, monkeypatch):
    from sharkyclips.web import servicepost

    c, fake = tt
    _connect_tiktok(c, fake)
    project = _project("pub-relay-lost", 2)
    _rendered(project, "c01")
    MP.save_clip_store(project, "c01", tiktok={"privacy": "PUBLIC_TO_EVERYONE"})
    PF.record(project, "c01", "tiktok", mode="api", status="preparing", caption="x", consent_at=1.0,
              settings={"privacy": "PUBLIC_TO_EVERYONE", "draft": True})
    fake.state["tt_refresh"] = "somebody-revoked-it"
    _age(expires_at=0)
    monkeypatch.setattr(services, "ready", lambda p: True)
    monkeypatch.setattr(servicepost, "run", lambda *a, **k: pytest.fail("went through the key"))
    with pytest.raises(SharkyClipsError):
        MP.run_post(project.id, "c01", "tiktok")
    assert _rec(project, "c01", "tiktok")["status"] == "failed" and not fake.state["tiktok_posts"]


def test_a_share_of_several_clips_never_turns_to_the_key_on_the_way(tt, monkeypatch):
    """Your own way to TikTok is lost between two clips, a Zernio key works and "consent" is ticked: still not the key."""
    from sharkyclips.web import share as SH

    c, _ = tt
    project = _project("pub-relay-batch", 3)
    for cid in ("c01", "c02"):
        _rendered(project, cid)
    seen, lost = [], {"now": False}
    monkeypatch.setattr(services, "account", lambda p: {"id": "1", "name": "@me"} if p == "tiktok" else None)
    monkeypatch.setattr(PF, "mode", lambda p: ("service" if lost["now"] else "assist") if p == "tiktok" else "semi")
    monkeypatch.setattr(PF, "hand_mode", lambda p: "semi")

    def social(project, cand, platform, when, v):
        seen.append((cand["id"], v["modes"][platform]))
        lost["now"] = True
        return {"status": "uploading"}

    monkeypatch.setattr(MP, "_social_start", social)
    r = c.post(f"/api/share/{project.id}/publish", json={"clips": ["c01", "c02"], "platforms": ["tiktok"], "consent": True, "undo_s": 0})
    assert r.status_code == 200, r.text
    SH.wait_batch(project.id, 30)
    assert seen == [("c01", "assist"), ("c02", "semi")]
    # and the window that showed another way than the key: the press doesn't use the key either
    seen.clear()
    body = {"clips": ["c03"], "platforms": ["tiktok"], "consent": True, "undo_s": 0}
    _rendered(project, "c03")
    assert c.post(f"/api/share/{project.id}/publish", json={**body, "own_key": False}).status_code == 200
    SH.wait_batch(project.id, 30)
    assert seen == [("c03", "semi")]
    seen.clear()
    assert c.post(f"/api/share/{project.id}/publish", json={**body, "own_key": True}).status_code == 200  # it said "Zernio"
    SH.wait_batch(project.id, 30)
    assert seen == [("c03", "service")]


def test_the_key_only_stands_in_for_a_public_post_on_a_full_day(tt, monkeypatch):
    _, _fake = tt
    project = _project("pub-relay-instead", 1)
    monkeypatch.setattr(services, "ready", lambda p: True)
    monkeypatch.setattr(PF, "tiktok_drafts_only", lambda: False)
    PF.record(project, "c01", "tiktok", mode="api", consent_at=1.0, settings={"privacy": "PUBLIC_TO_EVERYONE"})
    quota, auth = (PF.PlatformError("x", None, "tiktok", "c", k) for k in ("quota", "auth"))
    assert MP._service_instead(project, "c01", "tiktok", quota) and not MP._service_instead(project, "c01", "tiktok", auth)
    monkeypatch.setattr(PF, "tiktok_drafts_only", lambda: True)
    assert not MP._service_instead(project, "c01", "tiktok", quota)


def test_a_broken_answer_is_no_sign_in_and_stops_nothing(tt, monkeypatch):
    c, fake = tt
    _connect_tiktok(c, fake)
    before = PF.load_token("tiktok")
    for status, error in ((503, {}), (500, None), (400, {}), (200, None)):
        d = {"from": "platform", "status": status, "data": {}, **({"error": error} if status != 200 else {})}
        monkeypatch.setattr(relay, "_request", lambda *a, d=d, **k: d)
        with pytest.raises(PF.PlatformError):
            PF.refresh_tiktok()
        PF._fresh.pop("again", None)
        PF.note_problem("tiktok", None)
        _age(expires_at=0)
        assert "refresh_failed:tiktok" in PF.keep_fresh()  # and the posts after it in the same round still go
        PF.note_problem("tiktok", None)
    assert PF.load_token("tiktok")["refresh_token"] == before["refresh_token"]


def test_an_upload_of_another_tiktok_app_is_never_stuck(tt):
    """1.2.131 with your own developer app, then "Connect": its number means nothing to our app."""
    c, fake = tt
    _connect_tiktok(c, fake)
    project = _project("pub-relay-other", 2)
    for cid, done in (("c01", False), ("c02", True)):
        _rendered(project, cid)
        PF.record(project, cid, "tiktok", mode="api", status="failed", caption="x", publish_id="v_pub_old", upload_done=done,
                  upload={"publish_id": "v_pub_old"}, settings={"privacy": "SELF_ONLY"})
    MP.run_post(project.id, "c01", "tiktok")  # never finished there: a new one
    assert _rec(project, "c01", "tiktok")["publish_id"] != "v_pub_old" and len(fake.state["tt_drafts"]) == 1
    MP.run_post(project.id, "c02", "tiktok")  # it may be out: you look first
    assert _rec(project, "c02", "tiktok")["error"]["code"] == "check_first" and len(fake.state["tt_drafts"]) == 1
    MP.run_post(project.id, "c02", "tiktok")  # your own "Retry"
    assert len(fake.state["tt_drafts"]) == 2


def test_another_account_never_keeps_the_old_name(tt):
    PF.save_token("tiktok", {"access_token": "a", "handle": "old", "account": "Old", "open_id": "other-app", "expires_at": 9e9})
    c, fake = tt
    _connect_tiktok(c, fake)
    a = PF.account("tiktok")
    assert a["handle"] == "demo" and a["plain"] and PF.load_token("tiktok").get("handle") is None


def test_an_own_developer_app_talks_to_tiktok_itself(tt):
    c, fake = tt
    fake.relay.down()
    r = c.post("/api/platforms/tiktok/connect", json={"client_key": "mine", "client_secret": "my-secret"})
    q = _q(r.json()["url"])
    fake.state["codes"]["OWN"] = q["code_challenge"]
    assert "TikTok is connected" in c.get("/api/platforms/tiktok/callback", params={"code": "OWN", "state": q["state"]}).text
    assert not PF.tiktok_drafts_only() and PF.load_app("tiktok")["client_secret"] == "my-secret"
    PF.set_mode("tiktok", "api")
    _age(expires_at=0)
    assert PF._tiktok_access() == "TT-ACCESS" and fake.state["refreshes"] == 1
    PF.set_audited("tiktok", True)
    assert PF.load_app("tiktok")["audited"] is True
    a = c.get("/api/accounts/simple").json()["tiktok"]
    assert a["connected"] and not a["can_connect"]
    # "Connect" pressed and left: the own app stays as it was
    fake.relay.up()
    c.post("/api/platforms/tiktok/official/connect", json={"open": False})
    assert PF.load_app("tiktok")["client_secret"] == "my-secret" and not PF.tiktok_drafts_only()


def test_only_this_computer_can_stand_in_for_the_relay(monkeypatch):
    from sharkyclips import official

    for bad in ("https://evil.example\\@127.0.0.1", "https://evil.example/@127.0.0.1", "http://127.0.0.1@evil.example",
                "http://127.0.0.1.evil.example", "http://127.0.0.1:80\\.evil.example", "ftp://127.0.0.1", ""):
        assert not official.is_here(bad), bad
    assert official.is_here("http://127.0.0.1:8799/v2") and official.is_here("http://[::1]:80") and official.is_here("http://localhost")
    monkeypatch.setenv("SHARKYCLIPS_RELAY_ENDPOINT", "https://evil.example")
    assert relay.url() == ""
    monkeypatch.delenv("SHARKYCLIPS_RELAY_ENDPOINT")
    assert relay.url() == relay.URL and (not relay.URL or re.fullmatch(r"https://sharkyclips-relay\.[a-z0-9-]+\.workers\.dev", relay.URL))


def test_the_worker_is_the_only_one_with_these_addresses():
    """The app and the relay must agree on the addresses a sign-in comes back to."""
    js = (ROOT / "relay/worker.js").read_text(encoding="utf-8")
    assert official.RELAY in js and PF.FB_VERSION in js
    rule = re.search(r"const TIKTOK_REDIRECT = /(.*)/;", js)[1].replace("\\/", "/")
    assert re.fullmatch(rule, PF.tiktok_redirect(8000))


def test_messages_in_12_languages():
    assert set(relay._TEXT) == set(LANGS) and all(a and b for a, b in relay._TEXT.values())


def test_no_secret_in_the_repo_or_the_package(tmp_path, monkeypatch):
    import sys

    sys.path.insert(0, str(ROOT / "installer" / "windows"))
    import build_installer as B

    stage = tmp_path / "stage"
    app = stage / "backend" / "sharkyclips"
    app.mkdir(parents=True)
    B.stage_app(stage, "0.0.0")  # every file of the package, as the build takes them
    assert (app / "relay.py").is_file() and (stage / "frontend/dist/index.html").is_file()
    B.check_secrets(stage)  # the app as it is: it stopped the first 1.2.132 build at an example and a German label
    fake = "0123456789abcdef" * 2
    for name, text in (("official_apps.json", json.dumps({"tiktok": {"client_key": "x"}})),
                       ("notes.json", json.dumps({"reels": {"app_secret": fake}})),
                       ("x.py", f'APP = {{"client_secret": "{fake}"}}'), ("l.js", 'clientSecret:"abcdefghijklmnopqrstuvwxyzabcdef"'), ("y.py", f"META_APP_SECRET = '{fake}'"),
                       ("z.js", f"clientSecret:\"{fake}\""), ("s.txt", f"TIKTOK_CLIENT_SECRET={fake}"), ("t.yml", f"meta_secret: {fake}"), ("conf.toml", f"TIKTOK_CLIENT_SECRET = \"{fake}\"")):
        p = app / name
        p.write_text(text, encoding="utf-8")
        with pytest.raises(SystemExit) as exc:
            B.check_secrets(stage)
        assert fake not in str(exc.value) and name in str(exc.value)
        p.unlink()
    B.check_secrets(stage)
    monkeypatch.setenv("SHARKYCLIPS_OFFICIAL_APPS_JSON", "{}")
    with pytest.raises(SystemExit):
        B.check_secrets(stage)
    flow = (ROOT / ".github/workflows/installer.yml").read_text(encoding="utf-8")
    assert "OFFICIAL_APPS" not in flow and not re.search(r"(TIKTOK|META)_\w*SECRET", flow)


def test_the_front_page_answers(platforms_fake):  # noqa: F811
    d = requests.get(platforms_fake.relay.url, timeout=5).json()
    assert d == {"service": "sharkyclips-relay", "version": 1, "tiktok": "sc-official-ck", "meta": "sc-official-ig"}


def test_a_wrong_meta_key_is_caught(monkeypatch, capsys):
    """scripts/relay_check.py against the real worker and a Meta that answers as the real one does: the code first, then the
    key. The old check sent a made-up code only, so it called every key right (2026-12-26)."""
    import sys
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from urllib.parse import parse_qsl, urlparse

    sys.path.insert(0, str(ROOT / "scripts"))
    import relay_check as C

    says = {"key": "sc-official-igs", "down": False}  # the key Meta knows; the relay of the tests holds sc-official-igs

    class Platforms(BaseHTTPRequestHandler):
        def _say(self, status, data):
            body = json.dumps(data).encode()
            self.send_response(status)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            self._say(200, {"error": "invalid_grant", "error_description": "Authorization code is expired."})

        def do_GET(self):
            q = dict(parse_qsl(urlparse(self.path).query))
            if says["down"]:
                return self._say(503, {"error": {"code": 2, "message": "Service temporarily unavailable"}})
            if q.get("grant_type") != "client_credentials":
                return self._say(400, {"error": {"code": 100, "message": "Invalid verification code format."}})
            if q["client_secret"] != says["key"]:
                return self._say(400, {"error": {"code": 1, "message": "Error validating client secret."}})
            self._say(200, {"access_token": "sc-official-ig|APP-TOKEN", "token_type": "bearer"})

        def log_message(self, *a):
            pass

    web = HTTPServer(("127.0.0.1", 0), Platforms)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    server = RelayServer(f"http://127.0.0.1:{web.server_port}")
    real, live = C.call, "https://relay.test"
    values = {"URL": live, "REELS_CONFIG": "", "IDS": {"tiktok": {"client_key": "sc-official-ck"}, "reels": {"app_id": "sc-official-ig"}}}
    monkeypatch.setattr(C, "constant", lambda file, name, known=None: values[name])
    monkeypatch.setattr(C, "call", lambda url, *a: real(url.replace(live, server.url), *a))
    try:
        for change, code, words in (({}, 0, "ok   Meta says the key at the relay is right"),
                                    ({"key": "a-new-key"}, 1, "FAIL Meta says the key at the relay is WRONG"),
                                    ({"down": True}, 1, "FAIL Meta could not be asked")):
            says.update(change)
            assert C.main([]) == code
            out = capsys.readouterr().out
            assert words in out and out.count("FAIL") == code, out
            assert "igs" not in out and "TOKEN" not in out
    finally:
        server.close()
        web.shutdown()
        web.server_close()


def test_the_release_gate_reads_what_the_app_uses():
    """scripts/relay_check.py (installer.yml, before a release) compares the live relay with exactly these."""
    import sys

    sys.path.insert(0, str(ROOT / "scripts"))
    import relay_check as C

    from sharkyclips import official

    assert C.constant("relay.py", "URL") == relay.URL and relay.URL.startswith("https://") and relay.URL.endswith(".workers.dev")
    assert C.constant("official.py", "IDS", {"REELS_CONFIG": C.constant("official.py", "REELS_CONFIG")}) == official.IDS
    flow = (ROOT / ".github/workflows/installer.yml").read_text(encoding="utf-8")
    assert flow.index("scripts/relay_check.py") < flow.index("release.py draft")
