"""1.2.130: a title says "I died" only when the clip proves it (the owner's rule, all 12 languages).

Before, one word was enough: the AI's own guess about the clip ("he dies", moment type "fail") put "Öldüm ve hâlâ
anlamadım" / "I died out of nowhere" on clips in which nobody died (seen with "My style" off).

proven()  your death inside the clip as it is cut: the game showed it (match data, the death screen of a game), or it
          is said plainly in the clip ("öldüm", "I died"). A joke ("gülmekten öldüm"), a near miss ("az kalsın
          öldüm") and a question ("öldüm mü?") are no proof; neither is a word Whisper was not sure about.
claims()  does a title tell your death? Everything that writes titles without the style bank asks this
          (quality.safe_titles, modern.safe, options.build); the bank has its own proofs (bankfacts).
No proof = the plain title of the moment, never another dramatic guess.
"""

from __future__ import annotations

import re
import unicodedata

from .bankfacts import heard

CODES = {"lol_death", "df_death", "ow_death", "mc_died", "gta_wasted"}  # your own death, shown by the game
EDGE_S = 0.5  # an event this close to the cut is still in the clip
SURE = 0.5  # Whisper's own probability of the word that says it

# a title that tells your death (Turkish: on heard() words, where "öldüm" is "oeldum" and "oldum" stays "oldum")
CLAIMS = {
    "tr": r"\boel(?:dum|duk|uyorum|uyoruz|uyordum|musum|musuz|ecegim|ecegiz|dugum\w*|dugumuz\w*|um(?:u|un|e|de|den|le|um\w*|umuz\w*)?"
          r"|uruldum|durulduk|duruldum|unce)\b|\bgeberdim\b|\bbeni (?:\w+ )?oeldur(?!eme)\w*|\bgri ekran(?:dayim|a dustum|im)\b",
    "en": r"\b(?:i|we)(?:'\w+)?\b[^.!?]{0,40}\b(?:die|died|dying|dead)\b|\b(?:i|we) (?:just )?(?:got|get|was|were) (?:\w+ )?(?:killed|slain)\b"
          r"|\bkill(?:ed|s)? (?:me|us)\b|\b(?:my|our|that|this|the) (?:\w+ ){0,2}deaths?\b|^\W*(?:just )?(?:died|dead|dying|death)\b",
    "es": r"\bmor(?:i|imos|ir|iendo)\b|\bmuer(?:o|te|tes|to|ta|tos|tas)\b|\bmuriendo\b|\bme mat(?:o|a|an|aron)\b",
    "pt": r"\bmor(?:ri|remos|rer|rendo|ro|to|ta|tos|tas|te|tes)\b|\bme mat(?:ou|a|am|aram)\b",
    "de": r"\b(?:ge)?st(?:arb|arben|orben|erbe|erben)\b|\btod(?:es)?\b|\btot\b|\bmich (?:\w+ )?(?:getotet|gekillt|umgebracht)\b",
    "fr": r"\bmort(?:e|s|es)?\b|\bmour(?:ir|ais|ant|ons)\b|\bmeurs\b|\bm['’ ]?(?:a|ont) (?:\w+ )?tuee?\b",
    "hu": r"\b(?:meg)?halt(?:am|unk)\b|\bhalal(?:om|omat|unk|t|a|ok)?\b|\bmeghal(?:ok|unk)\b|\bmegoltek\b|\bmegolt (?:engem|minket)\b",
    "pl": r"\bzgin(?:alem|elam|elismy|elysmy)\b|\bumar(?:lem|lam|lismy)\b|\bumieram\b|\bsmierc(?:i|ia)?\b|\bnie zyje\b"
          r"|\bzabi(?:l|la|li) (?:mnie|nas)\b|\b(?:mnie|nas) (?:\w+ )?zabi(?:l|la|li)\b",
    "ru": r"\bум(?:ер|ерла|ерли|ираю|ираем|ереть|рем)\b|\bпогиб(?:ла|ли)?\b|\bсдох(?:ла|ли)?\b|\bсмерт(?:ь|и|ью)\b|\bм[её]ртв(?:а|ы|ый)?\b"
          r"|\bубил[аи]? (?:меня|нас)\b|\b(?:меня|нас) (?:\w+ )?убил[аи]?\b",
    "ar": r"(?<!\w)(?:و|ف|ل)?(?:مت|متنا|أموت|اموت|نموت|ميت|ميتة|موتي|موتنا|موت|الموت|موتة|الموتة|قتلني|قتلوني|قتلونا)(?!\w)",
    "zh": r"(?<![笑气氣吓嚇累饿餓困乐樂烦煩打杀殺击擊弄砸])死(?!守|磕|角|对头|對頭|敌|敵|忠)|[阵陣]亡|被(?:[击擊])?[杀殺]|被秒",
    "ja": r"(?<!必)死(?:ん|ぬ|に|亡|(?=[!！?？。\s]|$))|即死|デス(?![ァ-ヶー])|やられ(?:た|ちゃ|て)|[殺倒]され|キルされ",
}
# "died laughing": nobody died
JOKES = {
    "tr": r"\b(?:gulmek|gulerken|gulme|kahkaha|merak|aclik|korku|sikinti|yorgunluk|utanc|heyecan|sicak|soguk|uykusuzluk)\w*\b|\boeldum (?:bittim|gittim|geberdim)\b",
    "en": r"\b(?:laugh\w*|dead serious|dead inside|dead tired|dead ass|deathmatch|of boredom|to death)\b", "es": r"\b(?:risa|reir|hambre|miedo|sueno|aburrimiento)\b",
    "pt": r"\b(?:rir|riso|risada|fome|medo|sono|tedio)\b", "de": r"\b(?:lachen|gelacht|hunger|langeweile|muede|angst)\b",
    "fr": r"\b(?:rire|rires|faim|fatigue|peur|ennui)\b", "hu": r"\b(?:nevet\w*|rohog\w*|ehen|unalom\w*)\b",
    "pl": r"\b(?:smiechu|smiac|glodu|strachu|nudow)\b", "ru": r"\b(?:смех\w*|смеят\w*|голод\w*|страх\w*|скук\w*)\b",
    "ar": r"ضحك|جوع|خوف|ملل", "zh": r"笑", "ja": r"笑",
}
# plainly said about yourself, in the clip
SAID = {
    "tr": r"\boel(?:dum|duruldum)\b(?! m[iu]\w*\b)",
    "en": r"\bi(?:'ve| have)?(?: (?:just|literally|instantly|actually|already|also))? died\b|\bi(?:'m| am) dead\b|\b(?:how|why) did i (?:just )?die\b",
    "es": r"\bmori\b|\b(?:estoy|he) muert[oa]\b", "pt": r"\bmorri\b|\b(?:estou|to) mort[oa]\b",
    "de": r"\bich (?:bin|war) (?:\w+ ){0,3}(?:gestorben|tot)\b|\bbin ich (?:\w+ )?gestorben\b|\bich (?:\w+ )?gestorben bin\b",
    "fr": r"\bje suis (?:\w+ )?morte?\b|\bj['’]?suis (?:\w+ )?morte?\b", "hu": r"\bmeghaltam\b",
    "pl": r"\b(?:zginalem|zginelam|umarlem|umarlam)\b",
    "ru": r"\bя (?:\w+ ){0,2}(?:умер|умерла|погиб|погибла|сдох|сдохла)\b|\b(?:умер|умерла|погиб|погибла|сдох|сдохла) я\b",
    "ar": r"(?<!\w)(?:و|ف|ل)?مت(?!\w)", "zh": r"我(?:又|就|都|也|直接|刚|剛|已经|已經)*(?:死了|[阵陣]亡|被[杀殺])",
    "ja": r"死んだ|死んじゃった|死んでしまった|死にました",
}
# nearly, if, somebody else: no proof
NOT_ME = {
    "tr": r"\b(?:az kalsin|az daha|neredeyse|ramak|oelseydim|oeldum san\w*|oeldum zannet\w*)\b", "en": r"\b(?:almost|nearly|if|thought|would|could|might)\b",
    "es": r"\b(?:casi|si|pense|creia)\b", "pt": r"\b(?:quase|se|pensei|achei)\b", "de": r"\b(?:fast|beinahe|wenn|dachte)\b",
    "fr": r"\b(?:presque|failli|si|croyais|cru)\b", "hu": r"\b(?:majdnem|ha|azt hittem)\b", "pl": r"\b(?:prawie|gdybym|myslalem|myslalam|omal)\b",
    "ru": r"\b(?:чуть|почти|если|думал|думала)\b", "ar": r"كدت|لو |تقريبا", "zh": r"差点|差點|如果|以为|以為", "ja": r"敵|相手|あいつ|かと思|そう|たら",
}


def _norm(text: str, lang: str) -> str:
    if lang == "tr":
        return heard(text)
    t = str(text or "").replace("’", "'")
    if lang in ("ru", "zh", "ja"):
        return unicodedata.normalize("NFC", t).lower()
    t = "".join(ch for ch in unicodedata.normalize("NFKD" if lang != "ar" else "NFD", t.lower().replace("ł", "l"))
                if not ("ً" <= ch <= "ْ" if lang == "ar" else unicodedata.combining(ch)))
    return unicodedata.normalize("NFC", t)


def claims(text: str, lang: str) -> bool:
    """Does this title tell your death ("Öldüm ...", "Where did that death come from?")?"""
    lang = lang if lang in CLAIMS else "en"
    t = _norm(text, lang)
    return bool(re.search(CLAIMS[lang], t)) and not re.search(JOKES[lang], t)


def said(text: str, lang: str | None) -> bool:
    """One spoken sentence that says plainly that you died."""
    if lang not in SAID:
        return False
    t = _norm(text, lang)
    return bool(re.search(SAID[lang], t)) and not re.search(JOKES[lang], t) and not re.search(NOT_ME[lang], t)


def _sure(transcript: dict, start: float, end: float, lang: str) -> bool:
    """Is the word that says it one Whisper was sure about? (old transcripts without probabilities count)"""
    for s in transcript.get("segments") or []:
        for w in s.get("words") or []:
            if start <= (float(w.get("start") or 0) + float(w.get("end") or 0)) / 2 <= end \
                    and re.search(CLAIMS[lang], _norm(w.get("word") or "", lang)) \
                    and float(w.get("prob", w.get("probability", 1.0)) or 0) < SURE:
                return False
    return True


def proven(clip: dict, transcript: dict | None = None, project_dir=None) -> bool:
    """Did you die inside this clip, as it is cut (start / end / "deleted" of `clip`)?"""
    from ..textutil import sentences
    from . import bankfacts

    a, b = float(clip.get("start") or 0), float(clip.get("end") or 0)
    gone = clip.get("deleted") or []

    def inside(t) -> bool:
        return a - EDGE_S <= float(t) <= b + EDGE_S and not any(x < float(t) < y for x, y in gone)

    if any(r.get("code") in CODES and (r.get("t") is None or inside(r["t"])) for r in clip.get("reasons") or []):
        return True
    if any(e["kind"] == "death" and e.get("side") == "me" and inside(e.get("t") or 0)
           for e in bankfacts._timeline(bankfacts.game_data(project_dir))):
        return True
    lang = (transcript or {}).get("language")
    if lang not in SAID:
        return False
    return any(said(s["text"], lang) and _sure(transcript, s["start"] - 0.1, s["end"] + 0.1, lang)
               for s in sentences(bankfacts.still_said(transcript, clip), a, b))
