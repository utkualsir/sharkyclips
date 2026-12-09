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


def build(titles: list[dict], *, facts: dict | None = None, moment: str | None = None, lang: str = "en",
          what: str = "", champion: str | None = None, used=(), avoid=(), extra=()) -> list[dict]:
    """[{text, style, score?}] x 3 (always 3, all different). titles: the title system's list, best
    first (AI titles with the editor's score, then safe ones). avoid: the clip's old options (Write
    again), used: the project's other titles (safe titles pick unused heads first). extra: more
    fallback titles (template titles)."""
    from . import quality

    avoid = [a for a in avoid or () if a]
    out: list[dict] = []

    def ok(text: str, fresh: bool) -> bool:
        if not text or not text.strip():
            return False
        if any(not different(text, o["text"]) for o in out):
            return False
        return not (fresh and any(not different(text, a) for a in avoid))

    safe: list[dict] = []
    try:
        k = len(list(used or ()))
        for core in quality.safe_titles(facts or {}, moment, lang, n=14, what=what, champion=champion,
                                        used=list(used or ()) + avoid):
            safe.append({"text": f"{core} {quality.emojis_for(facts or {}, moment, k)}".strip(), "style": "safe"})
    except Exception:  # noqa: BLE001 - safe titles are the fallback; the AI ones still count
        safe = []
    pools = [
        [dict(t) for t in titles if t.get("text")],
        safe,
        [{"text": str(x), "style": "template"} for x in extra or () if x],
    ]
    for fresh in (True, False):  # new ideas first; old ones only when nothing else is left
        for pool in pools:
            for t in pool:
                if len(out) >= N_OPTIONS:
                    return out
                if ok(t["text"], fresh):
                    item = {"text": t["text"], "style": t.get("style") or "fact"}
                    if t.get("score") is not None:
                        item["score"] = round(float(t["score"]), 3)
                    out.append(item)
    from . import locales

    # last resort: still three choices, in the clip's language (1.2.99: English only for English clips)
    for g in GENERIC.get(lang) or locales.generic(lang) or GENERIC["en"]:
        if len(out) >= N_OPTIONS:
            break
        if ok(g, False):
            out.append({"text": g, "style": "safe"})
    return out[:N_OPTIONS]


GENERIC = {
    "en": ["YOU HAVE TO SEE THIS!", "WATCH UNTIL THE END!", "WHAT JUST HAPPENED?!", "THIS MOMENT!"],
    "tr": ["BUNU İZLEMENİZ LAZIM!", "SONUNU İZLEYİN!", "BU NASIL OLDU?!", "BU ANI KAÇIRMAYIN!"],
}


def with_options(tw: dict, **kw) -> dict:
    """The title system's result with the 3 options first (tw["titles"][0] = option 1 = the one
    uploaded) and tw["options"] = the options with their scores."""
    titles = list(tw.get("titles") or [])
    opts = build(titles, **kw)
    texts = {o["text"] for o in opts}
    rest = [t for t in titles if t.get("text") not in texts]
    return {**tw, "titles": [{"text": o["text"], "style": o["style"], **({"score": o["score"]} if "score" in o else {})}
                             for o in opts] + rest, "options": opts}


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
