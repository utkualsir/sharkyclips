"""What is PROVEN about one clip (or a whole match) for the "My style" text bank (1.2.124).

A fact is a short token ("triple", "kills_then_death", "win"); a line of stylebank.py is only used when all the tokens
it needs are here. Sources, best first: the match data (game_events.json: every kill, objective and result with its
side), the events found on the game screen (the clip's reasons), the clip's own words (only for what was SAID), and
the creator's note / project name for the result of the match. Nothing is ever guessed: no source = no fact.
"""

from __future__ import annotations

import re
from pathlib import Path

from .guidewrite import champions_in, claimed, fold, levels, said_result

KILL_THEN_DEATH_S = 30.0
AVENGE_S = 15.0
FIGHT_KILLS, FIGHT_S = 4, 15.0
SOLO_CLEAR_S = 8.0       # a kill without an assist is only a duel when nobody else fought around it
COMEBACK_BEHIND = 6
LATE_START_S = 90.0      # a recording that began later than this into the match can't tell the final score
MANY_KILLS, MANY_DEATHS, NEMESIS = 10, 7, 3
MULTI = {2: "double", 3: "triple", 4: "quadra", 5: "penta"}
SCREEN_MULTI = {"lol_doublekill": 2, "lol_triplekill": 3, "lol_quadrakill": 4, "lol_pentakill": 5}
SHOOTERS = {"delta_force", "cs2", "valorant", "apex", "arc_raiders", "fortnite", "marvel_rivals", "overwatch", "pubg",
            "warzone", "battlefield_6", "battlefield", "rainbow_six", "cod"}

# what somebody SAYS in the clip (folded Turkish: no accents, lower case) -> the fact
CUES = {
    "cue_no_ulti": r"\bulti\w* (?:var|hazir|geldi) (?:san|zan)\w*|\bultim? yok(?:mus)?\b|\bulti yoktu",
    "cue_sorry": r"\bpardon\b|\bozur dile\w*|\bkusura bakma|\bbenim hata\w*|\bhata bende\b",
    "cue_sold": r"\bsatti(?:n|lar|niz)?\b|\bsatiyor\w*|\bsatildi[km]\b|\bbeni sat\w*",
    "cue_mute": r"\bmute (?:u )?(?:att?i[mk]|atiyorum|atiyoruz|bastim|yedin\w*)\b|\bmuteledi[mk]\b|\bmuteliyorum\b|\bsessize ald[iu][mk]\b",
    "cue_duo": r"\bduom\w*|\bduo(?:mla|yla|muz)?\b",
    "cue_swarm": r"\bkac (?:tane|kisi) (?:geliyor|gelmis|geldi)|\b(?:iki|uc|dort|bes|\d) kisi (?:benim|bana|ustume|basimda)",
    "cue_tower_shot": r"\bkule\w* (?:\w+ )?(?:bana|beni) vur\w*",
    "tower": r"\bkule\w* alt\w* (?:\w+ ){0,2}(?:gir|dal|al|kes|vur|oel)\w*(?:d[iu][mk]|yorum|yoruz)\b|"
             r"\bdive (?:at|la)\w*(?:[dt][iu][mk]|yorum|yoruz)\b",  # you went in ("kule altında bekleyin" is no dive)
    "cue_how_died": r"\b(?:nasil|neden|niye|nereden) oeldum\b",
    "cue_ff": r"\bff\b|\bffley\w*|\bteslim olalim\b|\boyunu verelim\b",
    "cue_no_ff": r"\b(?:ff|teslim) (?:atma\w*|basma\w*|verme\w*|olma\w*|yok)\b",
    "cue_dodge": r"\bdodge ?(?:ladim|attim|ledim|ettim)\b|\bhepsini dodge\w*|\b(?:sweet|guzel|temiz|iyi) dodge\b",
    "cue_praise": r"\bcok guzel\b|\bcok iyi(?:sin)?\b|\btemiz (?:is|boyle|oynadi\w*)\b|\bhelal\b|\bbravo\b|\bmukemmel\b|\beline saglik\b|"
                  r"\bguzel(?:di)? kanka\b|\bne guzel (?:yap|oyna|at)\w+",
    "cue_nice_try": r"\biyi dene(?:di|din|me)\w*|\bnice try\b",
    "cue_carry": r"\btasiyo\w*|\btasiyi[cr]\w*|\bhard carry\b|\bcarryl\w+",
    "baron_enemy": r"\bbaron\w* (?:u )?(?:adamlar|onlar|rakip) al\w*",
    "cue_ulti_hit": r"\bne ulti\w* att\w*|\bultiye bak\b|\bguzel ulti\b|\bnasil ulti att\w*",
    "cue_fear_steal": r"\bcalacak(?:lar)?\b|\bcalmasin(?:lar)?\b|\bcalarlar\b",
    "cue_pray": r"\bdua (?:et|edi)\w*|\bbismillah\b|\byarabbi\b|\ballahim (?:ne olur|lutfen|yardim)",
    "cue_bug": r"\bbug\b|\bbuga\b|\boyun bozuk\b|\bbuglu\b",
    "cue_teleport": r"\bteleport\w* at\w*|\btp at\w*|\bisinlan(?:di|iyor)\b",
    "cue_said_kill": r"\b(?:ilk|bir|nihayet|sonunda) kill (?:al|gel)\w*",
    "escape": r"\bkurtuldum\b|\bkacabildim\b|\bkactim\b|\boelmedim\b|\bhala (?:yasiyorum|hayattayim)\b|\bnasil (?:yasadim|kactim|oelmedim)\b",
    "defense": r"\bsavun(?:duk|uyoruz|uyorum|dum)\b|\bburadan gecemez\w*|\bkapiyi tut(?:uyorum|tum|tuk)\b",
}
SURPRISE = (r"\boha\b|\bne oldu\b|\bnasil ya\b|\byok artik\b|\binanam\w+|\bsaka mi\b|\bne oluyor\b|\bnoluyo\w*|"
            r"\ballah allah\b|\bbu ne ya\b|\bnasil kac(?!ir)\w+|\bgercekten mi\b|\bnasil oldu (?:lan|ya|bu|o)\b|\bhayda\b")
ARGUE = (r"\bmute\b", r"\btrash\b", r"\bsatiyor\w*", r"\b(?:niye|neden) gelm\w+", r"\bne yapiyorsun\b", r"\bne yapmaya calis\w+",
         r"\bsenin yuzun\w+", r"\bsuc(?:u|lu) \w*sen\w*", r"\bbos konus\w*", r"\byalan soyl\w*", r"\bboyle olur mu\b",
         r"\bbana mi dedin\b", r"\breport\w*|\braporla\w*", r"\bsalak\w*", r"\bsifir fayda\b", r"\boynamayi bil\w+",
         r"\bniye (?:girdin|kactin|bekliyorsun)\b", r"\bugrasamam\b")
LAUGH = r"\b(?:ha ){2,}|\bhaha\w*|\bkahkaha\w*|\bguldurme\w*|\bgulmekten\b"


# 1.2.126: what a chat is ABOUT: only when it comes up at least twice in the clip (one word in passing is no topic)
TOPICS = {
    "topic_food": r"\byeme[kg]\w*|\bacikt\w+|\bpizza\w*|\bhamburger\w*|\blahmacun\w*|\bkebap\w*|\bkebab\w*|\bmakarna\w*|\bpilav\w*|"
                  r"\btost\w*|\bkahvalti\w*|\bcorba\w*|\bboerek\w*|\bborek\w*|\bkarnim ac\b",
    "topic_money": r"\bpara(?:m|n|si|yi|ya|dan|lar\w*|miz|yla)?\b|\blira\w*|\bmaas\w*|\bborc\w*|\bkredi\w*|\bbankaya\b|\bbankadan\b",
    "topic_school": r"\bokul\w*|\bdersi?m?\b|\bdersler\w*|\bsinav\w*|\boedev\w*|\bodev\w*|\buniversite\w*|\bogretmen\w*|\boegretmen\w*|\bvizeler\w*",
    "topic_sleep": r"\buyku\w*|\buyudu[mnk]\b|\buyuyama\w*|\buyuyac\w*|\buyandi[mnk]\b|\bsabahladi\w*|\byatac\w*",
    "topic_patch": r"\bpatch\w*|\byama(?:da|yi|lar|si|dan|nin)?\b|\bnerf\w*|\bbuffla\w*|\bguncelleme\w*",
    "topic_team": r"\btakim(?:im|imiz|in|a|da|dan|i)?\b|\bteam\w*",
}
TOPIC_MIN = {"topic_team": 3}
# the same words about the GAME: "hook yemekten", "ders vereceğim", gold that is short for the next item
GAME_TALK = (r"\b(?:(?:hook|ulti|stun|skill|yeteneg|yetenek|hasar|damage|dayak|tokat|sopa|cc|grab|kombo|mermi|kursun|headshot|gank|"
             r"slow|root|combo|flash)\w{0,4}|[qwer]) (?:\w+ )?ye(?:mek|mey|me[ds])\w*|\bders\w* (?:ver|ol|al|cikar)\w*")
GAME_MONEY = r"\bitem\w*|\bgold\w*|\baltin\w*|\besya\w*|\bfarm\w*|\bminyon\w*|\bbase\w*|\brecall\w*|\bcreep\w*|\bkule\w*|\bsilah\w*|\bloot\w*"
# the enemy gave up: only when somebody says so about THEM ("rakip ff attı"); "ff atalım" is our own talk
ENEMY_FF = (r"\b(?:rakip\w*|karsi\w*|adamlar|onlar|dusman\w*) (?:\w+ ){0,2}(?:ff|teslim|surrender) ?(?:e |a )?"
            r"(?:att?i(?:lar)?|verdi(?:ler)?|bast?i(?:lar)?|oldu(?:lar)?|etti(?:ler)?|cekti(?:ler)?)\b|"
            r"\b(?:rakibe|adamlara|onlara|karsiya) (?:\w+ )?ff (?:verdirdi[mk]|attirdi[mk]|bastirdi[mk])\b")
UNSURE = r"\b(?:mi|mu|miydi|muydu|sandi\w*|saniyo\w*|zannet\w*|bilmi\w*|herhalde|galiba|belki|keske|olsa\w*|atsa\w*|verse\w*|yoksa)\b"
RANKED = r"\bdereceli\w*|\branked\w*|\blp\b"  # only the creator's note: the game's own data doesn't name the queue
CARRIED_KILLS, CARRIED_ASSISTS = 1, 3


TELLING = (r"\bdikkat ed\w+|\bbana vur\w*|\byapamadim\b|\byardim ed\w*|\bgirmeyin\b|\bgelmeyin\b")


def heard(text: str) -> str:
    """Folded words for the cues; "öldüm" stays "oeldum" ("oldum" = "I became" is something else)."""
    low = re.sub("ö(?=l)", "oe", str(text or "").replace("İ", "i").replace("I", "ı").lower())
    return " ".join(re.findall(r"[^\W_]+", fold(low)))


def telling(line: str) -> bool:
    """A spoken line that tells something about the moment on its own ("OHA KAÇ TANE GELİYOR YA!"): only such a line is
    worth a title; "ZED BOT LAN" is clearly heard and still says nothing to a viewer."""
    low = heard(line)
    return any(re.search(rx, low) for rx in (*CUES.values(), SURPRISE, *ARGUE, TELLING))


class Facts:
    """tokens: the proven facts; values: what fills {c}, {e} ... (as written, not in capitals)."""

    def __init__(self) -> None:
        self.tokens: set[str] = set()
        self.values: dict[str, str] = {}
        self.conflicts: list[dict] = []

    def add(self, *names: str) -> None:
        self.tokens.update(names)

    def give(self, slot: str, value) -> None:
        from .bank import SLOT_FACTS

        if value not in (None, ""):
            self.values[slot] = str(value)
            self.tokens.add(SLOT_FACTS[slot])

    def __contains__(self, name: str) -> bool:
        return name in self.tokens


def game_data(project_dir: str | Path | None) -> dict:
    """The project's match data when it can be trusted ({} = none)."""
    from ..project import read_json

    if not project_dir:
        return {}
    p = Path(project_dir) / "game_events.json"
    try:
        d = read_json(p) if p.is_file() else {}
    except Exception:  # noqa: BLE001 - a broken file = no match data
        return {}
    if not isinstance(d, dict) or not d.get("used") or str(d.get("confidence") or "") not in ("high", "medium"):
        return {}
    return d


def _timeline(gd: dict) -> list[dict]:
    return sorted((e for e in gd.get("timeline") or [] if isinstance(e, dict) and e.get("kind")), key=lambda e: float(e.get("t") or 0))


def _match_at(gd: dict, start: float, end: float) -> dict | None:
    """The match a moment belongs to: the only one of the recording, else the one with an event right there."""
    ms = [m for m in gd.get("matches") or [] if isinstance(m, dict)]
    if len(ms) <= 1:
        return ms[0] if ms else None
    names = {e.get("match") for e in _timeline(gd) if start - 60 <= float(e.get("t") or 0) <= end + 60}
    return next((m for m in ms if m.get("file") in names), None) if len(names) == 1 else None


def _ours(e: dict) -> bool:
    return e.get("side") in ("me", "ally")


def _my_kill(e: dict) -> bool:
    return e.get("side") == "me" and e["kind"] in ("kill", "multikill") and not e.get("assist")


def _screen_events(c: dict) -> list[dict]:
    """The clip's reasons (found on the game screen) in the timeline's form."""
    out = []
    for r in c.get("reasons") or []:
        code, t = str(r.get("code") or ""), float(r.get("t") or 0)
        e = None
        if code in SCREEN_MULTI:
            e = {"kind": "multikill", "side": "me", "n": SCREEN_MULTI[code]}
        elif code in ("lol_kill", "df_kill", "df_revenge"):
            e = {"kind": "kill", "side": "me"}
        elif code == "df_multikill":
            n = int(r["value"]) if str(r.get("value") or "").isdigit() else 2
            e = {"kind": "multikill", "side": "me", "n": n, "shooter": True}
        elif code in ("lol_death", "df_death"):
            e = {"kind": "death", "side": "me"}
        elif code == "lol_first_blood":
            e = {"kind": "first_blood", "side": "me"}
        elif code == "lol_ace":
            e = {"kind": "ace", "side": "ally", "with_me": True}
        elif code in ("lol_baron", "lol_dragon", "lol_baron_steal", "lol_dragon_steal"):
            e = {"kind": "baron" if "baron" in code else "dragon", "side": "me", "steal": code.endswith("_steal")}
        if e:
            out.append({**e, "t": t})
    return sorted(out, key=lambda e: e["t"])


def _victims(f: Facts, evs: list[dict], names: dict[str, str]) -> None:
    """{r}: a champion YOU killed (never one you only helped with). Unknown = no slot, never a guess."""
    kills = [(e, e.get("victim_champion") or names.get(str(e.get("victim") or "").casefold())) for e in evs
             if _my_kill(e) and e.get("victim")]
    deaths = [e["t"] for e in evs if e["kind"] == "death"]
    if "solo" in f:  # a line about the duel names the one you met there
        kills = [k for k in kills if k[0].get("solo")]
    elif deaths:  # "X öldü, ben de öldüm": the one that fell before you
        kills = [k for k in kills if k[0]["t"] <= deaths[-1]]
    if kills and kills[-1][1]:
        f.give("r", kills[-1][1])


def _names(tl: list[dict]) -> dict[str, str]:
    """Player -> champion, as the match data itself says it somewhere."""
    return {str(e["who"]).casefold(): str(e["champion"]) for e in tl if e.get("who") and e.get("champion")}


def _events(f: Facts, evs: list[dict], from_match: bool, names: dict[str, str] | None = None) -> None:
    """The facts of the events of one clip (or of the whole match), and of their order."""
    mine = [e for e in evs if _my_kill(e)]
    deaths = [e for e in evs if e["kind"] == "death"]
    best = max([int(e.get("n") or 2) for e in mine if e["kind"] == "multikill"] or [0])
    if mine:
        f.add("kill")
    if best >= 2:
        shooter = any(e.get("shooter") for e in mine)
        f.add("multi")
        if shooter and best >= 3:
            f.add("fps_multi")
            f.give("n", best)
        else:
            f.add(MULTI[min(best, 5)])
    if best < 2 and any(e.get("solo") and not any(o is not e and o["kind"] in ("kill", "multikill", "death")
                                                  and abs(o["t"] - e["t"]) <= SOLO_CLEAR_S for o in evs) for e in mine):
        f.add("solo")
    for e in evs:
        k, side = e["kind"], e.get("side")
        if k == "first_blood":
            if side in ("me", "ally", "enemy"):  # "other": an old match file that doesn't know the teams
                f.add({"me": "first_blood", "ally": "fb_ally", "enemy": "fb_enemy"}[side])
        elif k == "ace":
            if side != "other":
                f.add("ace" if _ours(e) else "ace_enemy")
            if _ours(e) and (side == "me" or e.get("with_me") or any(
                    o.get("side") == "me" and o["kind"] in ("kill", "multikill") and -12 <= o["t"] - e["t"] <= 1 for o in evs)):
                f.add("ace_mine")
        elif k in ("baron", "dragon"):
            if _ours(e):
                f.add(k)
                if side == "me":
                    f.add(f"{k}_mine")
                if e.get("steal"):
                    f.add(f"{k}_steal", "steal")
                    if e.get("last_hit"):  # yours was the last hit ("ÇALDIM"), not only the team's ("ÇALDIK")
                        f.add(f"{k}_steal_mine")
            elif side == "enemy":
                f.add(f"{k}_enemy")
        elif k == "multikill" and int(e.get("n") or 0) >= 3 and side == "ally" and "a" not in f.values:
            f.add("ally_multi")
            f.give("a", e.get("champion"))
        elif k == "multikill" and int(e.get("n") or 0) >= 3 and side == "enemy" and "x" not in f.values:
            f.add("enemy_multi")
            f.give("x", e.get("champion"))
    if deaths:
        f.add("death")
        if from_match:
            f.give("e", deaths[-1].get("champion"))
    if from_match:
        _victims(f, evs, names or {})
    kills = [e["t"] for e in evs if e["kind"] in ("kill", "multikill")]
    if any(sum(1 for t in kills if s <= t <= s + FIGHT_S) >= FIGHT_KILLS for s in kills):
        f.add("fight")


def _order(f: Facts, evs: list[dict]) -> None:
    """What came after what, inside one clip."""
    aces = [e for e in evs if e["kind"] == "ace" and _ours(e)]
    objectives = [e for e in evs if e["kind"] in ("baron", "dragon") and _ours(e)]
    for d in (e for e in evs if e["kind"] == "death"):
        if any(0 <= d["t"] - k["t"] <= KILL_THEN_DEATH_S for k in evs if _my_kill(k)):
            f.add("kills_then_death")
        after = [e for e in evs if e["t"] > d["t"]]
        for e in after:
            if e in objectives:
                f.add(f"{e['kind']}_after", "took_after")
            elif e in aces:
                f.add("ace_after", "took_after")
            elif e["kind"] in ("kill", "multikill") and _ours(e) and d.get("who") and e.get("victim") == d["who"] \
                    and e["t"] - d["t"] <= AVENGE_S:
                f.add("avenged", "took_after")
    for a in aces:
        for o in objectives:
            if o["t"] >= a["t"]:
                f.add(f"ace_then_{o['kind']}")


def _result(f: Facts, *, match: dict | None, codes: set[str], note: str, title: str, now: bool) -> None:
    """Won or lost: the match data or the screen, else the creator's own words. Sources that disagree = no result."""
    data = {"win": "win", "victory": "win", "lose": "loss", "loss": "loss", "defeat": "loss"}.get(
        str((match or {}).get("result") or "").lower())
    screen = "win" if "lol_victory" in codes else "loss" if "lol_defeat" in codes else None
    said = said_result(note) or said_result(title)
    known = {x for x in (data, screen) if x}
    if len(said) == 1 and known and said != known:
        f.conflicts.append({"kind": "result", "story": next(iter(said)), "data": next(iter(known))})
        return
    known |= said if len(said) == 1 else set()
    if len(known) == 1:
        res = next(iter(known))
        f.add(res)
        if now and screen:
            f.add(f"{res}_now")


def _swing(tl: list[dict]) -> tuple[int, int]:
    """How far your team was behind (negative) and ahead in kills at some point. (0, 0): the recording didn't see the match
    from its start, or its file doesn't know the teams."""
    if not tl or float(tl[0].get("game_time") or 1e9) - float(tl[0].get("t") or 0) > LATE_START_S \
            or any(e.get("side") == "other" for e in tl if e["kind"] in ("kill", "multikill")):
        return 0, 0
    diff = low = high = 0
    for e in tl:
        if e["kind"] == "death":
            diff -= 1
        elif e["kind"] in ("kill", "multikill"):  # (a multikill stands for its last single kill)
            diff += 1 if _ours(e) else -1
        low, high = min(low, diff), max(high, diff)
    return low, high


def _comeback(tl: list[dict]) -> bool:
    """Far behind in kills at some point (only told by a recording that saw the match from its start)."""
    return _swing(tl)[0] <= -COMEBACK_BEHIND


def _thrown(tl: list[dict]) -> bool:
    """Far ahead in kills at some point (and lost in the end): the lead was given away."""
    return _swing(tl)[1] >= COMEBACK_BEHIND


def _champion(f: Facts, gid: str | None, match: dict | None, title: str, note: str) -> None:
    """Your champion, only when it is certain: match data, the note's "X ile", or the ONE name in the project name."""
    if match and match.get("champion"):
        f.give("c", match["champion"])
        return
    for text, one in ((note, False), (title, True)):
        names = champions_in(text, gid)
        low = fold(text)
        names = [n for n in names if not re.search(rf"\b(?:vs|karsi|rakip) {re.escape(fold(n))}|{re.escape(fold(n))}\W?\w* karsi", low)]
        if not one:
            names = [n for n in names if re.search(rf"{re.escape(fold(n))} (?:ile|oyna)", low)]
        if len(set(map(fold, names))) == 1:
            f.give("c", names[0])
            return


def my_champion_in(title: str, gid: str | None) -> str | None:
    """Your champion by the project's name alone ("kayle vs teemo" = Kayle); two names and no "vs" = not certain."""
    f = Facts()
    _champion(f, gid, None, title, "")
    return f.values.get("c")


def _enemy_gave_up(*texts: str) -> bool:
    """Said about them as a fact: a question ("rakip ff attı mı?") or a guess proves nothing."""
    for t in texts:
        for part, stop in re.findall(r"([^.,;:!?\n]+)([.,;:!?\n]?)", str(t or "")):
            low = heard(part)
            if stop != "?" and re.search(ENEMY_FF, low) and not re.search(UNSURE, low):
                return True
    return False


def _duo_sold(text: str) -> bool:
    """Your duo is the one who sold you: both in ONE sentence ("duom çok iyi oynadı. bizi sattılar" is about others)."""
    return any(re.search(CUES["cue_duo"], x) and re.search(CUES["cue_sold"], x) for x in map(heard, re.split(r"[.,;:!?\n]", str(text or ""))))


def _note_words(f: Facts, note: str) -> None:
    low = heard(note)
    if re.search(RANKED, low) and not re.search(r"\b(?:dereceli|ranked)\w* degil|\bnormal (?:mac|oyun)\w*", low):
        f.add("ranked")
    if re.search(CUES["cue_duo"], low):
        f.add("cue_duo")
    if _duo_sold(note):
        f.add("cue_duo_sold")


def _whole_match(gd: dict, tl: list[dict], match: dict | None) -> bool:
    """The recording saw the match from its start to its end: only then its numbers are the match's."""
    if not match or not tl:
        return False
    late = float(tl[0].get("game_time") or 1e9) - float(tl[0].get("t") or 0)
    return late <= LATE_START_S and any(str(e.get("code")) in ("lol_victory", "lol_defeat") for e in gd.get("events") or [])


def _share(tl: list[dict]) -> tuple[int, int]:
    """Your kills and assists."""
    return (sum(1 for e in tl if _my_kill(e)),
            sum(1 for e in tl if e["kind"] == "kill" and e.get("side") == "me" and e.get("assist")))


def _was_carried(gd: dict, tl: list[dict], match: dict | None) -> bool:
    if not _whole_match(gd, tl, match) or len(gd.get("matches") or []) != 1:
        return False
    if any(e.get("side") == "me" and (e["kind"] in ("first_blood", "ace") or e.get("last_hit") or e.get("steal")) for e in tl):
        return False  # you took something for the team
    kills, assists = _share(tl)
    return kills <= CARRIED_KILLS and assists <= CARRIED_ASSISTS


def _said(f: Facts, text: str, codes: set[str]) -> None:
    low = f" {heard(text)} "
    for name, rx in CUES.items():
        if re.search(rx, low):
            f.add(name)
    if _duo_sold(text):
        f.add("cue_duo_sold")
    if len(re.findall(r"\bhayir\b", low)) >= 2:
        f.add("cue_no_no")
    if "cue_how_died" in f:
        f.add("death")
    if "death" in f:
        f.tokens.discard("escape")
    if "kill" in f or "multi" in f:
        f.tokens.discard("cue_said_kill")
    loud = bool(codes & {"scream", "voice_excited"})
    hits = sum(bool(re.search(rx, low)) for rx in ARGUE)
    if hits >= 2 or (hits and loud):
        f.add("argue")
    if "laughter" in codes or re.search(LAUGH, low):
        f.add("laugh")
    if re.search(SURPRISE, re.sub(r"(?:allah ){4,}", " ", low)):  # (a long "Allah Allah Allah ..." is a war cry)
        f.add("surprise")
    if "scream" in codes:
        f.add("scream")
    if len(low.split()) >= 12:
        f.add("talk")
        chat = re.sub(GAME_TALK, " ", low)
        for name, rx in TOPICS.items():
            if name == "topic_money" and re.search(GAME_MONEY, low):
                continue
            if len(re.findall(rx, chat)) >= TOPIC_MIN.get(name, 2):
                f.add(name)


def _finish(f: Facts, gid: str | None) -> Facts:
    if gid == "lol":
        f.add("lol")
    if gid in SHOOTERS:
        f.add("shooter")
    if f.tokens & {"triple", "quadra", "penta", "ace", "steal", "shutdown"}:
        f.add("good")
    return f


def of_clip(c: dict, *, gid: str | None, project_dir=None, text: str = "", note: str = "", title: str = "",
            events=()) -> Facts:
    """The facts of one clip. text: its own words; events: titles/banks.clip_facts' events ("clutch", "1v3" said)."""
    f = Facts()
    start, end = float(c.get("start") or 0), float(c.get("end") or 0)
    gone = [(float(a), float(b)) for a, b in c.get("deleted") or []]

    def seen(t) -> bool:  # (a reason without a time is about the whole clip)
        return t is None or (start - 0.5 <= float(t) <= end + 0.5 and not any(a < float(t) < b for a, b in gone))

    c = {**c, "reasons": [r for r in c.get("reasons") or [] if seen(r.get("t"))]}
    codes = {str(r.get("code") or r.get("signal") or "") for r in c.get("reasons") or []}
    codes |= {str(r.get("signal") or "") for r in c.get("reasons") or []}
    gd = game_data(project_dir) if gid == "lol" else {}
    tl = _timeline(gd)
    match = _match_at(gd, start, end)
    inside = [e for e in tl if seen(e["t"])]
    evs = inside if tl else _screen_events(c)
    # who plays what: only from this clip's own match (the same player can have another champion in the next one)
    _events(f, evs, bool(tl), _names([e for e in tl if match and e.get("match") in (None, match.get("file"))]
                                     if len(gd.get("matches") or []) > 1 else tl))
    _order(f, evs)
    if codes & {"lol_shutdown"}:
        f.add("shutdown")
    for code, name in (("df_extracted", "extract"), ("df_extract_failed", "extract_fail"), ("df_revive", "revive")):
        if code in codes:
            f.add(name)
    if "e" in f.values and match:  # the same killer again (counted from the start of the recording)
        before = [e for e in tl if e["kind"] == "death" and e.get("champion") == f.values["e"] and e["t"] <= end
                  and e.get("match") == match.get("file")]
        if len(before) >= 2:
            f.add("nemesis_again")
    _result(f, match=match, codes=codes, note=note, title=title, now=True)
    mtl = [e for e in tl if not match or e.get("match") in (None, match.get("file"))]
    if "win" in f and (_comeback(mtl) or _tells_comeback(note)):
        f.add("comeback")
        if _enemy_gave_up(note, text):
            f.add("enemy_ff")
    if "win" in f and _was_carried(gd, mtl, match):
        f.add("carried")
    _note_words(f, note)
    _champion(f, gid, match, title, note)
    _said(f, text, codes)
    if gid in SHOOTERS:
        for e in events or ():
            key = str((e or {}).get("key") or "")
            if key in ("clutch", "headshot"):
                f.add(key)
            elif re.fullmatch(r"1v\d", key):
                f.add("clutch")
                f.give("v", key)
    return _finish(f, gid)


def shown(project_dir, c: dict) -> dict:
    """The clip as you cut it: your own trim and the parts you took out (review.json) win over the found cut."""
    from ..project import read_json

    p = Path(project_dir) / "review.json" if project_dir else None
    try:
        e = ((read_json(p) if p and p.is_file() else {}).get("edits") or {}).get(c.get("id")) or {}
        start, end = float(e.get("start", c["start"])), float(e.get("end", c["end"]))
        cut = {"deleted": [[float(a), float(b)] for a, b in e.get("deleted") or []]}
        return {**c, **cut, "start": start, "end": end} if end - start >= 1.0 else {**c, **cut}
    except Exception:  # noqa: BLE001 - an odd review file: the found cut
        return dict(c)


def still_said(transcript: dict, c: dict) -> dict:
    """The transcript without the words of the parts you took out."""
    gone = c.get("deleted") or []
    if not gone:
        return transcript
    return {**transcript, "segments": [{**s, "words": [
        w for w in s.get("words") or [] if not any(a <= (w["start"] + w["end"]) / 2 <= b for a, b in gone)]}
        for s in transcript.get("segments") or []]}


def words_shown(transcript: dict, c: dict) -> str:
    """What is said in the clip as it is cut now."""
    from ..textutil import sentences

    return "\n".join(x["text"] for x in sentences(still_said(transcript, c), c["start"], c["end"]))[:2500]


def for_clip(project, cand: dict) -> Facts:
    """The facts of one saved clip of a project (its cut as it is now)."""
    from ..analyze import story_of
    from . import banks

    cand = shown(project.dir, cand)
    meta = project.load_meta()
    game = banks.project_game(project)
    tr = project.load_transcript() if project.transcript_path.is_file() else {}
    return of_clip(cand, gid=game["id"] if game.get("known") else None, project_dir=project.dir, note=story_of(meta),
                   title=meta.get("title") or "",
                   text=words_shown(tr, cand) if tr else "",
                   events=banks.clip_facts(banks.get(game["id"]), cand, tr).get("events") or () if tr else ())


def _tells_comeback(note: str) -> bool:
    return bool(re.search(r"\bgeri(?:den| don)\w*|\bcomeback\b|\bcevirdik\b", claimed(note)))


def _note_events(f: Facts, note: str, data: set[int]) -> None:
    """The long video: the creator's note tells about the whole match. data: the multikills the match data has."""
    low = claimed(note)
    lv = levels(low)
    if lv and not f.tokens & set(MULTI.values()):
        f.add(MULTI[max(lv)], "multi", "kill")
    elif lv and max(lv) not in data:  # the note and the match data disagree: neither is written, the creator is asked
        f.conflicts.append({"kind": "multikill", "story": MULTI[max(lv)],
                            "data": next(x for x in reversed(list(MULTI.values())) if x in f)})
        f.tokens -= {*MULTI.values(), "multi", "minute", "good"}
        f.values.pop("m", None)
    for rx, names in ((r"\bace\b", ("ace",)), (r"\bilk kan\w*", ("first_blood",)), (r"\bshutdown\b", ("shutdown",)),
                      (r"\bbaron\w* (?:cal\w*|steal\w*)", ("baron_steal", "steal")),
                      (r"\bejder\w* (?:cal\w*|steal\w*)", ("dragon_steal", "steal")),
                      (r"\bbaron\w* al\w*", ("baron",))):
        if re.search(rx, low):
            f.add(*names)
    for rx, slot, many, limit in ((r"\b(\d{1,2}) (?:kill|oldurme)\w*", "k", "kills_many", MANY_KILLS),
                                  (r"\b(\d{1,2}) (?:kez|kere|defa) oldum\b", "d", "deaths_many", MANY_DEATHS)):
        if (m := re.search(rx, low)) and slot not in f.values:
            f.give(slot, m.group(1))
            if int(m.group(1)) >= limit:
                f.add(many)


def of_match(clips: list[dict], *, gid: str | None, project_dir=None, note: str = "", title: str = "",
             texts: list[str] | None = None, whole: bool = True) -> Facts:
    """The facts of a whole recording for its long video (one match; with several only the clips' own facts).
    whole=False: a best-of of these clips: only the events they show, no numbers of the whole match."""
    f = Facts()
    gd = game_data(project_dir) if gid == "lol" else {}
    tl = _timeline(gd)
    ms = [m for m in gd.get("matches") or [] if isinstance(m, dict)]
    match = ms[0] if len(ms) == 1 else None
    codes = {str(r.get("code") or "") for c in clips for r in c.get("reasons") or []}
    if len(ms) > 1:
        tl = []
    seen = tl if whole else [e for e in tl if any(float(c["start"]) <= float(e["t"]) <= float(c["end"]) for c in clips)]
    if tl:
        _events(f, seen, True)
        f.tokens.discard("solo")
        for slot, fact in (("e", "killer"), ("r", "victim_name")):  # one kill of many says nothing about the match
            f.values.pop(slot, None)
            f.tokens.discard(fact)
        if whole:
            _match_numbers(f, gd, tl, match)
    else:
        for c in clips:
            _events(f, _screen_events(c), False)
        got = [x for x in reversed(list(MULTI.values())) if x in f]
        f.tokens -= set(got[1:])  # the best one only
    if codes & {"lol_shutdown"} or any(str(e.get("code")) == "lol_shutdown" for e in gd.get("events") or []):
        f.add("shutdown")
    _note_events(f, note, {min(5, int(e.get("n") or 2)) for e in (tl or [x for c in clips for x in _screen_events(c)])
                           if _my_kill(e) and e["kind"] == "multikill"})
    if {str(e.get("code")) for e in gd.get("events") or []} & {"lol_victory", "lol_defeat"} and len(ms) == 1:
        codes |= {str(e.get("code")) for e in gd["events"]} & {"lol_victory", "lol_defeat"}
    _result(f, match=match, codes=codes if len(ms) <= 1 else set(), note=note, title=title, now=False)
    if "win" in f and (_comeback(tl) or _tells_comeback(note)):
        f.add("comeback")
        if _enemy_gave_up(note, *(texts or ())):
            f.add("enemy_ff")
    if whole and "loss" in f and _thrown(tl):
        f.add("thrown")
    if whole and "win" in f and _was_carried(gd, tl, match):
        f.add("carried")
    _note_words(f, note)
    _champion(f, gid, match, title, note)
    moods: dict[str, int] = {}
    for c, text in zip(clips, texts or [""] * len(clips)):
        one = Facts()
        _said(one, text, {str(r.get("code") or "") for r in c.get("reasons") or []}
              | {str(r.get("signal") or "") for r in c.get("reasons") or []})
        for m in ("laugh", "argue", "scream", "talk", "tower"):
            moods[m] = moods.get(m, 0) + (m in one)
    f.add(*(m for m, n in moods.items() if n >= (1 if m == "tower" else 2)))
    return _finish(f, gid)


def _match_numbers(f: Facts, gd: dict, tl: list[dict], match: dict | None) -> None:
    aces = [e for e in tl if e["kind"] == "ace" and _ours(e)]
    dragons = [e for e in tl if e["kind"] == "dragon" and _ours(e)]
    if len(aces) >= 2:
        f.give("ac", len(aces))
    if len(dragons) >= 2:
        f.give("dr", len(dragons))
    multi = [e for e in tl if _my_kill(e) and e["kind"] == "multikill"]
    if multi:
        top = max(multi, key=lambda e: int(e.get("n") or 2))
        if float(top.get("game_time") or 0) >= 60:
            f.give("m", int(float(top["game_time"]) // 60))
    by: dict[str, int] = {}
    for e in tl:
        if e["kind"] == "death" and e.get("champion"):
            by[e["champion"]] = by.get(e["champion"], 0) + 1
    if by:
        who, n = max(by.items(), key=lambda x: x[1])
        if n >= NEMESIS:
            f.give("e", who)
            f.give("en", n)
    # the final score only when the recording saw the whole match (its start and its end)
    deaths = sum(1 for e in tl if e["kind"] == "death")
    if deaths >= 2:
        f.add("deaths_two")
    if _whole_match(gd, tl, match):
        kills, assists = _share(tl)
        f.give("k", kills)
        f.give("d", deaths)
        f.give("as", assists)
        f.add("scored")
        if kills >= MANY_KILLS:
            f.add("kills_many")
        if deaths >= MANY_DEATHS:
            f.add("deaths_many")
