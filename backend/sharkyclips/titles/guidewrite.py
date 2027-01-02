"""Texts in the creator's own guide (1.2.123, titles/guide.py): titles, hook, description, hashtags, tags.

1.2.124: no AI writes a word here. The sentences come from a hand-written bank (stylebank.py), chosen by code from what
is proven about the clip (bankfacts.py -> bankpick.py); this file gives them the guide's form:

  titles       N options (the guide's number, 4), ALL CAPS the Turkish way (İ / I, names kept), the guide's emoji
               count (long 2, Shorts 1-2), long videos 55-85 characters with the hook over by the 50th and the game
               label on the 1st and the 4th title, Shorts 25-60 with the first part inside 40 characters; "#shorts" is added on YouTube only, when
               the clip is shared (multipost)
  hook         3-5 words in capitals + 1 emoji (the first seconds on screen)
  description  long: intro (+ 2 emojis), the match story ending in the guide's sign-off, the guide's like / subscribe
               line; Shorts: 1-2 sentences (+ 2 emojis), one question + the comment line. Plain text (no "**"); the
               social block is added when it is shared (brand layout)
  hashtags     the guide's core for the game + the clip's names / events; the 3 most important first
               (champion, game, event); 10-11 on YouTube (Instagram / TikTok take the first 3-5)
  tags         the guide's fixed tags + names / events of the clip, 12-14, at most 500 characters

The guide's own examples show the rhythm only: a line that shares a 4-word run with one is never used (copies()).
"""

from __future__ import annotations

import re
import unicodedata

from . import guide as guide_mod
from . import lexicon


# ------------------------------------------------------------------ claims (penta, won / lost) in a text

MULTI = [  # (level, pattern) in folded Turkish / English
    (5, r"\bpenta\w*|\bbeste bes\b|\b5\W?te 5\b|\bbes kisi\w*|\bbesini de\b|\bbesi de\b"),
    (4, r"\bquadra\w*|\bdortte dort\b|\b4\W?te 4\b|\bdort kisi\w*|\bdordunu de\b"),
    (3, r"\btriple\w*|\bucte uc\b|\b3\W?te 3\b|\buc kisi\w*|\buclu kill\b|\bucunu de\b"),
    (2, r"\bdouble\w*|\bikiside birden\b|\biki kisi\w*|\bikisini de\b"),
]
WIN = r"\bkazan(?:dik|dim|dilar|di|mak|ma|iyoruz)\b|\bgalibiyet\w*|\bzafer\w*|\bwin\b|\bwon\b|\bvictory\b|\bbeles lp\b"
LOSS = (r"\bkaybet(?:tik|tim|tiler|ti)\b|\bkaybedil\w*|\byenilgi\w*|\bmaci verdi\w*|\bmagl\w+|\bdefeat\b|\blost\b"
        r"|\bkaybettiginiz\b|\bkaybetmek\b")
EVENT_LEVEL = {"lol_pentakill": 5, "lol_quadrakill": 4, "lol_triplekill": 3, "lol_doublekill": 2}


def fold(text: str) -> str:
    t = str(text or "").replace("İ", "i").replace("I", "ı").lower().replace("’", "'")
    t = "".join(ch for ch in unicodedata.normalize("NFKD", t) if not unicodedata.combining(ch))
    return t.replace("ı", "i")


def levels(text: str) -> set[int]:
    low = fold(text)
    return {lv for lv, rx in MULTI if re.search(rx, low)}


def result_of(text: str) -> set[str]:
    low = fold(text)
    return ({"win"} if re.search(WIN, low) else set()) | ({"loss"} if re.search(LOSS, low) else set())


# 1.2.124: a note also tells what did NOT happen or what the others did ("baronu alamadık", "penta yedik", "rakip ace attı")
NOT_MINE = re.compile(
    r"\b(?:ye(?:dik|dim)|verdi\w*|kacti|kacirdi\w*|kaciriyor\w*|neredeyse|az kalsin|az daha|rakip\w*|onlar\w*|karsi\w*|dusman\w*|"
    r"yok|yoktu|olmadi|gelmedi|\w+(?:acak|ecek)t[iu]\w*|\w+m[ae]d[iu](?:k|m|lar|ler)?|"
    r"\w+(?:d[iu]|t[iu])l[ae]r|\w+(?:iyor|uyor|iyo|uyo)d[iu](?:m|k)?)\b")
SOMEONE_ELSE = re.compile(r"\b(?:atti|yapti|aldi|caldi|kesti)\b")
LOST_BY_THEM = re.compile(r"\b(?:rakip\w*|onlar\w*|karsi\w*|kaybettiler|neredeyse|az kalsin)\b")


def note_clauses(text: str) -> list[str]:
    """The folded parts of a sentence, each with its own verb."""
    return [x.strip() for x in re.split(r"[.,;:!?\n]|\b(?:ama|fakat|ancak|lakin|sonra|ve|yine de)\b", fold(text)) if x.strip()]


def claimed(text: str) -> str:
    """Only what the creator says they (or their team) did."""
    return ", ".join(c for c in note_clauses(text) if not NOT_MINE.search(c)
                     and not (SOMEONE_ELSE.search(c) and not re.search(r"\b(?:biz\w*|takimim\w*|ekibim\w*)\b", c)))


def said_result(text: str) -> set[str]:
    """Won / lost in the creator's own words ("rakip kazandı" and "neredeyse kazanıyorduk" are no win)."""
    out = {"win"} if "win" in result_of(claimed(text)) else set()
    if any("loss" in result_of(c) and not LOST_BY_THEM.search(c) for c in note_clauses(text)):
        out.add("loss")
    return out


def data_levels(facts: dict) -> set[int]:
    out = set()
    for e in (facts or {}).get("events") or []:
        k = str(e.get("key") or "")
        if k in EVENT_LEVEL:
            out.add(EVENT_LEVEL[k])
    return out


def data_result(facts: dict) -> set[str]:
    keys = {str(e.get("key") or "") for e in (facts or {}).get("events") or []}
    return ({"win"} if "lol_victory" in keys else set()) | ({"loss"} if "lol_defeat" in keys else set())


def story_conflicts(story: str, facts: dict) -> list[dict]:
    """The creator's note vs the match data: [{kind, story, data}] (each asks the creator one short question)."""
    if not story or not story.strip():
        return []
    out = []
    sl, dl = levels(claimed(story)), data_levels(facts)
    if sl and dl and not (sl & dl):
        name = {5: "penta", 4: "quadra", 3: "triple", 2: "double"}
        out.append({"kind": "multikill", "story": name[max(sl)], "data": name[max(dl)]})
    sr, dr = said_result(story), data_result(facts)
    if sr and dr and not (sr & dr):
        out.append({"kind": "result", "story": sorted(sr)[0], "data": sorted(dr)[0]})
    return out


def champions_in(text: str, gid: str | None) -> list[str]:
    from . import banks
    from .mytemplate import NAME_KINDS

    if not gid or gid not in banks.ids():
        return []
    low = fold(text)
    out = []
    for term, kind in banks.all_terms(banks.get(gid)):
        if kind in NAME_KINDS and len(term) >= 3 and re.search(rf"(?<!\w){re.escape(fold(term))}(?!\w)", low):
            out.append(term)
    return out


# ------------------------------------------------------------------ copies / hollow / banned

STOP = set("ve ile ama bu bir da de mi mı ki çok en daha ne nasıl için gibi kadar yine sonra şimdi her hiç ben biz "
           "sen siz o onlar beni bizi bana bize benim bizim the a an and of to in on with is it".split())


def _shingles(text: str, n: int) -> set[tuple[str, ...]]:
    from . import style

    w = re.findall(r"[^\W_]+", fold(style.strip_emojis(re.sub(r"\([^()]*\)\s*$", "", text or ""))))
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def example_texts(g: dict, kind: str = "titles") -> list[str]:
    out: list[str] = []
    for e in g.get("examples") or []:
        if kind == "titles":
            out += list(e.get("titles") or []) + ([e["hook"]] if e.get("hook") else [])
        else:
            out += [e.get("description") or "", e.get("cta") or ""]
    if kind == "titles":
        out += list(g.get("short_titles") or []) + list(g.get("hooks") or [])
    else:
        out += list(g.get("ctas") or [])
    return [x for x in out if x]


def copies(text: str, g: dict, kind: str = "titles", n: int | None = None) -> str | None:
    """The example `text` copies (shares an n-word run with: 4 for titles, 5 for descriptions), else None."""
    n = n or (4 if kind == "titles" else 5)
    mine = _shingles(text, n)
    if not mine:
        return None
    for ex in example_texts(g, kind):
        if mine & _shingles(ex, n):
            return ex
    return None


def banned(text: str) -> str | None:
    low = fold(text)
    for w in guide_mod.BANNED:
        if re.search(rf"\b{re.escape(fold(w))}", low):
            return w
    return None


HYPE_WORDS = {"efsan", "inani", "muhte", "harik", "mukem", "cilgi", "acayi", "olay", "tarih", "kaos", "sok", "katli",
              "yikim", "kabus", "ders", "rezal", "bozuk"}


# 1.2.123: the stock lines of the safe titles that name no event ("LISSANDRA İLE MAÇTAN BİR AN!"): hollow in guide mode
FILLERS = ("mactan bir an", "macin ortasinda", "yayindan bir an", "yayindan kisa bir an", "kaosun ortasinda",
           "macin en hareketli ani", "bu ani kliplemem", "a moment from the match", "in the middle of the match")


def filler(text: str) -> bool:
    t = " ".join(re.findall(r"[^\W\d_]+", fold(text)))
    # a line that ends in " an" / " ani" must end there ("MAÇTAN BİR ANDA ÇIKTIM" is fine); the others take endings
    return any(re.search(rf"\b{f}\b" if f.endswith((" an", " ani")) else rf"\b{f}", t) for f in FILLERS)


# ------------------------------------------------------------------ form (code, never the AI)

LABEL_END = re.compile(r"\s*\(([^()]{2,40})\)\s*$")


def _emojis(facts: dict | None, moment: str | None, n: int, k: int = 0) -> str:
    from . import quality, style

    pair = style.emojis(quality.emojis_for(facts or {}, moment, k))
    extra = [e for e in style.emojis("🔥😱💀") if e not in pair]
    return "".join((pair + extra)[:max(0, n)])


def _core(text: str) -> str:
    from . import style

    t = re.sub(r"(?<![\w#])#[^\s#]+", " ", str(text or ""))
    t = LABEL_END.sub("", t)
    t = style.strip_emojis(t).replace("**", "").replace("__", "")
    return " ".join(t.split()).strip(" -–—,;:")


def label_for(g: dict, gid: str | None, slot: int) -> str:
    labs = (g.get("labels") or {}).get(gid or "") or []
    if not labs:
        return ""
    return labs[0] if slot == 0 or len(labs) == 1 else labs[1]


def label_slots(g: dict) -> tuple[int, ...]:
    n = g["rules"]["long_titles"]
    return (0, n - 1) if n >= 2 else (0,)


def emoji_count(g: dict, fmt: str) -> tuple[int, int]:
    r = g["rules"]
    if fmt == "long":
        return r["long_emojis"], r["long_emojis"]
    lo, hi = r["short_emojis"]
    return lo, hi


def names_ascii(text: str, names: set[str], lang: str) -> str:
    """Champion / agent names keep their own letters in capitals (VIKTOR, never VİKTOR); Turkish words stay Turkish."""
    for n in sorted(names or (), key=len, reverse=True):
        if not n or not n.isascii():
            continue
        tr = "".join(lexicon.upper_char(ch, lang) for ch in n.lower())
        if tr != n.upper():
            text = re.sub(rf"(?<![^\W\d_]){re.escape(tr)}(?![^\W\d_])", n.upper(), text)
    return text


def with_label(title: str, label: str) -> str:
    return f"{title} {label}".strip() if label else title


def format_problems(title: str, g: dict, fmt: str, slot: int = 1, gid: str | None = None) -> list[str]:
    """The code check of one finished title ([] = it follows the guide's form)."""
    from . import style

    errs = []
    if "**" in title or "__" in title:
        errs.append("markdown")
    if re.search(r"(?<![\w#])#[^\s#]+", title):
        errs.append("hashtag in the title")
    if len(title) > guide_mod.TITLE_LIMIT:
        errs.append("over 100 characters")
    m = LABEL_END.search(title)
    body = LABEL_END.sub("", title) if m else title
    letters = [ch for ch in style.strip_emojis(body) if ch.isalpha()]
    if any(ch.islower() for ch in letters if ch != "v"):
        errs.append("not all capitals")
    if re.search(r"[a-zçğöşü]", style.strip_emojis(body).replace("v", "")):
        errs.append("lowercase letter")
    em = style.emojis(title)
    lo, hi = emoji_count(g, fmt)
    if not lo <= len(em) <= hi:
        errs.append(f"emoji count {len(em)} not {lo}-{hi}")
    if fmt == "long":
        lab = label_for(g, gid, slot)
        want = slot in label_slots(g) and bool(lab)
        if want and not (m and f"({m.group(1)})" == lab):
            errs.append(f"slot {slot + 1}: the game label is missing")
        if not want and m and guide_mod.text_game(m.group(1)):
            errs.append(f"slot {slot + 1}: a game label where the guide has none")
        lo_l, hi_l = g["rules"]["long_len"]
        if not lo_l <= len(title) <= hi_l:
            errs.append(f"length {len(title)} not {lo_l}-{hi_l}")
    else:
        comma = style.strip_emojis(body).find(",")  # the first part of "..., ..." ends at the comma
        if min(style.hook_end(title), comma if comma > 0 else 999) > g["rules"]["short_hook"]:
            errs.append(f"hook ends after {g['rules']['short_hook']} characters")
    if not re.search(r"[!?…]|\.\.\.", style.strip_emojis(body)):
        errs.append('no "!" / "?"')
    return errs


def hook_problems(hook: str, g: dict) -> list[str]:
    from . import style

    errs = []
    lo, hi = g["rules"]["hook_words"]
    words = re.findall(r"[^\W_]+(?:['’][^\W_]+)?", style.strip_emojis(hook))
    if not lo <= len(words) <= hi:
        errs.append(f"{len(words)} words, not {lo}-{hi}")
    if len(style.emojis(hook)) != 1:
        errs.append("not exactly 1 emoji")
    if any(ch.islower() for ch in style.strip_emojis(hook) if ch.isalpha() and ch != "v"):
        errs.append("not all capitals")
    last = fold(words[-1]) if words else ""
    if words and (last in DANGLING or (re.search(r"(?:dan|den|tan|ten)$", last) and last not in ADVERBS_DEN)
                  or filler(hook)):
        errs.append("cut off: the hook has to be a whole thought")
    return errs


ADVERBS_DEN = {"zaten", "birden", "yeniden", "gercekten", "simdiden", "aniden", "hemen", "sonradan", "onceden", "baştan",
               "bastan", "hidden", "titan", "golden", "garden", "sudden", "kendiliginden", "derinden", "candan",
               "benden", "bizden"}
DANGLING = {"ama", "ile", "ve", "ki", "de", "da", "bir", "cok", "en", "gibi", "icin", "hem", "ya da", "veya", "the", "and",
            "but", "with", "a", "of"}


# ------------------------------------------------------------------ writers


def my_champion(facts: dict | None, champion: str | None) -> str | None:
    """The player's own champion: the match data's ("game" term) wins over a guess from the project name
    ("liss panth kha" reads as Pantheon, the match data says Lissandra)."""
    from .mytemplate import NAME_KINDS

    for t in (facts or {}).get("terms") or []:
        if isinstance(t, dict) and t.get("src") == "game" and t.get("kind") in NAME_KINDS and t.get("term"):
            return str(t["term"])
    return champion


def clauses(text: str, minc: int = 2) -> list[str]:
    from . import style

    out = []
    for c in re.split(r"[!?.…,]+", fold(style.strip_emojis(LABEL_END.sub("", text)))):
        w = c.split()
        if len(w) > 2 and w[1] == "ile":  # "AHRI İLE İKİSİNİ BİRDEN İNDİRDİM" = "İKİSİNİ BİRDEN İNDİRDİM"
            w = w[2:]
        content = [x for x in w if x not in STOP and x[:5] not in HYPE_WORDS and x not in ("ya", "oha", "lan")]
        if w and len(content) >= minc:  # a clause of 2+ content words; never "BU NE YA"
            out.append(" ".join(w))
    return out


def same_clause(a: str, b: str) -> bool:
    """'LISSANDRA İLE İLK KANI ALDIM! İKİSİNİ BİRDEN İNDİRDİM!' and '... İKİSİNİ BİRDEN İNDİRDİM! ...' read as one."""
    ca, cb = set(clauses(a, 1)), set(clauses(b, 1))
    if ca and cb and (ca <= cb or cb <= ca):  # "ZAFER BİZİM!" inside "ZAFER BİZİM! BU SEFER TUTTU!"
        return True
    return bool(set(clauses(a)) & set(clauses(b)))


def same_start(a: str, b: str, n: int = 3) -> bool:
    """Two options that open with the same 3 words read as one ("MEZUN OLDUK DERKEN ... YAPTI / PATLADI")."""
    from . import style

    fa = re.findall(r"[^\W_]+", fold(style.strip_emojis(LABEL_END.sub("", a))))
    fb = re.findall(r"[^\W_]+", fold(style.strip_emojis(LABEL_END.sub("", b))))
    sa = fa[2:] if len(fa) > 2 and fa[1] == "ile" else fa  # "VIKTOR İLE PENTAKILL" / "VIKTOR İLE SHUTDOWN" differ
    sb = fb[2:] if len(fb) > 2 and fb[1] == "ile" else fb
    if min(len(sa), len(sb)) <= 4 and len(sa) > 2 and len(sb) > 2 and sa[:2] == sb[:2]:
        return True  # short ones: "TAKIM SAVAŞINA DALDIK!" / "TAKIM SAVAŞINA GİRDİK!"
    return len(fa) >= n and fa[:n] == fb[:n]


def quote_cores(quotes, lang: str) -> list[str]:
    """1.2.123: what was really said in the clip as a title ('"KAÇ TANE GELİYOR YA!"'): concrete when no event is known."""
    out = []
    for q in quotes or ():
        q = re.sub(r"[\"“”«»]", "", " ".join(str(q).split())).strip(" .,;:")
        if not 3 <= len(q.split()) <= 7 or len(q) > 60 or broken_text(q) or banned(q) or re.search(r"\s['’]", q):
            continue
        end = "" if q[-1] in "!?" else "!"
        out.append(f"\"{q}{end}\"")
    return out


def _sent(text: str) -> str:
    t = " ".join(str(text or "").replace("**", "").replace("__", "").split()).strip()
    t = re.sub(r"\b([Dd][ae])([A-ZÇĞİÖŞÜ][a-zçğıöşü])", r"\1 \2", t)  # "Siz deLeague" -> "Siz de League"
    if t and t[-1] not in ".!?…":
        t += "."
    return t


# a word split by a dot ("yak. lanarak"): a short piece, a dot, then the sentence goes on in lower case
SPLIT_WORD = re.compile(r"(?<![\w.])([^\W\d_]{1,4})\. [a-zçğıöşü]")
ABBREV = {"vs", "vb", "vd", "bkz", "örn", "dk", "sn", "dr", "no", "sa", "bs", "etc", "eg", "ie", "mr", "mrs", "st"}


def broken_text(text: str) -> str:
    """1.2.123: text that leaked from the model's answer format ("comment_topic_suggestion_1", "_pantheon_") or a word
    split in two: never published. '' = fine."""
    if "_" in text or re.search(r"\b[a-z]+[A-Z][a-z]+[A-Z]", text):
        return "a code word leaked into the text (with _ ): write plain sentences only"
    loose = re.sub(r"(?<=[\w\"”»’'])['’](?=\w)", "", text)  # "Ace'i", "“Baron”'u": a suffix, not a quote
    if loose.count("'") % 2 or loose.count("‘") != loose.count("’"):
        return "a quote mark is left open: write whole sentences"
    for m in SPLIT_WORD.finditer(text):
        if m.group(1).lower() not in ABBREV:
            return f"a word is split by a dot ('{m.group(0)}'): write whole words"
    return ""


def assemble_description(parts: dict, fmt: str, g: dict, *, facts: dict | None, moment: str | None, k: int = 0,
                         em: str = "") -> str:
    """The description body in the guide's layout (the social block and hashtags are added when it is shared)."""
    em = em or _emojis(facts, moment, 2, k)
    if fmt == "long":
        intro = " ".join(_sent(s) for s in [parts.get("intro") or ""])
        story = " ".join(_sent(s) for s in parts.get("story") or [] if str(s).strip())
        sign = g.get("sign_off") or ""
        if sign and fold(sign) not in fold(story):
            story = f"{story} {sign}".strip()
        topic = " ".join(str(parts.get("comment_topic") or "").split()).rstrip(".!?")
        cta = (g.get("cta_long") or "").replace("{question}", topic) if g.get("cta_long") and topic else ""
        return "\n\n".join(x for x in (f"{intro} {em}".strip(), story, cta) if x)
    summary = " ".join(_sent(s) for s in [parts.get("summary") or ""])
    q = " ".join(str(parts.get("question") or "").split())
    line = f"{q} {g.get('shorts_comment') or ''}".strip()
    return "\n\n".join(x for x in (f"{summary} {em}".strip(), line) if x)


# ------------------------------------------------------------------ the texts of one clip / video


def _conflicts(story: str, facts: dict | None, cf) -> list[dict]:
    out = story_conflicts(story, facts or {})
    return out + [c for c in cf.conflicts if c["kind"] not in {x["kind"] for x in out}]


def write_titles(model, g: dict, cf, *, fmt: str, gid: str | None, facts: dict | None = None, story: str = "",
                 used_titles=(), seen=(), forbidden=None, moment: str | None = None, reliable=None, what: str = "",
                 said: str = "", key: str = "") -> dict:
    """{titles: [{text, style, core}] x guide count, hook, checks}. cf: bankfacts.Facts of the clip / the match.
    model: only says which finished title fits best (None = the code picks alone)."""
    from . import bank, bankpick

    picks = bankpick.ask_model(model, cf, what=what, said=said, moment=moment if fmt == "short" else None, used=used_titles,
                               seen=seen, key=key, fmt=fmt)
    got = bankpick.titles(g, cf, fmt=fmt, gid=gid, used=used_titles, seen=seen, quotes=reliable or (), forbidden=forbidden,
                          moment=moment, picks=picks, key=key)
    first = got[0] if got else {}
    hook = bankpick.hook(g, cf, near=first.get("situation"), first=first.get("text") or "", key=key, forbidden=forbidden)
    checks = {"style": "guide", "bank": bank.version(), "conflicts": _conflicts(story, facts, cf), "hook": hook,
              "situation": first.get("situation") or ""}
    return {"titles": [{"text": t["text"], "style": t["style"], "core": t["core"]} for t in got], "hook": hook, "checks": checks}


def write_description(g: dict, cf, *, fmt: str, facts: dict | None = None, story: str = "", moment: str | None = None,
                      title: str = "", key: str = "", forbidden=None, avoid=()) -> dict:
    """{text, problems, question, conflicts}: the body only (no hashtags / socials). title: the clip's first title (its
    situation goes first)."""
    from . import bankpick

    ln = bankpick.line_of(title)
    near = ln.situation if ln else None
    em = ln.emojis[len(title) % len(ln.emojis)] if ln else bankpick.bank_emojis("talk")[0]
    parts: dict = {}
    if fmt == "long":
        parts = bankpick.story(g, cf, key=key, title=title)
    else:
        got = bankpick.one("desc", cf, near=near, key=key, avoid=avoid, ok=lambda t: not copies(t, g, "description")
                           and not (forbidden and forbidden(t)))
        parts = {"summary": got[1] if got else "", "question": bankpick.question(g, cf, near=near, key=key, forbidden=forbidden)}
    return {"text": assemble_description(parts, fmt, g, facts=facts, moment=moment, em=em), "problems": [],
            "mood_hashtags": [], "search_tags": [], "conflicts": _conflicts(story, facts, cf),
            "question": parts.get("question") or ""}


# ------------------------------------------------------------------ hashtags + tags (code only)

def hashtags(g: dict, *, fmt: str, gid: str | None, game_name: str, facts: dict | None, champion: str | None,
             moment: str | None, forbidden=None) -> list[str]:
    """The guide's hashtags for one clip / video: champion, game, event first; 10-11 (the guide's range)."""
    from .. import analyze
    from . import platformtext, style

    champion = my_champion(facts, champion)

    lo, hi = g["rules"]["hashtags"]
    gt = style.game_tags(gid, game_name) if gid else {}
    core = list((g.get("hashtag_cores") or {}).get(gid or "") or [])
    if not core and gt:
        core = [x for x in (gt.get("tag"), gt.get("tr")) if x]
    if g.get("channel_tag") and g["channel_tag"].casefold() not in {c.casefold() for c in core}:
        core.append(g["channel_tag"])
    game_tag = next((t for t in core if guide_mod.tag_game(t) == gid), core[0] if core else "")
    names = []
    own = None
    for t in (facts or {}).get("terms") or []:
        if isinstance(t, dict) and t.get("src") == "game":
            own = own or t["term"]
    for n in [own, champion] + [t["term"] for t in (facts or {}).get("terms") or []
                                if isinstance(t, dict) and t.get("kind") in ("champion", "champions", "agent", "operator",
                                                                               "character", "hero", "legend")]:
        if n and n not in names:
            names.append(n)
    name_tags = [f"#{style._camel(n)}" for n in names[:2]]
    ev_tags = []
    for e in (facts or {}).get("events") or []:
        for h in e.get("hashtags") or []:
            h = "#" + str(h).lstrip("#")
            if h.casefold() not in {x.casefold() for x in ev_tags}:
                ev_tags.append(h)
    out: list[str] = []

    def add(t: str | None) -> None:
        t = "#" + str(t or "").lstrip("#").replace(" ", "")
        if len(t) > 2 and t.casefold() not in {o.casefold() for o in out} and not analyze.has_profanity(t) \
                and t.lstrip("#").casefold() not in platformtext.profiles.PLATFORM_DEFAULTS["tiktok"]["banned"] \
                and not (forbidden and forbidden(t)) and not banned(t):
            out.append(t)

    # "#Rehber" (a tutorial) is wrong on a match video
    mood = style.MOOD_TAGS.get("other" if moment in ("useful", "informative") else moment or "", [])
    lead = [name_tags[0] if name_tags else None, game_tag, ev_tags[0] if ev_tags else None]
    for t in lead:
        add(t)
    for t in name_tags[1:] + ev_tags[1:3]:
        add(t)
    for t in core:
        add(t)
    if fmt == "short":
        for t in (g.get("shorts_cores") or {}).get(gid or "") or [gt.get("short"), "#Shorts"]:
            add(t)
    else:
        add(gt.get("long"))
    for t in list(gt.get("extra") or []) + mood + [gt.get("long"), gt.get("short")]:
        if len(out) >= lo:
            break
        add(t)
    if fmt == "short" and not any(t.casefold() == "#shorts" for t in out):
        out = out[: hi - 1] + ["#Shorts"]
    return out[:hi]


def tags(g: dict, *, gid: str | None, game_name: str, facts: dict | None, champion: str | None,
         bank_tags=(), fmt: str = "short") -> list[str]:
    """YouTube Studio tags: the guide's fixed tags for this game + names / events of the clip, 12-14, <= 500 chars."""
    from . import style

    champion = my_champion(facts, champion)

    lo, hi = g["rules"]["tags"]
    gt = style.game_tags(gid, game_name) if gid else {}
    short = (gt.get("label") or game_name or "").strip()
    out: list[str] = []

    def length(xs: list[str]) -> int:
        return sum(len(x) + (2 if " " in x else 0) for x in xs) + max(0, len(xs) - 1)

    def add(t: str | None) -> None:
        t = " ".join(str(t or "").replace("#", "").split())[:80]
        if len(t) >= 2 and t.casefold() not in {o.casefold() for o in out} and not banned(t) \
                and length(out + [t]) <= guide_mod.TAGS_CHARS and len(out) < hi:
            out.append(t)

    fixed = [t for t in g.get("fixed_tags") or [] if guide_mod.text_game(t) in (gid, None)]
    names = []
    for t in (facts or {}).get("terms") or []:
        if isinstance(t, dict) and t.get("kind") in ("champion", "champions", "agent", "operator", "character", "hero", "legend"):
            names.append(t["term"])
    if champion and champion not in names:
        names.insert(0, champion)
    if fixed:
        add(fixed[0])
    for n in names[:2]:
        add(f"{short} {n}".strip())
        add(f"{n} oynanış")
    for e in (facts or {}).get("events") or []:
        for t in e.get("tags") or []:
            add(t)
    for t in fixed[1:]:
        add(t)
    if g.get("channel_name") and short:
        add(f"{g['channel_name']} {short}")
    for t in list(bank_tags or []):
        add(t)
    for t in ([f"{game_name} Türkçe", f"{short} oynanış", f"{game_name} gameplay", f"{short} Türkçe",
               f"{short} komik anlar", f"{short} en iyi anlar", f"{game_name} TR"] if game_name else []) \
            + ([f"{short} shorts"] if fmt == "short" else [f"{game_name} uzun video"] if game_name else []):
        if len(out) >= lo:
            break
        add(t)
    return out
