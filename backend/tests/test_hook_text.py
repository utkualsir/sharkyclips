"""The words on the picture in the first seconds (titles/hooktext.py): never the raw talk, never what the captions show."""

from __future__ import annotations

import pytest

from sharkyclips import config
from sharkyclips.clips import ClipOptions, clip_text
from sharkyclips.project import Project, write_json_atomic
from sharkyclips.titles import hooktext
from sharkyclips.titles.plain import NUMBERED

SAID = "yes okay so I was walking there and then the whole team came at me from behind".split()


def _project(pid: str, words=SAID, lang: str = "en", content: str = "en") -> Project:
    p = Project(pid, config.workspace_dir() / pid)
    p.dir.mkdir(parents=True, exist_ok=True)
    ws = [{"start": 10 + i * 0.4, "end": 10.35 + i * 0.4, "word": w, "probability": 0.9} for i, w in enumerate(words)]
    write_json_atomic(p.transcript_path, {"language": lang, "segments": [
        {"start": 10.0, "end": ws[-1]["end"], "text": " ".join(words), "words": ws}]})
    write_json_atomic(p.meta_path, {"id": pid, "title": "x", "mode": "gaming", "content_language": content, "duration": 60})
    return p


def _cand(**kw) -> dict:
    return {"id": "c01", "start": 10.0, "end": 30.0, "peak": 15.0, "rank": 1, "reasons": [], "text": " ".join(SAID), **kw}


def _hook(p, cand, **o) -> str:
    return clip_text(p, cand, ClipOptions.from_dict(o))[2]


def test_no_event_no_hook_never_the_raw_talk():
    assert _hook(_project("hook-none"), _cand()) == ""
    assert _hook(_project("hook-loud"), _cand(reasons=[{"code": "loudness_spike", "t": 15.0, "strength": 0.9}])) == ""


def test_the_event_is_the_hook_the_biggest_one_and_only_inside_the_cut():
    p = _project("hook-event", content="tr")
    rs = [{"code": "lol_kill", "t": 12.0, "strength": 0.9}, {"code": "lol_triplekill", "t": 20.0, "strength": 0.4}]
    assert _hook(p, _cand(reasons=rs)) == "ÜÇLÜ LEŞ!"
    assert _hook(p, _cand(reasons=rs, end=17.0)) == "LEŞ GELDİ!"  # the triple kill was cut out
    assert _hook(p, _cand(reasons=rs, start=22.0)) == ""


def test_the_written_hook_stays_unless_it_is_what_is_being_said():
    p = _project("hook-ai")
    ev = [{"code": "lol_ace", "t": 15.0, "strength": 0.9}]

    def pub(text):
        return _cand(reasons=ev, publish={"hook_text": text, "language": "en"})

    assert _hook(p, pub("Nobody saw this coming")) == "Nobody saw this coming"
    assert _hook(p, pub("SO I WAS WALKING 😂")) == "ACE!"  # the captions show it at the same moment
    assert _hook(p, pub("So I was walking home")) == "ACE!"  # nearly the same sentence
    assert _hook(p, pub("team came at me")) == "ACE!"  # said later: still only a piece of the talk
    assert _hook(p, pub("okay")) == "okay"  # one word is no sentence
    assert _hook(p, pub("SO I WAS WALKING"), hook_text="so I was walking") == "so I was walking"  # yours always stays


def test_translated_captions_count_too():
    p = _project("hook-tr")
    c = _cand(publish={"hook_text": "Bütün takım geldi", "language": "tr"},
              translations={"tr": [{"start": 10.0, "end": 13.0, "text": "bütün takım geldi üstüme"}]})
    assert _hook(p, c) == "Bütün takım geldi"
    assert _hook(p, c, subtitle_lang="tr") == ""


@pytest.mark.parametrize(("hook", "said", "same"), [
    ("KIRACAĞIM KLAVYEYİ", "ya kıracağım klavyeyi artık", True), ("İKİ KİŞİ GELDİ", "iki kişi geldi", True),
    ("敌人来了", "他说敌人来了快跑", True), ("GEÇMİŞ OLSUN", "ya kıracağım klavyeyi", False)])
def test_letters_of_every_language(hook, said, same):
    assert hooktext.repeats(hook, said) is same


def test_every_event_in_twelve_languages():
    names = [n for n, _codes in hooktext.EVENTS]
    codes = [c for _n, cs in hooktext.EVENTS for c in cs]
    assert len(set(names)) == len(names) and len(set(codes)) == len(codes)
    assert set(hooktext.WORDS) == set(NUMBERED)
    for lang, words in hooktext.WORDS.items():
        assert set(words) == set(names), lang
        assert all(3 <= len(t) <= 30 and t[-1] in "!！" for t in words.values()), lang


def test_the_codes_are_real():
    """A code nobody writes would be a dead line; a renamed event would silently lose its hook."""
    from pathlib import Path

    from sharkyclips.game import gameprofiles

    known = {c for p in gameprofiles.all_profiles().values() for c in p.get("events") or {}}
    src = "".join(f.read_text(encoding="utf-8") for f in (Path(hooktext.__file__).parents[1] / "game").glob("*.py"))
    for _n, cs in hooktext.EVENTS:
        assert all(c in known or f'"{c}"' in src for c in cs), cs


def test_the_list_shows_the_same_hook_as_the_video():
    from fastapi.testclient import TestClient

    from sharkyclips.web import state
    from sharkyclips.web.app import app

    p = _project("hook-list")
    c = _cand(reasons=[{"code": "lol_quadrakill", "t": 15.0, "strength": 0.9}], hype_score=50)
    write_json_atomic(p.dir / "highlights.json", {"created_at": "x", "candidates": [c]})
    with TestClient(app, base_url="http://127.0.0.1") as client:
        got = client.get(f"/api/projects/{p.id}").json()
    cand = next(x for x in got["highlights"]["candidates"] if x["id"] == "c01")
    assert cand["default_hook"] == "QUADRA KILL!" == _hook(p, state.effective_cand(c, state.load_review(p)))
