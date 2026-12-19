"""The words of a photo slideshow (1.2.117): titles, the short text at the start, description, hashtags, YouTube tags.

  plain()   always there, at once, without any AI: from the dates of the photos and their file names
  write()   a free local model (Ollama on this computer, never a paid service) looks at up to LOOK_AT photos and writes
            in the content language: warm and simple, only what can be seen. It writes more titles than are shown, so
            "Suggest other titles" answers at once. When anything goes wrong, the plain texts stay
  final()   what is shown and posted: the user's own words first, then the written ones, then the plain ones

Which model: the app's own one when it can look at pictures, else another installed one that can, else a small free one
(SMALL_EYES), downloaded in the background without asking.
"""

from __future__ import annotations

import base64
import io
import math
import re
from datetime import datetime
from typing import Callable

from . import config, slideshow as S
from .errors import SharkyClipsError
from .project import Project

SMALL_EYES = "qwen3.5:2b"  # Apache-2.0, 2.7 GB, can look at pictures
LOOK_AT = 10
LOOK_SIDE = 448
TITLE_MAX = 70
SHOWN = 3

MONTHS = {
    "en": "January February March April May June July August September October November December",
    "tr": "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık",
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
    "pt": "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro",
    "de": "Januar Februar März April Mai Juni Juli August September Oktober November Dezember",
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre",
    "hu": "január február március április május június július augusztus szeptember október november december",
    "pl": "styczeń luty marzec kwiecień maj czerwiec lipiec sierpień wrzesień październik listopad grudzień",
    "ru": "январь февраль март апрель май июнь июль август сентябрь октябрь ноябрь декабрь",
    "ar": "يناير فبراير مارس أبريل مايو يونيو يوليو أغسطس سبتمبر أكتوبر نوفمبر ديسمبر",
}
MONTHS_OF = {  # "12 September": another form of the word
    "pl": "stycznia lutego marca kwietnia maja czerwca lipca sierpnia września października listopada grudnia",
    "ru": "января февраля марта апреля мая июня июля августа сентября октября ноября декабря",
}
DAY = {"en": "{m} {d}, {y}", "tr": "{d} {m} {y}", "es": "{d} de {m} de {y}", "pt": "{d} de {m} de {y}", "de": "{d}. {m} {y}",
       "fr": "{d} {m} {y}", "hu": "{y}. {m} {d}.", "pl": "{d} {m} {y}", "ru": "{d} {m} {y}", "ar": "{d} {m} {y}",
       "zh": "{y}年{n}月{d}日", "ja": "{y}年{n}月{d}日"}
MONTH = {"en": "{m} {y}", "tr": "{m} {y}", "es": "{m} de {y}", "pt": "{m} de {y}", "de": "{m} {y}", "fr": "{m} {y}", "hu": "{y}. {m}",
         "pl": "{m} {y}", "ru": "{m} {y}", "ar": "{m} {y}", "zh": "{y}年{n}月", "ja": "{y}年{n}月"}

# without a date / with {when}; "about" = with the user's own words or the files' names in {what}
PLAIN = {
    "en": {"titles": ["Lovely memories", "Our memories in {n} photos", "From our photo album"],
           "dated": ["Lovely memories, {when}", "{when} in {n} photos", "From our album, {when}"],
           "about": ["{what}", "{what} in {n} photos", "Memories: {what}"],
           "hook": "Lovely memories", "text": "{n} photos, one small story.", "tags": "memories photos family album"},
    "tr": {"titles": ["Güzel anılar", "{n} fotoğrafla anılarımız", "Albümümüzden kareler"],
           "dated": ["Güzel anılar, {when}", "{n} fotoğrafla {when}", "Albümümüzden, {when}"],
           "about": ["{what}", "{n} fotoğrafla {what}", "Anılarımızdan: {what}"],
           "hook": "Güzel anılar", "text": "{n} fotoğraf, küçük bir hikâye.", "tags": "anılar fotoğraf aile albüm"},
    "es": {"titles": ["Bonitos recuerdos", "Nuestros recuerdos en {n} fotos", "De nuestro álbum de fotos"],
           "dated": ["Bonitos recuerdos, {when}", "{when} en {n} fotos", "De nuestro álbum, {when}"],
           "about": ["{what}", "{what} en {n} fotos", "Recuerdos: {what}"],
           "hook": "Bonitos recuerdos", "text": "{n} fotos, una pequeña historia.", "tags": "recuerdos fotos familia album"},
    "pt": {"titles": ["Boas memórias", "Nossas memórias em {n} fotos", "Do nosso álbum de fotos"],
           "dated": ["Boas memórias, {when}", "{when} em {n} fotos", "Do nosso álbum, {when}"],
           "about": ["{what}", "{what} em {n} fotos", "Memórias: {what}"],
           "hook": "Boas memórias", "text": "{n} fotos, uma pequena história.", "tags": "memorias fotos familia album"},
    "de": {"titles": ["Schöne Erinnerungen", "Unsere Erinnerungen in {n} Fotos", "Aus unserem Fotoalbum"],
           "dated": ["Schöne Erinnerungen, {when}", "{when} in {n} Fotos", "Aus unserem Album, {when}"],
           "about": ["{what}", "{what} in {n} Fotos", "Erinnerungen: {what}"],
           "hook": "Schöne Erinnerungen", "text": "{n} Fotos, eine kleine Geschichte.", "tags": "erinnerungen fotos familie album"},
    "fr": {"titles": ["Beaux souvenirs", "Nos souvenirs en {n} photos", "De notre album photo"],
           "dated": ["Beaux souvenirs, {when}", "{when} en {n} photos", "De notre album, {when}"],
           "about": ["{what}", "{what} en {n} photos", "Souvenirs : {what}"],
           "hook": "Beaux souvenirs", "text": "{n} photos, une petite histoire.", "tags": "souvenirs photos famille album"},
    "hu": {"titles": ["Szép emlékek", "Emlékeink {n} fotóban", "A fotóalbumunkból"],
           "dated": ["Szép emlékek, {when}", "{when}, {n} fotóban", "Az albumunkból, {when}"],
           "about": ["{what}", "{what}, {n} fotóban", "Emlékek: {what}"],
           "hook": "Szép emlékek", "text": "{n} fotó, egy kis történet.", "tags": "emlékek fotók család album"},
    "pl": {"titles": ["Piękne wspomnienia", "Nasze wspomnienia na zdjęciach", "Z naszego albumu"],
           "dated": ["Piękne wspomnienia, {when}", "{when} na zdjęciach", "Z naszego albumu, {when}"],
           "about": ["{what}", "{what} na zdjęciach", "Wspomnienia: {what}"],
           "hook": "Piękne wspomnienia", "text": "Zdjęcia: {n}, jedna mała historia.", "tags": "wspomnienia zdjęcia rodzina album"},
    "ru": {"titles": ["Тёплые воспоминания", "Наши воспоминания, {n} фото", "Из нашего альбома"],
           "dated": ["Тёплые воспоминания, {when}", "{when}, {n} фото", "Из нашего альбома, {when}"],
           "about": ["{what}", "{what}, {n} фото", "Воспоминания: {what}"],
           "hook": "Тёплые воспоминания", "text": "{n} фото, одна маленькая история.", "tags": "воспоминания фото семья альбом"},
    "ar": {"titles": ["ذكريات جميلة", "ذكرياتنا في {n} صور", "من ألبوم صورنا"],
           "dated": ["ذكريات جميلة، {when}", "{when} في {n} صور", "من ألبومنا، {when}"],
           "about": ["{what}", "{what} في {n} صور", "ذكريات: {what}"],
           "hook": "ذكريات جميلة", "text": "{n} صور وحكاية صغيرة.", "tags": "ذكريات صور عائلة ألبوم"},
    "zh": {"titles": ["美好的回忆", "{n}张照片里的回忆", "来自我们的相册"],
           "dated": ["美好的回忆，{when}", "{n}张照片里的{when}", "来自我们的相册，{when}"],
           "about": ["{what}", "{n}张照片里的{what}", "回忆：{what}"],
           "hook": "美好的回忆", "text": "{n}张照片，一个小故事。", "tags": "回忆 照片 家人 相册"},
    "ja": {"titles": ["大切な思い出", "{n}枚の写真でふりかえる思い出", "わが家のアルバムから"],
           "dated": ["大切な思い出、{when}", "{n}枚の写真でふりかえる{when}", "わが家のアルバムから、{when}"],
           "about": ["{what}", "{n}枚の写真でふりかえる{what}", "思い出：{what}"],
           "hook": "大切な思い出", "text": "{n}枚の写真と小さな物語。", "tags": "思い出 写真 家族 アルバム"},
}

# what cameras, phones and chat apps write into file names: says nothing about the photo
NOISE = re.compile(r"^(img|image|images|dsc|dscn|dscf|pxl|mvimg|photo|photos|picture|pic|foto|fotos|fotoğraf|resim|whatsapp|"
                   r"screenshot|screen|ekran|görüntüsü|telegram|signal|received|fb|wa|at|am|pm|kopya|copy|edited|edit|scan|tmp|"
                   r"download|untitled|adsız|unnamed|file|bild|obraz|zdjęcie|the|ve|and|jpeg|jpg|png|heic)$", re.I)


# ===================================================================== without any AI


def _months(lang: str, of: bool) -> list[str]:
    return ((MONTHS_OF.get(lang) if of else None) or MONTHS.get(lang) or MONTHS["en"]).split()


def day_text(t: datetime, lang: str) -> str:
    return DAY.get(lang, DAY["en"]).format(d=t.day, n=t.month, m=_months(lang, True)[t.month - 1], y=t.year)


def month_text(t: datetime, lang: str) -> str:
    m = MONTH.get(lang, MONTH["en"]).format(n=t.month, m=_months(lang, False)[t.month - 1], y=t.year)
    return m[:1].upper() + m[1:]


def when_text(data: dict, lang: str) -> str:
    """The day, the month or the year of the photos, only from the camera's own date ("" = not known: a file's date is
    often just the day it was copied)."""
    days = []
    for p in S.active(data):
        if p.get("date_source") == "exif" and p.get("taken_at"):
            try:
                days.append(datetime.fromisoformat(p["taken_at"]))
            except ValueError:
                continue
    if not days or len(days) < len(S.active(data)) * 0.6 or min(days).year < 1950:
        return ""
    a, b = min(days), max(days)
    if a.date() == b.date():
        return day_text(a, lang)
    if (a.year, a.month) == (b.year, b.month):
        return month_text(a, lang)
    return str(a.year) if a.year == b.year else f"{a.year}-{b.year}"


def file_words(data: dict) -> str:
    """Words the user gave the files ("Antalya tatili 3.jpg"), when at least half of them have the same ones."""
    seen: dict[str, int] = {}
    live = S.active(data)
    for p in live:
        stem = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", str(p.get("name") or ""))
        words = [w for w in re.split(r"[\s_\-.,()\[\]]+", stem) if len(w) > 1 and re.fullmatch(r"[^\W\d_]+", w)]
        words = [w for w in words if not NOISE.match(w)]
        if words:
            key = " ".join(words[:5])
            seen[key] = seen.get(key, 0) + 1
    if not seen:
        return ""
    best = max(seen, key=lambda k: seen[k])
    if seen[best] < max(1, len(live) / 2) or len(best) < 4 or (len(live) > 1 and seen[best] < 2):
        return ""
    return best[:1].upper() + best[1:]


def plain(data: dict, lang: str) -> dict:
    words = PLAIN.get(lang) or PLAIN["en"]
    n = len(S.active(data))
    what = S.clean_text(data.get("subject"), 60) or file_words(data)
    if not what and data.get("labels"):
        before, _, result = S.LABELS.get(lang) or S.LABELS["en"]
        what = f"{before} → {result}"
    when = when_text(data, lang)
    kind = "about" if what else "dated" if when else "titles"
    titles = [t.format(n=n, what=what, when=when) for t in words[kind]]
    if n == 1:  # "in 1 photos" never reads well
        titles = [titles[0], titles[2], words["titles"][0]]
    titles = list(dict.fromkeys(titles))
    while len(titles) < SHOWN:
        titles += [t.format(n=n) for t in words["titles"] if t.format(n=n) not in titles][:1] or [words["hook"]]
    tags = words["tags"].split()
    if what:
        tags = [re.sub(r"[^\w]", "", what.lower().replace(" ", ""))[:30], *tags]
    return {"titles": titles[:SHOWN], "hook": S.clean_text(what or words["hook"], 40),
            "description": words["text"].format(n=n) if n > 1 else titles[0], "hashtags": [t for t in tags if t][:4],
            "tags": [x for x in [what, when, *words["tags"].split()] if x]}


# ===================================================================== what is shown and posted


def current(project: Project, data: dict) -> dict:
    """The written texts when there are any, else the plain ones."""
    lang = S.language_of(project, data)
    w = data.get("words") or {}
    if w.get("titles") and w.get("lang") == lang:
        return {**plain(data, lang), **{k: w[k] for k in ("titles", "hook", "description", "hashtags", "tags") if w.get(k)}}
    return plain(data, lang)


def final(project: Project, data: dict) -> dict:
    from .edit import brand
    from .titles import platformtext

    lang = S.language_of(project, data)
    t = current(project, data)
    own = data.get("own") or {}
    titles = t["titles"][:SHOWN]
    title = own.get("title") or titles[min(max(0, int(data.get("pick") or 0)), len(titles) - 1)]
    hashtags = own.get("hashtags")
    if hashtags is None:
        hashtags = platformtext.youtube_hashtags(t["hashtags"], lang, brand.channel_hashtags())
    return {"titles": titles, "title": title, "description": own["description"] if own.get("description") is not None else t["description"],
            "hashtags": ["#" + str(h).lstrip("#") for h in hashtags],
            "tags": own["tags"] if own.get("tags") is not None else t["tags"][:12],
            "language": lang, "ai": bool((data.get("words") or {}).get("titles"))}


def fresh(project: Project, data: dict) -> bool:
    """The written texts still belong to these photos (nothing to look at again)."""
    w = data.get("words") or {}
    return bool(w.get("titles")) and w.get("for") == S.set_digest(data) and w.get("lang") == S.language_of(project, data) \
        and w.get("subject", "") == S.clean_text(data.get("subject"), 60)


def more_titles(project: Project) -> bool:
    """The next titles that are written already. False = none left, they have to be written."""
    with S.lock(project):
        data = S.load(project)
        w = data.get("words") or {}
        rest = list(w.get("more") or [])
        if len(rest) < SHOWN:
            return False
        w["seen"] = (list(w.get("seen") or []) + list(w.get("titles") or []))[-60:]
        w["titles"], w["more"] = rest[:SHOWN], rest[SHOWN:]
        data["words"] = w
        data["pick"] = 0
        data["own"] = {k: v for k, v in (data.get("own") or {}).items() if k != "title"}
        S.save(project, data)
    return True


# ===================================================================== the local model


def eyes() -> tuple[str | None, bool]:
    """(the model that can look at pictures, is it installed). (None, False) = no Ollama on this computer."""
    from . import llm

    if config.get("llm_enabled") is False:
        return None, False
    if llm.server_version(1.0) is None and llm.ollama_exe() is None:
        return None, False
    llm.ensure_server()
    seeing = llm.vision_models()
    wanted = llm.choose_model()
    if wanted in seeing:
        return wanted, True
    for name in (llm.fast_model(), llm.DEFAULT_MODEL, SMALL_EYES, *seeing):
        if name in seeing:
            return name, True
    return SMALL_EYES, False


def _pictures(project: Project, data: dict) -> tuple[list[str], list[int]]:
    live = S.active(data)
    n = min(LOOK_AT, len(live))
    places = sorted({round(i * (len(live) - 1) / max(1, n - 1)) for i in range(n)}) if live else []
    out = []
    for k in places:
        img = S.open_image(S.photos_dir(project) / live[k]["file"], LOOK_SIDE * 2)
        img.thumbnail((LOOK_SIDE, LOOK_SIDE))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=85)
        out.append(base64.b64encode(buf.getvalue()).decode())
    return out, places


LOOK_SCHEMA = {"type": "object", "required": ["photos", "together"], "properties": {
    "photos": {"type": "array", "items": {"type": "string"}}, "together": {"type": "string"}}}
WRITE_SCHEMA = {"type": "object", "required": ["titles", "hook", "description", "hashtags", "tags"], "properties": {
    "titles": {"type": "array", "items": {"type": "string"}, "minItems": 6, "maxItems": 10}, "hook": {"type": "string"},
    "description": {"type": "string"}, "hashtags": {"type": "array", "items": {"type": "string"}},
    "tags": {"type": "array", "items": {"type": "string"}}}}

LOOK_SYSTEM = "You describe photos in plain English. Only what can really be seen. Never guess names, places, ages or family ties."


def _look(model, pictures: list[str]) -> dict:
    n = len(pictures)
    ask = (f"These {n} photos are from one person's own photo album, in order. 'photos': for each photo, 4 to 10 plain words "
           f"about what it shows ({n} entries). 'together': one plain sentence about what the album is about.")
    return model.json(LOOK_SYSTEM, ask, LOOK_SCHEMA, temperature=0, retries=1, num_predict=900, images=pictures)


def _system(lang_label: str) -> str:
    return (f"You write in {lang_label}, the way a kind grandparent or parent writes under their own photos for family and "
            "friends: warm, calm, simple everyday words, correct grammar. Never advertising, never clickbait, no big words, no "
            "questions to the viewer. You only write what the photo notes say; you never invent names, places, dates or who "
            "somebody is to somebody.")


def _task(lang_label: str, look: dict, *, n: int, when: str, subject: str, seen: list[str], style: str) -> str:
    notes = "\n".join(f"- {x}" for x in look.get("photos") or [])
    lines = [f"A short video made of {n} of my own photos. Notes about the photos:", notes, f"All together: {look.get('together') or ''}"]
    if subject:
        lines.append(f"In my own words, the video is about: {subject}. Build the texts on this.")
    if when:
        lines.append(f"Taken: {when} (use it in at most two titles).")
    if seen:
        lines.append("I did not like these titles, write clearly different ones: " + " | ".join(seen[-12:]))
    if style:
        lines.append(style)
    lines += [
        f"Write everything in {lang_label}:",
        "titles: 9 different titles, 2 to 6 words each, at most 45 characters. Each one is a short natural phrase somebody would "
        "really say about the whole album or its nicest moment (the mood, the day, being together, nature, the animals). Only "
        "common words you are sure about; never a list of the things in the photos, never a literal description of one photo. "
        "Normal sentence case, no emoji, no hashtags, no colon, no quotation marks. They must not all start the same way.",
        "hook: 2 to 5 words shown on the first photo (at most 28 characters), no emoji.",
        "description: one or two short warm sentences in the first person.",
        "hashtags: 4 single words or joined words without spaces, about these photos.",
        "tags: 8 short search phrases people would type to find such a video."]
    return "\n".join(lines)


def _style_line(lang: str) -> str:
    """The channel's own habits, only where they fit a quiet photo video (its length and its emojis)."""
    from .titles import profiles

    r = profiles.rules(lang)
    if r.get("source") != "channel":
        return ""
    return f"The titles of my channel are usually {r['len_lo']} to {r['len_hi']} characters long and have at most {min(1, r['emoji_max'])} emoji."


def _rules() -> dict:
    """Quiet titles: no shouting, whatever the language's gaming titles do."""
    from .titles import profiles

    return {**profiles.DEFAULT_RULES, "case": "normal", "emoji_max": 1, "double_ok": False}


def title_problem(text: str, lang: str) -> str | None:
    from .titles import locales, natural

    if not 4 <= len(text) <= TITLE_MAX:
        return "length"
    if "#" in text or re.search(r"https?:|[<>{}\[\]|]", text):
        return "marks"
    bad = natural.problems(text, lang, "title", _rules())
    if bad:
        return bad[0]
    return "language" if locales.wrong_language(text, lang) else None


def _clean_title(text: str, lang: str) -> str:
    from .titles import natural

    t = " ".join(str(text or "").split()).strip(" \"'“”„«»「」.")
    t = natural.tidy(t, lang, _rules())
    return t[:1].upper() + t[1:] if lang != "tr" else (t[:1].replace("i", "İ").upper() + t[1:])


def _words_of(text: str) -> set[str]:
    return {w.casefold() for w in re.findall(r"[^\W\d_]{3,}", text)}


def _different(a: str, b: str) -> bool:
    x, y = _words_of(a), _words_of(b)
    if not x or not y:
        return a.casefold() != b.casefold()
    return len(x & y) / min(len(x), len(y)) < 0.67


def _good_titles(raw: list, lang: str, seen: list[str]) -> list[str]:
    from .titles import natural

    out: list[str] = []
    old = {s.casefold() for s in seen}
    cand = [_clean_title(t, lang) for t in raw]
    ok = [t for t in cand if t and t.casefold() not in old and title_problem(t, lang) is None]
    ok.sort(key=lambda t: natural.penalty(t, lang, _rules()))  # stable: the model's own order inside one value
    for t in ok:
        if all(_different(t, x) for x in out):
            out.append(t)
    for t in ok:  # alike ones only at the end ("Suggest other titles")
        if t not in out:
            out.append(t)
    return out


JUDGE = (
    ("You are a strict {lang} copy editor. A small AI wrote short {lang} titles for a family's photo video, and many of them are "
     "clumsy, wrong or make no sense. Read the title word by word. Is every word correctly spelled and correctly inflected, does "
     "the whole title make clear sense, and would a native speaker really write exactly this under their own photos? If any answer "
     "is no, or you are not sure: NO. Answer with one word: YES or NO."),
    ("Photo notes:\n{notes}\n\nYou check one {lang} title for a video of these photos. Does it say one clear, warm and logical thing, "
     "without claiming something the notes do not show (a wrong animal, food, person or event), and without strange or poetic "
     "word combinations nobody says? If unsure: NO. Answer with one word: YES or NO."))
JUDGE_MIN = 0.6


def judge(model, titles: list[str], look: dict, label: str) -> list[float]:
    """How natural and true every title is (0..1), from the same local model, one title at a time."""
    from .titles.quality import SCORE_NO, SCORE_YES, _logit

    notes = "\n".join(f"- {x}" for x in look.get("photos") or [])
    out = []
    for t in titles:
        marks = []
        for system in JUDGE:
            p = model.yes_prob(system.format(lang=label, notes=notes), t, SCORE_YES, SCORE_NO)
            if p is None:
                return [1.0] * len(titles)  # an older Ollama can't say: the rules have checked them
            marks.append(_logit(p))
        out.append(1 / (1 + math.exp(-sum(marks) / len(marks))))
    return out


def _script_ok(text: str, lang: str) -> bool:
    """A single Latin word in a language with its own letters is English here ("nature" under a Japanese video)."""
    from .titles import locales

    return lang not in locales.SCRIPTS or bool(locales.SCRIPTS[lang].search(text))


def _write(model, look: dict, *, lang: str, n: int, when: str, subject: str, seen: list[str]) -> dict:
    from . import languages
    from .titles import locales, natural

    label = languages.prompt_name(lang)
    found: dict = {}

    def check(d: dict) -> list[str]:
        found["titles"] = list(dict.fromkeys([*found.get("titles", []), *_good_titles(d.get("titles") or [], lang, seen)]))
        if len(found["titles"]) >= SHOWN:
            return []
        why = {title_problem(_clean_title(t, lang), lang) for t in d.get("titles") or []} - {None}
        return [f"only {len(found['titles'])} usable titles. Problems: {'; '.join(sorted(str(x) for x in why)) or 'too much alike'}"]

    d = model.json(_system(label), _task(label, look, n=n, when=when, subject=subject, seen=seen, style=_style_line(lang)),
                   WRITE_SCHEMA, temperature=0.7, retries=2, num_predict=1100, check=check)
    marks = judge(model, found["titles"], look, label)
    good = [t for t, m in sorted(zip(found["titles"], marks, strict=True), key=lambda x: -x[1]) if m >= JUDGE_MIN]
    shown: list[str] = []
    for t in good:  # the best three that are not alike
        if len(shown) < SHOWN and all(_different(t, x) for x in shown):
            shown.append(t)
    good = [*shown, *(t for t in good if t not in shown)]
    out = {"titles": good[:SHOWN], "more": good[SHOWN:], "marks": {t: round(m, 2) for t, m in zip(found["titles"], marks, strict=True)}}
    hook = S.clean_text(_clean_title(d.get("hook"), lang), 60)
    if 2 <= len(hook) <= 32 and not locales.wrong_language(hook, lang) and not natural.problems(hook, lang, "title", _rules()) \
            and judge(model, [hook], look, label)[0] >= 0.75:
        out["hook"] = hook
    desc = " ".join(str(d.get("description") or "").split())[:400]
    if desc and not natural.problems(desc, lang, "description", _rules()) and not locales.wrong_language(desc, lang):
        out["description"] = natural.tidy(desc, lang, _rules())
    raw_tags = [h for h in d.get("hashtags") or [] if not locales.foreign_hashtag(str(h).lstrip("#"), lang) and _script_ok(str(h), lang)]
    tags = [re.sub(r"[^\w]", "", str(h).replace(" ", "")) for h in raw_tags]
    out["hashtags"] = [h for h in dict.fromkeys(tags) if 2 < len(h) <= 30 or lang in ("zh", "ja") and h][:4]
    out["tags"] = [t for t in dict.fromkeys(" ".join(str(x).lstrip("#").split()) for x in d.get("tags") or [])
                   if 2 <= len(t) <= 40 and _script_ok(t, lang) and not locales.wrong_language(t, lang)][:12]
    return out


def write(project: Project, *, again: bool = False, on_stage: Callable[[str, float | None], None] | None = None) -> dict:
    """The job: look at the photos (once per set of photos), write the texts. Raises when there is no model; whatever
    happens the plain texts are there."""
    from . import llm

    stage = on_stage or (lambda _s, _f: None)
    data = S.load(project)
    lang, key = S.language_of(project, data), S.set_digest(data)
    old = data.get("words") or {}
    name, there = eyes()
    if name is None:
        raise SharkyClipsError("The free AI on this computer isn't set up.", code="no_ai")
    if not there:
        stage("slideshow_model", None)
        llm.pull_model(name, lambda _m, f: stage("slideshow_model", f))
    stage("slideshow_looking", None)
    looked = old.get("look") if old.get("look") and old.get("for") == key else None
    pictures = None if looked else _pictures(project, data)[0]
    seen = [*(old.get("seen") or []), *(old.get("titles") or [])] if again else []
    subject = S.clean_text(data.get("subject"), 60)
    with llm.session(name, auto=False) as model:
        if looked is None:
            looked = _look(model, pictures or [])
        stage("slideshow_writing", None)
        out = _write(model, looked, lang=lang, n=len(S.active(data)), when=when_text(data, lang), subject=subject, seen=seen)
    for t in plain(data, lang)["titles"]:  # too few good ones: the plain titles are always right
        if len(out["titles"]) < SHOWN and t not in out["titles"] and t not in seen:
            out["titles"].append(t)
    if len(out["titles"]) < SHOWN:
        raise SharkyClipsError("The AI found no good texts for these photos.", code="no_texts")
    with S.lock(project):
        data = S.load(project)
        if S.set_digest(data) == key:  # the photos are still the ones it looked at
            data["words"] = {**out, "look": looked, "for": key, "lang": lang, "subject": subject, "model": name, "seen": seen[-60:]}
            if again:
                data["pick"] = 0
                data["own"] = {k: v for k, v in (data.get("own") or {}).items() if k != "title"}
            S.save(project, data)
    return out
