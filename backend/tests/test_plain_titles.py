"""1.2.125: a clip nobody wrote a title for never carries the words somebody said, nor half a word; an English short
form ("That's") and a champion's name ("Kai'Sa") keep their apostrophe in a Turkish text."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from sharkyclips import config
from sharkyclips.project import Project, write_json_atomic
from sharkyclips.titles import guide, plain, style, templates

SAID = "yani şimdi buraya gelirsen ben sana yardım ederim ama sen gelmiyorsun ki kanka ne yapacağız anlamadım gitti"
REASONS = [[], [{"code": "lol_triplekill", "strength": 0.9, "t": 12.0}], [{"code": "val_ace", "strength": 0.9, "t": 12.0}],
           [{"code": "voice_excited", "strength": 0.5, "t": 12.0}]]


@pytest.fixture
def project(tmp_path):
    p = Project("plain-1", tmp_path / "plain-1")
    p.dir.mkdir()
    p.save_meta({"title": "Akşam yayını", "metadata_game": "lol"})
    config.update(ui_language="tr", output_language="tr")
    yield p
    config.update(ui_language=None, output_language=None)
    guide.set_enabled(False) if guide.exists() else None


def cands(n=20):
    return [{"id": f"c{i:02d}", "rank": i, "start": i * 40.0, "end": i * 40.0 + 25, "text": f"{SAID} {i}",
             "reasons": [{**r, "t": i * 40.0 + 12} for r in REASONS[i % len(REASONS)]], "publish": {}} for i in range(1, n + 1)]


def bad(title: str) -> bool:
    """raw speech: four words in a row of what was said; or cut: the "…" / an unfinished word at the end"""
    words = re.findall(r"\w+", title.lower())
    said = SAID.lower()
    return not title.strip() or "…" in title or any(" ".join(words[i:i + 3]) in said for i in range(max(0, len(words) - 2)))


@pytest.mark.parametrize("mine", [False, True])
def test_twenty_clips_without_the_ai(project, mine):
    if mine:
        guide.save(guide.parse("# Rehber\n\nTürkçe başlıklar, kısa ve net.\n"), enabled=True)
        assert guide.on("tr")
    cs = cands()
    got = [plain.now(project, c) for c in cs]
    assert not [t for t in got if bad(t)], got
    assert got == [plain.now(project, c) for c in cs], "the same words at every look"
    if mine:
        lines = [t for t in got if plain.by_bank(project, t)]
        assert len(lines) >= 12 and len(set(lines)) == len(lines), "a line of the bank is never given to two clips"
        assert any("ÜÇ" in t for t in got), got  # the three kills are told
        kept = {v["text"] for v in json.loads((project.dir / plain.FILE).read_text(encoding="utf-8")).values()} - {""}
        assert kept == set(lines)
    else:
        assert "League of Legends anı" in got and any("TRIPLE" in t.upper() for t in got)
        assert not plain.by_bank(project, got[0])


def test_the_order_ai_title_event_game_number(project):
    c = cands(1)[0]
    assert plain.now(project, {**c, "publish": {"titles": ["Baron'u çaldım"]}}) == "Baron'u çaldım"
    assert plain.title(project, {**c, "reasons": [{"code": "val_ace", "strength": 1}]}).startswith("ACE!")
    assert plain.title(project, {**c, "reasons": []}) == "League of Legends anı"
    project.save_meta({"title": "x"})
    assert plain.title(project, {**c, "reasons": [], "rank": 3}) == "Klip 3"
    config.update(output_language="de")
    assert plain.title(project, {**c, "reasons": [], "rank": 3}) == "Clip 3"


def test_clips_of_one_video_never_share_a_plain_title(project):
    """1.2.125 review: 30 clips without an event were all called "League of Legends anı"."""
    quiet = [{**c, "reasons": []} for c in cands(12)]
    write_json_atomic(project.dir / "highlights.json", {"candidates": quiet, "mode": "gaming"})
    got = [plain.now(project, c) for c in quiet]
    assert len(set(got)) == 12, got
    assert got == [plain.now(project, c) for c in quiet]  # the same words on every screen
    assert "(" not in got[0] and got[4] == f"{got[0]} (5)"


def test_every_ui_language_has_the_words():
    from sharkyclips.languages import LANGUAGES

    assert set(plain.NUMBERED) == set(LANGUAGES) == set(templates.PATTERNS) == set(templates.NO_EVENT)


def test_nobody_builds_a_title_from_the_spoken_words():
    """publishing, easy, share, multipost, app, phone, covers, platforms, dub, history, trash, calibration, autopilot"""
    src = Path(plain.__file__).parents[1]
    bad_ = [f"{p.relative_to(src)}: {m.group(0)}" for p in src.rglob("*.py")
            for m in re.finditer(r'"titles"\)[^\n]{0,60}\n?[^\n]{0,60}(?:or|else) [^\n]{0,12}"text"\)? ?(?:or "")?\)?\[:\d+\]', p.read_text(encoding="utf-8"))]
    assert not bad_, bad_
    ui = src.parents[1] / "frontend" / "src"
    assert not [p.name for p in ui.rglob("*.tsx") if re.search(r"titles\[0\] (?:\|\||\?\?) \w+\.text", p.read_text(encoding="utf-8"))]


@pytest.mark.parametrize("text, want", [
    ("That's one. That's two.", None), ("It’s over, don’t go", None), ("I'm dead, we'll win", None), ("Drake's gone", None),
    ("Baron'u böyle çaldık", None), ("Rift'te, Ahri'yle, Yone'ye, Lee Sin'den", None), ("PENTA'DAN SONRA", None),
    ("Kai'Sa'yı kestim, Kha'Zix kaçtı", None), ("KAİ'SA İLE BEL'VETH'İ ALDIM", None), ("K'Sante geldi", None),
    ("VİK'TOR geldi", "VİKTOR geldi"), ("KİL'L aldım", "KILL aldım"), ("BOS'S", "BOSS"), ("TES'T", "TEST"),
])
def test_apostrophes_in_a_turkish_text(text, want):
    assert style.clean_public_text(text, "tr") == (want or text)


def test_the_apostrophe_reaches_the_tiktok_text(project, monkeypatch):
    from sharkyclips.web import multipost as M

    c = {**cands(1)[0], "publish": {"titles": ["That's one. Baron'u aldık"], "description": "", "hashtags": [], "language": "tr"}}
    d = M.drafts(project, c)
    assert d["youtube"]["title"].startswith("That's one. Baron'u aldık")
    assert "That's one. Baron'u aldık" in d["tiktok"]["caption"], d["tiktok"]["caption"]


def test_the_helper_line_only_when_it_helps(project, monkeypatch):
    from sharkyclips import components, llm, perf
    from sharkyclips.web import share

    have = {"app": False, "model": False}
    monkeypatch.setattr(components, "ollama_present", lambda: have["app"])
    monkeypatch.setattr(components, "llm_present", lambda m: have["model"])
    monkeypatch.setattr(llm, "server_version", lambda timeout=1.0: None)
    monkeypatch.setattr(perf, "knobs", lambda m=None: {"template_titles": False, "light": False, "llm_model": None})
    monkeypatch.setattr(components, "can_install_app", lambda: True)
    config.update(llm_enabled=True, title_helper_closed=None)

    def line(hl=None):
        components.forget_ready()
        return share._title_helper(project, hl or {"candidates": cands(2)})

    both, model = line(), None
    assert both["size_mb"] > 2000
    have["app"] = True
    model = line()
    assert 0 < model["size_mb"] < both["size_mb"], "only the model is missing: only its size"
    assert line({"candidates": [{**c, "publish": {"titles": ["Yazılmış"]}} for c in cands(2)]}) is None
    have["model"] = True
    assert line() is None, "installed"
    have.update(app=False, model=False)
    config.update(llm_enabled=False)
    assert line() is None, "titles without the AI are a choice"
    config.update(llm_enabled=True)
    guide.save(guide.parse("# Rehber\n\nTürkçe başlıklar, kısa ve net.\n"), enabled=True)
    assert line() is None, "the style bank writes the titles"
    guide.set_enabled(False)
    assert line()
    share.api_title_helper_close()
    assert line() is None, "closed once, closed for good"
    config.update(title_helper_closed=None)
