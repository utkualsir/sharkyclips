"""The words on the picture in a clip's first seconds (the hook), one place for the renderer, the live preview and the lists.

  1. what you typed yourself: always, as it is
  2. the hook the AI or the style bank wrote, unless it is only a piece of what is being said: the captions show that
  3. what the game showed in this clip: "TRIPLE KILL!"
  4. nothing. No event = no hook; never the raw words somebody said.
"""

from __future__ import annotations

import functools
import logging
import re

log = logging.getLogger("sharkyclips")
SHOWN_S = 3.4  # the hook's own time on screen (clips.build_ass) and a moment more

# what happened -> the codes of the signals that prove it (highlights/signals/game.py), the biggest first
EVENTS = (
    ("penta", ("lol_pentakill", "mr_penta")), ("hexa", ("mr_hexa",)), ("rampage", ("dota_rampage",)),
    ("quadra", ("lol_quadrakill", "mr_quad")), ("steal_baron", ("lol_baron_steal",)),
    ("steal_dragon", ("lol_dragon_steal",)), ("ace", ("lol_ace", "val_ace", "mr_ace", "val_team_ace")),
    ("clutch", ("val_clutch",)), ("squad", ("apex_squad_wipe", "wz_squad_wipe", "ow_team_kill")),
    ("triple", ("lol_triplekill", "dota_triple", "wz_triple", "mr_triple")),
    ("multi", ("df_multikill", "df_multi_line", "wz_multi", "dota_ultra")),
    ("shutdown", ("lol_shutdown",)), ("goal", ("fc_goal",)), ("revenge", ("df_revenge",)),
    ("double", ("lol_doublekill", "dota_double", "wz_double", "mr_double")),
    ("win", ("lol_victory", "val_victory", "cs2_victory", "dota_victory", "fn_victory", "mr_victory", "ow_victory",
             "wz_victory", "pubg_win", "apex_champion")),
    ("extracted", ("df_extracted", "arc_extracted")), ("lost_loot", ("df_extract_failed", "arc_failed")),
    ("first_blood", ("lol_first_blood", "dota_first_blood")), ("red_card", ("fc_red",)), ("penalty", ("fc_penalty",)),
    ("defused", ("cs2_defused", "val_defused")), ("wasted", ("gta_wasted",)), ("busted", ("gta_busted",)),
    ("loss", ("lol_defeat", "val_defeat", "cs2_defeat", "mr_defeat", "ow_defeat", "pubg_lose")),
    ("death", ("lol_death", "df_death", "ow_death", "mc_died")),
    ("kill", ("lol_kill", "df_kill", "apex_elim", "pubg_kill", "fn_elim", "ow_elim")),
)

# Two or three words, true whoever did it where the signal can't tell.
WORDS = {
    "en": {"penta": "PENTAKILL!", "hexa": "HEXAKILL!", "rampage": "RAMPAGE!", "quadra": "QUADRA KILL!",
           "steal_baron": "BARON STOLEN!", "steal_dragon": "DRAGON STOLEN!", "ace": "ACE!", "clutch": "CLUTCH!",
           "squad": "SQUAD WIPED!", "triple": "TRIPLE KILL!", "multi": "MULTI-KILL!", "shutdown": "SHUTDOWN!", "goal": "GOAL!",
           "revenge": "REVENGE!", "double": "DOUBLE KILL!", "win": "VICTORY!", "extracted": "WE GOT OUT!",
           "lost_loot": "ALL THE LOOT IS GONE!", "first_blood": "FIRST BLOOD!", "red_card": "RED CARD!", "penalty": "PENALTY!",
           "defused": "BOMB DEFUSED!", "wasted": "WASTED!", "busted": "BUSTED!", "loss": "DEFEAT!", "death": "I'M DEAD!",
           "kill": "GOT THE KILL!"},
    "tr": {"penta": "PENTA!", "hexa": "HEXA!", "rampage": "RAMPAGE!", "quadra": "QUADRA!", "steal_baron": "BARON ÇALINDI!",
           "steal_dragon": "EJDER ÇALINDI!", "ace": "ACE!", "clutch": "CLUTCH!", "squad": "BÜTÜN EKİP GİTTİ!",
           "triple": "ÜÇLÜ LEŞ!", "multi": "ÇOKLU LEŞ!", "shutdown": "SERİ BİTTİ!", "goal": "GOL!", "revenge": "İNTİKAM!",
           "double": "İKİLİ LEŞ!", "win": "ZAFER!", "extracted": "ÇIKTIK!", "lost_loot": "BÜTÜN GANİMET GİTTİ!",
           "first_blood": "İLK KAN!", "red_card": "KIRMIZI KART!", "penalty": "PENALTI!", "defused": "BOMBA ÇÖZÜLDÜ!",
           "wasted": "WASTED!", "busted": "BUSTED!", "loss": "BOZGUN!", "death": "ÖLDÜM!", "kill": "LEŞ GELDİ!"},
    "es": {"penta": "¡PENTAKILL!", "hexa": "¡HEXAKILL!", "rampage": "¡RAMPAGE!", "quadra": "¡QUADRA KILL!",
           "steal_baron": "¡BARÓN ROBADO!", "steal_dragon": "¡DRAGÓN ROBADO!", "ace": "¡ACE!", "clutch": "¡CLUTCH!",
           "squad": "¡ESCUADRA ELIMINADA!", "triple": "¡TRIPLE KILL!", "multi": "¡MULTIKILL!", "shutdown": "¡RACHA CORTADA!",
           "goal": "¡GOL!", "revenge": "¡VENGANZA!", "double": "¡DOBLE KILL!", "win": "¡VICTORIA!", "extracted": "¡LOGRAMOS SALIR!",
           "lost_loot": "¡TODO EL BOTÍN PERDIDO!", "first_blood": "¡PRIMERA SANGRE!", "red_card": "¡TARJETA ROJA!",
           "penalty": "¡PENALTI!", "defused": "¡BOMBA DESACTIVADA!", "wasted": "¡WASTED!", "busted": "¡BUSTED!",
           "loss": "¡DERROTA!", "death": "¡ESTOY MUERTO!", "kill": "¡BAJA CONSEGUIDA!"},
    "pt": {"penta": "PENTAKILL!", "hexa": "HEXAKILL!", "rampage": "RAMPAGE!", "quadra": "QUADRA KILL!",
           "steal_baron": "BARÃO ROUBADO!", "steal_dragon": "DRAGÃO ROUBADO!", "ace": "ACE!", "clutch": "CLUTCH!",
           "squad": "SQUAD ELIMINADO!", "triple": "TRIPLE KILL!", "multi": "MULTIKILL!", "shutdown": "SEQUÊNCIA ENCERRADA!",
           "goal": "GOL!", "revenge": "VINGANÇA!", "double": "DOUBLE KILL!", "win": "VITÓRIA!", "extracted": "CONSEGUIMOS SAIR!",
           "lost_loot": "PERDI TODO O LOOT!", "first_blood": "PRIMEIRO SANGUE!", "red_card": "CARTÃO VERMELHO!",
           "penalty": "PÊNALTI!", "defused": "BOMBA DESARMADA!", "wasted": "WASTED!", "busted": "BUSTED!", "loss": "DERROTA!",
           "death": "MORRI!", "kill": "MAIS UM ABATE!"},
    "de": {"penta": "PENTAKILL!", "hexa": "HEXAKILL!", "rampage": "RAMPAGE!", "quadra": "QUADRA KILL!",
           "steal_baron": "BARON GEKLAUT!", "steal_dragon": "DRACHE GEKLAUT!", "ace": "ACE!", "clutch": "CLUTCH!",
           "squad": "GANZER SQUAD WEG!", "triple": "TRIPLE KILL!", "multi": "MULTIKILL!", "shutdown": "SHUTDOWN!", "goal": "TOR!",
           "revenge": "RACHE!", "double": "DOUBLE KILL!", "win": "SIEG!", "extracted": "WIR SIND RAUS!",
           "lost_loot": "DIE GANZE BEUTE IST WEG!", "first_blood": "ERSTES BLUT!", "red_card": "ROTE KARTE!",
           "penalty": "ELFMETER!", "defused": "BOMBE ENTSCHÄRFT!", "wasted": "WASTED!", "busted": "BUSTED!",
           "loss": "NIEDERLAGE!", "death": "ICH BIN TOT!", "kill": "KILL GEHOLT!"},
    "fr": {"penta": "PENTAKILL !", "hexa": "HEXAKILL !", "rampage": "RAMPAGE !", "quadra": "QUADRA KILL !",
           "steal_baron": "BARON VOLÉ !", "steal_dragon": "DRAGON VOLÉ !", "ace": "ACE !", "clutch": "CLUTCH !",
           "squad": "ESCOUADE ÉLIMINÉE !", "triple": "TRIPLE KILL !", "multi": "MULTIKILL !", "shutdown": "SÉRIE STOPPÉE !",
           "goal": "BUT !", "revenge": "VENGEANCE !", "double": "DOUBLE KILL !", "win": "VICTOIRE !", "extracted": "ON EST SORTIS !",
           "lost_loot": "TOUT LE BUTIN PERDU !", "first_blood": "PREMIER SANG !", "red_card": "CARTON ROUGE !",
           "penalty": "PENALTY !", "defused": "BOMBE DÉSAMORCÉE !", "wasted": "WASTED !", "busted": "BUSTED !",
           "loss": "DÉFAITE !", "death": "JE SUIS MORT !", "kill": "KILL OBTENU !"},
    "hu": {"penta": "PENTAKILL!", "hexa": "HEXAKILL!", "rampage": "RAMPAGE!", "quadra": "QUADRA KILL!",
           "steal_baron": "ELLOPOTT BÁRÓ!", "steal_dragon": "ELLOPOTT SÁRKÁNY!", "ace": "ACE!", "clutch": "CLUTCH!",
           "squad": "AZ EGÉSZ CSAPAT KIESETT!", "triple": "TRIPLE KILL!", "multi": "MULTIKILL!", "shutdown": "VÉGE A SOROZATNAK!",
           "goal": "GÓL!", "revenge": "BOSSZÚ!", "double": "DOUBLE KILL!", "win": "GYŐZELEM!", "extracted": "KIJUTOTTUNK!",
           "lost_loot": "ODALETT A ZSÁKMÁNY!", "first_blood": "ELSŐ VÉR!", "red_card": "PIROS LAP!", "penalty": "BÜNTETŐ!",
           "defused": "BOMBA HATÁSTALANÍTVA!", "wasted": "WASTED!", "busted": "BUSTED!", "loss": "VERESÉG!",
           "death": "MEGHALTAM!", "kill": "MEGVAN A KILL!"},
    "ru": {"penta": "ПЕНТАКИЛЛ!", "hexa": "ГЕКСАКИЛЛ!", "rampage": "РАМПАГА!", "quadra": "КВАДРАКИЛЛ!",
           "steal_baron": "БАРОНА УКРАЛИ!", "steal_dragon": "ДРАКОНА УКРАЛИ!", "ace": "ЭЙС!", "clutch": "КЛАТЧ!",
           "squad": "ВЕСЬ ОТРЯД ЛЁГ!", "triple": "ТРИПЛКИЛЛ!", "multi": "МУЛЬТИКИЛЛ!", "shutdown": "СЕРИЯ ПРЕРВАНА!",
           "goal": "ГОЛ!", "revenge": "МЕСТЬ!", "double": "ДАБЛКИЛЛ!", "win": "ПОБЕДА!", "extracted": "МЫ ВЫБРАЛИСЬ!",
           "lost_loot": "ВЕСЬ ЛУТ ПОТЕРЯН!", "first_blood": "ПЕРВАЯ КРОВЬ!", "red_card": "КРАСНАЯ КАРТОЧКА!",
           "penalty": "ПЕНАЛЬТИ!", "defused": "БОМБА ОБЕЗВРЕЖЕНА!", "wasted": "ПОТРАЧЕНО!", "busted": "АРЕСТ!",
           "loss": "ПОРАЖЕНИЕ!", "death": "Я УМЕР!", "kill": "ЕСТЬ КИЛЛ!"},
    "ar": {"penta": "بنتاكيل!", "hexa": "هكساكيل!", "rampage": "رامبيج!", "quadra": "كوادراكيل!", "steal_baron": "سُرق البارون!",
           "steal_dragon": "سُرق التنين!", "ace": "آيس!", "clutch": "كلتش!", "squad": "انتهى الفريق كله!", "triple": "ثلاث قتلات!",
           "multi": "عدة قتلات!", "shutdown": "انتهت السلسلة!", "goal": "هدف!", "revenge": "انتقام!", "double": "قتلتان!",
           "win": "انتصار!", "extracted": "خرجنا!", "lost_loot": "ضاعت كل الغنائم!", "first_blood": "الدم الأول!",
           "red_card": "بطاقة حمراء!", "penalty": "ركلة جزاء!", "defused": "تم تفكيك القنبلة!", "wasted": "WASTED!",
           "busted": "BUSTED!", "loss": "هزيمة!", "death": "لقد مت!", "kill": "تمت القتلة!"},
    "zh": {"penta": "五杀！", "hexa": "六杀！", "rampage": "暴走！", "quadra": "四杀！", "steal_baron": "男爵被抢！",
           "steal_dragon": "小龙被抢！", "ace": "团灭！", "clutch": "残局翻盘！", "squad": "全队被灭！", "triple": "三杀！",
           "multi": "连续击杀！", "shutdown": "终结连杀！", "goal": "进球！", "revenge": "复仇！", "double": "双杀！", "win": "胜利！",
           "extracted": "成功撤离！", "lost_loot": "战利品全没了！", "first_blood": "第一滴血！", "red_card": "红牌！", "penalty": "点球！",
           "defused": "炸弹已拆除！", "wasted": "WASTED！", "busted": "BUSTED！", "loss": "失败！", "death": "我死了！", "kill": "拿下击杀！"},
    "ja": {"penta": "ペンタキル！", "hexa": "ヘキサキル！", "rampage": "ランページ！", "quadra": "クアドラキル！",
           "steal_baron": "バロンスティール！", "steal_dragon": "ドラゴンスティール！", "ace": "エース！", "clutch": "クラッチ！",
           "squad": "部隊壊滅！", "triple": "トリプルキル！", "multi": "マルチキル！", "shutdown": "シャットダウン！", "goal": "ゴール！",
           "revenge": "リベンジ！", "double": "ダブルキル！", "win": "勝利！", "extracted": "脱出成功！", "lost_loot": "戦利品ぜんぶ失った！",
           "first_blood": "ファーストブラッド！", "red_card": "レッドカード！", "penalty": "PK！", "defused": "爆弾解除！",
           "wasted": "WASTED！", "busted": "BUSTED！", "loss": "敗北！", "death": "やられた！", "kill": "キル獲得！"},
    "pl": {"penta": "PENTAKILL!", "hexa": "HEXAKILL!", "rampage": "RAMPAGE!", "quadra": "QUADRA KILL!",
           "steal_baron": "BARON UKRADZIONY!", "steal_dragon": "SMOK UKRADZIONY!", "ace": "ACE!", "clutch": "CLUTCH!",
           "squad": "CAŁY SKŁAD PADŁ!", "triple": "TRIPLE KILL!", "multi": "MULTIKILL!", "shutdown": "KONIEC SERII!",
           "goal": "GOL!", "revenge": "ZEMSTA!", "double": "DOUBLE KILL!", "win": "ZWYCIĘSTWO!", "extracted": "WYSZLIŚMY!",
           "lost_loot": "CAŁY ŁUP PRZEPADŁ!", "first_blood": "PIERWSZA KREW!", "red_card": "CZERWONA KARTKA!",
           "penalty": "RZUT KARNY!", "defused": "BOMBA ROZBROJONA!", "wasted": "WASTED!", "busted": "BUSTED!",
           "loss": "PORAŻKA!", "death": "NIE ŻYJĘ!", "kill": "MAM KILLA!"},
}


def event(cand: dict, lang: str) -> str:
    """The biggest thing the game showed inside the clip as it is cut now, in one or two words, else ""."""
    a, b = float(cand.get("start") or 0), float(cand.get("end") or 0)
    codes = {str(r.get("code") or "") for r in cand.get("reasons") or []
             if r.get("t") is None or b <= a or a - 0.5 <= float(r["t"]) <= b + 0.5}
    words = WORDS.get(lang) or WORDS["en"]
    return next((words[name] for name, proof in EVENTS if codes.intersection(proof)), "")


def _norm(text: str) -> list[str]:
    from .style import strip_emojis

    s = strip_emojis(str(text or "")).replace("İ", "i").replace("I", "ı").casefold().replace("ı", "i")
    s = re.sub(r"['’]", "", s)
    out: list[str] = []
    for w in re.findall(r"[^\W_]+", s):  # no spaces between words in Chinese / Japanese: letter by letter
        out += list(w) if re.search(r"[\u3040-\u30ff\u3400-\u9fff]", w) else [w]
    return out


def _run(hook: list[str], said: list[str]) -> int:
    """The longest run of the hook's words that was said in exactly this order."""
    best, row = 0, [0] * (len(said) + 1)
    for h in hook:
        new = [0] * (len(said) + 1)
        for j, w in enumerate(said, 1):
            if w == h:
                new[j] = row[j - 1] + 1
                best = max(best, new[j])
        row = new
    return best


def repeats(hook: str, now: str, whole: str = "") -> bool:
    """Is the hook only what the captions show at that moment (now), or a cut-out piece of the talk (whole)?"""
    h = _norm(hook)
    if len(h) < 2:  # one word ("PENTA!") is no sentence
        return False
    return _run(h, _norm(now)) >= max(2, round(0.7 * len(h))) or (len(h) >= 3 and _run(h, _norm(whole)) == len(h))


@functools.lru_cache(maxsize=8)
def _said(path: str, _mtime: int) -> tuple[tuple[float, float, str], ...]:
    from pathlib import Path

    from ..project import read_json_shared
    from ..textutil import clean_transcript

    tr = clean_transcript(read_json_shared(Path(path), {}) or {})
    return tuple((float(w["start"]), float(w["end"]), str(w["word"])) for s in tr.get("segments") or [] for w in s.get("words") or [])


def _spoken(project, cand: dict, subtitle_lang: str | None) -> tuple[str, str]:
    """(what the captions show while the hook is up, everything said in the clip)."""
    a, b = float(cand["start"]), float(cand["end"])
    try:
        f = project.transcript_path
        words = [w for w in _said(str(f), f.stat().st_mtime_ns) if a <= (w[0] + w[1]) / 2 <= b]
    except (OSError, ValueError, KeyError, TypeError):
        words = []
    now = " ".join(w for s, _e, w in words if s < a + SHOWN_S)
    whole = " ".join(w for _s, _e, w in words) or str(cand.get("text") or "")
    lines = (cand.get("translations") or {}).get(subtitle_lang or "") or []
    now += " " + " ".join(str(x.get("text") or "") for x in lines if float(x.get("start") or 0) < a + SHOWN_S
                          and float(x.get("end") or 0) > a)
    return now, whole


def shown(project, cand: dict, yours: str = "", subtitle_lang: str | None = None) -> tuple[str, str | None]:
    """(the hook on the picture, its language; None = the language that is spoken)."""
    if yours:
        return yours, None
    from .. import languages

    pub = cand.get("publish") or {}
    wrote = str(pub.get("hook_text") or "").strip()
    try:
        if wrote and not repeats(wrote, *_spoken(project, cand, subtitle_lang)):
            return wrote, pub.get("language")
        lang = pub.get("language") or languages.content_language(None, project)
        return event(cand, lang), lang
    except Exception:  # noqa: BLE001 - a hook must never stop a clip
        log.debug("hook of %s failed", cand.get("id"), exc_info=True)
        return wrote, pub.get("language")
