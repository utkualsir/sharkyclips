"""Opens the hand-written bank of "My style" (stylebank.py, stylebank_more.py, stylebank_long.py): one Line per text, with its tags."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache

SHAPES = {"t": "twist", "p": "power", "c": "comic"}
SLOT = re.compile(r"\{([a-z]+)\}")
# the fact a slot stands for: a line with {e} is only used when the killer is known, and so on
SLOT_FACTS = {"c": "champ", "e": "killer", "r": "victim_name", "a": "ally_name", "x": "enemy_name", "n": "count", "v": "versus",
              "k": "k_known", "d": "d_known", "as": "as_known", "en": "nemesis", "m": "minute", "ac": "aces_two",
              "dr": "dragons_two", "q": "said"}
# words only League of Legends has: such a line never lands on a shooter clip
LOL_WORDS = re.compile(r"gri ekran|ekran griye|minyon|koridor|ormanc|nexus|\bfarm\b|baron|ejder|yetenek|zafer ekran|bozgun ekran",
                       re.I)
# 1.2.125: "I came out of it alive": never on a clip in which you die (the owner found "ÜÇ KILL İLE ÇIKTIM!" over a death)
SURVIVED = re.compile(r"\bçıktı(?:m|ğımda)\b|\bsağ (?:salim|çık|kal)|\bcanlı çık|\bayaktayım\b|\bayakta kaldım\b|\bkurtuldum\b|\bsıyrıl|"
                      r"\bölümden döndüm\b|\bgeri döndüm\b|\b(?:sağ|sapasağlam|kill ile|pentayla) döndüm\b|\bburadayım\b|"
                      r"\byaşıyorum\b|\bölmedim\b|\bsıradaki (?:gelsin|lütfen)\b|\bsırasını beklesin\b|\bsıraya girsin\b|\bdevamı gelir\b|"
                      r"\byola devam\b|\b(?:beni|kimse) (?:yenemedi|alamadı|öldüremedi|deviremedi)\b|"
                      r"\böldüremed\w+|\bölmüyorum\b|\bölmüyor\b|\bben bitmedim\b|\bson adam benim\b|\bson adamım\b")
DIED = {"death", "kills_then_death", "took_after", "avenged", "cue_how_died"}  # a line that needs one of these tells the death itself
EMOJI_LEN = 4  # the longest pair (an emoji with its variation sign counts 2)


@dataclass(frozen=True)
class Line:
    id: str
    text: str
    kind: str        # title | quote | hook | question | desc | intro | story | topic
    situation: str
    rank: int
    fmt: str         # short | long | any
    shape: str       # twist | power | comic | "" (not a title)
    needs: frozenset
    conflicts: frozenset
    mood: str
    slots: tuple
    size: int        # letters without the filled-in names
    asked: bool = False  # asked for word for word: never dropped because a guide has a sentence like it
    blames: bool = False  # the long video: says it was your own team's fault, or that nobody helped

    @property
    def emojis(self) -> list[str]:
        from . import stylebank

        return stylebank.EMOJIS.get(self.mood) or stylebank.EMOJIS["power"]

    def fill(self, values: dict) -> str:
        return SLOT.sub(lambda m: str(values.get(m.group(1)) or ""), self.text).strip()


def line_id(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:10]


def says_survived(text: str) -> bool:
    return bool(SURVIVED.search(text.replace("İ", "i").replace("I", "ı").lower()))


@lru_cache(maxsize=1)
def _blames() -> frozenset:
    from . import stylebank_long

    return frozenset(stylebank_long.BLAMES)


@lru_cache(maxsize=1)
def _cut_only() -> frozenset:
    from . import stylebank_long

    return frozenset(stylebank_long.CUT_ONLY)


def make_line(raw: str, block: dict) -> Line:
    text, _bar, flags = raw.partition(" | ")
    shape = ""
    if block["kind"] in ("title", "quote"):
        shape, text = SHAPES[text[0]], text[2:]
    needs, conflicts, mood, asked = set(block["needs"]), set(), block["mood"], False
    blames = text.strip() in _blames()
    for f in flags.split():
        if f[0] == "+":
            needs.add(f[1:])
        elif f[0] == "-":
            conflicts.add(f[1:])
        elif f[0] == "@":
            mood = f[1:]
        elif f == "=":
            asked = True
        elif f == "~team":
            blames = True
        else:
            raise ValueError(f"unknown flag {f!r} in {raw!r}")
    slots = tuple(dict.fromkeys(SLOT.findall(text)))
    needs |= {SLOT_FACTS[s] for s in slots}
    if LOL_WORDS.search(text.replace("İ", "i").replace("I", "ı")):
        needs.add("lol")
    if says_survived(text) and not needs & DIED:
        conflicts.add("death")
    if text.strip() in _cut_only():
        conflicts.add("raw")
    return Line(line_id(text), text.strip(), block["kind"], block["key"], block["rank"], block["fmt"], shape,
                frozenset(needs), frozenset(conflicts), mood, slots, len(SLOT.sub("", text)), asked, blames)


@lru_cache(maxsize=1)
def _first() -> tuple[Line, ...]:
    """The Shorts' lines, and what the long video had with them from the start."""
    from . import stylebank, stylebank_more  # noqa: F401 - the second file adds its blocks to the first one's list

    return tuple(make_line(raw, b) for b in stylebank.BLOCKS for raw in b["lines"])


@lru_cache(maxsize=1)
def _long() -> tuple[Line, ...]:
    """The long video's own lines (after 1.2.138)."""
    from . import stylebank_long

    return tuple(make_line(raw, b) for b in stylebank_long.BLOCKS for raw in b["lines"])


@lru_cache(maxsize=1)
def lines() -> tuple[Line, ...]:
    return _first() + _long()


@lru_cache(maxsize=1)
def _retired() -> frozenset:
    from . import stylebank_long

    return frozenset(stylebank_long.RETIRED)


def of(kind: str, fmt: str | None = None) -> list[Line]:
    return [ln for ln in lines() if ln.kind == kind and (fmt is None or ln.fmt in (fmt, "any")) and ln.text not in _retired()]


def by_id(i: str) -> Line | None:
    return next((ln for ln in lines() if ln.id == i), None)


def version() -> str:
    """Changes with every edit of the Shorts' bank (part of the cache keys: an old title is never served for a new bank).
    The long video's own lines are not in it: a new one there leaves every Short's title as it is."""
    return _version()


def long_version() -> str:
    """The same for the long video's own lines."""
    return hashlib.sha1("\n".join(ln.text for ln in _long()).encode("utf-8")).hexdigest()[:8]


@lru_cache(maxsize=1)
def _version() -> str:
    from . import stylebank

    return f"{stylebank.VERSION}-" + hashlib.sha1("\n".join(ln.text for ln in _first()).encode("utf-8")).hexdigest()[:8]
