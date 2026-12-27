"""1.2.125: the Turkish app says "siz" everywhere. Catches the forms that slipped in before (verbs, "your ..." nouns,
instructions). Buttons stay short commands ("Sil", "Paylaş"), as every program has them."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TR = (ROOT / "frontend" / "src" / "i18n" / "locales" / "tr.ts").read_text(encoding="utf-8")
TEXTS = dict(re.findall(r'^  "([^"]+)":\s*(?:\n\s*)?"((?:[^"\\]|\\.)*)",', TR, re.M))

END = r"(?![\wçğıöşü'’])"
WRONG = [
    r"\b(?:sen|senin|sana|seni|sende|senden)" + END,
    r"\b(?!dursun|göstersin|versin|girsin)\w+(?:[ae]rs[ıi]n|[ıiuü]rs[ıiuü]n|m[ae]zs[ıi]n|yorsun|[ae]c[ae][kğ]s[ıi]n|m[ae]l[ıi]s[ıi]n|bilirsin)" + END,  # you do / will / must
    r"\w(?:[ıiuüae]rs[ae]n|yorsan|[dt][ıiuü]ys[ae]n|m[ae]zs[ae]n)" + END,  # if you
    r"\belinde (?:video|kay)",
    r"(?:^|[.:!?] )(?:videoların|klibin|kliplerin|kanalın|hesabın|telefonun|kaydın|tarzın|paylaşımın|gönderin|bilgisayarın|adın)"
    r"(?=$| (?:\w+ )?\w+[ıiuü]yor| (?!kendi)\w+(?:[ıiuü]ld[ıiuü]|nd[ıi])(?![\wçğıöşü])| artık| güvende)",  # "Videoların taşınıyor"
]


def test_the_scan_finds_the_old_texts():
    for bad in ("Elinde video yok mu?", "Geri yüklersen döner.", "Videoların taşınıyor…", "Paylaşımın", "Bunu yapabilirsin.", "sana sorar",
                "Telefonun bağlandı."):
        assert any(re.search(w, bad, re.I) for w in WRONG), bad


def test_no_turkish_text_says_sen():
    assert len(TEXTS) > 3500
    found = [f"{k}: {v}" for k, v in TEXTS.items() for w in WRONG if re.search(w, v, re.I)]
    assert not found, "\n".join(found)


def test_the_share_button_says_check_first():
    # 1.2.137: one big button that shares at once, and a small link for a look before that
    assert TEXTS["share.n_clips_one"] == TEXTS["share.n_clips_other"] == "{n} klibi paylaş"
    assert TEXTS["share.check_first"] == "Önce kontrol et"
