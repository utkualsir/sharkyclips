"""1.2.104: measure how much-watched gaming Shorts are titled in each of SharkyClips' 12 languages.

    .venv/Scripts/python docs/research/style-profiles/collect.py [--langs tr,en] [--raw <folder>]

Free and public only: yt-dlp reads YouTube's public search and channel pages (no account, no API key).
For each language:
  1. a few LoL / FPS Shorts searches written in that language (QUERIES);
  2. the channels behind the most-viewed results whose titles are really in that language (lang_ok);
  3. each channel's Shorts tab (up to SHORTS_PER_CHANNEL titles, with views) + a few descriptions;
  4. titles.profiles.measure() on all of them (the same code measures the creator's own channel).
Writes backend/sharkyclips/titles/style_profiles.json: numbers, patterns and the channel names as
sources. Raw titles go only to --raw (never into the repo).
Runs about 1-2 minutes per language (network only, no GPU); a hard stop of 25 minutes for all.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "backend"))
from sharkyclips.titles import profiles  # noqa: E402

QUERIES = {
    "en": ["league of legends shorts", "valorant shorts clutch", "cs2 shorts", "apex legends shorts"],
    "tr": ["lol türkçe shorts", "valorant türkçe shorts", "cs2 türkçe shorts", "pubg türkçe shorts"],
    "es": ["league of legends español shorts", "valorant español shorts", "cs2 español shorts", "lol en español momentos"],
    "pt": ["lol brasil shorts", "valorant br shorts", "cs2 br shorts", "league of legends br jogada",
           "warzone br shorts", "free fire shorts br", "cs2 clipes br"],
    "de": ["league of legends deutsch shorts", "valorant deutsch shorts", "cs2 deutsch shorts", "lol deutsch clip",
           "warzone deutsch shorts", "valorant clips deutsch", "cs2 clips deutsch", "fortnite deutsch shorts"],
    "fr": ["league of legends fr shorts", "valorant fr shorts", "cs2 fr shorts", "lol français clip"],
    "hu": ["lol magyar shorts", "valorant magyar shorts", "cs2 magyar shorts", "league of legends magyarul"],
    "ru": ["лига легенд шортс", "валорант шортс", "кс2 шортс", "лол моменты шортс"],
    "ar": ["لول عربي شورت", "فالورانت عربي شورت", "ببجي شورت", "كاونتر سترايك عربي"],
    "zh": ["英雄联盟 精彩 shorts", "无畏契约 shorts", "cs2 精彩操作", "英雄联盟 五杀"],
    "ja": ["LoL 日本 shorts", "ヴァロラント shorts", "apex 切り抜き shorts", "リーグオブレジェンド 切り抜き"],
    "pl": ["league of legends po polsku shorts", "valorant polska shorts", "cs2 polska shorts", "lol polska akcja"],
}
SEARCH_N = 40
CHANNELS = 6
SHORTS_PER_CHANNEL = 40
DESCRIPTIONS = 10
HARD_STOP_S = 25 * 60
SCRIPT = {"ru": re.compile(r"[Ѐ-ӿ]"), "ar": re.compile(r"[؀-ۿ]"),
          "zh": re.compile(r"[一-鿿]"), "ja": re.compile(r"[぀-ヿ]")}
T0 = time.time()


def ytdlp(*args: str, timeout: int = 90) -> list[str]:
    if time.time() - T0 > HARD_STOP_S:
        raise SystemExit("hard stop: 25 minutes")
    cmd = [sys.executable, "-m", "yt_dlp", "--no-warnings", "--ignore-errors", *args]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", timeout=timeout,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
    except subprocess.TimeoutExpired:
        return []
    return [ln for ln in r.stdout.splitlines() if ln.strip()]


def lang_ok(title: str, lang: str) -> bool:
    """Is this title written in `lang`? Scripts for ru / ar / zh / ja (ja: kana, zh: Han without kana),
    word frequencies (wordfreq) for the Latin languages."""
    if lang in SCRIPT:
        if lang == "zh":
            return bool(SCRIPT["zh"].search(title)) and not SCRIPT["ja"].search(title)
        return bool(SCRIPT[lang].search(title))
    from wordfreq import zipf_frequency

    words = [w.lower() for w in re.findall(r"[^\W\d_]{3,}", title)]
    if not words:
        return False
    if lang == "en":
        return sum(zipf_frequency(w, "en") >= 3.0 for w in words) >= max(1, len(words) // 2)
    native = sum(1 for w in words if zipf_frequency(w, lang) >= 2.5 and zipf_frequency(w, lang) > zipf_frequency(w, "en") + 0.3)
    return native >= 1 and native / len(words) >= 0.25


def collect(lang: str, raw: Path | None) -> dict:
    found: dict[str, dict] = {}
    for q in QUERIES[lang]:
        for ln in ytdlp("--flat-playlist", "--print", "%(channel_url)s\t%(channel)s\t%(view_count)s\t%(title)s",
                        f"ytsearch{SEARCH_N}:{q}"):
            parts = ln.split("\t")
            if len(parts) < 4 or not parts[0].startswith("http"):
                continue
            url, name, views, title = parts[0], parts[1], parts[2], "\t".join(parts[3:])
            v = int(views) if views.isdigit() else 0
            c = found.setdefault(url, {"name": name, "views": 0, "hits": 0, "native": 0})
            c["views"] += v
            c["hits"] += 1
            c["native"] += lang_ok(title, lang)
    ranked = sorted((c | {"url": u} for u, c in found.items() if c["native"] >= max(1, c["hits"] // 2)),
                    key=lambda c: -c["views"])
    titles, descs, sources, ids = [], [], [], []
    for c in ranked:
        if len(sources) >= CHANNELS:
            break
        rows = ytdlp("--flat-playlist", "--playlist-end", str(SHORTS_PER_CHANNEL), "--print",
                     "%(id)s\t%(view_count)s\t%(title)s", c["url"].rstrip("/") + "/shorts")
        mine = []
        for ln in rows:
            p = ln.split("\t")
            if len(p) >= 3 and lang_ok(p[2], lang):
                mine.append((p[0], int(p[1]) if p[1].isdigit() else 0, "\t".join(p[2:])))
        if len(mine) < max(8, len(rows) // 2):
            continue  # not a Shorts channel of this language
        titles += [t for _i, _v, t in mine]
        ids += [i for i, _v, _t in sorted(mine, key=lambda x: -x[1])[:2]]
        sources.append({"channel": c["name"], "url": c["url"], "shorts_read": len(mine),
                        "search_views": c["views"]})
    for vid in ids[:DESCRIPTIONS]:
        out = ytdlp("--skip-download", "--print", "%(description)s", f"https://www.youtube.com/shorts/{vid}", timeout=60)
        if out:
            descs.append("\n".join(out))
    if raw:
        raw.mkdir(parents=True, exist_ok=True)
        (raw / f"{lang}.json").write_text(json.dumps({"titles": titles, "descriptions": descs}, ensure_ascii=False,
                                                     indent=1), encoding="utf-8")
    m = profiles.measure(titles, descs, lang)
    return {"titles": m, "sources": sources, "patterns": patterns(titles, lang)}


def patterns(titles: list[str], lang: str) -> list[str]:
    """Structure habits in plain words (never a title itself)."""
    n = len(titles) or 1
    out = []
    cores = [profiles.core(t) for t in titles]
    first_cap = sum(1 for t in cores if t and t.split()[0].isupper() and len(t.split()[0]) > 2) / n
    name_first = Counter(t.split()[0].lower() for t in cores if t)
    if first_cap > 0.3:
        out.append("often opens with the champion / hero / gun name or a short shout")
    if sum("|" in t for t in titles) / n > 0.15:
        out.append('"moment | game" with a pipe')
    if sum(bool(re.search(r"\d", t)) for t in cores) / n > 0.25:
        out.append("numbers that are really in the clip (1v5, 4K, 200 IQ)")
    if sum(t.rstrip("!").endswith(("?", "？", "؟")) for t in cores) / n > 0.15:
        out.append("some are short questions")
    if sum(len(t) <= 25 for t in cores) / n > 0.3:
        out.append("many are only a few words")
    if sum(bool(re.search(r"[\"“”«»「」]", t)) for t in titles) / n > 0.1:
        out.append("a quote of what was said")
    del name_first
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--langs", default=",".join(profiles.LANGS))
    ap.add_argument("--raw", help="folder for the raw titles (outside the repo)")
    ap.add_argument("--out", default=str(profiles.DATA))
    a = ap.parse_args()
    out_path = Path(a.out)
    data = json.loads(out_path.read_text(encoding="utf-8")) if out_path.is_file() else {}
    data.setdefault("profiles", {})
    for lang in a.langs.split(","):
        t = time.time()
        prof = collect(lang, Path(a.raw) if a.raw else None)
        old = data["profiles"].get(lang) or {}
        if old.get("platforms"):
            prof["platforms"] = old["platforms"]
        data["profiles"][lang] = prof
        print(f"{lang}: {prof['titles'].get('n', 0)} titles from {len(prof['sources'])} channels in {time.time() - t:.0f} s",
              flush=True)
    data["collected"] = date.today().isoformat()
    data["method"] = ("yt-dlp on public YouTube search + channel Shorts pages (no account, no API key); per language "
                      "4 LoL / FPS Shorts searches in that language, the most-viewed channels whose titles are in "
                      "that language, their latest Shorts + descriptions of their top Shorts; measured with "
                      "titles.profiles.measure(). TikTok / Instagram rules: the platforms' help pages "
                      "(see 'platforms_sources'). Numbers only: no creator's titles are stored.")
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
