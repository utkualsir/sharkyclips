"""1.2.124 (phase 13.3): the hand-written text bank of "My style", what is proven about a clip, and the choice.

The bank: every line opened with five champions is spelled right, has the right length and form, claims nothing it
does not need as a fact, and no two lines read alike. The facts: only from the match data, the screen, the clip's own
words and the creator's note. The choice: combined situations first, four different builds, no line twice in a video,
none of the last 100, never the model's words, and what you pick is learned on this PC only.
"""

from __future__ import annotations

import itertools
import re
import time

import pytest

from sharkyclips.project import read_json, write_json_atomic
from sharkyclips.titles import bank, bankfacts, bankpick, guide, guidewrite, quality
from sharkyclips.titles.bankfacts import Facts
from test_style_guide import GUIDE, _fake, _lol_project, GuideLLM

CHAMPIONS = ["AHRI", "KHA'ZIX", "MISS FORTUNE", "CHO'GATH", "LISSANDRA"]
OTHERS = {"e": "ZED", "a": "JINX", "x": "YONE", "n": "4", "v": "1V3", "k": "14", "d": "9", "as": "7", "en": "4", "m": "18",
          "ac": "2", "dr": "3"}
# right Turkish the word list lacks (an ending on a game word, or a rare form)
FINE = {"respawn", "pentam", "ödüllüyü", "ultim", "ultin", "kârdayım", "şampiyonlaydı", "podcast"}


@pytest.fixture(autouse=True)
def _clean():
    from safe_delete import safe_unlink

    def clear():
        for p in (guide.path(), bankpick._path()):
            if p.is_file():
                safe_unlink(p)

    clear()
    yield
    clear()


@pytest.fixture
def g():
    return guide.save(guide.parse(GUIDE, "rehber.md"), enabled=True)


def opened(ln):
    names = CHAMPIONS if "c" in ln.slots else CHAMPIONS[:1]
    return [ln.fill({**OTHERS, "c": c}) for c in names]


# ===================================================================== the bank


def test_every_line_is_spelled_right_with_every_champion():
    allowed = quality.project_allowed("lol", "tr", extra=[*CHAMPIONS, "ZED", "JINX", "YONE"])
    bad = {(w, ln.text) for ln in bank.lines() for t in opened(ln) for w in quality.unknown_words(t, "tr", allowed)
           if w.replace("İ", "i").replace("I", "ı").lower() not in FINE}
    assert not bad, sorted(bad)[:20]


def test_every_line_has_its_length_and_form(g):
    from sharkyclips import question

    bad = []
    for ln in bank.lines():
        for t in opened(ln):
            if "{" in t or "  " in t or not t:
                bad.append(("slot", t))
            if ln.kind == "title" and ln.fmt == "short":
                full = f"{t} 🔥😱"
                first = re.split(r"[,!?.:]", t)[0]
                if not 25 <= len(full) <= 60 or len(first) > 40 or guidewrite.format_problems(full, g, "short"):
                    bad.append((len(full), len(first), t))
            elif ln.kind == "title":  # some slot of a long video takes it (with or without the game label)
                fits = [x for x in (0, 13, 20) if 55 <= len(f"{t} 🔥😱") + x <= 85]  # a short / a long game label
                if not fits:
                    bad.append((len(t), t))
            elif ln.kind == "hook" and guidewrite.hook_problems(f"{t} 🔥", g):
                bad.append((guidewrite.hook_problems(f"{t} 🔥", g), t))
            elif ln.kind == "question" and question.problem(t, "tr", set(), guided=True):
                bad.append((question.problem(t, "tr", set(), guided=True), t))
            if ln.kind == "title" and ln.shape not in ("twist", "power", "comic"):
                bad.append(("shape", t))
    assert not bad, bad[:20]


def test_a_name_never_carries_an_ending():
    """"{c} DE" / "{e}'İN" would need vowel harmony: every champion has to fit every line."""
    ending = re.compile(r"\{[ceax]\}(?:['’]|[^\W_])|\{[ceax]\} (?:DE|DA|DE|TE|TA|Mİ|MI|MÜ|MU|de|da|mi|mı|mü|mu)\b")
    assert [ln.text for ln in bank.lines() if ending.search(ln.text)] == []


def test_no_two_lines_read_alike():
    def words(t):
        return [w[:5] for w in re.findall(r"[^\W_]+", guidewrite.fold(re.sub(r"\{c\} (?:ile|İLE)|\{\w+\}", "", t)))]

    near = []
    for kind in ("title", "hook", "question", "desc"):
        rows = [(ln, words(ln.text)) for ln in bank.lines() if ln.kind == kind]
        for (a, wa), (b, wb) in itertools.combinations(rows, 2):
            sa, sb = set(wa), set(wb)
            runs = {tuple(wa[i:i + 4]) for i in range(len(wa) - 3)} & {tuple(wb[i:i + 4]) for i in range(len(wb) - 3)}
            if len(sa & sb) / max(1, len(sa | sb)) >= 0.5 or (runs and kind in ("title", "hook")):
                near.append((a.text, b.text))
    assert not near, near[:10]
    assert len({ln.id for ln in bank.lines()}) == len(bank.lines())


CLAIMS = {  # what a line says -> one of these facts has to be needed by it
    r"\bpenta (?:geldi|att|ald|cepte|yapt)|\bpentay[iı]": {"penta", "quadra"},
    r"\bquadra": {"quadra", "penta"}, r"\btriple": {"triple", "quadra"}, r"\bdouble": {"double"},
    r"\bkazandik\b|\bgalibiyet\b(?! (?:yok|gelmedi|onlarda|yolda))|\bzafer ekran": {"win", "win_now", "loss", "comeback"},
    r"\bkaybettik\b|\bbozgun": {"loss", "loss_now"}, r"\bilk kan": {"first_blood", "fb_ally", "fb_enemy"},
    r"\bshutdown": {"shutdown"}, r"\bheadshot": {"headshot"}, r"\bclutch": {"clutch"},
    r"\bbaron": {"baron", "baron_steal", "baron_enemy", "baron_after", "ace_then_baron", "ace"},
    r"\bejder": {"dragon", "dragon_steal", "dragon_enemy", "dragon_after", "dragons_two", "ace_then_dragon"},
}


def test_a_line_claims_only_what_it_needs():
    bad = [(rx, ln.text) for ln in bank.lines() for rx, facts in CLAIMS.items()
           if ln.kind != "question" and re.search(rx, guidewrite.fold(ln.text)) and not ln.needs & facts]
    assert not bad, bad[:20]


def test_every_fact_a_line_names_can_be_found():
    """A typo in a tag would make a line silently impossible."""
    from pathlib import Path

    src = Path(bankfacts.__file__).read_text(encoding="utf-8")
    known = set(re.findall(r'"([a-z_0-9]+)"', src)) | set(bank.SLOT_FACTS.values())
    for k in ("baron", "dragon"):
        known |= {f"{k}_mine", f"{k}_steal", f"{k}_enemy", f"{k}_after", f"ace_then_{k}"}
    known |= {"win_now", "loss_now"}
    assert {x for ln in bank.lines() for x in ln.needs | ln.conflicts} - known == set()


def test_no_empty_line_that_fits_every_clip():
    stock = ("savas bir anda basladi", "sov zamani", "bunu hak etmedim", "her sey bir anda oldu")
    assert [ln.text for ln in bank.lines() if any(x in guidewrite.fold(ln.text) for x in stock)] == []
    free = {ln.situation for ln in bank.lines() if ln.kind in ("title", "hook", "question", "desc") and not ln.needs}
    assert free == {"general"} and not [ln for ln in bank.lines() if ln.kind == "question" and ln.situation == "general"]


# ===================================================================== the facts


def _match(tmp_path, timeline, matches=({"file": "m", "champion": "Ahri", "result": "Win"},), **kw):
    write_json_atomic(tmp_path / "game_events.json", {
        "used": True, "confidence": "high", "matches": list(matches), "events": [],
        "timeline": [{"match": "m", "game_time": e["t"] + 30, **e} for e in timeline], **kw})
    return tmp_path


CLIP = {"start": 100.0, "end": 140.0, "reasons": []}
KILL = {"kind": "kill", "side": "me", "victim": "a"}


def test_match_data_tells_what_happened_in_the_clip_and_in_which_order(tmp_path):
    d = _match(tmp_path, [{**KILL, "t": 20.0}, {"t": 110.0, "kind": "multikill", "side": "me", "n": 3},
                          {"t": 118.0, "kind": "death", "side": "me", "who": "z", "champion": "Zed"},
                          {"t": 125.0, "kind": "ace", "side": "ally"}, {"t": 130.0, "kind": "baron", "side": "ally"},
                          {"t": 300.0, "kind": "dragon", "side": "me", "steal": True}])
    f = bankfacts.of_clip(CLIP, gid="lol", project_dir=d)
    assert {"triple", "multi", "good", "death", "kills_then_death", "ace_after", "baron_after", "took_after",
            "ace_then_baron", "win", "champ", "killer"} <= f.tokens
    assert not f.tokens & {"steal", "dragon", "double", "win_now", "loss", "solo"}  # not in this clip / not on screen
    assert f.values["c"] == "Ahri" and f.values["e"] == "Zed"


def test_the_enemys_baron_and_an_allys_multikill_are_not_mine(tmp_path):
    d = _match(tmp_path, [{"t": 105.0, "kind": "baron", "side": "enemy"},
                          {"t": 110.0, "kind": "multikill", "side": "ally", "n": 4, "champion": "Jinx"},
                          {"t": 112.0, "kind": "kill", "side": "me", "assist": True}])
    f = bankfacts.of_clip(CLIP, gid="lol", project_dir=d)
    assert {"baron_enemy", "ally_multi", "ally_name"} <= f.tokens and f.values["a"] == "Jinx"
    assert not f.tokens & {"baron", "multi", "quadra", "kill"}


def test_a_duel_needs_no_assist_and_nobody_else_around(tmp_path):
    f = bankfacts.of_clip(CLIP, gid="lol", project_dir=_match(tmp_path, [{**KILL, "t": 110.0, "solo": True}]))
    assert "solo" in f
    f = bankfacts.of_clip(CLIP, gid="lol", project_dir=_match(tmp_path, [
        {**KILL, "t": 110.0, "solo": True}, {"t": 113.0, "kind": "kill", "side": "enemy"}]))
    assert "solo" not in f and "kill" in f
    assert "solo" not in bankfacts.of_clip(CLIP, gid="lol", project_dir=_match(tmp_path, [{**KILL, "t": 110.0}]))


def test_untrusted_match_data_is_not_used(tmp_path):
    d = _match(tmp_path, [{"t": 110.0, "kind": "multikill", "side": "me", "n": 5}], confidence="low")
    assert not bankfacts.of_clip(CLIP, gid="lol", project_dir=d).tokens & {"penta", "win", "champ"}
    write_json_atomic(tmp_path / "game_events.json", [1, 2])
    assert not bankfacts.of_clip(CLIP, gid="lol", project_dir=tmp_path).tokens & {"penta", "win"}


def test_the_result_needs_a_source_and_a_contradiction_is_never_written(tmp_path):
    assert not bankfacts.of_clip(CLIP, gid="lol", text="hadi bakalım").tokens & {"win", "loss"}
    assert "loss" in bankfacts.of_clip(CLIP, gid="lol", note="Ahri ile penta yaptım ama kaybettik")
    f = bankfacts.of_clip(CLIP, gid="lol", project_dir=_match(tmp_path, []), note="maçı kaybettik")
    assert not f.tokens & {"win", "loss"} and f.conflicts == [{"kind": "result", "story": "loss", "data": "win"}]
    c = {**CLIP, "reasons": [{"t": 120, "code": "lol_defeat"}]}
    assert {"loss", "loss_now"} <= bankfacts.of_clip(c, gid="lol").tokens


def test_the_note_proves_events_for_the_whole_match_only():
    note = "Ahri ile penta yaptım ama kaybettik"
    assert "penta" not in bankfacts.of_clip(CLIP, gid="lol", note=note)
    f = bankfacts.of_match([CLIP], gid="lol", note=note)
    assert {"penta", "loss", "champ"} <= f.tokens and f.values["c"] == "Ahri"
    seen = {**CLIP, "reasons": [{"t": 110, "code": "lol_triplekill"}]}
    f = bankfacts.of_match([seen], gid="lol", note=note)
    assert not f.tokens & {"penta", "triple"} and f.conflicts[0]["kind"] == "multikill"


@pytest.mark.parametrize("note, wrong", [
    ("Baronu alamadık", "baron"), ("rakip baronu aldı", "baron"), ("ace yedik", "ace"), ("ilk kanı verdik", "first_blood"),
    ("ejderi çaldılar", "dragon_steal"), ("penta yedik", "penta"), ("neredeyse penta yapıyordum", "penta"),
    ("penta kaçtı elimden", "penta"), ("Zed penta attı", "penta"), ("rakip kazandı", "win"), ("neredeyse kazanıyorduk", "win"),
    ("maçı kazanamadık", "win"), ("az kalsın kaybettik", "loss"), ("geri dönemedik", "comeback")])
def test_a_note_about_what_did_not_happen_or_the_others_did(note, wrong):
    """1.2.124 review: the note was read without its side and its "not"."""
    assert wrong not in bankfacts.of_match([CLIP], gid="lol", note=note)


@pytest.mark.parametrize("note, right", [
    ("baronu aldık", "baron"), ("Ahri ile ace attık ama kaybettik", "ace"), ("ilk kanı aldım", "first_blood"),
    ("ejderi çaldık", "dragon_steal"), ("bizim takım baronu aldı", "baron"), ("penta geldi, maçı verdik", "loss"),
    ("rakip çok iyiydi ama penta attım", "penta"), ("geriden gelip kazandık", "comeback")])
def test_a_note_about_what_you_did(note, right):
    assert right in bankfacts.of_match([CLIP], gid="lol", note=note)


def test_an_old_match_file_without_teams_blames_nobody(tmp_path):
    d = _match(tmp_path, [{"t": 105.0, "kind": "baron", "side": "other"}, {"t": 106.0, "kind": "first_blood", "side": "other"},
                          {"t": 107.0, "kind": "ace", "side": "other"}]
               + [{"t": 110.0 + i, "kind": "kill", "side": "other"} for i in range(8)])
    f = bankfacts.of_clip(CLIP, gid="lol", project_dir=d)
    assert "win" in f and not f.tokens & {"baron_enemy", "fb_enemy", "ace_enemy", "comeback", "baron", "ace"}


def test_only_what_the_clip_still_shows_counts(tmp_path):
    late = {**CLIP, "end": 120.0, "reasons": [{"t": 135, "code": "lol_triplekill"}, {"t": 138, "code": "lol_victory"},
                                              {"t": 110, "code": "lol_kill"}]}
    f = bankfacts.of_clip(late, gid="lol")
    assert "kill" in f and not f.tokens & {"triple", "win", "win_now"}
    c = {**CLIP, "id": "c01", "reasons": [{"t": 110, "code": "lol_kill"}, {"t": 135, "code": "lol_triplekill"}]}
    write_json_atomic(tmp_path / "review.json", {"edits": {"c01": {"end": 125.0, "deleted": [[108.0, 112.0]]}}})
    cut = bankfacts.shown(tmp_path, c)
    assert cut["end"] == 125.0 and not bankfacts.of_clip(cut, gid="lol").tokens & {"triple", "kill"}
    words = {"segments": [{"start": t, "end": t + 2, "words": [{"start": t, "end": t + 1, "word": w}]}
                          for t, w in ((101.0, "önce"), (109.0, "silinen"), (130.0, "kesilen"))]}
    said = bankfacts.words_shown(words, cut)
    assert "önce" in said and "silinen" not in said and "kesilen" not in said
    write_json_atomic(tmp_path / "review.json", {"edits": {"c01": {"end": "x"}}})
    assert bankfacts.shown(tmp_path, c)["end"] == 140.0


def test_the_champion_is_never_guessed():
    assert "champ" not in bankfacts.of_clip(CLIP, gid="lol", title="ahri zed bot")  # two names: whose is it?
    assert bankfacts.of_clip(CLIP, gid="lol", title="ahri mid").values["c"] == "Ahri"
    assert "champ" not in bankfacts.of_clip(CLIP, gid="lol", title="ranked", text="ahri geliyor")


def test_the_final_score_needs_the_whole_match(tmp_path):
    tl = [{**KILL, "t": 60.0 * i} for i in range(1, 12)]
    end = [{"code": "lol_victory", "t": 900}]
    f = bankfacts.of_match([CLIP], gid="lol", project_dir=_match(tmp_path, tl, events=end))
    assert f.values["k"] == "11" and {"kills_many", "scored", "win"} <= f.tokens
    late = [{**e, "game_time": e["t"] + 600} for e in tl]
    f = bankfacts.of_match([CLIP], gid="lol", project_dir=_match(tmp_path, late, events=end))
    assert "k" not in f.values and "kills_many" not in f  # the recording began in the middle of the match
    f = bankfacts.of_match([CLIP], gid="lol", project_dir=_match(tmp_path, tl, events=end), whole=False)
    assert "k" not in f.values  # a best-of video tells no numbers of the match


@pytest.mark.parametrize("said, fact", [
    ("Ulan ultim var sanıyordum", "cue_no_ulti"), ("kanka çok pardon", "cue_sorry"), ("oha kaç tane geliyor ya", "cue_swarm"),
    ("mute attım direkt", "cue_mute"), ("ben nasıl öldüm arada", "cue_how_died"), ("FF'leyelim mi bu oyunu", "cue_ff"),
    ("yine çalacaklar diye korktum", "cue_fear_steal"), ("iyi denedi", "cue_nice_try"), ("kule altına daldım resmen", "tower"), ("allah allah ne oldu", "surprise")])
def test_what_was_said(said, fact):
    assert fact in bankfacts.of_clip(CLIP, gid="lol", text=said)


@pytest.mark.parametrize("said, fact", [
    ("ADC satış mı o da güzel", "cue_sold"), ("sen çalacaktın yani", "cue_fear_steal"), ("o nasıl kaçırdın lan onu", "surprise"),
    ("Allah Allah Allah Allah Allah", "surprise"), ("buna ben neden oldum", "death"), ("ben zengin nasıl oldum", "cue_how_died"),
    ("kule altında bekleyin", "tower")])
def test_what_was_not_said(said, fact):
    assert fact not in bankfacts.of_clip(CLIP, gid="lol", text=said)


def test_shooters_use_what_the_screen_and_the_words_say():
    c = {**CLIP, "reasons": [{"t": 110, "code": "df_multikill", "value": "4"}, {"t": 120, "code": "df_extracted"}]}
    f = bankfacts.of_clip(c, gid="delta_force", events=[{"key": "clutch"}, {"key": "1v3"}])
    assert {"fps_multi", "extract", "clutch", "count", "versus"} <= f.tokens and f.values["n"] == "4"
    assert not f.tokens & {"lol", "quadra", "triple"}


# ===================================================================== the choice


def facts(*tokens, **values):
    f = Facts()
    f.add("lol", *tokens)
    for k, v in values.items():
        f.give(k, v)
    return f


def pick(g, f, **kw):
    kw = {"fmt": "short", "gid": "lol", "key": "p:c01", **kw}
    return bankpick.titles(g, f, **kw)


def test_only_proven_lines_and_none_that_contradicts():
    f = facts("double", "multi", "kill", "death", "kills_then_death", c="Ahri")
    for ln in bank.of("title", "short"):
        if bankpick.proven(ln, f):
            assert ln.needs <= f.tokens and not ln.conflicts & f.tokens
            assert "win" not in ln.needs and "{e}" not in ln.text


def test_the_combined_situation_first_and_four_builds(g):
    f = facts("triple", "multi", "good", "kill", "loss", c="Ahri")
    out = pick(g, f, quotes=["oha kaç tane geliyor ya"])
    assert [o["style"] for o in out] == ["twist", "power", "comic", "quote"]
    assert out[0]["situation"] == "good_loss" and out[3]["text"].startswith('"OHA KAÇ TANE GELİYOR YA!"')
    for i, o in enumerate(out):
        assert not guidewrite.format_problems(o["text"], g, "short", i, "lol") and 25 <= len(o["text"]) <= 60


def test_a_quote_that_says_nothing_is_not_a_title(g):
    out = pick(g, facts("talk"), quotes=["zed aşağıda zed bot lan"])
    assert all(o["style"] != "quote" for o in out)


def test_never_empty_and_lines_for_any_clip_come_last(g):
    out = pick(g, facts())
    assert len(out) == 4 and {o["situation"] for o in out} == {"general"}
    assert not any(o["situation"] == "general" for o in pick(g, facts("talk"), key="p:c02"))


def test_no_line_twice_in_a_video_nor_in_the_last_hundred(g):
    f = facts("death", "talk", "laugh", c="Ahri")
    used, ids = [], []
    for i in range(12):
        out = pick(g, f, used=used, key=f"p:c{i}")
        assert len(out) == 4
        used += [o["text"] for o in out]
        ids += [o["line"] for o in out]
    assert len(ids) == len(set(ids)) and set(ids) == set(bankpick.memory()["recent"]["title"])
    again = pick(g, f, key="q:c01")  # another video: still none of the last 100
    assert not {o["line"] for o in again} & set(ids)


def test_the_same_clip_gets_new_titles_every_time(g):
    f = facts("penta", "multi", "good", "kill", c="Ahri")
    seen = []
    for _ in range(4):
        out = [o["text"] for o in pick(g, f, seen=seen)]
        assert not set(out) & set(seen) and len(out) == 4
        seen += out


def test_a_finished_title_leads_back_to_its_line():
    for ln in bank.lines():
        if ln.kind == "title":
            for t in opened(ln):
                got = bankpick.line_of(f"{t} 🔥😱 (LEAGUE OF LEGENDS)")
                assert got is not None and (got.id == ln.id or got.slots), (t, got)
    assert bankpick.line_of("BUGÜN PAZARDAN DOMATES ALDIM!") is None


def test_what_you_pick_moves_up_and_what_you_pass_moves_down(g):
    f = facts("penta", "multi", "good", "kill")
    pool = [ln for ln in bank.of("title", "short") if bankpick.proven(ln, f) and ln.situation == "penta" and ln.shape == "twist"]
    a, b = pool[0], pool[1]
    for _ in range(3):
        bankpick.liked(a.text + " 🔥")
        bankpick.skipped([b.text])
    order = [ln.id for ln in bankpick._candidates("title", f, "short", bankpick.memory(), key="k")]
    assert order[0] == a.id and order.index(b.id) > len(pool) // 2
    assert bankpick._path().parent == guide.folder()  # this PC only


def test_your_own_title_becomes_a_line(g):
    f = facts("ace", "good", c="Lissandra")
    ln = bankpick.own_line("Lissandra ile dondurduk, ace bizim oldu 🔥", f, "Lissandra")
    assert ln["text"] == "{c} İLE DONDURDUK, ACE BİZİM OLDU!" and "ace" in ln["needs"]
    assert bankpick.add_own(ln) and not bankpick.add_own(ln)
    assert bankpick.line_of("AHRI İLE DONDURDUK, ACE BİZİM OLDU! 🔥").situation == ln["situation"]
    own = bank.line_id(ln["text"])
    d = bankpick.memory()
    assert own in d["recent"]["title"]  # it is this clip's title now: not again right away
    assert own in {x.id for x in bankpick._candidates("title", facts("ace", "good", c="Ahri"), "short", d)}
    assert own not in {x.id for x in bankpick._candidates("title", facts("death", c="Ahri"), "short", d)}
    for bad, why in (("KISA!", "length"), ("X" * 80, "length"), ("BUGÜN PAZARDAN DOMATES ALDIM", "situation"),
                     ("KAAN YİNE GELMEDİ, ACE ONLARIN!", "situation"), ("ZED YOKKEN ACE ATMAK ÇOK KOLAY!", "situation"),
                     ("BEŞTE 5 YAPTIK, ACE BİZİM OLDU!", "situation")):  # names / numbers are true for one clip only
        with pytest.raises(ValueError, match=why):
            bankpick.own_line(bad, facts(), None)


@pytest.mark.parametrize("title, known", [
    ("ACE YEDİK, YİNE DE GÜLÜYORUZ!", {"ace_enemy", "laugh", "talk"}), ("ACE YEDİK, YİNE DE GÜLÜYORUZ!", {"ace", "laugh"}),
    ("BARONU ONLARA VERDİK, HELAL OLSUN!", {"baron", "talk"}), ("PENTAYI KAÇIRDIM, ELİM TİTREDİ!", {"penta", "quadra"}),
    ("KEDİM KLAVYEYE ATLADI, OYUN BİTTİ!", {"talk", "surprise", "death", "kill"}),
    ("ACE ATTIK, KEYFİMİZ YERİNDE!", {"talk", "kill"}), ("ZENGİN OLDUM, KİMSE TUTAMAZ BENİ!", {"death", "talk"})])
def test_a_typed_title_is_refused_when_the_clip_does_not_prove_it(title, known):
    """1.2.124 review: it would come back on clips where it is not true."""
    with pytest.raises(ValueError, match="situation"):
        bankpick.own_line(title, facts(*known), None)


def test_a_guide_with_other_numbers_still_gets_titles(g):
    f = facts("penta", "multi", "good", "kill", "win", c="Ahri")
    for fmt, rules in (("long", {"long_emojis": 3}), ("short", {"short_emojis": [3, 3]}), ("long", {"long_len": [25, 50]}),
                       ("long", {"long_len": [85, 95]})):
        other = {**g, "rules": {**g["rules"], **rules}}
        out = bankpick.titles(other, f, fmt=fmt, gid="lol", key="p:x")
        assert len(out) == 4 and len({o["text"] for o in out}) == 4, (rules, out)
        assert all(len(o["text"]) <= 100 for o in out)
        if "emojis" in str(rules):
            assert not [e for i, o in enumerate(out) for e in guidewrite.format_problems(o["text"], other, fmt, i, "lol")]


def test_a_lecture_never_gets_a_gamers_question(monkeypatch, g):
    from sharkyclips import question

    p = _turkish("bank-lecture")
    assert question.guided_here(p)
    hl = read_json(p.dir / "highlights.json")
    write_json_atomic(p.dir / "highlights.json", {**hl, "mode": "lecture"})
    assert not question.guided_here(p)
    monkeypatch.setattr(question, "from_guide", lambda *a: pytest.fail("a gamer's question"))
    assert question.write(p, hl["candidates"][0], None) is None


def test_a_name_said_five_times_never_slows_the_app_down(g):
    """1.2.124 security review: five open names in one line took 5.8 s to look up."""
    import time

    with pytest.raises(ValueError, match="situation"):
        bankpick.own_line("AHRI AHRI AHRI AHRI AHRI ACE!", facts("ace"), "Ahri")
    bankpick.add_own({"text": "{c} {c} {c} {c} {c} ACE!", "needs": ["ace"], "situation": "ace"})  # an odd saved file
    t = time.perf_counter()
    assert bankpick.line_of("BU " * 32 + "BİTTİ!") is None and bankpick.line_of("A " * 5000) is None
    assert time.perf_counter() - t < 0.5


def test_a_locked_memory_file_never_stops_a_title(g, monkeypatch):
    def locked(*a, **k):
        raise PermissionError("in use")

    monkeypatch.setattr(bankpick, "_save", locked)
    bankpick.liked(bank.of("title", "short")[0].text)
    bankpick.skipped([bank.of("title", "short")[1].text])
    assert len(pick(g, facts("talk"))) == 4


def test_a_broken_memory_file_is_only_an_empty_one(g):
    bankpick._path().parent.mkdir(parents=True, exist_ok=True)
    for text in ("{", "[1]", '{"recent": 5, "own": [3, {"x": 1}], "liked": null}',
                 '{"recent": {"title": 7}, "own": "x", "liked": [1], "skipped": {"a": "b"}}'):
        bankpick._path().write_text(text, encoding="utf-8")
        assert len(pick(g, facts("talk"))) == 4


def test_the_model_only_points_at_a_line(g, monkeypatch):
    from sharkyclips import llm

    monkeypatch.setattr(llm, "available", lambda: True)

    class M:
        answer = {"best": [3, 77, "x"]}

        def json(self, _s, prompt, schema, **kw):
            assert list(schema["properties"]) == ["best"]
            if isinstance(self.answer, Exception):
                raise self.answer
            return self.answer

    f = facts("penta", "multi", "good", "kill")
    m = M()
    assert bankpick.ask_model(m, f, what="x", said="", moment=None) == []  # nonsense in the answer: the code decides
    m.answer = {"best": [3, 77]}
    got = bankpick.ask_model(m, f, what="x", said="", moment=None)
    assert len(got) == 1 and bank.by_id(got[0]).situation == "penta"
    m.answer = RuntimeError("no server")
    assert bankpick.ask_model(m, f, what="x", said="", moment=None) == []
    assert bankpick.ask_model(None, f, what="x", said="", moment=None) == []


def test_long_titles_carry_the_label_and_the_story_has_an_end(g):
    f = facts("ace", "win", "first_blood", "talk", "good", c="Ahri", d=9, k=5, **{"as": 3})
    f.add("deaths_many", "scored")
    out = bankpick.titles(g, f, fmt="long", gid="lol", key="p:full")
    assert len(out) == 4
    for i, o in enumerate(out):
        assert not guidewrite.format_problems(o["text"], g, "long", i, "lol"), o
    st = bankpick.story(g, f, key="p:full")
    assert 3 <= len(st["story"]) <= 4 and "zafer ekranı" in st["story"][-1] and st["intro"] and st["comment_topic"]
    empty = bankpick.story(g, facts(), key="p:full")
    assert empty["story"] and empty["intro"] and empty["comment_topic"]


# ===================================================================== in the app


def _turkish(pid):
    p = _lol_project(pid)
    p.save_meta({**p.load_meta(), "content_language": "tr"})
    return p


def test_titles_again_and_the_question_need_no_ai(monkeypatch, g):
    from sharkyclips import analyze, llm, question

    _fake(monkeypatch, GuideLLM())
    p = _turkish("bank-again")
    analyze.analyze_project(p, out_lang="tr", translate=False)

    def boom(*a, **k):
        raise AssertionError("no AI here")

    monkeypatch.setattr(llm, "session", boom)
    monkeypatch.setattr(llm, "lazy_session", boom)
    before = read_json(p.dir / "highlights.json")["candidates"][0]["publish"]
    old = [o["text"] for o in before["title_options"]]
    pub = analyze.regenerate_titles(p, "c01", description=True)
    new = [o["text"] for o in pub["title_options"]]
    assert len(new) == 4 and not set(new) & set(old)
    assert pub["hook_text"] == before["hook_text"]  # the hook on the picture is never touched by new titles
    c = read_json(p.dir / "highlights.json")["candidates"][0]
    q = question.write(p, c, None)
    assert q and q in c["publish"]["description"]
    assert question.write(p, c, None) not in (None, q)  # "Another one"


def test_the_endpoints_learn_and_add_your_title(monkeypatch, g):
    from fastapi.testclient import TestClient

    from sharkyclips import analyze
    from sharkyclips.web import app as A

    _fake(monkeypatch, GuideLLM())
    p = _turkish("bank-api")
    analyze.analyze_project(p, out_lang="tr", translate=False)
    monkeypatch.setattr(A, "llm_available", lambda: False)
    base = f"/api/easy/clips/{p.id}/c01"
    with TestClient(A.app) as c:
        r = c.post(f"{base}/title-pick", json={"pick": 1}).json()
        assert not r["title_choice"].get("add")
        picked = bankpick.line_of(r["title"]).id
        assert bankpick.memory()["liked"] == {picked: 1}
        assert c.post(f"{base}/style-line").json()["ok"] is False  # an option is the bank's already
        r = c.post(f"{base}/titles-again", json={}).json()
        assert r["job"], r  # works with the AI off
        skipped = bankpick.memory()["skipped"]
        assert len(skipped) == 3 and picked not in skipped
        from sharkyclips.web import multipost, share

        # (typed title: the clip proves it)
        multipost.save_clip_store(p, "c01", drafts={"youtube": {"title": "AHRI İLE COŞTUM, PENTA BANA YAZILDI!"}})
        assert share.title_choice(p, A._cand(p, "c01"))["add"] is True
        r = c.post(f"{base}/style-line").json()
        assert r["ok"] is True, r
        assert bankpick.memory()["own"][0]["text"] == "{c} İLE COŞTUM, PENTA BANA YAZILDI!"
        assert share.title_choice(p, A._cand(p, "c01"))["add"] is False
        end = time.monotonic() + 60  # the titles job writes the bank's memory: never into the next test
        while any(j.status in ("queued", "running") for j in A.jobs.for_project(p.id)):
            assert time.monotonic() < end, "the titles job never ended"
            time.sleep(0.05)


def test_with_the_guide_off_nothing_of_the_bank_is_used(monkeypatch):
    from sharkyclips import analyze, question

    _fake(monkeypatch, GuideLLM())
    p = _lol_project("bank-off")
    analyze.analyze_project(p, out_lang="tr", translate=False)
    pub = read_json(p.dir / "highlights.json")["candidates"][0]["publish"]
    assert "bank" not in (pub.get("title_checks") or {}) and not bankpick._path().is_file()
    assert not question.guided("tr") and question.guided("en") is False


# ===================================================================== 1.2.125: a clip in which you die


@pytest.mark.parametrize("text", ["TEK KİŞİYE GİRDİM, ÜÇ KILL İLE ÇIKTIM!", "{c} İLE DALDIM, ÇIKTIĞIMDA BEŞİ DE YOKTU!", "HERKES DÜŞTÜ, BEN HÂLÂ BURADAYIM!",
                                  "TRIPLE KILL CEPTE, SIRADAKİ GELSİN!", "GELEN GİTTİ, SIRADAKİ GELSİN", "KULE BİLE DURDURAMADI"])
def test_a_line_that_says_you_came_out_alive_needs_a_clip_without_your_death(text):
    ln = next(x for x in bank.lines() if x.text == text)
    f = facts("death", *ln.needs, c="Ahri", n=3, v="1v3")
    assert ln.needs <= f.tokens
    assert ln.id not in {x.id for x in bankpick._candidates(ln.kind, f, "short", bankpick.memory())}
    f.tokens.discard("death")
    assert ln.id in {x.id for x in bankpick._candidates(ln.kind, f, "short", bankpick.memory())}


def test_no_text_of_a_death_clip_says_you_survived(g):
    """Every situation the bank knows, together with your death: titles, hooks and descriptions."""
    everything = {t for ln in bank.lines() for t in ln.needs} | {ln.situation for ln in bank.lines()}
    f = facts("death", *everything, c="Ahri", e="Zed", a="Lux", x="Yone", n=3, v="1v3")
    seen = 0
    for kind in ("title", "hook", "desc"):
        for ln in bankpick._candidates(kind, f, "short", bankpick.memory()):
            seen += 1
            assert not bank.says_survived(ln.text) or ln.needs & bank.DIED, ln.text
    assert seen > 150
    assert not {"extract"} & {ln.situation for ln in bankpick._candidates("hook", f, "short", bankpick.memory())}


def test_your_own_line_about_surviving_stays_off_a_death_clip():
    d = {**bankpick.memory(), "own": [{"text": "ACE ATTIK, BEN YİNE SAĞ ÇIKTIM!", "needs": ["ace"], "situation": "ace", "rank": 90}]}
    mine = bank.line_id("ACE ATTIK, BEN YİNE SAĞ ÇIKTIM!")
    assert mine in {x.id for x in bankpick._candidates("title", facts("ace", c="Ahri"), "short", d)}
    assert mine not in {x.id for x in bankpick._candidates("title", facts("ace", "death", c="Ahri"), "short", d)}


def test_the_weak_lines_are_gone():
    text = "\n".join(ln.text for ln in bank.lines())
    for bad in ("BEDAVA TERAPİ", "KARŞISI BOŞ KALDI", "OYUN DEĞİL BEN", "BU SAHNEYİ SAKLADIK", "BENDE UZUN BİR YERİ", "MAÇIN BU PARÇASI", "BENİ SATAN ÇIKTI",
                "KULE HÂKİM", "MAÇ YAPMADI", "BİRAZ TESADÜF"):
        assert bad not in text
