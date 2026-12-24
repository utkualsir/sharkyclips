"""A clip's title while nothing has written one (1.2.125): no AI helper installed, not analysed yet, or it gave up.

Never the raw words somebody said, and never a word cut in half. The first that fits:

  1. the sample project's ready titles (12 languages)
  2. "My style" is on (Turkish): a line of the style bank whose facts are proven for this clip
  3. the strongest thing the game showed: "ACE! VALORANT"
  4. the game: "League of Legends anı", the next ones of the same video "League of Legends anı (3)"
  5. "Klip 3"

The bank's line is picked once and kept in <project>/plain_titles.json, so the board, the share window and the upload
show the same words, and two clips of a video never get the same line; another cut, note or guide picks again.
Every place that needs "the clip's title" asks now() / title() here; nobody builds a title from cand["text"].
"""

from __future__ import annotations

import functools
import hashlib
import json
import logging
import threading

log = logging.getLogger("sharkyclips")
_lock = threading.RLock()
FILE = "plain_titles.json"

NUMBERED = {"en": "Clip {n}", "tr": "Klip {n}", "es": "Clip {n}", "pt": "Clipe {n}", "de": "Clip {n}", "fr": "Clip {n}",
            "hu": "{n}. klip", "ru": "Клип {n}", "ar": "مقطع {n}", "zh": "片段 {n}", "ja": "クリップ {n}", "pl": "Klip {n}"}


def now(project, cand: dict) -> str:
    """The title the AI / the bank wrote for the clip, else a plain one. Never empty."""
    return next((t for t in (cand.get("publish") or {}).get("titles") or [] if t), None) or title(project, cand)


def title(project, cand: dict) -> str:
    from .. import languages, sample

    lang = "en"
    try:
        if sample.is_sample(project):
            return sample.clip_title(cand)
        lang = languages.content_language(None, project)
        from . import banks

        game = banks.project_game(project)
        name = game.get("name") if game.get("known") else None
        return _bank(project, cand, lang, game) or _template(project, cand, name, lang) or numbered(cand, lang)
    except Exception:  # noqa: BLE001 - a title idea must never break a list
        log.debug("plain title of %s failed", cand.get("id"), exc_info=True)
        return numbered(cand, lang)


def _template(project, cand: dict, game: str | None, lang: str) -> str | None:
    """The event / game title. Clips of one video that would read the same get their number: "League of Legends anı (3)"."""
    from . import templates

    text = next(iter(templates.titles(cand, game, lang)), None)
    if not text:
        return None
    f = project.dir / "highlights.json"
    try:
        same = _templates(str(f), f.stat().st_mtime_ns, game, lang).get(text) or ()
    except OSError:  # no list yet
        same = ()
    rank = cand.get("rank") or 0
    return f"{text} ({rank})" if rank and any(r < rank for i, r in same if i != cand.get("id")) else text


@functools.lru_cache(maxsize=32)
def _templates(path: str, _mtime: int, game: str | None, lang: str) -> dict[str, tuple]:
    from pathlib import Path

    from ..project import read_json_shared
    from . import templates

    out: dict[str, tuple] = {}
    for c in (read_json_shared(Path(path), {}) or {}).get("candidates") or []:
        for text in templates.titles(c, game, lang)[:1]:
            out[text] = (*out.get(text, ()), (c.get("id"), c.get("rank") or 0))
    return out


def numbered(cand: dict, lang: str) -> str:
    return NUMBERED.get(lang, NUMBERED["en"]).format(n=cand.get("rank") or cand.get("id") or "")


def by_bank(project, text: str | None) -> bool:
    """Is this title one the style bank wrote here (so it already has the guide's form)?"""
    return bool(text) and any(x.get("text") == text for x in _read(project).values())


def _read(project) -> dict:
    from ..project import read_json_shared

    d = read_json_shared(project.dir / FILE, {})
    return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}


def _bank(project, cand: dict, lang: str, game: dict) -> str | None:
    from . import bankfacts, guide

    g = guide.on(lang)
    if g is None or cand.get("manual"):  # (a clip made by hand gets its texts from the AI or from you)
        return None
    from ..analyze import story_of
    from ..project import write_json_atomic
    from . import bankpick

    cut = bankfacts.shown(project.dir, cand)
    gd = project.dir / "game_events.json"
    key = hashlib.sha1(json.dumps([guide.digest(), cut["start"], cut["end"], cut.get("deleted"), game.get("id"),
                                   story_of(project.load_meta()), gd.stat().st_mtime_ns if gd.is_file() else 0],
                                  sort_keys=True).encode()).hexdigest()[:12]
    with _lock:
        saved = _read(project)
        old = saved.get(cand["id"]) or {}
        if old.get("key") == key:
            return old.get("text") or None
        text = bankpick.steady(g, bankfacts.for_clip(project, cand), gid=game.get("id") if game.get("known") else None,
                               key=f"{project.id}:{cand['id']}",
                               used=[v.get("text") or "" for k, v in saved.items() if k != cand["id"]])
        saved[cand["id"]] = {"key": key, "text": text}
        write_json_atomic(project.dir / FILE, saved)
    return text or None
