"""1.2.131 "Send to TikTok as a draft": TikTok's inbox upload (video.upload). The video lands in the user's TikTok inbox
and the user posts it there; SharkyClips never calls it shared before TikTok says so."""

from __future__ import annotations

import json
import re
import time

import pytest

from sharkyclips import official, platforms as PF
from sharkyclips.web import multipost as MP, share as SH, shareevents
from test_multipost import _client, _rec, _rendered
from test_one_click_publish import _connect_tiktok, platforms_fake  # noqa: F401
from test_publishing import _idle, _project, _wait, cfg  # noqa: F401
from test_share_truth import SRC

LANGS = ("en", "tr", "es", "pt", "de", "fr", "hu", "ru", "ar", "zh", "ja", "pl")


@pytest.fixture
def tt(platforms_fake, monkeypatch):  # noqa: F811
    monkeypatch.setenv("SHARKYCLIPS_OFFICIAL_API", "tiktok")
    monkeypatch.setenv("SHARKYCLIPS_OFFICIAL_AUDITED", "tiktok")  # drafts next to posts; before the audit: test_relay.py
    platforms_fake.state["privacy_options"] = ["PUBLIC_TO_EVERYONE", "SELF_ONLY"]
    c = _client()
    _connect_tiktok(c, platforms_fake)
    return c, platforms_fake


def _send(c, project, cid="c01", **body):
    return c.post(f"/api/publish/{project.id}/{cid}", json={"platforms": ["tiktok"], "when": "now", "tiktok": {"draft": True}, **body})


def _done(project, cid="c01"):
    _wait(lambda: _rec(project, cid, "tiktok").get("status") in ("drafted", "published", "failed"), 60)
    _wait(_idle, 30)
    return _rec(project, cid, "tiktok")


def test_a_draft_goes_to_the_inbox_and_is_never_called_shared(tt):
    from sharkyclips import history

    c, fake = tt
    project = _project("pub-tt-draft", 2)
    _rendered(project, "c01")
    fake.state["tt_processing_polls"] = 1
    r = _send(c, project)  # no privacy, no music confirmation: TikTok asks for both when the draft is posted
    assert r.status_code == 200, r.text
    rec = _done(project)
    assert rec["status"] == "drafted" and not rec.get("url") and not rec.get("posted_at") and not rec["consent_at"], rec
    assert fake.state["tiktok_posts"] == [] and len(fake.state["tt_drafts"]) == 1
    sent = fake.state["tt_drafts"][0]
    parts = fake.state["tiktok_uploads"][sent["id"]]
    assert set(sent) == {"id", "source_info"} and sum(p["len"] for p in parts) == sent["source_info"]["video_size"]
    # the board: waiting for you, not shared, not ticked for the next share, no wrong "live" anywhere
    card = next(x for x in c.get(f"/api/share/{project.id}").json()["clips"] if x["id"] == "c01")
    assert card["posts"]["tiktok"]["status"] == "drafted" and not card["posts"]["everywhere"]
    assert card["status"]["kind"] == "scheduled" and card["status"]["shared"] == [] and not card["checked"]
    assert card["status"]["planned"] == [{"platform": "tiktok", "at": None, "by_hand": False, "draft": True}]
    assert not (history.shared_clips(project).get("c01") or {}).get("tiktok")
    # pressed again: nothing goes twice
    assert _send(c, project).json()["results"]["tiktok"]["skipped"]
    assert c.post(f"/api/publish/{project.id}/c01/retry/tiktok").status_code >= 400
    assert len(fake.state["tt_drafts"]) == 1


def test_posted_in_tiktok_later_becomes_shared(tt):
    c, fake = tt
    project = _project("pub-tt-draft2", 2)
    _rendered(project, "c01")
    _send(c, project)
    rec = _done(project)
    polls = fake.state["status_polls"]
    assert not any("draft_posted" in a for a in MP.tick()) and fake.state["status_polls"] == polls  # asked only now and then
    PF.record(project, "c01", "tiktok", checked_at=time.time() - 9999)
    assert not any("draft_posted" in a for a in MP.tick()) and _rec(project, "c01", "tiktok")["status"] == "drafted"
    fake.state["tt_drafts_posted"] = [rec["publish_id"]]
    PF.record(project, "c01", "tiktok", checked_at=time.time() - 9999)
    assert any("draft_posted" in a for a in MP.tick())
    assert _rec(project, "c01", "tiktok")["status"] == "published"


def test_five_waiting_drafts_say_so_and_are_not_tried_again(tt):
    c, fake = tt
    fake.state["tt_drafts"] = [{"id": f"v_inbox_old{i}"} for i in range(5)]
    project = _project("pub-tt-draft3", 2)
    _rendered(project, "c01")
    _send(c, project)
    rec = _done(project)
    assert rec["status"] == "failed" and (rec["error"]["message"], rec["error"]["hint"]) == PF.DRAFTS_FULL
    assert not rec["next_try_at"] and rec["error"]["kind"] == "fatal"
    rule = re.search(r'\[/(.*tiktok)/i, "tt_drafts"\]', (SRC / "plainerror.ts").read_text(encoding="utf-8")).group(1)
    assert re.search(rule, PF.DRAFTS_FULL[0], re.I)


def test_without_the_permission_there_is_no_draft_and_the_questions_stay(tt):
    c, fake = tt
    PF.save_token("tiktok", {**PF.load_token("tiktok"), "scope": "user.info.basic,video.publish"})
    project = _project("pub-tt-draft4", 2)
    _rendered(project, "c01")
    r = _send(c, project)
    assert r.status_code == 400 and not fake.state.get("tt_drafts") and not fake.state["tiktok_posts"]
    v = c.get(f"/api/publish/{project.id}/c01?platforms=tiktok").json()
    assert v["tiktok"]["can_draft"] is False and v["tiktok"]["draft"] is False
    assert any(p["code"] == "privacy_missing" for p in v["problems"])


@pytest.mark.parametrize("first,then", [(False, True), (True, False)])
def test_changing_your_mind_never_goes_on_with_the_old_kind(tt, monkeypatch, first, then):
    """The upload broke off, then you switched draft <-> post: the unfinished upload of the old kind is left behind."""
    import requests

    c, fake = tt
    project = _project(f"pub-tt-mind{int(first)}", 2)
    _rendered(project, "c01")
    real = PF.tiktok_send
    monkeypatch.setattr(PF, "tiktok_send", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("gone")))
    choice = {"privacy": "PUBLIC_TO_EVERYONE"}
    _send(c, project, consent=True, tiktok={**choice, "draft": first})
    assert _done(project)["status"] == "failed"
    monkeypatch.setattr(PF, "tiktok_send", real)
    _send(c, project, consent=True, tiktok={**choice, "draft": then})
    assert _done(project)["status"] == ("drafted" if then else "published")
    old = fake.state["tiktok_posts" if then else "tt_drafts"]
    assert len(old) == 1 and old[0]["id"] not in fake.state["tiktok_uploads"]


def test_a_draft_never_becomes_a_public_post_through_the_own_key(tt, monkeypatch):
    from sharkyclips import services

    monkeypatch.setattr(services, "ready", lambda p: True)
    project = _project("pub-tt-draft5", 2)
    PF.record(project, "c01", "tiktok", status="uploading", consent_at=1.0, settings={"privacy": "PUBLIC_TO_EVERYONE", "draft": True})
    exc = PF.api_error("tiktok", "x", None, "access_token_invalid", 401)
    assert not MP._service_instead(project, "c01", "tiktok", exc)
    PF.record(project, "c01", "tiktok", settings={"privacy": "PUBLIC_TO_EVERYONE", "draft": False})
    assert not MP._service_instead(project, "c01", "tiktok", exc)  # 1.2.132: nor a post


def test_the_share_board_plans_a_draft_without_the_music_confirmation(tt):
    c, fake = tt
    project = _project("pub-tt-draft6", 2)
    for cid in ("c01", "c02"):
        _rendered(project, cid)
    MP.save_clip_store(project, "c01", tiktok={"draft": True})
    MP.save_clip_store(project, "c02", tiktok={"privacy": "SELF_ONLY"})
    one = c.post(f"/api/share/{project.id}/plan", json={"clips": ["c01"], "platforms": ["tiktok"]}).json()
    assert not one["needs_consent"] and one["problems"] == 0 and one["rows"][0]["platforms"][0]["draft"]
    both = c.post(f"/api/share/{project.id}/plan", json={"clips": ["c01", "c02"], "platforms": ["tiktok"]}).json()
    assert both["needs_consent"]  # the other clip is a real post
    r = c.post(f"/api/share/{project.id}/publish", json={"clips": ["c01"], "platforms": ["tiktok"]})
    assert r.status_code == 200, r.text
    SH.wait_batch(project.id)
    assert _done(project)["status"] == "drafted" and not fake.state["tiktok_posts"]
    # deleted in TikTok: "Share it again" makes the clip free, then it can really be posted
    c.post(f"/api/share/{project.id}/unschedule", json={"clips": ["c01"]})
    assert MP.clip_states(project, "c01")["tiktok"]["status"] == "idle"
    _send(c, project, consent=True, tiktok={"draft": False, "privacy": "SELF_ONLY"})
    assert _done(project)["status"] == "published" and len(fake.state["tt_drafts"]) == 1


def test_approved_is_not_audited(monkeypatch):
    monkeypatch.delenv("SHARKYCLIPS_OFFICIAL_API", raising=False)
    monkeypatch.setenv("SHARKYCLIPS_OFFICIAL_APPS", "")
    monkeypatch.setitem(official.IDS, "tiktok", {"client_key": "k"})
    assert official.enabled("tiktok") and not official.audited("tiktok")  # everybody connects, only drafts go


def test_words_in_12_languages():
    assert set(shareevents.DRAFT_TEXT) == set(LANGS)
    for lang in LANGS:
        text = (SRC / f"i18n/locales/{lang}.ts").read_text(encoding="utf-8")
        got = {k: json.loads(v) for k, v in re.findall(r'"(mp\.tt_draft|mp\.tt_draft_hint|mp\.st_drafted)": (".*"),', text)}
        assert len(got) == 3 and "TikTok" in got["mp.tt_draft"] and got["mp.st_drafted"] == shareevents.DRAFT_TEXT[lang][0], lang
    tr = (SRC / "i18n/locales/tr.ts").read_text(encoding="utf-8")
    assert "\"TikTok'a taslak gönder\"" in tr and "Video TikTok gelen kutunuza gider, son adım sizde." in tr and '"Taslak gönderildi"' in tr


def test_the_key_window_changes_only_tiktok(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(SRC.parents[1] / "docs/platform-approval"))
    import consent_windows as W

    f = tmp_path / "official_apps.json"
    f.write_text(json.dumps({"reels": {"app_id": "1", "app_secret": "2"}}), encoding="utf-8")
    assert W.check("sbkey000001", "secret000001") is None
    assert W.check("", "secret000001") and W.check("same00000001", "same00000001") and W.check("a b c d e f", "secret000001")
    W.save(f, "sbkey000001", "secret000001")
    data = json.loads(f.read_text(encoding="utf-8"))
    assert data == {"reels": {"app_id": "1", "app_secret": "2"},
                    "tiktok": {"client_key": "sbkey000001", "client_secret": "secret000001"}}
    f.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError):
        W.save(f, "sbkey000001", "secret000001")
    assert f.read_text(encoding="utf-8") == "{broken"  # never replaced
    assert "secret000001" not in "".join(capsys.readouterr())


def test_signed_out_a_ticked_draft_is_prepared_and_never_goes_through_the_own_key(tt, monkeypatch):
    """The tick is on the clip, TikTok's sign-in is gone and a Zernio key works: "Share" must not post it publicly."""
    from sharkyclips.web import servicepost

    c, fake = tt
    project = _project("pub-tt-draft6", 2)
    _rendered(project, "c01")
    MP.save_clip_store(project, "c01", tiktok={"draft": True})
    monkeypatch.setattr(PF, "mode", lambda p: "service" if p == "tiktok" else "semi")
    monkeypatch.setattr(PF, "tiktok_can_draft", lambda: False)
    monkeypatch.setattr(PF, "official_connected", lambda p: False)
    monkeypatch.setattr(servicepost, "run", lambda *a, **k: pytest.fail("sent through the own key"), raising=False)
    plan = SH.plan(project, {"clips": ["c01"], "platforms": ["tiktok"]})
    assert plan["rows"][0]["platforms"][0]["by_hand"] and not plan["tiktok_line"]
    r = c.post(f"/api/publish/{project.id}/c01", json={"platforms": ["tiktok"], "when": "now", "consent": True})
    assert r.status_code == 200, r.text
    assert _rec(project, "c01", "tiktok")["mode"] in MP.OWN_WAY
    # without the tick the own key stays the way
    MP.save_clip_store(project, "c02", tiktok={"draft": False})
    assert SH.plan(project, {"clips": ["c02"], "platforms": ["tiktok"]})["rows"][0]["platforms"][0]["mode"] == "service"


def test_a_stopped_draft_then_a_real_post_is_really_posted(tt):
    """TikTok already has the draft in the inbox: "post it" is a new upload, never answered with "Draft sent"."""
    c, fake = tt
    project = _project("pub-tt-draft7", 2)
    _rendered(project, "c01")
    _send(c, project)
    assert _done(project)["status"] == "drafted"
    PF.record(project, "c01", "tiktok", status="failed", error=None)  # the network broke off while TikTok was still at it
    _send(c, project, consent=True, tiktok={"draft": False, "privacy": "SELF_ONLY"})
    assert _done(project)["status"] == "published" and len(fake.state["tiktok_posts"]) == 1


def test_a_stopped_draft_sent_again_is_the_new_video(tt):
    c, fake = tt
    project = _project("pub-tt-draft10", 2)
    _rendered(project, "c01")
    _send(c, project)
    first = _done(project)["publish_id"]
    PF.record(project, "c01", "tiktok", status="cancelled", error=None)  # you pressed Stop, then cut the clip differently
    _send(c, project)
    assert _done(project)["status"] == "drafted" and len(fake.state["tt_drafts"]) == 2
    assert _rec(project, "c01", "tiktok")["publish_id"] != first


def test_retry_follows_a_draft_tick_made_after_the_failure(tt, monkeypatch):
    c, fake = tt
    project = _project("pub-tt-draft8", 2)
    _rendered(project, "c01")
    real = PF.tiktok_init
    monkeypatch.setattr(PF, "tiktok_init", lambda *a, **k: (_ for _ in ()).throw(PF.PlatformError("no", None, "tiktok", "x", "fatal")))
    _send(c, project, consent=True, tiktok={"draft": False, "privacy": "SELF_ONLY"})
    assert _done(project)["status"] == "failed"
    monkeypatch.setattr(PF, "tiktok_init", real)
    MP.save_clip_store(project, "c01", tiktok={"draft": True})
    assert c.post(f"/api/publish/{project.id}/c01/retry/tiktok").status_code == 200
    assert _done(project)["status"] == "drafted" and not fake.state["tiktok_posts"]


def test_a_draft_next_to_a_shared_post_can_be_freed_alone(tt):
    c, fake = tt
    project = _project("pub-tt-draft9", 2)
    _rendered(project, "c01")
    _send(c, project)
    assert _done(project)["status"] == "drafted"
    PF.record(project, "c01", "reels", status="published", url="https://example.invalid/r")
    assert c.post(f"/api/publish/{project.id}/c01/unplan/tiktok").status_code == 200
    assert _rec(project, "c01", "tiktok")["status"] == "idle" and _rec(project, "c01", "reels")["status"] == "published"
    assert 'publishApi.unplan(pid, c.id, p)' in (SRC / "pages/ShareClips.tsx").read_text(encoding="utf-8")
