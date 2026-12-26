"""1.2.133 (#51): "Post" was pressed in TikTok Studio, but its list never showed the video. It may be out:
SharkyClips never calls it "not shared", never posts it again by itself, and Retry looks once more first."""

from __future__ import annotations

import uuid

import pytest

from sharkyclips import config, easy, platforms as PF, tiktok_browser as TB
from sharkyclips.errors import SharkyClipsError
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
    before, language = config.get("platform_modes"), config.get("ui_language")
    config.update(platform_modes={"tiktok": "browser"}, ui_language="en")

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
    S.project = _project(f"look-first-{uuid.uuid4().hex[:8]}", 1)  # (its own: a clip shared in another test counts as shared)
    _rendered(S.project, "c01")
    PF.record(S.project, "c01", "tiktok", mode="browser", status="processing", caption="Huge play 1", submitted_at=1.0)
    yield S
    config.update(platform_modes=before, ui_language=language)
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


def test_the_board_offers_the_look_instead_of_a_button_that_does_nothing(lost):
    """"Try again" of the board leaves such a post alone, so its card must show TikTok's own button."""
    give_up(lost)
    card = next(c for c in share.board(lost.project)["clips"] if c["id"] == "c01")
    assert card["status"]["kind"] == "failed"
    assert [(f["platform"], f["look"]) for f in card["status"]["failed"]] == [("tiktok", True)]
    PF.record(lost.project, "c01", "tiktok", status="failed", submitted_at=None, error={"message": "no", "kind": "fatal"})
    card = next(c for c in share.board(lost.project)["clips"] if c["id"] == "c01")
    assert [f["look"] for f in card["status"]["failed"]] == [False]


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


# ------------------------------------------------------------------ nothing on the way may forget "it may be out"


def test_a_retry_that_stops_before_the_look_still_has_to_look(lost, monkeypatch):
    """Your Retry failed on something else first (a swear still heard): "Retry all", Share and a second Retry must not post."""
    give_up(lost)
    MP.retry(lost.project, "c01", "tiktok")

    def held(*a):
        raise SharkyClipsError("A swear in this clip is still heard.", "Listen to the clip.")

    monkeypatch.setattr(MP, "_file_for", held)
    with pytest.raises(SharkyClipsError):
        MP.run_post(lost.project.id, "c01", "tiktok")
    assert rec(lost)["error"]["message"].startswith("A swear"), "the message is about what happened now"
    lost.jobs.clear()
    assert share.retry(lost.project, ["c01"]) == {"done": [], "errors": []}
    for mode in ("browser", "semi", "service"):
        assert MP._social_start(lost.project, CAND, "tiktok", None, {"modes": {"tiktok": mode}})["skipped"] is True
    assert lost.jobs == [] and lost.posts == []
    lost.rows = [ROW]
    assert retry_and_run(lost)["status"] == "published" and lost.posts == []


CAND = {"id": "c01", "start": 1.0, "end": 6.0}


def _cancel_after_post(s, monkeypatch) -> None:
    PF.record(s.project, "c01", "tiktok", status="preparing", submitted_at=None, cleared=True, error=None)

    def post(*a, on_submit, **kw):
        s.posts.append(a)
        on_submit()
        raise MP.JobCancelled()  # TB.post's next step sees your Cancel

    monkeypatch.setattr(TB, "post", post)
    monkeypatch.setattr(MP, "_file_for", lambda p, *a: p.dir / "source.mp4")
    monkeypatch.setattr(MP, "_fit", lambda p, c, t, f: f)
    with pytest.raises(MP.JobCancelled):
        MP.run_post(s.project.id, "c01", "tiktok")


def test_a_cancel_after_post_was_pressed_is_too_late(lost, monkeypatch):
    _cancel_after_post(lost, monkeypatch)
    assert rec(lost)["status"] == "failed" and rec(lost)["error"]["code"] == "check_first"
    assert MP._social_start(lost.project, CAND, "tiktok", None, {})["skipped"] is True
    assert len(lost.posts) == 1 and lost.jobs == []


def test_undo_of_a_share_after_post_was_pressed(lost, monkeypatch):
    PF.record(lost.project, "c01", "tiktok", status="uploading", submitted_at=5.0, error=None)
    monkeypatch.setattr(MP, "active_job", lambda *a: None)
    share.unschedule(lost.project, ["c01"])
    assert rec(lost)["status"] == "failed" and rec(lost)["error"]["code"] == "check_first"


def test_a_cancelled_post_of_an_older_version_is_looked_up_too(lost):
    PF.record(lost.project, "c01", "tiktok", status="cancelled", submitted_at=5.0, error=None)
    assert MP._social_start(lost.project, CAND, "tiktok", None, {"modes": {"tiktok": "browser"}})["skipped"] is True
    assert rec(lost)["error"]["code"] == "check_first" and lost.jobs == []


def test_a_cancel_before_post_was_pressed_is_a_cancel(lost, monkeypatch):
    PF.record(lost.project, "c01", "tiktok", status="uploading", submitted_at=None, error=None)
    monkeypatch.setattr(MP, "active_job", lambda *a: None)
    share.unschedule(lost.project, ["c01"])
    assert rec(lost)["status"] == "cancelled"


def test_a_deleted_project_does_not_forget_it(lost):
    from sharkyclips import trash

    PF.record(lost.project, "c01", "tiktok", status="uploading", submitted_at=5.0, error=None)
    trash._stop_posts(lost.project, ["c01"])
    assert rec(lost)["error"]["code"] == "check_first"
