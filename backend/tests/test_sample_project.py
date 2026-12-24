"""1.2.78: the built-in sample project (a result without a video of your own) is quick and never posted."""

from __future__ import annotations

import json

import pytest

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
