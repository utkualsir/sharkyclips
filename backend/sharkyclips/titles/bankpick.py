"""Picks the texts of "My style" from the hand-written bank (1.2.124): by code, from what is proven about the clip.

A line is a candidate only when every fact it needs is proven and none that contradicts it (bankfacts.py). The order:
combined situations, then one strong event, then a moment / feeling, the lines that fit any clip last. The first of
the four options is the strongest situation, with your champion's name in most clips; then the other two moods (hard
dominance, rage, chaos in the team) and something that was really said. No line twice in one video, one "BIKTIM /
DELİRECEĞİM" per video, none of the last 100 titles. The local model never writes: it may only say which of the
candidates fits best; without it the same code picks.

The long video (after 1.2.138, long_titles) has its own lines, its own memory of what the last videos used, and its own
rules: the hook is over within 50 characters, the four are built differently, one quotes what was really said, none repeats
a title of the match's own Shorts.

What you like is learned on this PC only (<settings>/style/bank.json): titles you tap move up, titles you pass with
"Change titles" move down, and a title you typed can become a line of your own.
"""

from __future__ import annotations

import hashlib
import re
import threading
from functools import lru_cache

from . import bank, guide, guidewrite, options, style
from .bank import Line
from .bankfacts import Facts, heard, telling

SHAPES = ("twist", "power", "comic")
SHORT_LEN = (14, 60)  # 1.2.126: one punch is enough ("KIPIRDAYAN ÖLÜR!")
QUOTE_MIN = 25        # a quote needs a few words more to say something
# "I am going mad / I am fed up": once per video, else every clip sounds the same
RAGE = re.compile(r"\b(?:delir|cildir)(?:dim|dik|iyorum|iyoruz|ecegim|acagim)\b|\bbikti(?:m|k)\b|\bkafayi (?:yedi[mk]|yiyecegim|yiyorum)\b|"
                  r"\bkir(?:acagim|arim)\b|\bsinir krizi\b")
HOOK_MAX = 50         # the long video: the first part of a title is over by then
# "long" / "quote": what the last ~25 / 12 long videos used (the Shorts' list above turns over within two videos)
# "long_first": the last long videos, and whether their first title blamed the team ("team|<video>", "ok|<video>")
KEEP = {"title": 100, "long": 100, "long_first": 3, "quote": 12, "longplain": 80, "hook": 60, "question": 60, "desc": 60, "intro": 10, "story": 30, "topic": 10}
OWN_MAX = 100
GENERAL = "general"
MODEL_BONUS = (14, 9, 5)
# the judge's label of the moment -> the situations it speaks for
MOOD_FIT = {"funny": {"laugh", "laugh_death", "sorry", "no_ulti", "mute", "how_died"}, "fail": {"death", "how_died", "kill_death"},
            "skill": {"solo", "dodge", "ulti_hit", "triple", "quadra"}, "surprising": {"surprise", "steal_win"}}
_lock = threading.RLock()


# ===================================================================== what you like (this PC only)


def _path():
    return guide.folder() / "bank.json"


def memory() -> dict:
    from ..project import read_json_shared

    # (1.2.125: a file that is being replaced right now is waited for, not read as "nothing liked yet": the next
    # change would have saved that)
    d = read_json_shared(_path(), {})
    d = d if isinstance(d, dict) else {}
    recent = d.get("recent") if isinstance(d.get("recent"), dict) else {}

    def rows(x) -> list:
        return x if isinstance(x, list) else []

    def counts(x) -> dict[str, int]:
        return {str(k): v for k, v in x.items() if isinstance(v, int)} if isinstance(x, dict) else {}

    return {"liked": counts(d.get("liked")), "skipped": counts(d.get("skipped")),
            "recent": {k: [str(x) for x in rows(recent.get(k))][-n:] for k, n in KEEP.items()},
            "own": [x for x in rows(d.get("own")) if isinstance(x, dict) and x.get("text")][-OWN_MAX:]}


def _save(d: dict) -> None:
    from ..project import write_json_atomic

    p = _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(p, d)


def _keep(d: dict) -> None:
    try:
        _save(d)
    except OSError:
        pass  # a full disk / a locked file never costs the clip its titles


def _count(which: str, texts) -> None:
    ids = [ln.id for ln in map(line_of, texts) if ln]
    if not ids:
        return
    with _lock:
        d = memory()
        for i in ids:
            d[which][i] = min(9, d[which].get(i, 0) + 1)
        _keep(d)


def liked(text: str) -> None:
    _count("liked", [text])


def skipped(texts) -> None:
    _count("skipped", texts)


def _remember(kind: str, ids) -> None:
    ids = [i for i in ids if i]
    if not ids:
        return
    with _lock:
        d = memory()
        d["recent"][kind] = ([x for x in d["recent"][kind] if x not in ids] + ids)[-KEEP[kind]:]
        _keep(d)


def _taste(d: dict) -> tuple[dict[str, int], dict[tuple[str, str], float]]:
    """Points per line, and (a third of them) per kind of line: the same build for the same situation."""
    line: dict[str, int] = {}
    build: dict[tuple[str, str], float] = {}
    for which, w in (("liked", 10), ("skipped", -6)):
        for i, n in d[which].items():
            line[i] = line.get(i, 0) + w * min(3, int(n))
    for i, pts in line.items():
        ln = _by_id().get(i)
        if ln:
            key = (ln.situation, ln.shape)
            build[key] = max(-12.0, min(12.0, build.get(key, 0) + pts / 3))
    return line, build


# ===================================================================== your own lines


def _too_many_names(text: str) -> bool:
    """The same name twice or more than two names: no line for another clip (and slow to look up)."""
    slots = bank.SLOT.findall(text)
    return len(slots) > 2 or len(slots) != len(set(slots))


def _own_lines(d: dict) -> list[Line]:
    out = []
    for x in d["own"]:
        text = str(x["text"])
        slots = tuple(dict.fromkeys(bank.SLOT.findall(text)))
        if _too_many_names(text):
            continue
        out.append(Line(bank.line_id(text), text, "title", str(x.get("situation") or "own"), int(x.get("rank") or 60), "short",
                        str(x.get("shape") or "twist"), frozenset(x.get("needs") or []) | {bank.SLOT_FACTS[s] for s in slots
                                                                                          if s in bank.SLOT_FACTS},
                        frozenset({"death"} if bank.says_survived(text) else ()), str(x.get("mood") or "power"), slots, len(bank.SLOT.sub("", text))))
    return out


CLAIMS = (  # what a typed title says happened -> the fact a clip must have before the title is used again
    (r"\bpenta\w*", "penta"), (r"\bquadra\w*", "quadra"), (r"\btriple\w*|\buc kill\b", "triple"),
    (r"\bdouble\w*|\biki kill\b", "double"), (r"\bace\w*", "ace"), (r"\bilk kan\w*", "first_blood"),
    (r"\bshutdown\w*|\bodul\w*", "shutdown"), (r"\bbaron\w*", "baron"), (r"\bejder\w*", "dragon"), (r"\bkule\w*", "tower"),
    (r"\boel(?:dum|uyorum|dur\w*|um)\b|\bgri ekran\w*|\bmezar\w*", "death"), (r"\bclutch\w*", "clutch"),
    (r"\bheadshot\w*|\bkafadan\b", "headshot"), (r"\bcal(?:dim|dik)\b", "steal"),
    (r"\bgul(?:mek|du|uyor|me)\w*|\bkahkaha\w*", "laugh"), (r"\bbagir\w*|\bciglik\w*", "scream"), (r"\bkill\w*", "kill"))


def own_line(title: str, f: Facts, champion: str | None) -> dict:
    """A title you typed as a line of the bank: your champion's name becomes {c}, and it is only used again where
    what it says is proven. Raises ValueError with a short reason when it can't be one."""
    from ..analyze import has_profanity

    text = guidewrite.names_ascii(style.upper(guidewrite._core(title), "tr"), {champion} if champion else set(), "tr")
    text = " ".join(re.sub(r"[{}|]", " ", text).split())
    names = guidewrite.champions_in(text, "lol") if "lol" in f else []
    if len(names) == 1 and re.match(rf"{re.escape(_up(names[0]))} İLE\b", text):
        champion = names[0]  # "AHRI İLE ...": you say yourself who you played
    for slot, name in (("c", champion), *((s, f.values.get(s)) for s in ("e", "a", "x"))):
        if name:
            text = re.sub(rf"(?<!\w){re.escape(_up(name))}(?!\w)", f"{{{slot}}}", text)
    people = [guidewrite.fold(p) for p in (guide.on("tr") or {}).get("people") or []]
    if _too_many_names(text) or (guidewrite.champions_in(text, "lol") if "lol" in f else []) or re.search(r"\d", text) or any(
            re.search(rf"\b{re.escape(p)}", guidewrite.fold(text)) for p in people if p):
        raise ValueError("situation")  # another name or a number: true for this clip only
    if not re.search(r"[!?.…]$", text):
        text += "!"
    size = len(bank.SLOT.sub("x" * 8, text)) + bank.EMOJI_LEN + 1
    if not SHORT_LEN[0] <= size <= SHORT_LEN[1]:
        raise ValueError("length")
    if has_profanity(text) or guidewrite.banned(text):
        raise ValueError("words")
    parts = re.split(r"[.,;:!?]|\bAMA\b", text)
    needs = [fact for rx, fact in CLAIMS if any(re.search(rx, heard(p)) for p in parts)]
    needs += [f"{r}_now" if f"{r}_now" in f else r for r in guidewrite.said_result(text)]
    if set(needs) & {"penta", "quadra", "triple", "double"}:
        needs = [x for x in needs if x != "kill"]
    twisted = any(guidewrite.NOT_MINE.search(guidewrite.fold(p)) and any(re.search(rx, heard(p)) for rx, _x in CLAIMS)
                  for p in parts)  # "ACE YEDİK", "PENTAYI KAÇIRDIM": the word is there, the event isn't
    if not needs or twisted or not set(needs) <= f.tokens:  # it has to say what happens in THIS clip
        raise ValueError("situation")
    top = next(iter(_candidates("title", f, "short", memory())), None)
    situation = top.situation if top is not None and set(needs) & top.needs else needs[0]
    return {"text": text, "needs": needs, "situation": situation, "rank": (top.rank if top is not None else 50) + 15,
            "shape": "comic" if f.tokens & {"laugh"} else "twist", "mood": top.mood if top is not None else "power"}


def add_own(line: dict) -> bool:
    """False: it was there already."""
    with _lock:
        d = memory()
        if any(x["text"] == line["text"] for x in d["own"]):
            return False
        d["own"] = (d["own"] + [line])[-OWN_MAX:]
        # it is this clip's title already: not again right away
        d["recent"]["title"] = (d["recent"]["title"] + [bank.line_id(line["text"])])[-KEEP["title"]:]
        _save(d)
        return True


# ===================================================================== a text -> its line


def _words(text: str) -> str:
    return " ".join(re.findall(r"[^\W_]+", guidewrite.fold(guidewrite._core(text))))


@lru_cache(maxsize=1)
def _by_id() -> dict[str, Line]:
    return {ln.id: ln for ln in bank.lines()}


def warm() -> None:
    """1.2.129: everything the first title loads (the word list, the names, the bank): once, before anybody waits for it."""
    from .. import vocab
    from . import trdict

    trdict.known("ev")
    vocab.game_terms("lol", "tr")
    style.is_swear("ev", "tr")
    _index()
    _ranks()
    bank.version()


def _slot_pattern(text: str) -> re.Pattern:
    """A line with names left open. A name is 1-24 letters, so a text that doesn't fit is given up quickly."""
    return re.compile(r"\s?(.{1,24}?)\s?".join(re.escape(_words(p)) for p in bank.SLOT.split(text)[::2]))


@lru_cache(maxsize=1)
def _index() -> tuple[dict[str, Line], list[tuple[re.Pattern, Line]]]:
    plain, slotted = {}, []
    for ln in bank.lines():
        if ln.slots:
            slotted.append((_slot_pattern(ln.text), ln))
        else:
            w = _words(ln.text)
            if w not in plain or ln.kind == "title":  # a hook may read like a title: the title counts
                plain[w] = ln
    return plain, slotted


@lru_cache(maxsize=2048)
def _line_of(words: str) -> Line | None:
    plain, slotted = _index()
    return plain.get(words) or next((ln for rx, ln in slotted if rx.fullmatch(words)), None)


def line_of(text: str) -> Line | None:
    """The bank line a finished title / hook / question was made from (None: it is not from the bank)."""
    w = _words((text or "")[:200])
    if not w:
        return None
    for ln in _own_lines(memory()):
        if _slot_pattern(ln.text).fullmatch(w):
            return ln
    return _line_of(w)


# ===================================================================== choosing


def _up(name: str) -> str:
    """A name in capitals: "LISSANDRA", never "LİSSANDRA"."""
    return name.upper() if name.isascii() else style.upper(name, "tr")


def filled(ln: Line, f: Facts, caps: bool = True) -> str:
    return ln.fill({k: _up(v) if caps else v for k, v in f.values.items()})


def proven(ln: Line, f: Facts) -> bool:
    return ln.needs <= f.tokens and not (ln.conflicts & f.tokens)


def _jitter(key: str, i: str) -> int:
    return int(hashlib.sha1(f"{key}:{i}".encode()).hexdigest()[:6], 16)


@lru_cache(maxsize=1)
def _ranks() -> dict[str, int]:
    return {ln.situation: ln.rank for ln in bank.of("title", "short")}


def _rank(ln: Line) -> int:
    """How strong a line's situation is; a hook or a question has the rank of the titles of its situation."""
    if ln.situation == GENERAL:
        return 0
    return ln.rank or _ranks().get(ln.situation) or max(
        [_ranks()[n] for n in ln.needs if n in _ranks()] or [20]) + 5 * (len(ln.needs) > 1)


def _score(ln: Line, *, taste, uses: dict[str, int], moment: str | None, picks, key: str) -> float:
    line, build = taste
    s = _rank(ln) / (1 + 0.35 * uses.get(ln.situation, 0))
    s += line.get(ln.id, 0) + build.get((ln.situation, ln.shape), 0)
    s += 10 * (ln.situation in MOOD_FIT.get(moment or "", ()))
    s += next((b for i, b in zip(picks, MODEL_BONUS) if i == ln.id), 0)
    return s + _jitter(key, ln.id) % 8


def _candidates(kind: str, f: Facts, fmt: str, d: dict, *, uses: dict | None = None, moment: str | None = None,
                picks=(), key: str = "") -> list[Line]:
    """Every proven line, the best first; the lines that fit any clip always last."""
    taste = _taste(d)
    pool = [ln for ln in [*bank.of(kind, fmt), *(_own_lines(d) if kind == "title" and fmt == "short" else [])] if proven(ln, f)]
    return sorted(pool, key=lambda ln: (ln.situation == GENERAL, -_score(ln, taste=taste, uses=uses or {}, moment=moment,
                                                                        picks=picks, key=key)))


def _passes(pool: list[Line], recent: list[str], used: set[str]):
    """New lines first; then, only when nothing new is left, the ones shown longest ago; this video's own last."""
    age = {i: n for n, i in enumerate(recent)}
    yield [ln for ln in pool if ln.id not in age and ln.id not in used]
    yield sorted((ln for ln in pool if ln.id in age and ln.id not in used), key=lambda ln: age[ln.id])
    yield sorted((ln for ln in pool if ln.id in used), key=lambda ln: age.get(ln.id, -1))


def rages(text: str) -> bool:
    return bool(RAGE.search(guidewrite.fold(text)))


def _apart(a: str, b: str) -> bool:
    return options.different(a, b) and not guidewrite.same_start(a, b) and not guidewrite.same_clause(a, b)


def copied(ln: Line, core: str, g: dict) -> bool:
    return not ln.asked and bool(guidewrite.copies(core, g))


def form_problems(text: str, g: dict, fmt: str, slot: int = 1, gid: str | None = None) -> list[str]:
    """The guide's form. How long the first part may be is a rule for titles of two parts: a single punch
    ("LISSANDRA İLE DÖRT KİŞİYİ TEK KOMBODA GÖMDÜM!") has no second part to wait for."""
    errs = guidewrite.format_problems(text, g, fmt, slot, gid)
    if fmt == "short" and not re.search(r"[,.:;!?…]+\s+[^\W_]", style.strip_emojis(text)):
        errs = [e for e in errs if not e.startswith("hook ends")]
    return errs


def _with_emojis(core: str, ln: Line | None, g: dict, fmt: str, key: str, limit: int) -> str:
    lo, hi = guidewrite.emoji_count(g, fmt)
    pairs = ln.emojis if ln else bank_emojis("talk")
    pair = style.emojis(pairs[_jitter(key, core) % len(pairs)])
    pair += [e for e in style.emojis("🔥😱💀👀") if e not in pair]  # (a guide may ask for three)
    for n in range(hi, lo - 1, -1):
        text = f"{core} {''.join(pair[:n])}".strip()
        if len(text) <= limit:
            return text
    return text


def bank_emojis(mood: str) -> list[str]:
    from . import stylebank

    return stylebank.EMOJIS[mood]


def _quote(quotes, g: dict, forbidden, taken: list[str], key: str) -> dict | None:
    """What was really said, clearly heard, as the fourth option."""
    from ..analyze import has_profanity

    cores = [q for q in guidewrite.quote_cores(quotes, "tr") if telling(q)]
    cores.sort(key=lambda q: -options._said_rank(q.strip('"'), "tr"))
    for q in cores:
        text = _with_emojis(style.upper(q, "tr"), None, g, "short", key, SHORT_LEN[1])
        if QUOTE_MIN <= len(text) <= SHORT_LEN[1] and not has_profanity(q) and not (forbidden and forbidden(q)) \
                and not guidewrite.copies(q, g) and all(_apart(text, t) for t in taken) \
                and not guidewrite.format_problems(text, g, "short"):
            return {"text": text, "style": "quote", "core": q}
    return None


def titles(g: dict, f: Facts, *, fmt: str, gid: str | None, used=(), seen=(), quotes=(), forbidden=None,
           moment: str | None = None, picks=(), key: str = "") -> list[dict]:
    """[{text, style, core, line, situation}]: the guide's number of titles, all different, never none.
    used: the titles of the project's other clips; seen: every title this clip ever showed."""
    if fmt == "long":
        return long_titles(g, f, gid=gid, shorts=used, seen=seen, quotes=quotes, forbidden=forbidden, picks=picks, key=key)
    d = memory()
    n = g["rules"]["short_titles"]
    gone = {ln.id for ln in map(line_of, [*used, *seen]) if ln}
    uses: dict[str, int] = {}
    for t in used:
        if ln := line_of(t):
            uses[ln.situation] = uses.get(ln.situation, 0) + 1
    uses = {s: (c + 1) // 2 for s, c in uses.items()}  # (a clip shows about two titles of its situation)
    pool = _candidates("title", f, fmt, d, uses=uses, moment=moment, picks=picks, key=key)
    lo, hi = SHORT_LEN
    out: list[dict | None] = [None] * n
    taken: list[str] = []
    named = 0
    raged = any(rages(t) for t in used)
    slots = range(n)

    def make(ln: Line, slot: int, loose: bool = False) -> str | None:
        core = filled(ln, f)
        text = _with_emojis(core, ln, g, fmt, key, 100 if loose else hi)
        errs = form_problems(text, g, fmt, slot, gid)
        if loose:
            errs = [e for e in errs if not e.startswith(("length", "hook ends"))]
        if raged and rages(core) and not loose:
            return None
        if not (lo <= len(text) <= hi or loose and len(text) <= 100) or errs or copied(ln, core, g) \
                or (forbidden and forbidden(core)) or not all(_apart(text, t) for t in taken):
            return None
        return text

    for slot in slots:
        last = slot >= len(SHAPES)
        if last and quotes and (q := _quote(quotes, g, forbidden, [*taken, *used, *seen], key)):
            out[slot] = q
            taken.append(q["text"])
            continue
        here = [o["situation"] for o in out if o]
        had = set() if last else {o["style"] for o in out if o}
        name_next = named * 2 < sum(o is not None for o in out) + (_jitter(key, "name") % 2)
        # the champion's name: in the first title of about three clips out of four, and in one of the four always
        lead = slot == 0 and _jitter(key, "lead") % 4 > 0
        must = not named and "champ" in f and slot == len(SHAPES) - 1

        def order(ln: Line, i: int, top: int) -> tuple:
            # a line for any clip never beats one about this clip; then a mood the others don't have yet, then the
            # score's order; about half of the titles carry the champion's name, one situation doesn't fill all four
            name = "c" in ln.slots
            return (ln.situation == GENERAL, must and not name, ln.shape in had, lead and not (name and _rank(ln) >= 0.8 * top),
                    i + 6 * here.count(ln.situation) + 4 * (name != name_next))

        for part in _passes(pool, d["recent"]["title"], gone):
            top = max((_rank(ln) for ln in part), default=0)
            ranked = [part[i] for i in sorted(range(len(part)), key=lambda i: order(part[i], i, top))]
            got = next(((ln, t) for ln in ranked if (t := make(ln, slot))), None)
            if got:
                ln, text = got
                out[slot] = {"text": text, "style": ln.shape, "core": filled(ln, f), "line": ln.id, "situation": ln.situation}
                taken.append(text)
                named += "c" in ln.slots
                raged = raged or rages(text)
                break
    if None in out:  # a guide with unusual lengths: the closest line rather than no title at all
        spare = pool
        for slot in [i for i, o in enumerate(out) if o is None]:
            fits = [(abs(max(lo - len(t), len(t) - hi, 0)), i, ln, t) for i, ln in enumerate(spare[:120])
                    if ln.id not in gone and (t := make(ln, slot, loose=True))]
            if fits:
                _x, _i, ln, text = min(fits, key=lambda x: x[:2])
                out[slot] = {"text": text, "style": ln.shape, "core": filled(ln, f), "line": ln.id, "situation": ln.situation}
                taken.append(text)
    done = [o for o in out if o]
    _remember("title", [o.get("line") for o in done])
    return done


# ---------------------------------------------------------------- the long video: one title for the whole match


def hook_part(text: str) -> str:
    """The first part of a title: up to its first mark (a quote: up to its end) or the turn ("... AMA ...")."""
    t = style.strip_emojis(text).strip()
    if t.startswith('"') and (q := t.find('"', 1)) > 0:
        return t[:q + 1]
    m = re.search(r"[.,:;!?…]| AMA ", t)
    return t[:m.start() + 1].rstrip() if m else t


def build_of(text: str, f: Facts | None = None) -> tuple:
    """How a title is built (so four titles are not one title four times): what it opens with, its turn, its length."""
    t = guidewrite._core(text)
    name = _up(f.values.get("c") or "") if f else ""
    opens = "quote" if t.startswith('"') else "name" if name and t.startswith(name) else "event"
    parts = len([x for x in re.split(r"[.,:;!?…]+", t) if x.strip()])
    return opens, "?" if "?" in t else ":" if ":" in t else "!", min(3, parts)


def echoes(text: str, others) -> bool:
    """Does it say a title of `others` again (the match's own Shorts)? The same line, a whole part of it, or 4 words in a row."""
    mine = guidewrite._shingles(text, 4)
    return any(t and (mine & guidewrite._shingles(t, 4) or guidewrite.same_clause(text, t)) for t in others)


TEAM = re.compile(r"\b(?:takim|ekip|ekib|bizimkiler|ormanci|destek)\w*")


def blames_team(ln: Line | None, core: str) -> bool:
    """Does this title put it on your own team? The long video's lines carry it as a tag; a line really said and a Shorts'
    line or one of your own (taken only when nothing else fits) count as soon as they name the team."""
    if ln and ln.kind == "title" and ln.fmt != "short":
        return ln.blames
    return bool(TEAM.search(guidewrite.fold(core).replace("karsi takim", "").replace("rakip takim", "")))


def _last_blamed(d: dict, key: str) -> bool:
    """Did the first title of the long video before this one blame the team?"""
    last = next((x for x in reversed(d["recent"]["long_first"]) if x.partition("|")[2] != key), "")
    return last.startswith("team|")


def _remember_first(key: str, blamed: bool) -> None:
    with _lock:
        d = memory()
        rows = [x for x in d["recent"]["long_first"] if x.partition("|")[2] != key]
        d["recent"]["long_first"] = [*rows, f"{'team' if blamed else 'ok'}|{key}"][-KEEP["long_first"]:]
        _keep(d)


def _long_recent(d: dict, kind: str) -> list[str]:
    return [*d["recent"]["title"], *d["recent"]["long"]] if kind == "title" else d["recent"]["quote"]


def _long_quote(g: dict, f: Facts, d: dict, make, *, quotes, forbidden, shorts, seen, slot: int, key: str) -> dict | None:
    """What was really said (clearly heard, no swear word), and how the match around it went."""
    from ..analyze import has_profanity
    from . import is_rude

    said = [q.strip('"') for q in guidewrite.quote_cores(quotes, "tr") if telling(q)]
    said.sort(key=lambda q: -options._said_rank(q, "tr"))
    told = " | ".join(_words(t) for t in [*shorts, *seen])
    for q in dict.fromkeys(said):
        if has_profanity(q) or is_rude(q, "tr") or style.is_swear(q, "tr") or (forbidden and forbidden(q)) or guidewrite.copies(q, g) or _words(q) in told:
            continue
        fq = Facts()
        fq.tokens, fq.values = f.tokens | {"said"}, {**f.values, "q": q.upper() if q.isascii() and "i" not in q.lower() else style.upper(q, "tr")}
        pool = [ln for ln in _candidates("quote", fq, "long", d, key=key) if ln.id not in d["recent"]["quote"]]
        for ln in pool:
            if text := make(ln, slot, fq):
                return {"text": text, "style": "quote", "core": filled(ln, fq), "line": ln.id, "situation": ln.situation}
    return None


def long_titles(g: dict, f: Facts, *, gid: str | None, shorts=(), seen=(), quotes=(), forbidden=None, picks=(),
                key: str = "") -> list[dict]:
    """The guide's number of titles for the whole match: the biggest event and how it ended first. shorts: the titles of the
    match's own clips (never said again); seen: every title this long video ever showed."""
    d = memory()
    n = g["rules"]["long_titles"]
    lo, hi = g["rules"]["long_len"]
    gone = {ln.id for ln in map(line_of, seen) if ln}
    pool = _candidates("title", f, "long", d, picks=picks, key=key)
    taste = _taste(d)
    labels = [x for x in guidewrite.label_slots(g) if x < n]
    free = [x for x in range(n) if x not in labels]
    quote_slot = free[-1] if free and quotes else None
    out: list[dict | None] = [None] * n
    taken: list[str] = []
    raged = any(rages(t) for t in shorts)
    blamed, last_blamed = False, _last_blamed(d, key)  # your own team: in one of the titles, never first twice in a row

    def make(ln: Line, slot: int, facts: Facts = f, loose: bool = False) -> str | None:
        core = filled(ln, facts)
        if (blamed or slot == 0 and last_blamed) and blames_team(ln, core):
            return None
        lab = guidewrite.label_for(g, gid, slot) if slot in labels else ""
        text = guidewrite.with_label(_with_emojis(core, ln, g, "long", key, (100 if loose else hi) - (len(lab) + 1 if lab else 0)), lab)
        errs = form_problems(text, g, "long", slot, gid)
        if loose:
            errs = [e for e in errs if not e.startswith("length")]
        elif len(hook_part(core)) > HOOK_MAX or raged and rages(core):
            return None
        if not (lo <= len(text) <= hi or loose and len(text) <= 100) or errs or copied(ln, core, g) \
                or (forbidden and forbidden(core)) or echoes(core, shorts) or not all(_apart(text, t) for t in taken):
            return None
        return text

    def put(slot: int, got: dict) -> None:
        nonlocal raged, blamed
        out[slot] = got
        taken.append(got["text"])
        blamed = blamed or blames_team(bank.by_id(got["line"]), got["core"])
        raged = raged or rages(got["text"])

    for slot in [*labels, *([quote_slot] if quote_slot is not None else []), *[x for x in free if x != quote_slot]]:
        if slot == quote_slot and (q := _long_quote(g, f, d, make, quotes=quotes, forbidden=forbidden, shorts=shorts, seen=seen,
                                                    slot=slot, key=key)):
            put(slot, q)
            continue
        done = [o for o in out if o]
        here = [o["situation"] for o in done]
        shapes = {o["style"] for o in done}
        builds = {build_of(o["text"], f) for o in done}
        named = sum("c" in (bank.by_id(o["line"]) or pool[0]).slots for o in done) if done else 0
        must = "champ" in f and not named and len(done) == n - 1

        def points(ln: Line) -> float:
            """Its situation first; then a situation, a mood and a name the others don't have yet."""
            return _score(ln, taste=taste, uses={}, moment=None, picks=picks, key=key) - 45 * here.count(ln.situation) \
                - 20 * (ln.shape in shapes) + (12 if "c" in ln.slots and (slot == 0 or named * 2 < len(done)) else 0) \
                + 500 * (must and "c" in ln.slots) - 1000 * (ln.situation == GENERAL)

        def pick() -> dict | None:
            for part in _passes(pool, _long_recent(d, "title"), gone):
                ranked = sorted(part, key=lambda ln: -points(ln))
                # a line that fits every match only when nothing of this one is left, however it is built
                for general, other_build in ((False, True), (False, False), (True, True), (True, False)):
                    for ln in ranked:
                        if (ln.situation == GENERAL) != general or other_build and build_of(filled(ln, f), f) in builds:
                            continue
                        if text := make(ln, slot):
                            return {"text": text, "style": ln.shape, "core": filled(ln, f), "line": ln.id, "situation": ln.situation}
            return None

        if got := pick():
            put(slot, got)
    spare = pool + _candidates("title", f, "short", d, key=key) if None in out else []
    for slot in [i for i, o in enumerate(out) if o is None]:  # a guide with unusual lengths: the closest line, never no title
        fits = [(max(lo - len(t), len(t) - hi, 0), i, ln, t) for i, ln in enumerate(spare[:160])
                if ln.id not in gone and (t := make(ln, slot, loose=True))]
        if fits:
            _x, _i, ln, text = min(fits, key=lambda x: x[:2])
            put(slot, {"text": text, "style": ln.shape, "core": filled(ln, f), "line": ln.id, "situation": ln.situation})
    done = [o for o in out if o]
    _remember("long", [o["line"] for o in done if o["style"] != "quote"])
    _remember("quote", [o["line"] for o in done if o["style"] == "quote"])
    if out and out[0]:
        _remember_first(key, blames_team(bank.by_id(out[0]["line"]), out[0]["core"]))
    return done


def steady(g: dict, f: Facts, *, gid: str | None, key: str, used=()) -> str:
    """One short title for a clip nothing has written a text for yet (titles/plain.py): the same answer at every look,
    and nothing is remembered as shown. "" when no line fits, or when only "fits any clip" lines are left that the
    video's other clips already have."""
    from ..analyze import _forbidden

    forbidden = _forbidden(gid)
    gone = {ln.id for ln in map(line_of, used) if ln}
    lo, hi = SHORT_LEN
    pool = _candidates("title", f, "short", {"liked": {}, "skipped": {}, "own": []}, key=key)
    for ln in [ln for ln in pool if ln.id not in gone] + [ln for ln in pool if ln.id in gone and ln.situation != GENERAL]:
        core = filled(ln, f)
        text = _with_emojis(core, ln, g, "short", key, hi)
        if lo <= len(text) <= hi and not form_problems(text, g, "short", 1, gid) and not copied(ln, core, g) \
                and not forbidden(core):
            return text
    return ""


def one(kind: str, f: Facts, *, fmt: str = "short", ok=None, near: str | None = None, key: str = "", avoid=(),
        caps: bool = False, general: bool = True) -> tuple[Line, str] | None:
    """One hook / question / description line: (line, filled text). near: the situation of the clip's first title."""
    d = memory()
    gone = {ln.id for ln in map(line_of, avoid) if ln}
    pool = _candidates(kind, f, fmt, d, key=key)
    if near:
        pool.sort(key=lambda ln: (ln.situation == GENERAL, ln.situation != near))
    if not general:
        pool = [ln for ln in pool if ln.situation != GENERAL]
    for part in _passes(pool, d["recent"][kind], gone):
        for ln in part:
            text = filled(ln, f, caps)
            if ok is None or ok(text):
                _remember(kind, [ln.id])
                return ln, text
    return None


def hook_form(g: dict) -> dict:
    """The guide with one word less allowed on the picture: the bank's lines are whole thoughts ("GÜLMEKTEN ÖLÜYORUZ")."""
    lo, hi = g["rules"]["hook_words"]
    return {**g, "rules": {**g["rules"], "hook_words": [max(min(lo, 2), lo - 1), hi]}}


def hook(g: dict, f: Facts, *, near: str | None, first: str, key: str, forbidden=None) -> str:
    """3-5 words and one emoji for the picture; never the same words as the first title."""
    g = hook_form(g)

    def ok(text: str) -> bool:
        return not guidewrite.hook_problems(f"{text} 🔥", g) and not guidewrite.copies(text, g, n=3) \
            and not (forbidden and forbidden(text)) and not guidewrite.same_start(text, first, n=2) \
            and not guidewrite.same_clause(text, first)

    got = one("hook", f, near=near, key=key, ok=ok, caps=True)
    if not got:
        return ""
    ln, text = got
    return f"{text} {style.emojis(ln.emojis[_jitter(key, text) % len(ln.emojis)])[0]}"


def question(g: dict, f: Facts, *, near: str | None = None, key: str = "", avoid=(), forbidden=None) -> str:
    """The question at the end, about this clip's situation. "" = nothing certain is known: no question at all."""
    got = one("question", f, near=near, key=key, avoid=avoid, general=False,
              ok=lambda t: not guidewrite.copies(t, g, "description", n=4) and not (forbidden and forbidden(t)))
    return got[1] if got else ""


def _intro(g: dict, f: Facts, near: Line | None, title: str, key: str) -> str:
    """The first sentence under the long video: as loud as its title and about the same thing, never the title again."""
    d = memory()
    about = set(near.needs) - set(bank.SLOT_FACTS.values()) if near else set()

    def points(ln: Line) -> float:
        needs = set(ln.needs) - set(bank.SLOT_FACTS.values())
        return 1000 * bool(needs) + 120 * len(needs & about) - 40 * len(about - needs) * bool(about) + _rank(ln) + _jitter(key, ln.id) % 8

    pool = sorted((ln for ln in bank.of("intro", "long") if proven(ln, f)), key=lambda ln: -points(ln))
    for fresh in (True, False):
        for ln in pool:
            text = filled(ln, f, False)
            if fresh and (ln.id in d["recent"]["intro"] or title and echoes(text, [title])) or guidewrite.copies(text, g, "description"):
                continue
            _remember("intro", [ln.id])
            return text
    return ""


def story(g: dict, f: Facts, *, key: str = "", title: str = "") -> dict:
    """The long video's text: {intro, story: [3-4 sentences], comment_topic}, in the order of a match story."""
    from . import stylebank_more

    parts: dict[str, list[Line]] = {}
    for ln in bank.of("story", "long"):
        if proven(ln, f):
            parts.setdefault(ln.situation, []).append(ln)

    def fits(sk: tuple) -> int:
        return sum(p in parts for p in sk)

    order = sorted(stylebank_more.SKELETONS, key=lambda sk: (-fits(sk), _jitter(key, "-".join(sk))))
    chosen = [parts[p][0] for p in order[0] if p in parts]
    for p in ("team", "trouble", "fight", "voice"):  # few parts known: a second sentence of one of them
        for ln in parts.get(p, [])[1:]:
            if len(chosen) >= 4:
                break
            if not any(_same_fact(ln, c) for c in chosen):
                chosen.insert(max(1, len(chosen) - 1), ln)
    _remember("story", [ln.id for ln in chosen])
    clean = [t for ln in chosen if not guidewrite.copies(t := filled(ln, f, False), g, "description")]
    intro = _intro(g, f, line_of(title) if title else None, title, key)
    topic = one("topic", f, fmt="long", key=key, ok=lambda t: not guidewrite.copies(t, g, "description"))
    return {"intro": intro, "story": clean, "comment_topic": topic[1] if topic else ""}


def _same_fact(a: Line, b: Line) -> bool:
    """Two sentences about the same thing ("{m}. dakikada ... pentayı" and "Bir kavgada ... pentayı")."""
    names = set(bank.SLOT_FACTS.values())
    return bool((a.needs - names) & (b.needs - names))


# ===================================================================== the local model: only which one fits best

PICK_SCHEMA = {"type": "object", "properties": {"best": {"type": "array", "items": {"type": "integer"}, "minItems": 1, "maxItems": 3}},
               "required": ["best"]}


def ask_model(model, f: Facts, *, what: str, said: str, moment: str | None, used=(), seen=(), key: str = "",
              fmt: str = "short") -> list[str]:
    """The ids of the lines the model likes best for this clip ([] = no model, no answer: the code picks alone)."""
    from .. import llm

    if model is None or not llm.available():
        return []
    d = memory()
    gone = {ln.id for ln in map(line_of, [*used, *seen]) if ln} | set(d["recent"]["title"])
    if fmt == "long":
        gone |= set(d["recent"]["long"])
    pool = [ln for ln in _candidates("title", f, fmt, d, moment=moment, key=key)
            if ln.id not in gone and ln.situation != GENERAL][:12]
    if len(pool) < 3:
        return []
    ask = (f"A gaming clip: {what[:300]}\nWhat is said in it: {said[:500] or '-'}\n\nFinished Turkish titles, all of them "
           "true for this clip:\n" + "\n".join(f"{i}. {filled(ln, f)}" for i, ln in enumerate(pool, 1))
           + "\n\nWhich 3 fit this clip best? Pick what a player would shout at that moment: hard, angry or chaotic. Never pick a "
             "soft, calm or jokey line. Answer with their numbers, the best first.")
    if fmt == "long":
        ask = ask.replace("A gaming clip: ", "A whole match as one long video: ", 1).replace("true for this clip:", "true for this match:", 1) \
            .replace("Which 3 fit this clip best? Pick what a player would shout at that moment: hard, angry or chaotic.",
                     "Which 3 fit the whole match best? Pick the ones that tell its biggest moment and how it ended, the way a player "
                     "would shout it: hard, angry or chaotic.", 1)
    try:
        got = model.json("You choose titles for a gamer's clips. Answer only with JSON that matches the schema.", ask,
                         PICK_SCHEMA, temperature=0.1, num_predict=60)
        return [pool[int(i) - 1].id for i in dict.fromkeys(got.get("best") or []) if 1 <= int(i) <= len(pool)][:3]
    except Exception:  # noqa: BLE001 - the pick is a bonus
        return []
