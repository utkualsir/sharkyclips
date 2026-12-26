"""1.2.133 (#51): "Post" was pressed in TikTok Studio, but its list never showed the video. It may be out:
SharkyClips never calls it "not shared", never posts it again by itself, and Retry looks once more first."""

from __future__ import annotations

import pytest

from sharkyclips import config, easy, platforms as PF, tiktok_browser as TB
from sharkyclips.web import multipost as MP, share, shareevents

ROW = {"found": True, "scheduled": False, "href": "https://www.tiktok.com/@me/video/1", "text": "x"}


@pytest.fixture
def lost(monkeypatch):
    """A clip whose "Post" was pressed; .rows = what TikTok's list says, .posts = what was posted."""
    from test_multipost import _rendered
    from test_publishing import _clean_projects, _project

    class S:
        rows: list = []
        posts: list = []
        jobs: list = []

    S.rows, S.posts, S.jobs = [], [], []
    before = config.get("platform_modes")
    config.update(platform_modes={"tiktok": "browser"})

    def find(titles):
        r = S.rows.pop(0) if S.rows else {"found": False}
        if isinstance(r, Exception):
            raise r
        return [r]

    monkeypatch.setattr(TB, "ready", lambda: True)
    monkeypatch.setattr(TB, "find_posts", find)
    monkeypatch.setattr(TB, "post", lambda *a, **kw: S.posts.append(a) or {
        "status": "published", "url": "https://www.tiktok.com/@me/video/2", "row": "x", "username": "me"})
    monkeypatch.setattr(MP, "submit", lambda pid, cid, plat: S.jobs.append((cid, plat)) or type("J", (), {
        "status": "queued", "blocked": False, "id": "j1"})())
    S.project = _project("look-first", 1)
    _rendered(S.project, "c01")
    PF.record(S.project, "c01", "tiktok", mode="browser", status="processing", caption="Huge play 1", submitted_at=1.0)
    yield S
    config.update(platform_modes=before)
    _clean_projects()


def rec(s) -> dict:
    return MP._rec(s.project, "c01", "tiktok")


def give_up(s) -> None:
    for _ in range(3):
        MP._browser_verify(s.project, "c01", rec(s))


def test_it_is_not_called_not_shared(lost):
    give_up(lost)
    r = rec(lost)
    assert r["status"] == "failed" and r["error"]["code"] == "check_first"
    assert "may already be there" in r["error"]["message"] and "only if the video isn't there" in r["error"]["hint"]
    n = easy.notices()["items"][-1]
    assert "not shared" not in n["title"] and "may already be there" in n["body"], n
    assert n.get("user_fix") is True, "nothing to report: it is a look at your account"
    assert set(shareevents.LOOK_TEXT) == set(shareevents.TEXT)


@pytest.mark.parametrize("code", ["check_first", "not_found"], ids=["now", "saved by an older version"])
def test_share_and_retry_all_leave_it_alone(lost, code):
    give_up(lost)
    PF.record(lost.project, "c01", "tiktok", error={**rec(lost)["error"], "code": code})
    assert share.retry(lost.project, ["c01"]) == {"done": [], "errors": []}
    cand = {"id": "c01", "start": 1.0, "end": 6.0}
    assert MP._social_start(lost.project, cand, "tiktok", None, {})["skipped"] is True
    assert lost.jobs == [] and lost.posts == []


def retry_and_run(s) -> dict:
    MP.retry(s.project, "c01", "tiktok")
    assert s.jobs == [("c01", "tiktok")]
    return MP._run_browser(s.project, "c01", s.project.dir / "source.mp4", rec(s), None)


def test_your_retry_finds_it_after_all_and_posts_nothing(lost):
    give_up(lost)
    lost.rows = [ROW]
    assert retry_and_run(lost)["status"] == "published" and lost.posts == []
    assert rec(lost)["url"] == ROW["href"] and not rec(lost).get("error")


def test_your_retry_cannot_look_and_posts_nothing(lost):
    give_up(lost)
    lost.rows = [TB.Blocked("captcha", "TikTok shows a CAPTCHA.")]
    assert retry_and_run(lost)["status"] == "failed" and lost.posts == []
    assert rec(lost)["error"]["code"] == "check_first"


def test_your_retry_posts_once_when_it_really_is_not_there(lost):
    give_up(lost)
    assert retry_and_run(lost)["status"] == "published" and len(lost.posts) == 1


def test_an_ordinary_failure_is_retried_as_before(lost):
    PF.record(lost.project, "c01", "tiktok", status="failed", submitted_at=None, error={"message": "no", "kind": "fatal"})
    lost.rows = [AssertionError("nothing to look up")]
    assert retry_and_run(lost)["status"] == "published" and len(lost.posts) == 1
