"""1.2.123 (phase 13.2): "My style" = the creator's own written style guide.

The guide here is MADE UP (a fictional channel, fictional friends, example.com links): the real one is the creator's
private data and never enters the repo. Checks: the file is read as data into rules (socials, people, labels,
hashtag cores, CTA, numbers, examples), saving backs up the style folder, the format is applied by code (capitals,
emojis, game label on the 1st + 4th long title, 55-85 characters, hook in the first 40, hashtags 10-11, tags 12-14),
facts only (a penta / a result / a rank / a friend's name needs a source, the creator's note vs the match data asks
instead of guessing), no copy of an example, no hollow title, and with the guide off everything is as before.
"""

from __future__ import annotations

import contextlib
import json
import re

import pytest

from sharkyclips import analyze
from sharkyclips.project import read_json, write_json_atomic
from sharkyclips.titles import bankpick, guide, guidewrite, options, style
from test_game_metadata import LOL_TALK, FakeLLM, _project as _meta_project

GUIDE = """# Deniz Oyun yazım notlarım

## 1. Ben kimim
* **Kanal Sahibi:** Deniz Oyun (Deniz)
* **Ana Oyunlar:** League of Legends + Delta Force
* **Ekip / Arkadaşlar:** Kaan (Duo / Jungle), Selin (Support).

## 2. Her açıklamanın altına

```text
🎮 Yayınlar:
🟣 Twitch: https://example.com/denizoyun
📸 Instagram: https://example.com/ig/denizoyun
```

## 3. Uzun videolar (YouTube)

### A. Başlıklar: her videoya 4 farklı varyasyon
1. Hepsi BÜYÜK HARF.
3. Konuya uyan **2 adet emoji** koyarım.
4. 1. ve 4. başlığın sonunda oyun etiketi olur: `(LOL OYNANIŞ)`, `(LEAGUE OF LEGENDS TR)` veya `(DELTA FORCE)`.
5. En iyisi **55-85 karakter** arası.

### B. Açıklama
2. Son cümle hep **"İyi seyirler!"** olur.
3. * *Şablon:* `Beğenip abone olursanız sevinirim, [videoya özel soru] yorumlara yazın! 🎯💬`

### C. Hashtagler (10-11 adet)
* **LoL için sabit çekirdek:** `#LeagueOfLegends #LoLTR #DenizOyun #GamingTR`
* **FPS için sabit çekirdek:** `#DeltaForce #DeltaForceTR` + `#FPSGaming #DenizOyun`

### D. Etiketler (Tags)
* Etiket kutusuna 12-14 adet aranan kelime.
* *Örnek yapı:* `LoL Türkçe Oynanış, LoL [Şampiyon] [Rol], Deniz Oyun LoL, LoL eğlenceli maçlar`

## 4. Shorts

### A. Shorts başlıkları (4 varyasyon)
* Kısa, BÜYÜK HARF, 1-2 emoji, en sonda **`#shorts`**.
* *Örnekler:*
  * `ANNIE İLE KULEYİ TEK BAŞIMA SAVUNDUM! 🔥🐻 #shorts`

### B. Shorts açıklaması
* Bir soru, sonra (`Cevabını yaz 👇🎯`).
* Shorts Hashtagleri (`#LeagueOfLegends #LoLTR #LoLShorts #DenizOyun #Shorts` + şampiyon adı).

### C. Videonun üstündeki yazılar
* **Kanca (ilk 2 saniye):** 3-5 kelime, BÜYÜK HARF + 1 emoji.
  * *Örnekler:* `KULE BENİM 🐻`, `JUNGLE YİNE GELMEDİ 😤`
* **Son 2 saniye soru (CTA):** kısa.
  * *Örnekler:* `Sence bu kuleyi bırakmalı mıydım?`, `Jungle burada gelmeli miydi?`

## 5. Örnekler

### Örnek 1: Annie Mid Savunma
* **Başlıklar:**
  1. `ANNIE İLE KULEYİ TEK BAŞIMA SAVUNDUM! AYI HERKESİ DURDURDU! 🔥🐻 (LOL OYNANIŞ)`
  2. `TİBBERS GELDİ RAKİP KAÇTI! ORTA KORİDORDA KAOS VE KAHKAHA! 😱🔥`
* **Açıklama:**
  > Orta koridorda **Annie** ile kuleyi tek başıma savunduğum bir maç! 🔥🐻
  >
  > Tibbers sahneye çıktığı an rakip beşli dağıldı ve kule ayakta kaldı. İyi seyirler!
* **Hashtagler:** `#LeagueOfLegends #LoLTR #Annie #MidLane #DenizOyun #GamingTR`

### Örnek 2: YouTube Shorts (Annie)
* **Başlık:** `ANNIE İLE KULEYİ TEK BAŞIMA SAVUNDUM! 🔥🐻 #shorts`
* **Ekran İçi Kanca (İlk 2 sn):** `KULE BENİM 🐻`
* **Ekran İçi CTA (Son 2 sn):** `Sence bu kuleyi bırakmalı mıydım?`
"""


@pytest.fixture(autouse=True)
def _no_guide():
    """Every test starts and ends without a saved guide (the throwaway settings folder is shared)."""
    from safe_delete import safe_unlink

    def clear():
        if guide.path().is_file():
            safe_unlink(guide.path())

    clear()
    yield
    clear()


@pytest.fixture
def g():
    return guide.parse(GUIDE.encode("utf-8"), "rehber.md")


@pytest.fixture
def saved(g):
    return guide.save(g, enabled=True)


# ===================================================================== reading the file


def test_the_file_becomes_rules(g):
    assert g["lang"] == "tr" and g["channel_name"] == "Deniz Oyun" and g["channel_tag"] == "#DenizOyun"
    assert g["socials"].splitlines() == ["🎮 Yayınlar:", "🟣 Twitch: https://example.com/denizoyun",
                                         "📸 Instagram: https://example.com/ig/denizoyun"]
    assert g["people"] == ["Kaan", "Selin"]
    assert g["labels"]["lol"] == ["(LOL OYNANIŞ)", "(LEAGUE OF LEGENDS TR)"] and g["labels"]["delta_force"] == ["(DELTA FORCE)"]
    assert g["hashtag_cores"]["lol"][:2] == ["#LeagueOfLegends", "#LoLTR"] and "#DenizOyun" in g["hashtag_cores"]["lol"]
    assert g["hashtag_cores"]["delta_force"][:2] == ["#DeltaForce", "#DeltaForceTR"]
    assert g["shorts_cores"]["lol"] == ["#LeagueOfLegends", "#LoLTR", "#LoLShorts", "#DenizOyun", "#Shorts"]
    assert g["fixed_tags"] == ["LoL Türkçe Oynanış", "Deniz Oyun LoL", "LoL eğlenceli maçlar"]
    assert g["cta_long"] == "Beğenip abone olursanız sevinirim, {question} yorumlara yazın! 🎯💬"
    assert g["sign_off"] == "İyi seyirler!" and g["shorts_comment"] == "Cevabını yaz 👇🎯"
    assert g["rules"]["long_titles"] == 4 and g["rules"]["long_emojis"] == 2 and g["rules"]["long_len"] == [55, 85]
    assert g["rules"]["hashtags"] == [10, 11] and g["rules"]["tags"] == [12, 14] and g["rules"]["hook_words"] == [3, 5]
    assert g["rules"]["short_emojis"] == [1, 2]
    assert [e["format"] for e in g["examples"]] == ["long", "short"] and g["examples"][0]["game"] == "lol"
    assert g["hooks"] == ["KULE BENİM 🐻", "JUNGLE YİNE GELMEDİ 😤"]
    assert g["ctas"] == ["Sence bu kuleyi bırakmalı mıydım?", "Jungle burada gelmeli miydi?"]
    s = guide.summary(g)
    assert s["people"] == ["Kaan", "Selin"] and s["examples"]["long"] == 1 and not s["missing"]


def test_the_file_is_only_data():
    with pytest.raises(ValueError):
        guide.parse(b"\x00\x01binary" * 10)
    with pytest.raises(ValueError):
        guide.parse(b"x" * (guide.MAX_BYTES + 1))
    weird = GUIDE.replace("https://example.com/denizoyun", "javascript:alert(1) https://example.com/denizoyun")
    g = guide.parse(weird)
    assert "javascript" not in "".join(ln for ln in g["socials"].splitlines() if "http" in ln.split(":", 1)[0])
    assert "\u202e" not in guide.parse(GUIDE + "\n\u202eabc")["socials"]


def test_save_backs_up_and_the_switch_only_applies_to_its_language(g):
    style.save({"examples": [{"title": "ESKİ BAŞLIK!", "format": "short"}]})  # an older My style file exists
    before = {p.name for p in guide.folder().iterdir()}
    out = guide.save(g, enabled=False)
    new = [p for p in guide.folder().iterdir() if p.name.startswith("backup-") and p.name not in before]
    assert len(new) == 1 and (new[0] / "profile.json").is_file()
    assert not out["enabled"] and guide.on("tr") is None
    guide.set_enabled(True)
    assert guide.on("tr") is not None and guide.on("en") is None and guide.on(None) is None


# ===================================================================== off = exactly as before


def test_off_changes_nothing(g):
    before_active, before_digest, before_layout = style.active("tr"), style.digest("tr", "lol", "short"), style.layout("tr")
    guide.save(g, enabled=False)
    assert style.active("tr") == before_active
    assert style.digest("tr", "lol", "short") == before_digest
    assert style.layout("tr") == before_layout
    guide.set_enabled(True)
    a = style.active("tr")
    assert a is not None and a["guide"]["channel_tag"] == "#DenizOyun"
    assert style.layout("tr") == {"label": "", "short_socials": True, "block": g["socials"]}
    assert style.active("en") == before_active if before_active is None else True


# ===================================================================== the form, by code

FACTS = {"events": [{"key": "lol_pentakill", "word": "pentakill", "label": "Pentakill", "hashtags": ["#Pentakill"],
                     "tags": ["LoL pentakill"]}],
         "terms": [{"term": "Ahri", "kind": "champions", "src": "game"}]}


# ===================================================================== the note, copies, look-alikes


def test_a_note_the_match_data_contradicts_is_asked_about():
    data = {"events": [{"key": "lol_triplekill"}, {"key": "lol_victory"}]}
    got = guidewrite.story_conflicts("Ahri ile penta yaptım ama kaybettik", data)
    assert got == [{"kind": "multikill", "story": "penta", "data": "triple"}, {"kind": "result", "story": "loss", "data": "win"}]
    assert guidewrite.story_conflicts("Ahri ile triple attım, kazandık", data) == []


def test_copies_banned_words_and_hook_form(g):
    assert guidewrite.copies("Annie ile kuleyi tek başıma savundum bugün", g)
    assert not guidewrite.copies("Ahri ile beşini de tek başıma indirdim", g)
    assert guidewrite.banned("BU NE TERÖR!") and not guidewrite.banned("BU NE MAÇ!")
    assert guidewrite.hook_problems("AHRI ACE AMA ⚔️", g) and guidewrite.hook_problems("AHRI İLE MAÇTAN 😤", g)
    assert not guidewrite.hook_problems("AHRI İLE ACE ALDIK ⚔️", g) and not guidewrite.hook_problems("BU SEFER GERÇEKTEN ⚔️", g)


def test_two_options_that_read_alike_count_as_one():
    assert guidewrite.same_start("MEZUN OLDUK DERKEN DOUBLE KILL YAPTI! ⚔️🔥", "MEZUN OLDUK DERKEN DOUBLE KILL PATLADI! 😎🔥")
    assert not guidewrite.same_start("AHRI İLE BARONU ÇALDIK! 🔥", "BARONU AHRI İLE ÇALDIK! 🔥")
    assert guidewrite.same_start("TAKIM SAVAŞINA DALDIK! 😱", "TAKIM SAVAŞINA GİRDİK! 🔥")
    assert not guidewrite.same_start("ACE ATTIK! EKİP BAĞIRDI!", "ACE! RAKİP TAKIMI TEMİZLEDİK!")
    assert guidewrite.same_clause("AHRI İLE İLK KANI ALDIM! İKİSİNİ BİRDEN İNDİRDİM! 💥",
                                  "AHRI İLE İKİSİNİ BİRDEN İNDİRDİM! TEMİZ OLDU! 🔥")
    assert guidewrite.same_clause("ZAFER BİZİM! 🏆", "ZAFER BİZİM! BU SEFER TUTTU! 💪")
    assert not guidewrite.same_clause("İLK KANI ALDIM! BU NE YA!", "ZED ÇOK SERT GELDİ! BU NE YA?!")


# ===================================================================== hashtags + tags


def test_hashtags_most_important_first_and_ten_to_eleven(g):
    h = guidewrite.hashtags(g, fmt="long", gid="lol", game_name="League of Legends", facts=FACTS, champion=None,
                            moment="skill")
    assert h[:3] == ["#Ahri", "#LeagueOfLegends", "#Pentakill"] and 10 <= len(h) <= 11, h
    assert len({x.casefold() for x in h}) == len(h) and "#Shorts" not in h
    useful = guidewrite.hashtags(g, fmt="long", gid="lol", game_name="League of Legends", facts=FACTS, champion=None,
                                 moment="useful")
    assert "#Rehber" not in useful and 10 <= len(useful) <= 11  # a match video is no tutorial
    s = guidewrite.hashtags(g, fmt="short", gid="lol", game_name="League of Legends", facts=FACTS, champion=None,
                            moment="skill")
    assert 10 <= len(s) <= 11 and "#Shorts" in s and s[:3] == h[:3]
    t = guidewrite.tags(g, gid="lol", game_name="League of Legends", facts=FACTS, champion=None,
                        bank_tags=["LoL Türkçe", "League of Legends"])
    from sharkyclips.web.multipost import tags_length

    assert 12 <= len(t) <= 14 and tags_length(t) <= 500 and t[0] == "LoL Türkçe Oynanış", t
    assert "LoL Ahri" in t and "Deniz Oyun LoL" in t


# ===================================================================== the whole thing with a (fake) AI


class GuideLLM(FakeLLM):
    """The model may only say which finished title fits best: asked for words, it would write nonsense here."""

    def json(self, system, prompt, schema, check=None, soft=None, **kw):
        if "best" in schema["properties"]:
            self.prompts.append(prompt)
            return {"best": [2, 99, 1]}  # 99 is not on the list: ignored
        return super().json(system, prompt, schema, check=check, soft=soft, **kw)


def _lol_project(pid: str):
    p = _meta_project(pid, "viktor ranked", LOL_TALK.replace("Yasuo", "Ahri"))
    cand = {"id": "c01", "rank": 1, "start": 10.0, "end": 30.0, "duration": 20.0, "hype_score": 80, "hype_raw": 0.4,
            "signal_scores": {}, "text": LOL_TALK, "reasons": [{"t": 15, "code": "lol_pentakill", "value": "Ahri"}]}
    write_json_atomic(p.dir / "highlights.json", {"mode": "gaming", "duration": 120, "candidates": [cand]})
    return p


def _fake(monkeypatch, fake):
    from sharkyclips import llm

    @contextlib.contextmanager
    def lazy(model=None):
        yield fake

    monkeypatch.setattr(llm, "lazy_session", lazy)
    monkeypatch.setattr(llm, "session", lazy)


def _texts(p):
    c = read_json(p.dir / "highlights.json")["candidates"][0]
    pub = c["publish"]
    return {k: pub.get(k) for k in ("titles", "title_options", "hashtags", "tags", "description", "hook_text")}


def test_the_pick_depends_on_the_clip_not_on_the_folder():
    """1.2.137: the key held the whole path, so the same clip got other titles in another folder (and about 1 run in 80 of the
    test below failed by the name of its temp folder)."""
    keys = {analyze._bank_key({"project_dir": d}, {"id": "c01"}) for d in ("/tmp/a/workspace/p1", "/home/b/p1")}
    assert keys == {"p1:c01"} and analyze._bank_key({"project_dir": "/tmp/a/p2"}, {"id": "c01"}) not in keys
    assert analyze._bank_key({}, {"rank": 3}) == ":3"


def test_a_pentakill_stays_the_main_thing_whatever_the_project_is_called(saved):
    """The first title is always the pentakill; at most one of the four tells what was said instead."""
    from sharkyclips.titles.bankfacts import Facts

    f = Facts()
    f.add("good", "kill", "lol", "multi", "penta", "talk", "tower")
    f.give("c", "Viktor")
    assert "champ" in f
    said = 0
    for i in range(300):
        bankpick._save({**bankpick.memory(), "recent": {}})
        got = [o["situation"] for o in bankpick.titles(saved, f, fmt="short", gid="lol", key=f"p{i}:c01")]
        assert len(got) == 4 and got[0] in ("penta", "multi"), (i, got)
        weak = [x for x in got if x not in ("penta", "multi")]
        assert len(weak) <= 1 and set(weak) <= {"talk"}, (i, got)
        said += len(weak)
    assert said <= 15


def test_analysis_in_the_guide(monkeypatch, saved):
    _fake(monkeypatch, GuideLLM())
    p = _lol_project("guide-an")
    analyze.analyze_project(p, out_lang="tr", translate=False)
    t = _texts(p)
    opts = [o["text"] for o in t["title_options"]]
    assert len(opts) == 4 and len(set(opts)) == 4, opts
    for o in opts:
        assert not guidewrite.format_problems(o, saved, "short"), (o, guidewrite.format_problems(o, saved, "short"))
        assert "ANNIE" not in o and "KAAN" not in o and "KAZANDIK" not in o
        assert 14 <= len(o) <= 60 and bankpick.line_of(o).situation in ("penta", "multi"), o  # from the bank, about this clip
    assert not guidewrite.hook_problems(t["hook_text"], saved), t["hook_text"]
    body = t["description"]
    assert "**" not in body and "Cevabını yaz 👇🎯" in body and "?" in body
    assert 10 <= len(t["hashtags"]) <= 11 and t["hashtags"][1] == "#LeagueOfLegends"
    assert 12 <= len(t["tags"]) <= 14
    # sharing: "#shorts" only at the end of the YouTube title; the guide's hashtags + social block in the description
    from sharkyclips.project import get_project
    from sharkyclips.web import multipost

    proj = get_project("guide-an")
    cand = read_json(p.dir / "highlights.json")["candidates"][0]
    d = multipost.drafts(proj, cand)
    assert d["youtube"]["title"].endswith(" #shorts") and d["youtube"]["title"].count("#") == 1
    full = d["youtube"]["full_description"]
    assert "https://example.com/denizoyun" in full and full.count("#") >= 10 and "Hashtag" not in full
    assert "#shorts" not in d["tiktok"]["caption"].lower() and len(re.findall(r"#\w+", d["tiktok"]["caption"])) <= 5
    for p in ("tiktok", "reels"):  # the guide's links reach Instagram / TikTok whole, line by line
        assert "Twitch: https://example.com/denizoyun" in d[p]["caption"], d[p]["caption"]


def test_off_is_exactly_as_before(monkeypatch, g):
    from sharkyclips import channelstyle

    monkeypatch.setattr(channelstyle, "remember", lambda *a, **k: None)  # the app's "recent titles" between the runs
    _fake(monkeypatch, GuideLLM())
    p = _lol_project("guide-off-a")
    analyze.analyze_project(p, out_lang="tr", translate=False)
    before = _texts(p)
    guide.save(g, enabled=False)
    q = _lol_project("guide-off-b")
    analyze.analyze_project(q, out_lang="tr", translate=False)
    assert _texts(q) == before
    assert len(before["title_options"]) == 3  # the 1.2.122 options


def test_long_video_in_the_guide(monkeypatch, saved):
    from sharkyclips import longmeta

    _fake(monkeypatch, GuideLLM())
    p = _lol_project("guide-long")
    analyze.analyze_project(p, out_lang="tr", translate=False)
    out = longmeta.write(p, kind="full", lang="tr", force=True)
    assert out["profile"] == "guide" and len(out["titles"]) == 4, out["titles"]
    for i, t in enumerate(out["titles"]):
        assert not guidewrite.format_problems(t, saved, "long", i, "lol"), (t, guidewrite.format_problems(t, saved, "long", i, "lol"))
    body = out["body"]
    paras = body.split("\n\n")
    assert len(paras) == 3 and paras[1].endswith("İyi seyirler!") and paras[2].startswith("Beğenip abone")
    assert "PENTA" in " ".join(out["titles"]) and "penta" in paras[1]
    assert 10 <= len(out["hashtags"]) <= 11 and 12 <= len(out["tags"]) <= 14


def test_api_preview_save_switch_and_story(saved):
    from fastapi.testclient import TestClient

    from sharkyclips.web.app import app

    with TestClient(app) as c:
        r = c.post("/api/mystyle/guide/preview", json={"text": GUIDE, "name": "rehber.md"}).json()
        assert r["summary"]["channel_tag"] == "#DenizOyun"
        assert c.post("/api/mystyle/guide/preview", json={"text": GUIDE, "name": "x.exe"}).status_code >= 400
        v = c.put("/api/mystyle/guide", json={"enabled": False}).json()
        assert v["exists"] and not v["enabled"] and guide.on("tr") is None
        v = c.post("/api/mystyle/guide", json={"text": GUIDE, "name": "rehber.md"}).json()
        assert v["enabled"] and guide.on("tr") is not None
        p = _lol_project("guide-story")
        r = c.put(f"/api/projects/{p.id}/story", json={"text": "  Ahri ile   penta yaptım  "}).json()
        assert r["text"] == "Ahri ile penta yaptım"
        assert read_json(p.dir / "meta.json")["story"] == "Ahri ile penta yaptım"
        r = c.put(f"/api/projects/{p.id}/story", json={"text": "Ahri\u202e ile\u200b penta"}).json()
        assert r["text"] == "Ahri ile penta"  # bidi / zero-width signs never reach a prompt or a title
        assert c.put(f"/api/projects/{p.id[:-2]}/story", json={"text": "x"}).status_code == 404  # exact id only
        assert c.put(f"/api/projects/{p.id}/story", json={"text": ""}).json()["text"] == ""


def test_nothing_private_in_the_repo():
    """The repo carries only made-up guides (this file); no real channel's links or names in the guide code."""
    from pathlib import Path

    src = (Path(guide.__file__).read_text(encoding="utf-8") + Path(guidewrite.__file__).read_text(encoding="utf-8"))
    assert not re.search(r"https?://(?!example\.com)[\w.]+\.(?:com|tv)/\w+", src)
    assert json.dumps(guide.DEFAULTS)
    assert options.N_OPTIONS == 3


def test_the_cover_never_shows_the_game_label_or_the_shorts_tag(saved):
    from sharkyclips import cover

    assert cover.words_of("KAAN İLE BARONU ÇALDIK 😱🔥 (LEAGUE OF LEGENDS TR)", 60) == "KAAN İLE BARONU ÇALDIK"
    assert cover.words_of("BARON (LEAGUE OF LEGENDS)", 60) == "BARON (LEAGUE OF LEGENDS)"  # not the guide's label
    assert cover.words_of("BARONU ÇALDIK! ŞAKA DEĞİL 😱 #shorts", 60) == "BARONU ÇALDIK! ŞAKA DEĞİL"
    assert cover.words_of("Yeni rekor (ikinci deneme)", 60) == "Yeni rekor (ikinci deneme)"  # not a game: kept


def test_the_end_question_may_say_sence_only_with_the_guide():
    from sharkyclips import question

    assert question.problem("Sence Ahri o dalgayı nasıl temizledi?", "tr", set()) is not None  # off: stock as before
    assert question.problem("Sence Ahri o dalgayı nasıl temizledi?", "tr", set(), guided=True) is None


def test_the_title_link_from_the_guide_to_youtube_only():
    assert guide.youtube_title("BARONU ÇALDIK! ŞAKA DEĞİL 😱") == "BARONU ÇALDIK! ŞAKA DEĞİL 😱 #shorts"
    assert guide.plain_title("**BARONU ÇALDIK!** 😱 #shorts") == "BARONU ÇALDIK! 😱"
    long = "A" * 95
    assert guide.youtube_title(long) == long  # no room: the tag is left out, nothing is cut


def test_a_hostile_file_is_read_fast():
    """Long runs that make nested patterns backtrack (found in the 1.2.123 security review) stay quick."""
    import time

    bad = GUIDE + "\n(" + "A" * 4000 + "x\n## " + " " * 30000 + "\n" + "*" * 20000 + "\n"
    t = time.perf_counter()
    guide.parse(bad[: guide.MAX_BYTES], "kotu.md")
    assert time.perf_counter() - t < 2.0


def test_without_a_guide_share_texts_covers_and_questions_stay_as_before():
    """1.2.123 review: nothing outside the guide changes (covers, markdown in typed texts, question marks)."""
    from sharkyclips import cover, platforms, publishing, question

    assert guide.on(None) is None and guide.on("tr") is None
    assert cover.words_of("I missed every shot (lol)", 60) == "I missed every shot (lol)"
    assert "**big**" in publishing.compose_description("a **big** play", [], None, lang="en", short=True)
    assert question.clean("Hangisini seçerdin...?", "tr") == "Hangisini seçerdin...?"
    assert "**" in platforms.caption("tiktok", "my **typed** title", "", [], None, lang="en")
    assert style.proofread_tr("arkanaya yaslan")[0] == "arkanaya yaslan"  # the guide's typo list is its own


def test_only_a_turkish_guide_is_taken():
    en = ("# My channel notes\n\n## Long videos\n### Titles for the video and the description\n"
          "1. All capitals and the title with 2 emojis for the long video, with the game label.\n") * 3
    with pytest.raises(ValueError, match="not_turkish"):
        guide.parse(en, "notes.md")


def test_a_quote_is_only_what_was_said_in_one_piece():
    assert guidewrite.quote_cores(["kaç tane geliyor ya", "a", "comment_x geldi"], "tr") == ['"kaç tane geliyor ya!"']
    assert guidewrite.quote_cores(["koyma gülüm", "youtube 'a gider çıtır"], "tr") == []  # too short / broken
    assert guidewrite.broken_text("comment_topic_suggestion_1 geldi.")  # the answer format leaked
    assert guidewrite.broken_text("Tuzağa yak. lanarak düştük.")  # a word split by a dot
    assert not guidewrite.broken_text("Lucian vs. Thresh, 1. dakikada ilk kan geldi.")
    assert not guidewrite.broken_text("Baronu aldık. Sonra maçı kazandık.")


