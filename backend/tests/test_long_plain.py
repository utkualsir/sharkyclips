"""After 1.2.138: the long video's titles without a style of your own (titles/longplain.py) and "Refresh the titles"."""

from __future__ import annotations

import re
import string

import pytest

from sharkyclips import fullvideo, longmeta
from sharkyclips.errors import SharkyClipsError
from sharkyclips.project import Project, write_json_atomic
from sharkyclips.titles import bankpick, longplain, longtext
from sharkyclips.titles.bankfacts import Facts

LANGS = sorted(longplain.LINES)


@pytest.fixture(autouse=True)
def _clean():
    from safe_delete import safe_unlink

    for _ in range(2):
        if bankpick._path().is_file():
            safe_unlink(bankpick._path())
        if _ == 0:
            yield


def facts(*tokens, **values):
    f = Facts()
    f.add("lol", *tokens)
    for k, v in values.items():
        f.give(k, v)
    return f


FULL = {"c": "Kayle", "k": 14, "d": 9, "as": 7}


def test_every_app_language_has_every_situation():
    assert LANGS == sorted(longtext.PLAIN)
    keys = {k for k, _n in longplain.ORDER} | {"quote"}
    for lang in LANGS:
        rows = longplain.LINES[lang]
        assert set(rows) == keys, lang
        for k, lines in rows.items():
            slots = [{x[1] for x in string.Formatter().parse(ln) if x[1]} for ln in lines]
            assert slots == [{x[1] for x in string.Formatter().parse(ln) if x[1]} for ln in longplain.LINES["en"][k]] or k not in ("quote",)
            assert all(s <= {"c", "m", "k", "d", "q", "s"} for s in slots) and len(set(lines)) == len(lines)
            assert k == "quote" or len(lines) >= 3
        for table in (longplain.SCORE, longplain.SCORE_SHORT, longplain.CUT):
            assert table[lang]


@pytest.mark.parametrize("lang", LANGS)
def test_what_happened_comes_before_i_played_a_match(lang):
    f = facts("shutdown", "champ", c="Thresh")
    rows = longplain.candidates(f, lang)
    plain = [t for s, t, _i in rows if s == "match"]
    events = {t for s, t, _i in rows if s == "shutdown"}
    assert plain and events
    for key in "abcdef":
        assert longplain.titles(f, lang, key=key, picks=plain)[0] not in plain


@pytest.mark.parametrize("lang", LANGS)
def test_many_kills_are_never_a_match_where_nothing_worked(lang):
    bad = facts("deaths_many", "loss", "champ", **FULL)
    assert "feed_loss" in {s for s, _t, _i in longplain.candidates(bad, lang)}
    for good in ("kills_many", "triple", "quadra", "penta"):
        got = {s for s, _t, _i in longplain.candidates(facts("deaths_many", "loss", "champ", good, **FULL), lang)}
        assert "feed_loss" not in got and got


@pytest.mark.parametrize("lang", LANGS)
def test_a_line_tells_only_its_own_situation(lang):
    """A win in a line needs the win, a multikill needs the multikill ...: read by the same check as the model's titles."""
    for _key, needs in longplain.ORDER:
        f = facts(*needs, **FULL)
        for s, t, _i in longplain.candidates(f, lang):
            # ("no win this time" is a loss told with the word "win": any result word needs a known result)
            known = facts(*needs, "death", *(("win", "loss") if needs & {"win", "loss"} else ()))
            assert not longplain.unproven(t, lang, known), (s, t)
            if "win" in needs and s != "comeback":  # ("lost until we turned it around")
                assert not re.search(longplain.CLAIMS["loss"], t, re.I), (s, t)
            assert len(t) <= 80 and "{" not in t


@pytest.mark.parametrize("lang", LANGS)
def test_the_check_finds_a_result_nobody_knows(lang):
    win = longplain.LINES[lang]["win"][0].format(c="Kayle")
    loss = longplain.LINES[lang]["loss"][0].format(c="Kayle")
    penta = longplain._fill(longplain.LINES[lang]["multi"][0], longplain._values(facts("penta", c="Kayle"), lang))
    none = facts(c="Kayle")
    assert all(longplain.unproven(t, lang, none) for t in (win, loss, penta))
    assert not longplain.unproven(win, lang, facts("win")) and longplain.unproven(win, lang, facts("loss"))
    assert not any(longplain.unproven(x.format(n="Kayle"), lang, none) for x in longtext.PLAIN[lang][:1])


@pytest.mark.parametrize("lang", LANGS)
def test_four_natural_titles_and_a_text_that_goes_with_them(lang):
    f = facts("triple", "multi", "win", "ace", "scored", "deaths_many", **FULL)
    got = longplain.titles(f, lang, key="p")
    assert len(got) == 4 == len(set(got)) and "Kayle" in got[0]
    assert not set(got) & {x.format(n="Kayle") for x in longtext.PLAIN[lang]}
    text = longplain.body(f, lang, got[0], got)
    assert not text.startswith(got[0]) and "14/9/7" in text and text.endswith(longplain.CUT[lang])
    assert longplain.CUT[lang] not in longplain.body(f, lang, got[0], got, cut=False)
    again = longplain.titles(f, lang, key="p", seen=got)
    assert again and not set(again) & set(got)


@pytest.mark.parametrize("lang", LANGS)
def test_what_was_stolen_is_named_or_not_told(lang):
    def told(*tokens):
        return [t for s, t, _i in longplain.candidates(facts("steal", "win", *tokens, c="Kayle"), lang) if s == "steal_win"]

    unknown, baron, dragon, both = told(), told("baron_steal"), told("dragon_steal"), told("dragon_steal", "baron_steal")
    assert len(unknown) == 2 and baron[:2] == dragon[:2] == unknown and both == baron
    assert baron[2].startswith(longplain.STOLEN[lang][0]) and dragon[2].startswith(longplain.STOLEN[lang][1]) and baron[2] != dragon[2]
    for t, tokens in ((baron[2], ("steal", "win")), (dragon[2], ("steal", "win"))):
        assert not longplain.unproven(t, lang, facts(*tokens)) and len(t) <= 60


def test_the_turkish_lines_of_the_owner():
    f = facts("steal", "win", "baron_steal", c="Kayle")
    assert "Baronu çaldık, maçı da aldık" in [t for _s, t, _i in longplain.candidates(f, "tr")]
    rows = [t for _s, t, _i in longplain.candidates(facts("champ", c="Kayle"), "tr")]
    assert rows[0] == "Kayle ile baştan sona bir maç" and len(rows) == 4 == len(set(rows))


def test_a_quote_the_shorts_and_the_last_videos():
    f = facts("win", c="Kayle")
    got = longplain.titles(f, "en", key="p", said=["How many are coming"])
    assert got[2] == '"How many are coming" and we won it'
    bankpick._path().unlink()
    assert not [t for t in longplain.titles(f, "en", key="p", said=["How many are coming"], shorts=["How many are coming!? #Shorts"]) if '"' in t]
    bankpick._path().unlink()
    first = longplain.titles(f, "en", key="p")
    other = longplain.titles(f, "en", key="q", shorts=first[:1])
    assert other and not set(other) & set(first)


def test_the_model_only_picks():
    class M:
        def json(self, _s, prompt, schema, **kw):
            assert list(schema["properties"]) == ["best"]
            return {"best": [2, 99]}

    f = facts("win", "ace", c="Kayle")
    rows = [t for _s, t, _i in longplain.candidates(f, "en")]
    assert longplain.ask(M(), f, "en", "x") == [rows[1]] and longplain.ask(None, f, "en", "x") == []


def test_the_fixed_pattern_is_the_last_resort():
    class M:
        def json(self, *a, **k):
            return {"titles": ["I played Kayle and it was a long one", "A strange fight at the dragon", "We won with Kayle today"], "description": ""}

    kw = {"system": "", "lang": "en", "lang_label": "en", "game_name": "League of Legends", "m": None, "minutes": 40.0,
          "moments": ["A fight"], "allowed": {"kayle", "dragon"}, "forbidden": lambda t: None, "rude": lambda t: False,
          "too_similar": lambda a, b: a == b, "plain": ["The best moments of my Kayle match", "x y z"], "name": "Kayle"}
    none = facts(c="Kayle")
    got = longtext.write(M(), unproven=lambda t: longplain.unproven(t, "en", none), **kw)
    assert got["titles"] == ["I played Kayle and it was a long one", "A strange fight at the dragon"]  # no win nobody proved
    alone = longtext.write(None, cut=False, **kw)
    assert alone["titles"][0] == kw["plain"][0] and "cut out" not in alone["body"]


def test_a_champion_that_is_not_yours_is_never_told_as_yours():
    f = facts(c="Yorick")
    assert longplain.unproven("Kassadin ile harika bir savaş", "tr", f, "lol") and longplain.unproven("A fight with Ahri", "en", facts(), "lol")
    assert not longplain.unproven("Yorick ile uzun bir maç", "tr", f, "lol")


# ===================================================================== the draft


@pytest.fixture
def waiting(tmp_path, monkeypatch):
    p = Project("lp", tmp_path / "lp")
    p.dir.mkdir()
    p.save_meta({"id": "lp", "title": "my kayle stream", "duration": 1800.0, "content_language": "en"})
    write_json_atomic(p.dir / "highlights.json", {"mode": "gaming", "candidates": []})
    n = iter(range(100))

    def write(project, **kw):
        i = next(n)
        return {"titles": [f"New {i} a", f"New {i} b"], "body": f"Text {i}.", "hashtags": ["#LoL"], "tags": ["lol"], "language": "en",
                "profile": "natural"}

    monkeypatch.setattr(fullvideo, "_texts", lambda project, lang, force, on_stage: write(project))
    monkeypatch.setattr(fullvideo, "_thumbnail", lambda *a, **k: {})
    monkeypatch.setattr(fullvideo, "_long_chapters", lambda *a, **k: [])
    return p


def test_a_waiting_draft_changes_only_when_you_ask(waiting):
    d = fullvideo.prepare(waiting)["draft"]
    assert d["title"] == "New 0 a" and "Text 0." in d["description"]
    assert fullvideo.prepare(waiting)["draft"]["title"] == "New 0 a"  # made again for its chapters: the same words
    d = fullvideo.new_titles(waiting)["draft"]
    assert d["title"] == "New 1 a" and "Text 1." in d["description"] and "Text 0." not in d["description"]


def test_the_whole_recording_never_says_it_was_cut(waiting, monkeypatch):
    from sharkyclips import longfacts

    monkeypatch.setattr(longfacts, "mode", lambda: "edited")
    monkeypatch.setattr(fullvideo, "_texts", lambda *a: {"titles": ["A", "B"], "body": f"We won. {longplain.CUT['en']}", "language": "en"})
    assert longplain.CUT["en"] in fullvideo.prepare(waiting)["draft"]["description"]
    monkeypatch.setattr(longfacts, "mode", lambda: "raw")
    d = fullvideo.prepare(waiting)["draft"]
    assert d["title"] == "A" and d["body"] == "We won." and longplain.CUT["en"] not in d["description"]


def test_what_you_wrote_yourself_stays(waiting):
    d = fullvideo.prepare(waiting)["draft"]
    fullvideo.patch(waiting, draft=fullvideo.clean_draft(d, {"title": "My own title", "description": "My own text"}))
    for d in (fullvideo.prepare(waiting)["draft"], fullvideo.new_titles(waiting)["draft"]):
        assert d["title"] == "My own title" and d["description"] == "My own text"
    assert d["titles"] == ["New 1 a", "New 1 b"]  # offered, not put in
    assert fullvideo.prepare(waiting, force=True)["draft"]["title"] == "My own title"


@pytest.mark.parametrize("status", ["uploading", "scheduled", "published"])
def test_what_is_on_youtube_is_never_touched(waiting, status):
    before = fullvideo.prepare(waiting)["draft"]
    fullvideo.patch(waiting, status=status)
    assert fullvideo.prepare(waiting, force=True)["draft"] == before and fullvideo.new_titles(waiting)["draft"] == before


def test_the_button_refuses_a_video_that_is_out(waiting, monkeypatch):
    from sharkyclips.web import longedit_api as L

    class App:
        _project = staticmethod(lambda pid: waiting)

    asked = []
    monkeypatch.setattr(L, "_app", lambda: App)
    monkeypatch.setattr(L, "view", lambda p: {"ok": True})
    monkeypatch.setattr(L, "submit_titles", asked.append)
    monkeypatch.setattr(L, "sound_lock", lambda p: None)
    with pytest.raises(SharkyClipsError, match="no title yet"):
        L.api_long_titles("lp")
    fullvideo.prepare(waiting)
    assert L.api_long_titles("lp") == {"ok": True} and asked == ["lp"]
    monkeypatch.setattr(L, "sound_lock", lambda p: "out")
    with pytest.raises(SharkyClipsError, match="already on YouTube"):
        L.api_long_titles("lp")
    assert asked == ["lp"]


def test_without_the_ai_no_title_of_a_short_is_copied(tmp_path, monkeypatch):
    p = Project("noai", tmp_path / "noai")
    p.dir.mkdir()
    p.save_meta({"id": "noai", "title": "kayle stream", "duration": 1800.0, "content_language": "en"})
    write_json_atomic(p.transcript_path, {"language": "en", "segments": []})
    clip = {"id": "c01", "rank": 1, "start": 10.0, "end": 40.0, "text": "", "reasons": [{"code": "lol_victory", "t": 20.0}],
            "publish": {"titles": ["A Short's own title"]}}
    write_json_atomic(p.dir / "highlights.json", {"mode": "gaming", "candidates": [clip]})
    monkeypatch.setattr(fullvideo, "_llm_ready", lambda: False)
    got = fullvideo._texts(p, "en", False, None)
    assert got["titles"] and "A Short's own title" not in got["titles"]
    assert longmeta.shorts_titles({"candidates": [clip]}) == ["A Short's own title"]
    assert not [t for t in got["titles"] if re.search("{|}", t)]
