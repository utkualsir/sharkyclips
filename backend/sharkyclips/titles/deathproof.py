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

# Per language, on _norm() text (Turkish: heard() words, "öldüm" is "oeldum", "oldum" stays "oldum"), clause by clause:
# KILLED  something killed ME ("killed me", "beni öldürdü"): a claim unless it is denied
# DIED    I died / a death: a claim unless it is denied or somebody else's
KILLED = {
    "tr": r"\b(?:beni|bizi) (?:\w+ ){0,2}oeldur(?!e?m)\w*|\boeldur(?:du|duler|uyor|uyorlar|mus|musler) (?:\w+ )?(?:beni|bizi)\b"
          r"|\bbeni (?:\w+ )?tek (?:yedi|atti)\w*\b|\btek yedim\b|\b(?:beni|bizi) (?:\w+ )?(?:kes|bic|sil|katlet|erit|parcala)[td]?[td][iu](?:ler|lar)?\b"
          r"|\bkatledildim\b|\bmezara gird(?:im|ik)\b",
    "en": r"\b(?:kill(?:ed|s|ing)?|one[- ]?shot(?:s|ted)?|murder(?:ed|s)?|slain|slayed|delet(?:ed|es)|ended|melted|obliterated) (?:me|us)\b|\bone[- ]?shot(?:ted)? by\b"
          r"|\b(?:got|get|getting|was|were|am|being|been) (?:\w+ )?(?:killed|slain|murdered|deleted|one[- ]?shot(?:ted)?)\b|^\W*(?:killed|slain|murdered) by\b",
    "es": r"\b(?:me|nos) (?:ha |han |habia |acaban? de |vuelven? a )?(?:mat|elimin|revent)(?:o|a|an|aron|ado|ar)\b|\bme (?:\w+ )?one ?shot\w*",
    "pt": r"\b(?:me|nos) (?:\w+ )?(?:mat|elimin|delet)(?:ou|a|am|aram|ando)\b|\bmat(?:ou|aram)[- ](?:me|nos)\b|\b(?:fui|fomos) (?:mort|eliminad)[oa]s?\b|\bmat(?:ou|aram) a gente\b",
    "de": r"\b(?:mich|uns) (?:\w+ ){0,3}(?:getotet|gekillt|umgebracht|erledigt|totet|toten|killt|killen|one ?shott?et)\b"
          r"|\b(?:totet\w*|toten|killt\w*|killen|one ?shott?et) (?:er |sie )?(?:mich|uns)\b|(?:^\W*|\bich )wurde (?:\w+ )?(?:getotet|gekillt)\b",
    "fr": r"\bm['’ ]?(?:a|as|ont) (?:\w+ )?(?:tue|bute|eclate|one ?shot\w*)e?s?\b|\b(?:nous|me) (?:a |ont )?tue(?:nt)?\b|\bfait (?:\w+ )?(?:tuer|buter|one ?shot\w*)\b",
    "hu": r"\bmegolt(?:ek)?\b|\blelottek\b",
    "pl": r"\bzabi(?:l|la|li|ja|jaja) (?:mnie|nas)\b|\b(?:mnie|nas) (?:\w+ )?zabi(?:l|la|li|ja|jaja)\b|\bzosta(?:lem|lam|lismy) (?:\w+ )?zabi\w+",
    "ru": r"\b(?:убил[аи]?|убива[её]т|убивают|ваншотнул[аи]?) (?:меня|нас)\b|\b(?:меня|нас) (?:\w+ ){0,2}(?:убил[аи]?|убива[её]т|убивают|ваншотнул[аи]?)\b"
          r"|^\W*убит[аы]?\b",
    "ar": r"(?<!\w)(?:و|ف)?(?:ي|ت)?قتل(?:ني|وني|ونا|تني)(?!\w)|تم قتل(?:ي|نا)(?!\w)",
    "zh": r"被(?!我)[^，。！？!?,.]{0,6}?(?:[击擊]?[杀殺]|秒|[干幹]掉|打死|[带帶]走)|(?:我|又|就|直接)[挂掛]了",
    "ja": r"やられ|殺され|倒され|(?:キル|ワンパン|瞬殺)され",
}
DIED = {
    "tr": r"\boel(?:dum|duk|uyorum|uyoruz|uyordum|musum|musuz|ecegim|ecegiz|dugum\w*|dugumuz\w*|um(?:u|un|e|de|den|le|um\w*|umuz\w*)?"
          r"|uruldum|durulduk|duruldum|duruldugum\w*|unce|uverdim|up|mek|mus)\b|\bgeberdim\b|\bgri ekran(?:dayim|a dustum|im)\b",
    "en": r"\b(?:i|we)(?:'\w+)?(?: \w+){0,4} (?:die|died|dying|dead)\b|\bim dead\b|\b(?:my|our|that|this|the|a|another) (?:\w+ ){0,2}deaths?\b"
          r"|^\W*(?:just |instantly )?(?:died|dead|dying|death)\b",
    "es": r"\bmor(?:i|imos|ir|iendo)\b|\bmuero\b|\bmuriendo\b|\bmuertes?\b|\b(?:estoy|estamos|quede|quedamos|he|hemos) (?:\w+ )?muert[oa]s?\b|^\W*muert[oa]s?\b",
    "pt": r"\bmorr(?:i|emos|er|endo|o)\b|\bmortes?\b|\b(?:estou|to|fiquei|estamos|ficamos) (?:\w+ )?mort[oa]s?\b|^\W*mort[oa]s?\b",
    "de": r"\b(?:ge)?st(?:arb|arben|orben|erbe|erben)\b|\btod(?:es)?\b|\btot\b",
    "fr": r"\bmort(?:e|s|es)?\b|\bmour(?:ir|ais|ant|ons)\b|\bmeurs\b|\bon meurt\b",
    "hu": r"\b(?:meg)?halt(?:am|unk)\b|\bhalal(?:om|omat|unk|t|a|ok)?\b|\bmeghal(?:ok|unk)\b",
    "pl": r"\bzgin(?:alem|elam|elismy|elysmy)\b|\bumar(?:lem|lam|lismy)\b|\bumieram\b|\bgine\b|\bzginac\b|\bsmierc(?:i|ia)?\b|\bnie zyj(?:e|emy)\b",
    "ru": r"\bум(?:ер|ерла|ерли|ираю|ираем|ереть|рем)\b|\bпогиб(?:ла|ли)?\b|\bсдох(?:ла|ли)?\b|\bсмерт(?:ь|и|ью)\b|\bм[её]ртв(?:а|ы|ый)?\b",
    "ar": r"(?<!\w)(?:و|ف|ل)?(?:مت|متنا|أموت|اموت|نموت|ميت|ميتة|موتي|موتنا|موت|الموت|موتة|الموتة|وفاتي)(?!\w)",
    "zh": r"暴[毙斃]|(?<!必)死(?!守|磕|角|对头|對頭|敌|敵|忠|神|[锁鎖])|[阵陣]亡",
    "ja": r"(?<!必)死(?:ん|ぬ|に|亡|(?=[!！?？。\s]|$))|即死|デス(?![ァ-ヶー])",
}
# denied, nearly, without: right at the verb, so "I can't believe I died" is still a death
DENIED = {
    "tr": r"\b(?:az kalsin|az daha|az kaldi|neredeyse|ramak)\b|\boelumden (?:don|kac|kurtul)\w*|\boelmed\w*|\boelmeden\b|\boelmek uzere\w*|\boeldurecek\w*|\boeluyordum\b.*\bkurtul\w*|\boelumu (?:kandir|atlat)\w*",
    "en": r"\b(?:almost|nearly|never|not|without|no|barely|\w+n'?t|cannot|refused? to|if i)(?: (?:even|just|get|got|getting|me|be|been|a|single|have|yet))*"
          r" (?:die|died|dying|dead|deaths?|kill\w*|one[- ]?shot\w*|slain|murder\w*)\b|\b(?:tried|trying|tries|wants?|failed) to (?:kill|one[- ]?shot|murder)\b",
    "es": r"\b(?:no|nunca|casi|sin|ni|jamas)(?: (?:me|nos|he|hemos|ha|han|estoy|una|ninguna|sola))* (?:mor\w+|muer\w+|muri\w+|mat\w+|elimin\w+)|\b(?:intento|intentaron|quiso) matar",
    "pt": r"\b(?:nao|nunca|quase|sem|nem)(?: (?:que|eu|me|nos|estou|to|fui|uma|nenhuma))* (?:morr\w+|mort\w+|mat\w+|elimin\w+)",
    "de": r"\b(?:nicht|nie|niemals|fast|beinahe|ohne|kein\w*|noch nicht)(?: (?:zu|mal|einmal|ein|einzigen|mich))* (?:ge)?(?:st[aeo]rb\w*|tot\w*|tod\w*|kill\w*)",
    "fr": r"\b(?:sans|pas|jamais|presque|failli)(?: (?:que|me|etre|faire|se|je|suis|une|seule|encore))* (?:mort\w*|mour\w*|meurs|tue\w*|bute\w*)",
    "hu": r"\b(?:majdnem|nem|sose\w*|soha\w*|alig)(?: (?:is|en))* (?:meg)?(?:hal\w*|olt\w*)|\bhalal\w* nelkul\b",
    "pl": r"\b(?:nie|prawie|omal|bez|ledwo|nigdy nie)(?: (?:nie|mnie|nas|ani|jednej))* (?:zgin\w+|umar\w+|umier\w+|smierci|zabi\w+)",
    "ru": r"\b(?:не|почти|едва|без)(?: (?:что|не|меня|единой|одной))* (?:ум[ие]р\w*|погиб\w*|сдох\w*|смерт\w*|уби\w*|м[её]ртв\w*)",
    "ar": r"(?<!\w)(?:ما|لم|لا|لن|بدون|كدت|كاد|دون)\s+(?:أن\s+)?(?:و|ف)?(?:مت|متنا|أموت|اموت|نموت|موت|أي موت|يقتلني|يقتلوني|قتلني|قتلوني)(?!\w)",
    "zh": r"[没沒](?:有)?(?:被[^，。]{0,4})?(?:死|[杀殺]|秒|打死|[挂掛])|不死|(?:差[点點]|[险險]些|几乎|幾乎)[^，。！？]{0,8}?(?:死|[杀殺]|秒|[挂掛])|死里逃生|死裡逃生|[锁鎖卡]死",
    "ja": r"死な(?:な|ず|い)|死ぬかと|死にかけ|死にそう|(?:やら|殺さ|倒さ|キルさ|ワンパンさ|瞬殺さ)れ(?:な|ず|かけ|そう)",
}
# somebody else died, or it is only a name / a saying (never excuses KILLED)
OTHERS = {
    "tr": r"\b(?:rakib|dusman|adam|herif)\w* (?:\w+ )?oelum\w*|\boelum (?:cukuru|vadisi|sessizligi|kalim)\b",
    "en": r"\b(?:him|her|them|he|she|they|it|enem\w+|teammates?|everyone|everybody|nobody|boss|\w+'s)(?: \w+){0,2} (?:die|died|dies|dying|dead|deaths?)\b"
          r"|\b(?:he|she|they|enem\w+|boss)(?:'s|'re| is| are| was| were) (?:\w+ )?dead\b|\bdead (?:by daylight|space|island|cells|rising|or alive|serious|end|zone|inside|tired|last|silence|weight)\b"
          r"|\bdeath (?:stranding|note|match|star|row|run)\b|\b(?:sudden|enemy) deaths?\b|\bleft 4 dead\b|\bdying light\b|\bdeath'?s? (?:ball|mark|timer|recap|dance|comp|cam|spiral)\b|\bdead side\b|\bshould be dead\b",
    "es": r"\bmuertes? subitas?\b|\bmuerte del? \w+|\b(?:vas|van|va) a morir\b|\bhasta la muerte\b", "pt": r"\bmortes? subitas?\b|\bmorte d[oa] \w+|\b(?:vai|vao) morrer\b",
    "de": r"\b(?:er|sie|es|gegner\w*|feind\w*|alle|boss|jungler|mitspieler|team|carry) (?:\w+ )?(?:ist|sind|war|waren) (?:\w+ ){0,2}(?:tot|gestorben)\b"
          r"|\b(?:er|gegner\w*|feind\w*) (?:starb|stirbt|starben)\b|\btod des \w+|\btot(?:er|en)? winkel\b",
    "fr": r"\b(?:il|elle|ils|elles|ennemis?|adversaires?|boss|tous|jungler) (?:est|sont|etait|etaient) (?:\w+ ){0,2}morte?s?\b|\b(?:angle|temps|point|poids) mort\b|\bmort (?:subite|du|de l)\b",
    "hu": r"\bellen\w+ halala\b|\bhirtelen halal\b", "pl": r"\bsmierc (?:wroga|przeciwnika|bossa)\b|\b(?:on|ona|oni|wrog|przeciwnik|boss)\b(?: \w+)? nie zyj\w+|\bnagla smierc\b",
    "ru": r"\b(?:он|она|они|враг\w*|противник\w*|босс\w*|все|тиммейт\w*|союзник\w*|команда)(?: \w+){0,2} (?:умер\w*|погиб\w*|сдох\w*|м[её]ртв\w*)\b|\bсмерть (?:врага|босса|противника)\b|\bм[её]ртв\w* (?:зон\w*|точк\w*|космос)\b",
    "ar": r"(?:ملك|منطقة) الموت|موت (?:العدو|الخصم|الزعيم)|(?:العدو|الخصم|هو)\s+ميت", "zh": r"秒死(?!我)|死[他她你它]|(?:[对對]面|[敌敵](?:人|方)|他[们們]?|她|老板|Boss|boss|[队隊]友)[^，。！？我]{0,4}死|死[亡]?(?:搁浅|擱淺|空间|空間)|突然死亡|死亡倒[计計]|死斗|死鬥|毒死了?[他她]",
    "ja": r"(?:敵|相手|あいつ|ボス|味方|みんな)[がはもを]?[^、。！？]{0,8}?(?:死|デス)|デス(?:ストランディング|ノート|マッチ)",
}
# "died laughing": nobody died
JOKES = {
    "tr": r"\b(?:gulmek|gulerken|gulme|kahkaha|merak|aclik|korku|sikinti|yorgunluk|utanc|heyecan|sicak|soguk|uykusuzluk)\w*\b",
    "en": r"\b(?:laugh\w*|of boredom|to death)\b", "es": r"\b(?:risa|reir|hambre|miedo|sueno|aburrimiento)\b",
    "pt": r"\b(?:rir|riso|risada|fome|medo|sono|tedio)\b", "de": r"\b(?:lachen|gelacht|hunger|langeweile|muede|angst)\b",
    "fr": r"\b(?:rire|rires|faim|fatigue|peur|ennui)\b", "hu": r"\b(?:nevet\w*|rohog\w*|ehen|unalom\w*)\b",
    "pl": r"\b(?:smiechu|smiac|glodu|strachu|nudow)\b", "ru": r"\b(?:смех\w*|смеят\w*|голод\w*|страх\w*|скук\w*)\b",
    "ar": r"ضحك|جوع|خوف|ملل", "zh": r"笑|[吓嚇累饿餓困乐樂烦煩气氣]死", "ja": r"笑",
}
# plainly said about yourself, in the clip ("I'm dead" is not: people say it when they laugh)
SAID = {
    "tr": r"\boel(?:dum|duruldum)\b(?! m[iu]\w*\b)",
    "en": r"\bi(?:'ve| have)?(?: (?:just|literally|instantly|actually|already|also))? died\b|\b(?:how|why) did i (?:just )?die\b",
    "es": r"\bmori\b|\bhe muerto\b", "pt": r"\bmorri\b",
    "de": r"\bich (?:bin|war) (?:\w+ ){0,3}gestorben\b|\bbin ich (?:\w+ )?gestorben\b|\bich (?:\w+ )?gestorben bin\b",
    "fr": r"\bje suis (?:\w+ )?morte?\b|\bj['’ ]?suis (?:\w+ )?morte?\b", "hu": r"\bmeghaltam\b",
    "pl": r"\b(?:zginalem|zginelam|umarlem|umarlam)\b",
    "ru": r"\bя (?:\w+ ){0,2}(?:умер|умерла|погиб|погибла|сдох|сдохла)\b|\b(?:умер|умерла|погиб|погибла|сдох|сдохла) я\b",
    "ar": r"(?<!\w)(?:و|ف|ل)?مت(?!\w)", "zh": r"我(?:又|就|都|也|直接|刚|剛|已经|已經)*(?:死了|[阵陣]亡|被[杀殺])",
    "ja": r"死んだ|死んじゃった|死んでしまった|死にました",
}
# a sentence with one of these proves nothing: not, nearly, if, somebody said so, another game, a way of speaking
DOUBT = {
    "tr": r"\b(?:az kalsin|az daha|az kaldi|neredeyse|ramak|eger|oeldum san\w*|oeldum zannet\w*|oeldum (?:bittim|gittim|geberdim)|dedi\w*|diyor\w*|gecen|dun|onceki|diye|gorunce|sana)\b"
          r"|\b\w+(?:[aeiu]r|m[ae]z|[ae]c[ae]k)?s(?:am|em|an|en|aydi|eydi|aydim|eydim)\b(?=.*\boeldum\b)|\b\w+rs[ae]\b",
    "en": r"\b(?:almost|nearly|if|thought|think|thinks|would|could|might|not|never|said|says|told|last (?:game|time|round|match)|yesterday|earlier|\w+n'?t)\b",
    "es": r"\b(?:casi|si|pense|creia|no|nunca|dijo|dice|dicen|ayer|anterior|pasada)\b", "pt": r"\b(?:quase|se|pensei|achei|nao|nunca|disse|diz|ontem|passada)\b",
    "de": r"\b(?:fast|beinahe|wenn|dachte|nicht|nie|niemals|sagte?|gesagt|gestern|letzte\w*)\b",
    "fr": r"\b(?:presque|failli|si|croyais|cru|pas|jamais|dit|disait|hier|derniere)\b", "hu": r"\b(?:majdnem|ha|azt hittem|nem|soha|mondta|tegnap|multkor)\b",
    "pl": r"\b(?:prawie|gdybym|myslalem|myslalam|omal|nie|nigdy|powiedzial\w*|mowi|wczoraj|poprzedni\w*)\b",
    "ru": r"\b(?:чуть|почти|если|бы|думал|думала|не|никогда|сказал\w*|говорит|вчера|прошл\w*)\b", "ar": r"كدت|كاد|لو |تقريبا|(?<!\w)(?:ما|لم|لا|لن|قال|إذا|أمس)(?!\w)",
    "zh": r"差[点點]|如果|要是|以为|以為|[没沒]|不|[说說]我|上[一]?[局把]|昨天", "ja": r"敵|相手|あいつ|味方|みんな|彼|ふり|[？?]|かと思|そう|たら|ない|言っ|昨日|前の試合",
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


def _clauses(text: str, lang: str) -> list[str]:
    return [c.strip() for c in re.split(r"[.!?…,;:。！？、，؟،()\"“”«»]+| [-–—] ", _norm(text, lang)) if c.strip()]


def claims(text: str, lang: str) -> bool:
    """Does this title tell your death ("Öldüm ...", "Where did that death come from?")? Not: "I almost died", "I never
    died", "the enemy is dead", "died laughing". When in doubt yes: a plain title is better than a false death."""
    lang = lang if lang in DIED else "en"
    for c in _clauses(text, lang):
        if re.search(DENIED[lang], c):
            continue
        if re.search(KILLED[lang], c):
            return True
        if re.search(DIED[lang], c) and not re.search(OTHERS[lang], c) and not re.search(JOKES[lang], c):
            return True
    return False


def said(text: str, lang: str | None) -> bool:
    """One spoken sentence that says plainly that you died, here and now."""
    if lang not in SAID:
        return False
    t = re.sub(r"[^\w'’\s]+", " ", _norm(text, lang)) if lang not in ("zh", "ja") else _norm(text, lang)
    return bool(re.search(SAID[lang], t)) and not any(re.search(x[lang], t) for x in (JOKES, DOUBT, DENIED))


def without(text: str | None, lang: str, died: bool) -> str:
    """`text`, or nothing when it tells a death that nothing proves."""
    return "" if text and not died and claims(text, lang) else text or ""


def may_tell(project, clips: list[dict]) -> bool:
    """May a text about these clips (dicts with start / end) tell your death? Outside games always (a talk may be about it)."""
    try:
        if (project.load_meta().get("mode") or "gaming") != "gaming":
            return True
        tr = project.load_transcript() if project.transcript_path.is_file() else {}
    except Exception:  # noqa: BLE001 - nothing to read = nothing proven
        return False
    return any(proven(c, tr, project.dir) for c in clips)


def _sure(transcript: dict, start: float, end: float, lang: str) -> bool:
    """Is the word that says it one Whisper was sure about? (old transcripts without probabilities count)"""
    for s in transcript.get("segments") or []:
        for w in s.get("words") or []:
            if start <= (float(w.get("start") or 0) + float(w.get("end") or 0)) / 2 <= end \
                    and re.search(DIED[lang], _norm(w.get("word") or "", lang)) \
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
