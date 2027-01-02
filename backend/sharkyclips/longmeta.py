"""Long-video metadata in the creator's style (My style, Brand kit): the full stream / match as
a 16:9 YouTube video, or a best-of montage.

From the analyzed clips (what happens, facts, moment type) the local LLM writes 6 titles and
the long description ("... ile karşınızdayım!" opener, one story paragraph, "İyi seyirler!",
like / subscribe / comment CTA), checked against the style rules and written again when they
fail; hashtags and tags follow the creator's long-video pattern. Without a style of their own
they come from the certain facts of the match: titles/longplain.py (hand-written, 12 languages),
and titles/longtext.py (1.2.109) when nothing is certain. Both a guide and the plain voice may
quote what was clearly said and never repeat a title of the match's own Shorts.

Saved in highlights.json -> "long_metadata" (cached per clip list, style and model).
"""

from __future__ import annotations

import hashlib
import json
import re
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from typing import Callable

from . import languages
from .errors import SharkyClipsError
from .project import Project, read_json, write_json_atomic
from .textutil import sentences
from .titles import style as style_mod

MAX_ITEMS = 12
VERSION = 2  # 2: 1.2.109 natural texts without a style of your own
FULL_VERSION = 1  # the whole match only: 1: after 1.2.138, its own lines (titles/longplain.py, stylebank_long.py) and quotes
SEEN = 40  # titles this long video already showed ("Refresh the titles" never brings one back)


def _merge_facts(facts: list[dict]) -> dict:
    events, terms, seen_e, seen_t = [], [], set(), set()
    for f in facts:
        for e in f.get("events") or []:
            if e["key"] not in seen_e:
                seen_e.add(e["key"])
                events.append(e)
        for t in f.get("terms") or []:
            if t["term"].casefold() not in seen_t:
                seen_t.add(t["term"].casefold())
                terms.append(t)
    return {"events": events, "terms": terms}


def _moment(items: list[dict]) -> str:
    counts: dict[str, int] = {}
    for c in items:
        m = (c.get("llm") or {}).get("moment_type") or "other"
        counts[m] = counts.get(m, 0) + 1
    return max(counts, key=counts.get) if counts else "other"


def context(meta: dict, game: dict, items: list[dict], facts: dict, kind: str) -> str:
    from .titles import banks

    lines = []
    for i, c in enumerate(items, start=1):
        llm = c.get("llm") or {}
        lines.append(f"{i}. ({llm.get('moment_type') or 'moment'}) {llm.get('what_happens') or (c.get('text') or '')[:200]}")
    what = "the whole match / stream as one long video" if kind == "full" else "a best-of compilation of these moments"
    return f"""Video: {what}
Stream / video title: {meta.get('title', '')}
Game: {game['name'] if game.get('known') else 'unknown (never name or guess a game)'}
Match facts (from the game screen and the words, reliable): {banks.facts_text(facts) or 'none'}

The best moments, in order:
{chr(10).join(lines)}"""


def write(project: Project, items: list[dict] | None = None, *, kind: str = "full", lang: str | None = None,
          force: bool = False, on_stage: Callable[[str], None] | None = None, model_name: str | None = None,
          ai: bool = True) -> dict:
    """{titles, description, hashtags, tags, checks}; items: candidates (default: the top analyzed clips).
    ai=False: no local AI here, the code picks from the hand-written lines alone."""
    from . import llm
    from .analyze import SYSTEM, _forbidden, game_names, lang_name, too_similar
    from .titles import banks, feedback, glossary as glossary_mod

    hl_path = project.dir / "highlights.json"
    if not hl_path.is_file():
        raise SharkyClipsError("No highlights yet for this project.")
    hl = read_json(hl_path)
    meta = project.load_meta()
    lang = languages.content_language(lang, project)
    if items is None:
        items = sorted([c for c in hl["candidates"] if (c.get("publish") or {}).get("available")],
                       key=lambda c: c["rank"])[:MAX_ITEMS]
        if not items and not ai:
            items = sorted(hl["candidates"], key=lambda c: c.get("rank") or 999)[:MAX_ITEMS]
        items = sorted(items, key=lambda c: c["start"])
    if not items:
        raise SharkyClipsError("Analyze the clips with the AI first.", user_fix=True)
    game = banks.project_game(project)
    from .titles import mytemplate

    mine = mytemplate.for_project(style_mod.active(lang), project, game, lang) or style_mod.sample()
    gid = game["id"]
    bank = banks.get(gid)
    transcript = project.load_transcript() if project.transcript_path.is_file() else {}
    facts = _merge_facts([banks.clip_facts(bank, c, transcript) for c in items])
    clip_text = "\n".join(x["text"] for c in items for x in sentences(transcript, c["start"], c["end"]))[:4000]
    strong = ai and llm.metadata_boost()
    name = "" if not ai else model_name or (llm.choose_model(ignore_fast=True) if strong else llm.choose_model())
    payload = [VERSION, kind, name, lang, gid, style_mod.digest(lang, gid, "long") if style_mod.active(lang) else "sample",
               [[c["id"], c["start"], c["end"], (c.get("llm") or {}).get("what_happens")] for c in items]]
    from .analyze import story_of

    if story_of(meta):  # 1.2.123: the creator's note (only when there is one: other keys stay the same)
        payload.append(story_of(meta))
    shorts = shorts_titles(hl) if kind == "full" else []
    if kind == "full":
        from .titles import bank as title_bank

        payload += [FULL_VERSION, title_bank.long_version(), hashlib.sha1("\n".join(shorts).encode()).hexdigest()[:12]]
    key = hashlib.sha1(json.dumps(payload, ensure_ascii=False).encode()).hexdigest()[:20]
    cache = project.cache_dir / "llm" / f"long_{key}.json"
    if cache.is_file() and not force:
        return read_json(cache)
    if on_stage:
        on_stage("long_writing")
    gl = glossary_mod.build(transcript, lang, meta.get("title", ""), game["name"], game=game["name"] or None,
                            game_terms=banks.glossary_terms(bank), extra_allowed=banks.caps_words(bank))
    facts, b = _basis(project, meta, game, facts, kind, lang)
    used: list[str] = []  # a full-match title names the same champions as its clips: that's fine
    ctx = context(meta, game, items, facts, kind)
    moment = _moment(items)
    what = "; ".join(((c.get("llm") or {}).get("what_happens") or "")[:160] for c in items[:6])
    known = bool(game.get("known"))
    said = _quotes(transcript, items, lang, gid, gl, facts) if kind == "full" else []
    if not style_mod.active(lang) or not ai and not mine.get("guide"):
        out = _natural(project, hl, items, name=name, lang=lang, game=game, bank=bank, gl=gl, facts=facts, moment=moment, kind=kind,
                       b=b, meta=meta, said=said, shorts=shorts, what=what, ai=ai)
        write_json_atomic(cache, out)
        if kind == "full":
            _keep(hl_path, out)
        return out
    if kind == "full":  # 1.2.109: what is certain about the match, and its names count as known words
        from .titles import longtext

        ctx += "\n\nCertain facts of this match:\n" + longtext.facts_lines(b["m"], b["minutes"])
        gl.allowed.update(w.casefold() for n in b["names"] for w in n.split())
    if mine.get("guide"):  # 1.2.123: the creator's own guide (1.2.124: from the bank, facts only)
        out = _guided(project, mine["guide"], meta=meta, name=name, lang=lang, game=game, bank=bank, facts=facts, b=b,
                      transcript=transcript, moment=moment, kind=kind, items=items, strong=strong, said=said, shorts=shorts,
                      what=what, ai=ai)
        write_json_atomic(cache, out)
        if kind == "full":
            _keep(hl_path, out)
        return out
    with llm.session(name) as model:
        tw = style_mod.write_titles(
            model, mine, system=SYSTEM, context=ctx, lang=lang, lang_label=lang_name(lang), fmt="long",
            gid=gid if known else None, game_name=game["name"] if known else "", what_happens=what,
            facts=banks.facts_text(facts), clip_text=clip_text, glossary=gl, used_titles=used,
            too_similar=too_similar, forbidden=_forbidden(gid), moment=moment,
            liked=feedback.examples(lang, "gaming")[0], strong=strong, game_names=game_names())
        if kind == "full":
            tw["titles"] = _with_plain(model, tw["titles"], b["plain"], mine, lang, moment, set(b["names"]))
        title = (tw["titles"] or [{"text": meta.get("title") or ""}])[0]["text"]
        d = style_mod.write_description(
            model, mine, system=SYSTEM, context=ctx, lang=lang, lang_label=lang_name(lang), fmt="long",
            gid=gid if known else None, game_name=game["name"] if known else "", what_happens=what,
            facts=banks.facts_text(facts), clip_text=clip_text, title=title, glossary=gl, forbidden=_forbidden(gid),
            strong=strong)
        if mine.get("template") and d["text"] and style_mod.person_problem(d["text"].split("\n\n")[0], lang):
            # "the player on Kayle reacts ...": your own video is never told about you; the template's plain text instead
            # (names only when the champion is certainly yours: the others were only talked about)
            sure = facts if b["mine"] else {**facts, "terms": []}
            d["text"] = mytemplate.fallback_description(mine["template"], "long", lang, game["name"] if known else "", sure)
    j = {"moment_type": moment}
    hashtags = style_mod.build_hashtags(mine, fmt="long", gid=gid if known else None,
                                        game_name=game["name"] if known else "", facts=facts, moment=moment,
                                        clip_text=clip_text, llm=d["mood_hashtags"], lang=lang,
                                        forbidden=_forbidden(gid))
    tags = style_mod.build_tags(mine, fmt="long", gid=gid if known else None, game_name=game["name"] if known else "",
                                facts=facts, moment=j["moment_type"], llm=d["search_tags"],
                                bank_tags=banks.build_tags(bank, facts, moment, lang), forbidden=_forbidden(gid))
    out = {"kind": kind, "titles": [t["text"] for t in tw["titles"]], "title_styles": [t["style"] for t in tw["titles"]],
           "description": style_mod.compose(d["text"], hashtags) if d["text"] else "", "body": d["text"],
           "hashtags": hashtags, "tags": tags, "language": lang, "model": name, "strong": strong,
           "game": {"id": gid, "name": game["name"]}, "clips": [c["id"] for c in items],
           "checks": {**tw["checks"], "description": d["problems"]},
           "profile": "my_style" if style_mod.active(lang) else "sample",
           "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    write_json_atomic(cache, out)
    if kind == "full":
        _keep(hl_path, out)
    return out


MATCH_EVENT = {"penta": "lol_pentakill", "quadra": "lol_quadrakill", "triple": "lol_triplekill", "double": "lol_doublekill"}


def guide_facts(facts: dict, m: dict | None) -> dict:
    """The clips' facts + what the match data says for sure (result, best multikill) as events."""
    events = list(facts.get("events") or [])
    keys = {e.get("key") for e in events}
    extra = []
    if m:
        res = {"win": "lol_victory", "lose": "lol_defeat"}.get(str(m.get("result") or ""))
        if res and res not in keys:
            extra.append({"key": res, "word": "", "label": "Victory" if res == "lol_victory" else "Defeat", "hashtags": [],
                          "tags": []})
        multi = str(m.get("multi") or "").lower()
        key = next((v for k, v in MATCH_EVENT.items() if k in multi), None)
        if key and key not in keys:
            extra.append({"key": key, "word": multi, "label": m.get("multi"), "hashtags": [], "tags": []})
    return {**facts, "events": extra + events}


def _guided(project: Project, g: dict, *, meta: dict, name: str, lang: str, game: dict, bank: dict, facts: dict,
            b: dict, transcript: dict, moment: str, kind: str, items: list[dict], strong: bool, said: list[str],
            shorts: list[str], what: str, ai: bool) -> dict:
    """The creator's own guide: every text from the hand-written bank (1.2.124); the AI may only say which line fits best."""
    from . import llm, longfacts
    from .analyze import _forbidden, story_of
    from .titles import banks, bankfacts, guidewrite, mytemplate

    known = bool(game.get("known"))
    gid = game["id"] if known else None
    gf = guide_facts(facts, b.get("m"))
    cf = bankfacts.of_match(
        items, gid=gid, project_dir=project.dir, note=story_of(meta), title=meta.get("title") or "", whole=kind == "full",
        texts=[" ".join(x["text"] for x in sentences(transcript, c["start"], c["end"])) for c in items])
    if longfacts.mode() == "raw":
        cf.add("raw")  # the whole recording as it is: no line says that something was cut out
    champion = cf.values.get("c")
    # the certain champion, not the name's guess (the guess leaves the facts too)
    others = [t for t in gf.get("terms") or [] if isinstance(t, dict) and t.get("kind") not in mytemplate.NAME_KINDS]
    gf = {**gf, "terms": ([{"term": champion, "kind": mytemplate.NAME_KINDS[0], "src": "game"}] if champion else []) + others}
    old = (saved(project) or {}) if kind == "full" else {}
    key = f"{project.id}:{kind}"
    seen = _seen(old)
    with _picker(llm, name, ai and kind == "full") as model:
        tw = guidewrite.write_titles(model, g, cf, fmt="long", gid=gid, facts=gf, story=story_of(meta), moment=moment, key=key,
                                     forbidden=_forbidden(game["id"]), used_titles=shorts, seen=seen, reliable=said, what=what,
                                     said=" / ".join(said))
    d = guidewrite.write_description(g, cf, fmt="long", facts=gf, story=story_of(meta), moment=moment, key=key,
                                     title=(tw["titles"] or [{"text": ""}])[0]["text"])
    hashtags = guidewrite.hashtags(g, fmt="long", gid=gid, game_name=game["name"] if known else "", facts=gf,
                                   champion=champion, moment=moment, forbidden=_forbidden(game["id"]))
    tags = guidewrite.tags(g, gid=gid, game_name=game["name"] if known else "", facts=gf, champion=champion,
                           bank_tags=banks.build_tags(bank, gf, moment, lang), fmt="long")
    return {"kind": kind, "titles": [t["text"] for t in tw["titles"]], "title_styles": [t["style"] for t in tw["titles"]],
            "description": style_mod.compose(d["text"], hashtags) if d["text"] else "", "body": d["text"],
            "hashtags": hashtags, "tags": tags, "language": lang, "model": name, "strong": strong,
            "game": {"id": game["id"], "name": game["name"]}, "clips": [c["id"] for c in items],
            "checks": {**tw["checks"], "description": d["problems"]}, "hook": tw.get("hook") or "",
            "seen": seen, "profile": "guide", "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


@contextmanager
def _picker(llm, name: str, wanted: bool):
    """The local model, loaded only when it is really asked; None without one. A model that can't start stops nothing."""
    if not wanted:
        yield None
        return
    with llm.lazy_session(name or None) as model:
        yield model


def _seen(old: dict) -> list[str]:
    return list(dict.fromkeys([*(old.get("seen") or []), *(old.get("titles") or [])]))[-SEEN:]


def shorts_titles(hl: dict) -> list[str]:
    """Every title the match's own clips have or offer: the long video never copies one."""
    out = []
    for c in hl.get("candidates") or []:
        pub = c.get("publish") or {}
        out += [str(t) for t in pub.get("titles") or [] if t] + [str(o["text"]) for o in pub.get("title_options") or [] if o.get("text")]
    return list(dict.fromkeys(out))


def _quotes(transcript: dict, items: list[dict], lang: str, gid: str | None, gl, facts: dict) -> list[str]:
    """What was clearly said in the match's best moments (no swear word, no doubt): only in the language of the texts."""
    from .analyze import quality_inputs

    if str(transcript.get("language") or "")[:2] != lang:
        return []
    out: list[str] = []
    for c in items:
        try:
            out += quality_inputs(transcript, c, lang, gid, gl, facts)["reliable"][:3]
        except Exception:  # noqa: BLE001 - no quote then
            continue
    return list(dict.fromkeys(out))[:16]


def _sayable(said: list[str], lang: str, bad) -> list[str]:
    """The quotes a title may carry without a style of your own: 3-7 words, a reaction first."""
    from .titles import bankfacts, options

    got = [q.strip().strip('"“”„«» ').rstrip(".,;:… ") for q in said]
    got = [q for q in got if len(q) <= 45 and '"' not in q and (lang in ("zh", "ja") or 3 <= len(q.split()) <= 7) and not bad(q)
           and (lang != "tr" or bankfacts.telling(q))]
    return sorted(dict.fromkeys(got), key=lambda q: -options._said_rank(q, lang))


def _keep(hl_path, out: dict) -> None:
    hl = read_json(hl_path)  # re-read: other jobs may have saved meanwhile
    hl["long_metadata"] = out
    write_json_atomic(hl_path, hl)


def _basis(project: Project, meta: dict, game: dict, facts: dict, kind: str, lang: str) -> tuple[dict, dict]:
    """What is certain: (facts with the biggest event first and YOUR champion only, {m, names, mine, event, plain, minutes})."""
    from .titles import bankfacts, longtext, mytemplate

    title = str(meta.get("title") or "")
    m = longtext.match_facts(project) if kind == "full" else None
    names = [t["term"] for t in facts.get("terms") or [] if t.get("kind") in mytemplate.NAME_KINDS]
    facts = {**facts, "events": longtext.ranked(facts.get("events") or [])}
    event = next((str(e.get("label") or "") for e in facts["events"]), "")
    mine = (m or {}).get("champion") or bankfacts.my_champion_in(title, game["id"] if game.get("known") else None)
    if mine:  # (yours, not one of the other nine)
        names = [mine, *[n for n in names if n != mine]]
        facts["terms"] = [{"term": mine, "kind": mytemplate.NAME_KINDS[0]}]
    gname = game["name"] if game.get("known") else ""
    return facts, {"m": m, "names": names, "mine": mine or "", "event": event,
                   "minutes": float(meta.get("duration") or 0) / 60,
                   "plain": longtext.plain_titles(m, gname, names[:1] if mine else [], event, title, lang)}


def _with_plain(model, titles: list[dict], plain: list[str], mine: dict, lang: str, moment: str, names: set[str]) -> list[dict]:
    """Your style: only titles the editor understands, then the plain ones in the same look. Never none."""
    from .titles import mytemplate, quality

    ok = [t for t, x in zip(titles, quality.score(model, [t["text"] for t in titles], lang)) if x >= quality.SCORE_MIN]
    for core in plain:
        core = core.split(" | ")[0]
        text = (mytemplate.finish_title(core, "long", mine["template"], lang, moment, names=names) if mine.get("template")
                else style_mod.fix_title(core, lang, moment, names=names))
        if text not in {t["text"] for t in ok}:
            ok.append({"style": "plain", "text": text})
    return ok[:6]


def _natural(project: Project, hl: dict, items: list[dict], *, name: str, lang: str, game: dict, bank: dict, gl,
             facts: dict, moment: str, kind: str, b: dict, meta: dict, said: list[str], shorts: list[str], what: str,
             ai: bool) -> dict:
    """No style of the creator's own: natural texts from what is certain. What the match proves = the hand-written lines
    (titles/longplain.py), the model only says which fits; nothing proven = it writes them (titles/longtext.py)."""
    from . import llm, longfacts
    from .analyze import SYSTEM, _forbidden, has_profanity, lang_name, scrub_profanity, story_of, too_similar
    from .titles import bankfacts, banks, is_rude, longplain, longtext, quality

    gid = game["id"]
    moments = [scrub_profanity(str((c.get("llm") or {}).get("what_happens") or ""))[:170] for c in items]
    gname = game["name"] if game.get("known") else ""
    allowed = quality.project_allowed(gid, lang, extra=[*gl.terms, *b["names"]])
    cut = longfacts.mode() != "raw"

    def rude(t: str) -> bool:
        return has_profanity(t) or is_rude(t, lang)

    gaming = (hl.get("mode") or meta.get("mode") or "gaming") == "gaming"
    tr = lang == "tr"  # (the note and the project's name are read with Turkish words)
    cf = bankfacts.of_match(items, gid=gid if gname and gaming else None, project_dir=project.dir, whole=kind == "full",
                            note=story_of(meta) if tr else "", title=(meta.get("title") or "") if tr else "")
    if b["mine"] and "champ" not in cf:
        cf.give("c", b["mine"])
    seen = _seen(saved(project) or {}) if kind == "full" else []
    good = _sayable(said, lang, lambda q: rude(q) or bool(_forbidden(gid)(q)))
    got = None
    if kind == "full" and gaming and longplain.candidates(cf, lang):
        with _picker(llm, name, ai) as model:
            picks = longplain.ask(model, cf, lang, what)
        ts = longplain.titles(cf, lang, key=project.id, seen=seen, shorts=shorts, said=good, picks=picks,
                              ok=lambda t: not rude(t) and not _forbidden(gid)(t))
        if ts:
            got = {"titles": ts, "body": longplain.body(cf, lang, ts[0], ts, cut=cut), "checks": {"style": "proven", "picks": picks}}
    with (llm.session(name) if ai and got is None else nullcontext()) as model:
        got = got or longtext.write(model, system=SYSTEM, lang=lang, lang_label=lang_name(lang), game_name=gname, m=b["m"],
                             minutes=b["minutes"], moments=[x for x in moments if x][:6],
                             allowed=allowed, forbidden=_forbidden(gid),
                             rude=rude, too_similar=too_similar, plain=b["plain"], name=b["mine"], event=b["event"],
                             unproven=(lambda t: longplain.unproven(t, lang, cf, gid if gname else None)) if gaming else None, cut=cut)
    tag = "".join(w[:1].upper() + w[1:] for w in re.findall(r"\w+", gname)) or None
    hashtags = quality.clip_hashtags(game_tag=tag, facts=facts, lo=1)
    return {"kind": kind, "titles": got["titles"], "title_styles": ["natural"] * len(got["titles"]),
            "description": style_mod.compose(got["body"], hashtags) if got["body"] else "", "body": got["body"],
            "hashtags": hashtags, "tags": banks.build_tags(bank, facts, moment, lang), "language": lang, "model": name,
            "strong": False, "game": {"id": gid, "name": game["name"]}, "clips": [c["id"] for c in items],
            "checks": got["checks"], "profile": "natural", "seen": seen,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def saved(project: Project) -> dict | None:
    p = project.dir / "highlights.json"
    return (read_json(p).get("long_metadata") if p.is_file() else None) or None
