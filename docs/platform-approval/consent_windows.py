"""Two small windows for the owner while a video is recorded (record_real.py starts them, real-consent.md).

    python docs/platform-approval/consent_windows.py keys <official_apps.json>    two boxes: the TikTok Sandbox keys
    python docs/platform-approval/consent_windows.py go   <go file>               "Start filming" next to the consent page

keys: what is pasted goes into the file's "tiktok" entry and nowhere else: every other entry ("reels") stays as it is,
nothing is printed, logged or put on a command line. A file that can't be read is never replaced.
The texts are Turkish: only the owner sees these windows, and they are never on the video (it films one other window).
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

NEED = ("client_key", "client_secret")


def check(key: str, secret: str) -> str | None:
    """What is wrong with the pasted texts (without repeating them), or None."""
    if not key or not secret:
        return "İki kutu da dolu olmalı."
    if key == secret:
        return "İki kutuda aynı metin var: üstte Client key, altta Client secret olmalı."
    if not all(re.fullmatch(r"[A-Za-z0-9_\-]{8,128}", x) for x in (key, secret)):
        return "Metinde boşluk ya da beklenmeyen bir işaret var: TikTok sayfasındaki kopyala düğmesini kullanın."
    return None


def save(path: Path, key: str, secret: str) -> None:
    """Only the "tiktok" entry changes. Raises when the file is there but can't be read (it is never replaced then)."""
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(data, dict):
        raise ValueError("not a key file")
    others = {k: v for k, v in data.items() if k != "tiktok"}
    data["tiktok"] = {"client_key": key, "client_secret": secret}
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        back = json.loads(tmp.read_text(encoding="utf-8"))
        if {k: v for k, v in back.items() if k != "tiktok"} != others:
            raise ValueError("the other entries would change")
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)  # never a second copy of the keys


def _window(title: str):
    import tkinter as tk

    root = tk.Tk()
    root.title(title)
    root.resizable(False, False)
    root.attributes("-topmost", True)
    root.configure(padx=22, pady=18, bg="#101626")
    return tk, root


def _label(tk, root, text: str, **kw):
    w = tk.Label(root, text=text, bg="#101626", fg=kw.pop("fg", "#e8eefc"), justify="left", anchor="w", wraplength=430,
                 font=("Segoe UI", kw.pop("size", 11), kw.pop("weight", "normal")))
    w.pack(fill="x", pady=kw.pop("pady", (0, 6)))
    return w


def keys(path: Path) -> int:
    tk, root = _window("SharkyClips - TikTok Sandbox anahtarı")
    done = {"code": 1}
    _label(tk, root, "TikTok Sandbox anahtarını yapıştırın", size=14, weight="bold")
    _label(tk, root, "TikTok portalı > SharkyClips > Sandbox > Credentials. Yazdıklarınız gizli görünür ve sadece bu "
                     "bilgisayardaki ayar klasörünüze kaydedilir.", fg="#a9b6d3", pady=(0, 12))
    boxes = []
    for name in ("Client key", "Client secret"):
        _label(tk, root, name, weight="bold", pady=(0, 2))
        e = tk.Entry(root, show="•", width=48, font=("Segoe UI", 12))
        e.pack(fill="x", ipady=5, pady=(0, 12))
        boxes.append(e)
    note = _label(tk, root, "", fg="#ffb4b4")

    def ok(_event=None):
        key, secret = (e.get().strip() for e in boxes)
        why = check(key, secret)
        if why is None:
            try:
                save(path, key, secret)
            except (OSError, ValueError):
                why = "Kaydedilemedi: anahtar dosyası okunamıyor. Hiçbir şey değiştirilmedi."
        if why:
            note.configure(text=why)
            return
        done["code"] = 0
        for e in boxes:
            e.delete(0, "end")
        note.configure(text="Kaydedildi. Bu pencere kapanıyor.", fg="#8ff0b4")
        root.after(1500, root.destroy)

    tk.Button(root, text="Kaydet", command=ok, font=("Segoe UI", 12, "bold"), padx=24, pady=6).pack(anchor="e")
    root.bind("<Return>", ok)
    boxes[0].focus_force()
    root.mainloop()
    return done["code"]


def go(path: Path) -> int:
    tk, root = _window("SharkyClips - kayıt")
    _label(tk, root, "TikTok izin sayfası açılınca buraya basın", size=14, weight="bold")
    _label(tk, root, "Önce gerekiyorsa giriş yapın (filme alınmaz). Üç izni gören sayfa gelince \"Filme al\"a basın, "
                     "birkaç saniye bekleyin, sonra TikTok sayfasında Authorize'a basın.", fg="#a9b6d3", pady=(0, 12))

    def start():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("go", encoding="utf-8")
        root.destroy()

    tk.Button(root, text="Filme al", command=start, font=("Segoe UI", 12, "bold"), padx=24, pady=6).pack(anchor="e")
    root.update_idletasks()
    root.geometry(f"+{max(0, root.winfo_screenwidth() - root.winfo_reqwidth() - 60)}+80")
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit({"keys": keys, "go": go}[sys.argv[1]](Path(sys.argv[2])))
