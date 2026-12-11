"""Three title options per clip (1.2.89), picked with one tap on the card / in the share preview.

The 1.2.84 title system writes 5 candidates a round and its editor scores them; the best ones that
pass (best score first) are the options. When fewer than 3 pass, the rest are safe titles (events,
moment, champion: always correct, never a quote), each clearly different from the others. Option 1
(the best score) is the clip's title until you tap another one; the tapped one becomes the clip's chosen
title (the Easy card title, web/easy.py) and is what every share uses. A title you type stays yours.

"Write again" asks for 3 new options: titles too close to the old ones go last (avoid=...).
"""

from __future__ import annotations

import re

N_OPTIONS = 3


def _words(text: str) -> set[str]:
    return {w.casefold() for w in re.findall(r"[^\W_]+", text or "") if len(w) > 1}


def _core(text: str) -> str:
    from .quality import _core_key

    return _core_key(text)


def different(a: str, b: str) -> bool:
    """Two options must read differently: not the same words, not mostly the same words."""
    if _core(a) == _core(b):
        return False
    wa, wb = _words(a), _words(b)
    if not wa or not wb:
        return True
    return len(wa & wb) / len(wa | wb) < 0.75


def keep_words(facts: dict | None, champion: str | None) -> set[str]:
    """Names / game terms that stay as written when a title is tidied (the 1-2 key words in capitals)."""
    from . import natural, quality

    out = set(natural.KEY_TERMS)
    for name in (champion, quality.main_name(facts or {})):
        for w in str(name or "").split():
            out.add(w.lower())
    return out


def build(titles: list[dict], *, facts: dict | None = None, moment: str | None = None, lang: str = "en",
          what: str = "", champion: str | None = None, used=(), avoid=(), extra=(), seen=()) -> list[dict]:
    """[{text, style, score?}] x 3 (always 3, all different). titles: the title system's list, best
    first (AI titles with the editor's score, then safe ones). avoid: the clip's old options (Write
    again), seen: every option this clip ever showed (1.2.104: never shown again while new ones exist),
    used: the project's other titles (safe titles pick unused heads first). extra: more fallback titles.
    1.2.104: every option is tidied to the style (titles.profiles.rules: the channel first, then the content
    language's profile), clickbait is dropped (titles.natural), and the three get different shapes."""
    from . import natural, profiles, quality

    rules = profiles.rules(lang)
    keep = keep_words(facts, champion)
    avoid = [a for a in avoid or () if a]
    seen = [a for a in seen or () if a]
    out: list[dict] = []

    def fix(text: str) -> str:  # tidied, then its form drawn from the measured spread (#Shorts comes at sharing)
        return natural.vary(natural.tidy(text, lang, rules, keep), lang, rules, keep) if text else text

    def ok(text: str, fresh: bool, shape: bool, again: bool = False) -> bool:
        if not text or not text.strip() or natural.hype(text, lang) or natural.asks_viewer(text, lang):
            return False
        if not again and any(not different(text, a) for a in seen):
            return False  # shown on this clip before: never again while anything new is left
        if any(not different(text, o["text"]) for o in out):
            return False
        if shape and natural.structure(text) in {natural.structure(o["text"]) for o in out}:
            return False
        return not (fresh and any(not different(text, a) for a in avoid))

    safe: list[dict] = []
    try:
        k = len(list(used or ()))
        for core in quality.safe_titles(facts or {}, moment, lang, n=14, what=what, champion=champion,
                                        used=list(used or ()) + avoid + seen):
            emo = quality.emojis_for(facts or {}, moment, k) if rules.get("emoji_share", 0) >= 0.5 else ""
            safe.append({"text": f"{core} {emo}".strip(), "style": "safe"})
    except Exception:  # noqa: BLE001 - safe titles are the fallback; the AI ones still count
        safe = []
    ai = [dict(t, text=fix(t["text"])) for t in titles if t.get("text")]
    # the editor's order, but a title that still reads AI-made goes after the natural ones
    ai = [t for _p, _i, t in sorted((natural.penalty(t["text"], lang, rules) >= 1.5, i, t) for i, t in enumerate(ai))]
    pools = [
        ai,
        [dict(t, text=fix(natural.one_sentence(t["text"]))) for t in safe],
        [{"text": fix(str(x)), "style": "template"} for x in extra or () if x],
    ]
    for shape in (True, False):  # three different shapes first
        for fresh in (True, False):  # new ideas first; old ones only when nothing else is left
            for pool in pools:
                for t in pool:
                    if len(out) >= N_OPTIONS:
                        return out
                    if ok(t["text"], fresh, shape):
                        item = {"text": t["text"], "style": t.get("style") or "fact"}
                        if t.get("score") is not None:
                            item["score"] = round(float(t["score"]), 3)
                        out.append(item)
            if len(out) >= N_OPTIONS:
                return out
    from . import locales

    # last resort: still three choices, in the clip's language (1.2.99: English only for English clips)
    generic = [fix(g) for g in locales.generic(lang) or locales.generic("en")]
    for again in (False, True):  # shown titles come back only when nothing else is left at all
        for t in [*generic, *(x["text"] for pool in pools for x in pool)]:
            if len(out) >= N_OPTIONS:
                return out
            if ok(t, False, False, again):
                out.append({"text": t, "style": "safe"})
    return out[:N_OPTIONS]


GENERIC: dict[str, list[str]] = {}  # 1.2.104: the calm last-resort lines live in locales.CALM_OTHER (12 languages)


def with_options(tw: dict, **kw) -> dict:
    """The title system's result with the 3 options first (tw["titles"][0] = option 1 = the one
    uploaded) and tw["options"] = the options with their scores."""
    titles = list(tw.get("titles") or [])
    opts = build(titles, **kw)
    texts = {key(o["text"]) for o in opts}  # 1.2.104: an option is a re-formed title (caps / emojis drawn): same core
    rest = [t for t in titles if key(t.get("text") or "") not in texts]
    return {**tw, "titles": [{"text": o["text"], "style": o["style"], **({"score": o["score"]} if "score" in o else {})}
                             for o in opts] + rest, "options": opts}


SEEN_MAX = 60


def seen_of(pub: dict) -> list[str]:
    """Every option this clip has shown (1.2.104 "Change titles": none of them comes back while new ones exist)."""
    return [str(x) for x in pub.get("title_options_seen") or [] if x]


def remember(pub: dict) -> None:
    """Add the clip's current options to its shown list (before new ones replace them)."""
    seen = seen_of(pub) + [str(o.get("text") or "") for o in pub.get("title_options") or [] if o.get("text")]
    pub["title_options_seen"] = list(dict.fromkeys(seen))[-SEEN_MAX:]


def key(text: str) -> str:
    """Letters only, folded, without hashtags / emojis: "BARONU ÇALDIK! 🔥 #Shorts" = "Baronu çaldık"."""
    return _core(re.sub(r"(?<![\w#])#[^\s#]+", " ", text or ""))


def view(pub: dict, current: str | None, norm=lambda x: " ".join(str(x or "").split())) -> dict:
    """{options: [{text, score?, safe}], pick: index of the option that is the clip's title now, or None
    (your own title)}. current: the title the clip will be shared with."""
    opts = [{"text": o["text"], **({"score": o["score"]} if o.get("score") is not None else {}),
             "safe": o.get("style") in ("safe", "template")} for o in pub.get("title_options") or [] if o.get("text")]
    cur = norm(current)
    pick = next((i for i, o in enumerate(opts) if cur and norm(o["text"]) == cur), None)
    return {"options": opts, "pick": pick}
