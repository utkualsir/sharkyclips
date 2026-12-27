"""May a NEW account connect YouTube right now? (1.2.136)

Google lets at most 100 people connect with an app it has not verified yet, for ever: the count never goes down. It
answers the 101st on its own page and never sends that answer back, so the app can't see it. That is why the website
carries one small public file, https://sharkyclips.com/status.json, changed by hand and without a release:

    {"youtube_connect": "full"}       no new accounts: say so and show the way without a connection
    {"youtube_connect": "open"}       new accounts may connect (Google shows its warning screen first)
    {"youtube_connect": "verified"}   Google has checked the app: everybody may connect, no warning screen

Asked only when somebody without a connection is about to connect (Settings > Accounts, the connect window), at most
once in 10 minutes. A plain GET: no id, no version, no cookie, nothing about the user. No file, no internet or anything
unexpected in it = None: everything is as it was before 1.2.136. Never asked for a user who is connected, was connected
before (Google signed them out: they are one of the 100) or uses their own Google project (it has its own 100).

SHARKYCLIPS_STATUS_URL: another address on this computer (tests); "" = never ask.
"""

from __future__ import annotations

import json
import os
import threading
import time

URL = "https://sharkyclips.com/status.json"
STATES = ("full", "open", "verified")
FRESH_S = 600.0  # a good answer
RETRY_S = 60.0  # no answer: ask again soon
KEEP_S = 24 * 3600.0  # no internet for a moment: the last good answer of this run still counts
MAX_BYTES = 4096
TIMEOUT = (2.0, 2.0)  # connect, each read
LIMIT_S = 4.0  # all of it: the button never waits longer

_lock = threading.Lock()
_seen: dict = {"asked": 0.0, "ok": False, "state": None, "good_at": 0.0}


def _url() -> str:
    raw = os.environ.get("SHARKYCLIPS_STATUS_URL")
    if raw is None:
        return URL
    from .official import is_here

    return raw if is_here(raw) else ""


def _fetch(url: str) -> tuple[bool, str | None]:
    """(did the site answer, what it says)."""
    import requests

    try:
        with requests.Session() as s:
            s.headers.clear()
            s.headers.update({"User-Agent": "SharkyClips", "Accept": "application/json"})
            # an `auth` of our own: without one requests adds a password from the user's .netrc file
            with s.get(url, timeout=TIMEOUT, allow_redirects=False, stream=True, auth=lambda r: r) as r:
                if r.status_code >= 500:
                    return False, None
                if r.status_code != 200:
                    return True, None
                raw = r.raw.read(MAX_BYTES + 1, decode_content=True)
    except (requests.RequestException, OSError, ValueError):
        return False, None
    except Exception:  # noqa: BLE001 - urllib3's own errors: never in the way of a sign-in
        return False, None
    if len(raw) > MAX_BYTES:
        return True, None
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except ValueError:
        return True, None
    state = data.get("youtube_connect") if isinstance(data, dict) else None
    return True, state if state in STATES else None


def _ask(url: str) -> tuple[bool, str | None]:
    """_fetch with one limit for all of it: a site that answers a byte at a time must not hold the button."""
    got: list[tuple[bool, str | None]] = []
    t = threading.Thread(target=lambda: got.append(_fetch(url)), name="ytdoor", daemon=True)
    t.start()
    t.join(LIMIT_S)
    return got[0] if got else (False, None)


def published() -> str | None:
    """What the website says ("full" | "open" | "verified"), None = not known."""
    url = _url()
    if not url:
        return None
    if not _lock.acquire(timeout=LIMIT_S + 0.5):
        return _seen["state"]
    try:
        now = time.monotonic()
        if _seen["asked"] and now - _seen["asked"] < (FRESH_S if _seen["ok"] else RETRY_S):
            return _seen["state"]
        ok, state = _ask(url)
        now = time.monotonic()
        if ok:
            _seen.update(state=state, good_at=now)
        elif now - _seen["good_at"] > KEEP_S:
            _seen["state"] = None
        _seen.update(asked=now, ok=ok)
        return _seen["state"]
    finally:
        _lock.release()


def known() -> str | None:
    """The last answer, without asking."""
    return _seen["state"]


def forget() -> None:
    """Tests: as if the app had just started."""
    with _lock:
        _seen.update(asked=0.0, ok=False, state=None, good_at=0.0)


def concerns_me() -> bool:
    """Only somebody new who would use the built-in Google app."""
    from . import youtube

    return not youtube.connected() and youtube.signed_out() is None and youtube.client_mode() == "shared"


def state() -> str | None:
    return published() if concerns_me() else None
