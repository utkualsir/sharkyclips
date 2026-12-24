"""1.2.130, the owner's rule: a title says "I died" only when the clip proves it (match data / the game's death screen, or
"öldüm" said plainly in the clip). In all 12 languages; without a proof the clip gets a plain title."""

from __future__ import annotations

import pytest

from sharkyclips import analyze
from sharkyclips.project import read_json, write_json_atomic
from sharkyclips.titles import deathproof, locales, modern, options, quality

LANGS = ["en", "tr", "es", "pt", "de", "fr", "hu", "pl", "ru", "ar", "zh", "ja"]
AI = {  # what the AI writes about a death nobody saw: (titles about your death, an honest one)
    "tr": (["Öldüm ve hâlâ anlamadım", "BU ÖLÜMÜ HAK ETMEDİM!", "Burada nasıl öldüğümü bilmiyorum"], "Rakibi köşede bekledim"),
    "en": (["I died out of nowhere", "Where did that death come from?", "I just got killed by a minion"], "I waited in the corner"),
    "es": (["Morí de la nada en el medio", "¿Cómo me mataron ahí?"], "Esperé en la esquina"),
    "pt": (["Morri do nada no meio do mapa", "Como me mataram ali?"], "Esperei no canto do mapa"),
    "de": (["Ich bin aus dem Nichts gestorben", "Wer hat mich da getötet?"], "Ich habe in der Ecke gewartet"),
    "fr": (["Je suis mort de nulle part", "Il m'a tué en une seconde"], "J'ai attendu dans le coin"),
    "hu": (["A semmiből haltam meg", "Hogyan öltek meg? Megöltek!"], "A sarokban vártam rá"),
    "pl": (["Zginąłem znikąd na środku", "Zabili mnie w sekundę"], "Czekałem na niego w rogu"),
    "ru": (["Я умер на ровном месте", "Меня убили за секунду"], "Я ждал его в углу"),
    "ar": (["مت من العدم في لحظة", "قتلوني في ثانية واحدة"], "انتظرته في الزاوية"),
    "zh": (["我莫名其妙就死了", "刚出门就被秒了"], "我在角落里等他过来"),
    "ja": (["いきなり死んだ", "一瞬でやられた"], "角でずっと待っていた"),
}
SAY = {"tr": "Ya ben burada öldüm!", "en": "Oh no, I just died.", "es": "¡Otra vez me morí!", "pt": "Cara, eu morri aqui.",
       "de": "Ich bin schon wieder gestorben.", "fr": "Mais je suis mort là.", "hu": "Most meg meghaltam.", "pl": "No i zginąłem.",
       "ru": "Да я опять умер.", "ar": "لقد مت هنا", "zh": "我又死了", "ja": "また死んだ！"}


def _tr(text: str, lang: str, prob: float = 0.95, t: float = 5.0) -> dict:
    words = list(text) if lang in ("zh", "ja") else text.split()
    return {"language": lang, "segments": [{"start": t, "end": t + 3, "text": text, "words": [
        {"word": w if lang in ("zh", "ja") else f" {w}", "start": t + i * 0.1, "end": t + i * 0.1 + 0.09, "probability": prob}
        for i, w in enumerate(words)]}]}


CLIP = {"id": "c01", "rank": 1, "start": 0.0, "end": 20.0, "reasons": []}


@pytest.mark.parametrize("lang", LANGS)
def test_every_built_in_death_line_is_known_as_one(lang):
    """Every line the app itself has for a death (a new one must be seen too), and none of the others."""
    bank = (modern.BANKS.get(lang) or {}).get("fail") or {}
    own = {"tr": quality.MOMENT_TITLES_TR, "en": quality.MOMENT_TITLES_EN}.get(lang) or locales.moments(lang)
    for t in [*(x for v in bank.values() for x in v), *own["fail"]]:
        if t not in ("NEREDEN GELDİ BU?!", "BU SEFER OLMADI!", "BURADA NE OLDU?!"):  # (these say nothing about a death)
            assert deathproof.claims(t, lang), t
    events = {"tr": quality.EVENT_TITLES_TR, "en": quality.EVENT_TITLES_EN}.get(lang) or locales.events(lang)
    others = [t for v in events.values() for t in v] + [t for k, v in own.items() if k != "fail" for t in v]
    others += [t for k, s in (modern.BANKS.get(lang) or {}).items() if k != "fail" for v in s.values() for t in v] + list(locales.generic(lang) or [])
    assert [t for t in others if deathproof.claims(t, lang)] == []


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("moment", ["fail", "other", "rage", "emotional", None])
def test_without_a_proof_no_option_says_you_died(lang, moment):
    dead, honest = AI[lang]
    assert all(deathproof.claims(t, lang) for t in dead) and not deathproof.claims(honest, lang)
    tw = {"titles": [{"text": t, "style": "story", "score": 0.9} for t in [*dead, honest]], "hook_text": dead[0], "checks": {}}
    for what in ("The streamer dies to a gank", "He gets killed under the tower", "A quiet moment"):
        out = options.with_options(tw, facts={"gaming": True, "died": False}, moment=moment, lang=lang, what=what, champion="Viktor",
                                   said=[])
        assert len(out["options"]) == 3 and out["hook_text"] == ""
        assert [t["text"] for t in out["titles"] if deathproof.claims(t["text"], lang)] == []
        assert [t for t in quality.safe_titles({}, moment, lang, n=20, what=what, champion="Viktor") if deathproof.claims(t, lang)] == []


@pytest.mark.parametrize("lang", LANGS)
def test_with_a_proof_the_death_title_is_back(lang):
    tw = {"titles": [{"text": AI[lang][0][0], "style": "story", "score": 0.9}], "checks": {}}
    out = options.with_options(tw, facts={"gaming": True, "died": True}, moment="fail", lang=lang, what="he dies")
    assert any(deathproof.claims(o["text"], lang) for o in out["options"])


@pytest.mark.parametrize("lang", LANGS)
def test_said_plainly_in_the_clip_is_a_proof(lang):
    assert deathproof.proven(CLIP, _tr(SAY[lang], lang))
    assert not deathproof.proven(CLIP, _tr(AI[lang][1], lang))
    assert not deathproof.proven(CLIP, _tr(SAY[lang], lang, prob=0.2))  # not clearly heard
    assert not deathproof.proven({**CLIP, "end": 4.0}, _tr(SAY[lang], lang))  # after the clip's end
    assert not deathproof.proven({**CLIP, "deleted": [[4.5, 9.0]]}, _tr(SAY[lang], lang))  # you took that part out


@pytest.mark.parametrize("text", ["Gülmekten öldüm ya!", "Az kalsın öldüm.", "Öldüm mü ben şimdi?", "Adamı öldürdüm!", "Yasuo öldü.",
                                  "Ben artık baba oldum.", "Ölmedim ki daha.", "Açlıktan öldüm bugün."])
def test_a_joke_a_near_miss_or_somebody_else_is_no_proof(text):
    assert not deathproof.proven(CLIP, _tr(text, "tr"))


@pytest.mark.parametrize("text,lang", [("I almost died there.", "en"), ("I died laughing.", "en"), ("I thought I died.", "en"), ("The enemy died.", "en"),
                                       ("Casi me morí.", "es"), ("Ich bin fast gestorben.", "de"), ("Je suis mort de rire.", "fr"),
                                       ("Я чуть не умер.", "ru"), ("我差点死了", "zh"), ("敵が死んだ", "ja"), ("Morri de rir.", "pt")])
def test_no_proof_in_other_languages_either(text, lang):
    assert not deathproof.proven(CLIP, _tr(text, lang))


def test_the_game_shows_it(tmp_path):
    seen = {**CLIP, "reasons": [{"code": "lol_death", "t": 8.0, "strength": 0.3}]}
    assert deathproof.proven(seen) and not deathproof.proven({**seen, "end": 6.0})  # cut off before the death
    assert deathproof.proven({**CLIP, "reasons": [{"code": "gta_wasted", "t": 8.0}]})
    assert not deathproof.proven({**CLIP, "reasons": [{"code": "lol_kill", "t": 8.0}]})
    tl = [{"t": 9.0, "kind": "death", "side": "me"}]
    write_json_atomic(tmp_path / "game_events.json", {"used": True, "confidence": "high", "timeline": tl})
    assert deathproof.proven(CLIP, None, tmp_path)
    write_json_atomic(tmp_path / "game_events.json", {"used": True, "confidence": "low", "timeline": tl})
    assert not deathproof.proven(CLIP, None, tmp_path)  # a guess about which match it was proves nothing
    write_json_atomic(tmp_path / "game_events.json", {"used": True, "confidence": "high", "timeline": [{**tl[0], "side": "ally"}]})
    assert not deathproof.proven(CLIP, None, tmp_path)  # an ally died


def test_the_gate_drops_an_ai_title_that_made_the_death_up():
    tw = {"titles": [{"text": "Öldüm ve hâlâ anlamadım", "style": "story"}], "checks": {}}
    f = analyze._with_death({}, None, CLIP, {"language": "tr", "segments": []}, True)
    assert f["died"] is False
    out = analyze._gate_titles(tw, {"language": "tr", "segments": []}, CLIP, "tr", "lol", None, f, "fail", what="the streamer dies")
    assert out["titles"] and not any(deathproof.claims(t["text"], "tr") for t in out["titles"])


def test_a_talk_about_death_outside_games_keeps_its_title():
    tw = {"titles": [{"text": "Why we never talk about death", "style": "story", "score": 0.9}], "checks": {}}
    out = options.with_options(tw, facts={"gaming": False, "died": False}, moment="useful", lang="en")
    assert any("death" in o["text"].lower() for o in out["options"])


# ------------------------------------------------------------------ the whole analysis with an AI that sees deaths everywhere


def _all_texts(p) -> list[str]:
    pub = read_json(p.dir / "highlights.json")["candidates"][0]["publish"]
    return [t for t in [*pub["titles"], *(o["text"] for o in pub["title_options"]), pub.get("hook_text"), pub.get("cover_text")] if t]


@pytest.mark.parametrize("lang", LANGS)
def test_no_way_through_the_analysis_makes_a_death_up(monkeypatch, lang):
    from test_game_metadata import FakeLLM, _project
    from test_style_guide import _fake

    dead, honest = AI[lang]

    class Dramatic(FakeLLM):
        def json(self, system, prompt, schema, check=None, soft=None, **kw):
            d = super().json(system, prompt, schema)
            if "game_or_topic" in d:
                d.update(what_happens="The streamer dies out of nowhere and is angry.", moment_type="fail", hook_text=dead[0], cover_text=dead[0])
            elif "titles" in d and "keep" not in str(schema["properties"]["titles"]):
                d["titles"] = [{"style": "story", "text": t} for t in [*dead, honest, *dead]]
            elif "titles" in d:
                d.update(hook_text=dead[0], cover_text=dead[0])
            return d

    p = _project(f"death-{lang}", "ranked", " ".join([honest] * 6))
    tr = read_json(p.dir / "transcript.json")
    write_json_atomic(p.dir / "transcript.json", {**tr, "language": lang})
    write_json_atomic(p.dir / "meta.json", {**p.load_meta(), "content_language": lang})
    cand = {"id": "c01", "rank": 1, "start": 10.0, "end": 30.0, "duration": 20.0, "hype_score": 80, "hype_raw": 0.4,
            "signal_scores": {}, "text": honest, "reasons": []}
    write_json_atomic(p.dir / "highlights.json", {"mode": "gaming", "duration": 120, "candidates": [cand]})
    _fake(monkeypatch, Dramatic())
    for step in (lambda: analyze.analyze_project(p, out_lang=lang, translate=False),
                 lambda: analyze.analyze_project(p, out_lang=lang, meta_only=True),
                 lambda: analyze.regenerate_titles(p, "c01")):
        step()
        got = _all_texts(p)
        assert len(got) >= 4 and [t for t in got if deathproof.claims(t, lang)] == [], (lang, got)


# ---------------------------------------------------------------- the sentences of the review before 1.2.130


@pytest.mark.parametrize("lang,text", [
    ("es", "¡No me morí!"), ("es", "No morí."), ("pt", "Eu não morri!"), ("de", "Ich bin nicht gestorben!"), ("fr", "Je suis pas mort !"),
    ("pl", "Nie zginąłem!"), ("ru", "Я не умер!"), ("ar", "ما مت"), ("zh", "我没死"), ("hu", "Nem haltam meg."), ("en", "He said I died."),
    ("en", "Did you see how I died last game?"), ("en", "I'm dead, that was so funny."), ("tr", "Girersem öldüm."), ("tr", "Bir vursaydı öldüm."),
    ("ja", "味方が死んだ")])
def test_denied_maybe_or_told_is_no_proof(lang, text):
    assert not deathproof.proven(CLIP, _tr(text, lang)), text


DEATHS = {
    "tr": ["Yine öldürdüler beni", "ÖLDÜM GİTTİM", "Bizi öldürdüler", "Beni kestiler", "Öldürüldüğüm an"],
    "en": ["He one-shot me from nowhere", "Killed by a minion", "IM DEAD", "Got one shot", "I can't believe I died"],
    "es": ["Me han matado otra vez", "Me ha matado un minion"], "pt": ["Fui morto", "Ele me matou"],
    "de": ["Er killt mich einfach", "Er tötet mich"], "fr": ["Il me tue", "Ma mort"], "hu": ["Megölt egy minion"],
    "pl": ["Zostałem zabity"], "ru": ["Меня убивают", "Убит миньоном"], "ar": ["تم قتلي"], "zh": ["我又挂了", "被干掉了"], "ja": ["ワンパンされた"],
}
ALIVE = {
    "tr": ["Az kalsın ölüyordum", "Ölümden döndüm", "Beni öldürmeye çalıştı", "Hiç ölmedim", "Rakibi öldürdüm", "Yine oldum olası şanslıyım"],
    "en": ["I almost died", "I never died", "I won without dying", "Dead by Daylight chase", "Dead Space got me", "He died, I won"],
    "es": ["Casi muero", "Sin morir ni una vez", "Muerte súbita"], "pt": ["Quase morri", "Sem morrer"],
    "de": ["Der Gegner ist tot", "Fast gestorben"], "fr": ["Sans mourir", "Il est mort", "Angle mort"], "hu": ["Majdnem meghaltam"],
    "pl": ["Prawie zginąłem", "Nagła śmierć"], "ru": ["Чуть не умер", "Враги мертвы"], "ar": ["لا أموت", "قتلتهم كلهم"],
    "zh": ["我没死", "对面死了", "我一枪秒死他", "锁死他", "卡死了"], "ja": ["敵が死んだ", "死ぬかと思った", "必死に逃げた"],
}


@pytest.mark.parametrize("lang", LANGS)
def test_what_tells_your_death_and_what_does_not(lang):
    assert [t for t in DEATHS[lang] if not deathproof.claims(t, lang)] == []
    assert [t for t in ALIVE[lang] if deathproof.claims(t, lang)] == []


def test_an_old_package_loses_its_false_death():
    pub = {"hook_text": "I died here", "cover_text": "I DIED", "cover_prompt": 'A soldier. bold short overlay text "I DIED", no logos'}
    kept = dict(pub)
    analyze._drop_false_death(kept, {"gaming": True, "died": True}, "en")
    assert kept == pub
    analyze._drop_false_death(pub, {"gaming": True, "died": False}, "en")
    assert pub["hook_text"] == pub["cover_text"] == "" and "DIED" not in pub["cover_prompt"]


# ---------------------------------------------------------------- the other two places where the AI writes words for a clip


class _Says:
    model = "fake"

    def __init__(self, answer):
        self.answer = answer

    def json(self, *a, **kw):
        return dict(self.answer)


@pytest.mark.parametrize("proof", [False, True])
def test_a_story_and_a_loop_tell_a_death_only_with_a_proof(proof, monkeypatch):
    from test_stories_hooks import _c, _project

    from sharkyclips import story
    from sharkyclips.edit import loop

    codes = ["df_death"] if proof else []
    cands = [_c("c01", 10.0, 30.0, 60, "fail", codes), _c("c02", 50.0, 70.0, 80, "skill")]
    p = _project(f"death-story-{proof}", cands)
    st = {"title": "I died and came back", "arc": "fail_comeback", "pitch": "x",
          "segments": [{"cid": "c01", "start": 10.0, "end": 30.0}, {"cid": "c02", "start": 50.0, "end": 70.0}]}
    pub = story.ai_publish(_Says({
        "titles": ["I died, then I won", "He killed me twice", "The long way back", "I died again"], "description": "One round, two halves, one end." * 2,
        "hashtags": ["#a", "#b", "#c", "#d", "#e"], "hook_text": "I died here", "cover_scene": "A soldier alone in the rain",
        "cover_text": "I DIED"}), p, st, {c["id"]: c for c in cands}, "en")
    told = [t for t in [*pub["titles"], pub["hook_text"], pub["cover_text"], st["title"]] if deathproof.claims(t, "en")]
    assert (len(told) == 6) if proof else (told == [] and pub["titles"] == ["The long way back"]), told
    assert ("I DIED" in pub["cover_prompt"]) is proof

    monkeypatch.setattr(loop, "seam_for", lambda *a, **k: loop.Seam(10.0, 30.0, 10.0, 30.0, options=[{"end": 30.0, "score": 1, "text": "and so"}]))
    seam = loop.ai_polish(p, 10.0, 30.0, _Says({"choice": 1, "hook_text": "I died here", "why": "x"}), lang="en", hook_text="Watch",
                          reasons=cands[0]["reasons"])
    assert seam.hook_text == ("I died here" if proof else None)
