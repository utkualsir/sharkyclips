"""TikTok and Instagram Reels (1.2.18), next to YouTube.

Two ways to post, and the app always says which one is active:
  semi  (default) the clip is exported with the platform's preset into Downloads/SharkyClips, the
        caption + hashtags go to the clipboard and the platform's upload page opens: you drop the
        file in and press Post. Works for everyone, no account linking.
  api   automatic, through the official APIs, after a guided setup with YOUR OWN developer app:
        TikTok Content Posting API (Login Kit + PKCE, loopback redirect), Instagram Graph API
        (Instagram Login token "IGAA..." of a Business / Creator account on graph.instagram.com, or
        since 1.2.37 a Facebook-side token "EAA..." - Business portfolio system user, "API setup with
        unified login" - on graph.facebook.com; resumable Reels upload either way).
        Both platforms review apps first: until TikTok approves yours, its posts are private
        ("Only me"); until Meta approves yours, only the app's own accounts can post.

Tokens are kept encrypted (secretstore) in <settings>/platforms/<name>/token.enc.
Tests point the API hosts at fake servers: SHARKYCLIPS_TIKTOK_ENDPOINT / SHARKYCLIPS_IG_ENDPOINT /
SHARKYCLIPS_FB_ENDPOINT (loopback only).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Callable
from urllib.parse import urlencode, urlparse

from . import config, secretstore
from .errors import SharkyClipsError

PLATFORMS = ("youtube", "tiktok", "reels", "facebook")
PRESET = {"tiktok": "tiktok", "reels": "instagram_reels", "facebook": "instagram_reels", "youtube": "youtube_shorts"}
UPLOAD_PAGE = {"tiktok": "https://www.tiktok.com/tiktokstudio/upload",
               "reels": "https://www.instagram.com/",  # Instagram has no address for its upload window
               "facebook": "https://www.facebook.com/reels/create"}
CAPTION_MAX = {"tiktok": 2200, "reels": 2200, "facebook": 2200}
HASHTAG_MAX = {"tiktok": 10, "reels": 30, "facebook": 30}
# 1.2.106: no video.list any more: SharkyClips reads no views / likes from TikTok (and shows none)
TIKTOK_SCOPES = "user.info.basic,video.upload,video.publish"
CHUNK = 10 * 1024 * 1024
ProgressFn = Callable[[float], None]

# 1.2.50: Meta restricted the user's business account for "automation that breaks the rules"
# (Account Integrity, 2026-11-16). Every automatic call to Meta (Graph API posting, status
# polls, stats, token refresh, connecting, the Instagram look-ups of the publish queue) is OFF:
# Instagram is posted by hand from the Instagram app ("Manual mode": a reminder at the planned
# time, the video + caption ready to copy). Only a code change turns this back on (tests do).
META_AUTOMATION = False
# 1.2.50: the same care everywhere else: at most this many automatic posts a day per platform,
# and a failed automatic post is tried again by itself at most this many times.
AUTO_RETRY_MAX = 1


def meta_on() -> bool:
    """Phase 3 (1.2.103): Instagram's API may be used: the old switch (tests), SharkyClips' own app once Meta
    approved it, or (1.2.116) an account that is already connected through that app."""
    from . import official

    if META_AUTOMATION:
        return True
    if not official.enabled("reels"):
        return False
    return official.switched_on("reels") or bool((load_token("reels") or {}).get("official"))


def _endpoint(env: str, default: str) -> str:
    url = os.environ.get(env)
    if url:
        from . import official

        if not official.is_here(url):
            raise SharkyClipsError(f"{env} may only point at this computer.")
        return url.rstrip("/")
    return default


def tiktok_api() -> str:
    return _endpoint("SHARKYCLIPS_TIKTOK_ENDPOINT", "https://open.tiktokapis.com")


def tiktok_auth_url() -> str:
    return _endpoint("SHARKYCLIPS_TIKTOK_ENDPOINT", "https://www.tiktok.com")


def ig_api() -> str:
    return _endpoint("SHARKYCLIPS_IG_ENDPOINT", "https://graph.instagram.com")


def ig_upload_api() -> str:
    return _endpoint("SHARKYCLIPS_IG_ENDPOINT", "https://rupload.facebook.com")


IG_VERSION = "v21.0"
FB_VERSION = "v27.0"


def fb_api() -> str:
    return _endpoint("SHARKYCLIPS_FB_ENDPOINT", "https://graph.facebook.com")


def fb_login_host() -> str:
    return _endpoint("SHARKYCLIPS_FB_ENDPOINT", "https://www.facebook.com")


def _ig_graph(tok: dict) -> str:
    """The Graph API a saved Instagram token talks to: graph.facebook.com for a Facebook-side token
    (EAA...), graph.instagram.com for an Instagram Login token (IGAA...)."""
    if tok.get("graph") == "facebook":
        return f"{fb_api()}/{FB_VERSION}"
    return f"{ig_api()}/{IG_VERSION}"


def _ig_upload_url(tok: dict, container: str) -> str:
    version = FB_VERSION if tok.get("graph") == "facebook" else IG_VERSION
    return f"{ig_upload_api()}/ig-api-upload/{version}/{container}"


def _http():
    import requests

    return requests


def _http_ipv4():
    """A session that reaches sites over IPv4 only (an IPv4 source address can't open an IPv6 connection)."""
    import requests
    from requests.adapters import HTTPAdapter

    class _Ipv4(HTTPAdapter):
        def init_poolmanager(self, *args, **kw):
            super().init_poolmanager(*args, source_address=("0.0.0.0", 0), **kw)

    s = requests.Session()
    s.mount("https://", _Ipv4())
    return s


def folder(name: str) -> Path:
    return config.config_dir() / "platforms" / name


def _token_path(name: str) -> Path:
    return folder(name) / "token.enc"


def load_token(name: str) -> dict | None:
    return secretstore.load(_token_path(name))


def save_token(name: str, data: dict) -> None:
    folder(name).mkdir(parents=True, exist_ok=True)
    secretstore.save(_token_path(name), data)


def forget(name: str, everything: bool = True) -> None:
    """Sign out. everything=False (Disconnect in Accounts) keeps your developer app's keys, so
    Reconnect is one click."""
    if name == "tiktok":
        _tiktok_revoke()
    if name in META:
        _meta_revoke(name)
    _connect_note.pop(name, None)
    _token_path(name).unlink(missing_ok=True)
    try:  # 1.2.103: the numbers read from the platform go too (privacy policy)
        purge_stats(name, everything=True)
    except OSError:
        pass
    for f in ("avatar.jpg", "problem.json", "quota.json"):
        (folder(name) / f).unlink(missing_ok=True)
    _creator_cache.clear()
    if everything:
        (folder(name) / "app.enc").unlink(missing_ok=True)


META = ("reels", "facebook")  # one sign-in at Meta serves both


def _meta_revoke(name: str = "reels") -> None:
    """1.2.114: Disconnect also ends the access at Meta (SharkyClips' own app only). Offline: best effort.
    Instagram and Facebook share that access: it ends with the last of the two."""
    from . import official

    tok = load_token(name) or {}
    token = tok.get("user_token") or tok.get("access_token")
    other = load_token("facebook" if name == "reels" else "reels") or {}
    if not (tok.get("official") and tok.get("graph") == "facebook" and token) or not official.enabled(name) \
            or (other.get("official") and other.get("access_token")):
        return
    try:
        _http().delete(f"{fb_api()}/{FB_VERSION}/me/permissions", timeout=10, params={"access_token": token})
    except Exception:  # noqa: BLE001 - forget it locally anyway
        pass


def _tiktok_revoke() -> None:
    """Disconnect also ends the access at TikTok (not just on this computer). Offline: best effort."""
    tok, app = load_token("tiktok") or {}, load_app("tiktok") or {}
    token = tok.get("access_token")
    if not token or not app.get("client_key"):
        return
    if tok.get("official"):  # SharkyClips' own app: its secret is only at the relay
        from . import relay

        try:
            relay.ask("tiktok", "tiktok/revoke", client_key=app["client_key"], token=token)
        except SharkyClipsError:
            pass
        return
    try:
        _http().post(f"{tiktok_api()}/v2/oauth/revoke/", timeout=10, data={
            "client_key": app.get("client_key"), "client_secret": app.get("client_secret") or "", "token": token})
    except Exception:  # noqa: BLE001 - forget it locally anyway
        pass


def load_app(name: str) -> dict | None:
    app = secretstore.load(folder(name) / "app.enc")
    if app and app.get("official"):  # SharkyClips' own app: this build's ids, and what this build knows about the audit
        from . import official

        app = {**_no_secrets(app), **(official.app(name) or {}), "audited": official.audited(name)}
    return app


SECRETS = ("client_secret", "app_secret")


def _no_secrets(app: dict) -> dict:
    return {k: v for k, v in app.items() if k not in SECRETS}


def drop_old_secrets() -> None:
    """1.2.132: up to 1.2.131 the secret of SharkyClips' own Meta app was kept next to the sign-in: it goes. The secret of
    a developer app of the user's own stays (that way talks to the platform directly)."""
    for name in META + ("tiktok",):
        try:
            app = secretstore.load(folder(name) / "app.enc")
            if app and app.get("official") and any(k in app for k in SECRETS):
                save_app(name, _no_secrets(app))
        except Exception:  # noqa: BLE001 - tried again at the next start
            pass


def save_app(name: str, data: dict) -> None:
    folder(name).mkdir(parents=True, exist_ok=True)
    secretstore.save(folder(name) / "app.enc", data)


# ===================================================================== status / mode


def connected(name: str) -> bool:
    tok = load_token(name)
    return bool(tok and tok.get("access_token"))


_assist_cache: dict[str, float | bool] = {"at": 0.0, "ok": False}


def assist_available() -> bool:
    """1.2.70: a browser the assisted upload can fill in is installed (cached for a minute)."""
    import os

    if os.environ.get("SHARKYCLIPS_ASSIST_DEFAULT") == "semi" and not os.environ.get("SHARKYCLIPS_ASSIST_BROWSER"):
        return False  # tests: no real browser unless a test brings its own
    now = time.time()
    if now - float(_assist_cache["at"]) > 60:
        from . import assist

        # #45: any installed browser that can fill counts (before: only the picked one, so a default
        # Firefox hid an installed Chrome / Opera GX and the mode said "needs Chrome, Edge, ...")
        p = assist.pick()
        ok = bool(p) and assist.can_fill(p[0]) or any(assist.can_fill(k) for k in assist.installed())
        _assist_cache.update(at=now, ok=ok)
    return bool(_assist_cache["ok"])


def helper_ready() -> bool:
    """The browser the assisted upload would open really has the SharkyClips Helper: it loads it by itself
    (Edge, Opera, Brave) or the Helper has already spoken from it (Chrome, once loaded by hand)."""
    from . import assist

    p = assist.pick()
    return bool(p) and assist.has_helper(p[0])


def mode(name: str) -> str:
    """'api' only when automatic posting is on AND the token works (connected, not signed out);
    1.2.70 'assist' (the default for TikTok, an option for Instagram): SharkyClips fills in the
    upload page in your browser and you click Post; else 'semi' (by hand)."""
    if name == "youtube":
        return "api"
    if official_connected(name) and not _key_first(name):  # 1.2.103: connected through SharkyClips' own approved app
        return "api"
    return _own_mode(name)


def _own_mode(name: str) -> str:
    from . import services

    if services.ready(name):  # 1.2.119: your own free key at Zernio / Upload-Post (a working own developer app goes first)
        own_app = hand_mode(name) == "api" and not (load_token(name) or {}).get("official")
        return "api" if own_app else "service"
    return hand_mode(name)


def _key_first(name: str) -> bool:
    """1.2.132: until TikTok's audit our own connection only sends drafts. Somebody whose own key already posts TikTok
    clips keeps exactly that."""
    from . import official, services

    return name == "tiktok" and not official.audited(name) and services.ready(name)


def _drafts_only() -> PlatformError:
    return PlatformError("TikTok only takes drafts from SharkyClips for now.", "Share the clip again: it goes to your TikTok inbox.",
                         "tiktok", "drafts_only", "fatal")


def tiktok_drafts_only() -> bool:
    """1.2.132: connected through SharkyClips' own TikTok app, and TikTok hasn't audited its posting yet: every clip goes
    as a draft, whatever a setting, an old plan or a request says (tiktok_init is the last door)."""
    from . import official

    return bool((load_token("tiktok") or {}).get("official")) and not official.audited("tiktok")


def hand_mode(name: str) -> str:
    """The way without SharkyClips' own connection and without a service key: what mode() falls back to."""
    if name == "facebook":
        return "semi"
    want = (config.get("platform_modes") or {}).get(name)
    if want is None:  # 1.2.70 TikTok, 1.2.103 Instagram too: nothing picked yet: the page opens filled in
        want = "assist"
    if want == "assist":
        # 1.2.116: only with a Helper that really answered from that browser. Without it the page opened empty
        # and nobody filled it in: then the helped way (file + texts + page, web/helped.py) is used
        return "assist" if assist_available() and helper_ready() else "semi"
    if name == "reels" and not meta_on():
        return "semi"  # 1.2.50: Manual mode, always
    if name == "tiktok" and want == "browser":  # 1.2.42: TikTok Studio in SharkyClips' own browser
        from . import tiktok_browser

        return "browser" if tiktok_browser.ready() else "semi"
    if want != "api" or not connected(name):
        return "semi"
    return "semi" if (problem(name) or {}).get("kind") == "signed_out" else "api"


def official_connected(name: str) -> bool:
    """1.2.103: connected through SharkyClips' own app, its switch is on and the sign-in still works."""
    from . import official

    if name not in official.PLATFORMS or not official.enabled(name):
        return False
    tok = load_token(name) or {}
    if not tok.get("access_token") or not tok.get("official"):
        return False
    return (problem(name) or {}).get("kind") != "signed_out"


def official_start(name: str, port: int) -> str:
    """1.2.103 one-click "Connect": the platform's own sign-in page with SharkyClips' app (PKCE for
    TikTok). The browser comes back to the callback route, which finishes the sign-in."""
    from . import official

    if not official.enabled(name):
        raise SharkyClipsError("This platform can't be connected yet.",
                               "When you share, its upload page opens ready for you.")
    from . import relay

    keys = official.app(name) or {}
    _connect_note.pop(name, None)
    relay.check(name, keys["client_key" if name == "tiktok" else "app_id"])  # not there: said before you allow anything
    # what is saved now (a developer app of your own, too) is only replaced once the new sign-in worked
    if name == "tiktok":
        return _tiktok_sign_in(keys["client_key"], port, {**keys, "official": True})
    state = f"{int(port)}.{secrets.token_urlsafe(16)}"  # the website's page reads the port from the state
    redirect = official.relay()
    with _plock:
        _pending["ig"] = {"state": state, "redirect": redirect, "at": time.time(), "official": True, "for": name}
        _connect_note.pop(name, None)
    # 1.2.114 Unified Login: the permissions live in the configuration (config_id), never in a scope
    q = {"client_id": keys["app_id"], "config_id": keys["config_id"], "redirect_uri": redirect,
         "response_type": "code", "state": state}
    return f"{fb_login_host()}/dialog/oauth?{urlencode(q)}"


# 1.2.116: how the last Connect at Meta ended, for the waiting Settings page: {platform: {"code", "message", "hint"}}
_connect_note: dict[str, dict] = {}
_APPROVAL = {
    "en": ("Waiting for Meta's approval: helped sharing is used until then.",
           "SharkyClips copies the text, shows the video and opens the upload page. You drop the video in and press Share."),
    "tr": ("Meta onayı bekleniyor, yardımlı paylaşım kullanılıyor.",
           "SharkyClips metni kopyalar, videoyu gösterir ve yükleme sayfasını açar. Siz videoyu sürükleyip Paylaş'a basarsınız."),
    "es": ("Esperando la aprobación de Meta: mientras tanto se usa el envío con ayuda.",
           "SharkyClips copia el texto, muestra el video y abre la página de subida. Tú arrastras el video y pulsas Compartir."),
    "pt": ("Aguardando a aprovação da Meta: até lá, o compartilhamento com ajuda é usado.",
           "O SharkyClips copia o texto, mostra o vídeo e abre a página de envio. Você arrasta o vídeo e toca em Compartilhar."),
    "de": ("Wartet auf die Freigabe von Meta: bis dahin wird mit Hilfe geteilt.",
           "SharkyClips kopiert den Text, zeigt das Video und öffnet die Upload-Seite. Du ziehst das Video hinein und klickst auf Teilen."),
    "fr": ("En attente de l'accord de Meta : en attendant, le partage guidé est utilisé.",
           "SharkyClips copie le texte, montre la vidéo et ouvre la page d'envoi. Tu fais glisser la vidéo et tu cliques sur Partager."),
    "hu": ("A Meta jóváhagyására várunk: addig segített megosztás működik.",
           "A SharkyClips kimásolja a szöveget, megmutatja a videót és megnyitja a feltöltő oldalt. Te behúzod a videót, és megosztod."),
    "ru": ("Ждём одобрения Meta: пока используется публикация с помощью.",
           "SharkyClips копирует текст, показывает видео и открывает страницу загрузки. Вы перетаскиваете видео и нажимаете «Поделиться»."),
    "ar": ("بانتظار موافقة Meta: تُستخدم المشاركة بمساعدة حتى ذلك الحين.",
           "ينسخ SharkyClips النص ويعرض الفيديو ويفتح صفحة الرفع. اسحب الفيديو إليها ثم اضغط على مشاركة."),
    "zh": ("正在等待 Meta 批准：在此之前使用辅助分享。",
           "SharkyClips 会复制文字、显示视频并打开上传页面。你把视频拖进去，然后点击分享。"),
    "ja": ("Meta の承認待ちです。それまではサポート付きの共有を使います。",
           "SharkyClips が文章をコピーし、動画を表示して、アップロードページを開きます。動画をドラッグして「シェア」を押してください。"),
    "pl": ("Czekamy na zgodę Meta: do tego czasu działa udostępnianie z pomocą.",
           "SharkyClips kopiuje tekst, pokazuje film i otwiera stronę wysyłania. Przeciągasz film i klikasz Udostępnij."),
}


def approval_error() -> SharkyClipsError:
    lang = str(config.get("ui_language") or "en")
    return SharkyClipsError(*(_APPROVAL.get(lang) or _APPROVAL["en"]), code="approval")


def tiktok_failed(exc: SharkyClipsError | None = None, denied: bool = False) -> None:
    """1.2.132: a Connect at TikTok ended without an account: remembered for the waiting Settings page."""
    _connect_note["tiktok"] = {"code": "denied" if denied else getattr(exc, "code", None) or "error",
                               "message": exc.message if exc else None, "hint": exc.hint if exc else None}


def connect_failed(exc: SharkyClipsError | None = None, denied: bool = False) -> SharkyClipsError | None:
    """A Connect at Meta ended without an account: remembered for the waiting Settings page. Before the approval
    Meta refuses everybody without a role on the app; that refusal is told as what it is."""
    from . import official

    with _plock:
        name = (_pending.get("ig") or {}).get("for") or _last_for.get("name") or "reels"
    refused = exc is None or getattr(exc, "kind", None) in ("auth", "account", "fatal")
    if not denied and refused and getattr(exc, "code", None) != "relay" and not official.switched_on(name):
        exc = approval_error()
    _connect_note[name] = {"code": "denied" if denied else getattr(exc, "code", None) or "error",
                           "message": exc.message if exc else None, "hint": exc.hint if exc else None}
    return exc


def simple(name: str) -> dict:
    """1.2.103 Settings: just "Connected" / "Not connected" and whether a Connect button makes sense."""
    from . import official, services

    if name == "youtube":
        from . import youtube

        st = youtube.status()
        conn = bool(st["connected"])
        ch = st.get("channel") if isinstance(st.get("channel"), dict) else {}
        return {"platform": "youtube", "connected": conn,
                "reconnect": bool(not conn and st.get("signed_out")), "can_connect": True,
                "account": (ch.get("title") or None) if conn else None,
                "avatar": bool(conn and ch.get("thumbnail")), "connected_at": st.get("connected_at") if conn else None}
    on = official.enabled(name)
    conn = official_connected(name)
    tok = load_token(name) or {}
    lost = on and bool(tok.get("official")) and not conn
    own = services.account(name) if mode(name) == "service" else None  # 1.2.119: your own key
    if own:
        conn = False
    if name == "tiktok" and not conn and not own and mode(name) == "api":  # your own developer app does it
        conn, on, lost = True, False, False
    return {"platform": name, "connected": conn, "reconnect": lost,
            # 1.2.132: your key posts to TikTok already, our own connection would only send drafts: nothing to press
            "can_connect": on and not (own and _key_first(name)),
            "drafts_only": name == "tiktok" and not official.audited(name) and on and not own,
            "approved": official.switched_on(name), "note": None if conn else _connect_note.get(name),
            "service": services.SERVICES[services.OF[name]]["name"] if own else None, "service_account": own["name"] if own else None,
            "filled_page": not conn and mode(name) == "assist", **(_who(name, tok) if conn else {"account": None, "avatar": False,
                                                                       "connected_at": None})}


def _who(name: str, tok: dict) -> dict:
    """Which account is connected (name + picture): shown in Settings and before sharing (1.2.105)."""
    handle = None if name == "facebook" else tok.get("handle") or (tok.get("account") if name == "reels" else None)
    return {"account": f"@{str(handle).lstrip('@')}" if handle else tok.get("account"),
            "avatar": avatar_path(name).is_file(), "connected_at": tok.get("connected_at") or tok.get("saved_at")}


def status(name: str) -> dict:
    tok = load_token(name) or {}
    app = load_app(name) or {}
    out = {"platform": name, "mode": mode(name), "connected": bool(tok.get("access_token")),
           "account": tok.get("account"), "audited": bool(app.get("audited")),
           "has_app": bool(app.get("client_key") or app.get("app_id") or name == "reels"),
           "upload_page": UPLOAD_PAGE.get(name), "preset": PRESET[name]}
    if name == "tiktok":
        out["privacy_note"] = "self_only" if not app.get("audited") else None
    if name == "reels":
        out["privacy_note"] = "app_review" if not app.get("audited") else None
        out["expires_at"] = tok.get("expires_at")
        out["meta_off"] = not meta_on()
    return out


def set_mode(name: str, value: str) -> dict:
    if name not in ("tiktok", "reels") or value not in ("semi", "api", "browser", "assist") or             (value == "browser" and name != "tiktok"):
        raise SharkyClipsError("Unknown platform or mode.")
    if value == "assist" and not assist_available():
        raise SharkyClipsError("The assisted upload needs Google Chrome, Microsoft Edge, Opera, Opera GX, Brave or Vivaldi.",
                               "Install one of them, or keep posting by hand.")
    if value == "browser":
        from . import tiktok_browser

        if not tiktok_browser.logged_in():
            raise SharkyClipsError("Log in to TikTok first.", "Settings > Accounts > TikTok > Log in to TikTok.",
                user_fix=True)
    if name == "reels" and value == "api" and not meta_on():
        raise SharkyClipsError("Automatic Instagram posting is switched off.",
                               "Meta restricted the account for automation: Instagram stays in Manual mode "
                               "(SharkyClips reminds you, you post from the Instagram app).")
    if value == "api" and not connected(name):
        raise SharkyClipsError("Connect the account first.", "Follow the guided setup, or keep the semi-automatic mode.",
            code="not_connected")
    modes = dict(config.get("platform_modes") or {})
    modes[name] = value
    config.update(platform_modes=modes)
    return status(name)


def set_audited(name: str, audited: bool) -> dict:
    app = load_app(name) or {}
    if app.get("official"):
        raise SharkyClipsError("SharkyClips' own app can't be changed here.")
    app["audited"] = bool(audited)
    save_app(name, app)
    return status(name)


# ===================================================================== captions


SHORTS_TAG = re.compile(r"\s*#(?:youtube)?shorts?(?![\w])", re.I)


def caption(platform: str, title: str, description: str, hashtags: list[str], note: str | None = None,
            socials: str = "", lang: str | None = None, natural: bool = False, whole: bool = False) -> str:
    """Title + the first line of the description (+ `note`, e.g. the AI-voice line) + hashtags
    + the channel's socials block, within the platform's limits. The note is never cut off; a
    tight caption drops socials lines from the bottom (a link is never cut), then shortens the body.
    `whole` (1.2.118, videos from photos): the whole description, the business' phone number is in its last lines."""
    from .youtube import _has_swear, censor_text

    title, description = censor_text(title, None), censor_text(description, None)
    hashtags = [h for h in hashtags if not _has_swear(str(h), None)]
    if platform != "youtube":  # polish-1: "#Shorts" is a YouTube tag; never on TikTok / Instagram
        title = SHORTS_TAG.sub("", title).strip()
        description = SHORTS_TAG.sub("", description).strip()
        hashtags = [h for h in hashtags if not SHORTS_TAG.fullmatch("#" + str(h).lstrip("#").strip())]
    tags = []
    for h in hashtags:
        h = "#" + str(h).lstrip("#").strip()
        if len(h) > 1 and h.lower() not in (t.lower() for t in tags):
            tags.append(h)
    tags = tags[: HASHTAG_MAX.get(platform, 10)]
    first = next((ln.strip() for ln in (description or "").splitlines()
                  if ln.strip() and not ln.strip().startswith("#")), "")
    if whole:
        first = "\n".join(ln.strip() for ln in (description or "").splitlines() if not ln.strip().startswith("#")).strip()
    if natural and platform in ("tiktok", "reels"):
        # 1.2.104: hook first line, ~100-150 characters, 3-5 specific hashtags (titles.platformtext)
        from .titles import platformtext

        tags = ["#" + t for t in platformtext.social_hashtags(tags, platform, lang)]
        body = platformtext.social_body(title.strip(), first, len(" ".join(tags)), platform, lang)
    else:
        body = title.strip()
        if first and first.lower() != body.lower():
            body += "\n\n" + first
    extra = f"\n\n{note.strip()}" if note and note.strip() else ""
    tail = ("\n\n" + " ".join(tags)) if tags else ""
    limit = CAPTION_MAX.get(platform, 2200)
    block = ""
    if socials and socials.strip():
        from .edit import brand

        block = brand.fit_block(socials.strip(), limit - len((body + extra + tail).strip()) - 2)
    text = (body + extra + tail + (f"\n\n{block}" if block else "")).strip()
    if len(text) > limit:
        text = body[: max(0, limit - len(extra) - len(tail) - 1)].rstrip() + "…" + extra + tail
    return text


# ===================================================================== TikTok


_pending: dict[str, dict] = {}
_plock = threading.Lock()


def tiktok_redirect(port: int) -> str:
    return f"http://127.0.0.1:{port}/api/platforms/tiktok/callback"


def tiktok_start(client_key: str, client_secret: str, port: int) -> str:
    """The user's own developer app: keep it and return the TikTok sign-in URL (PKCE)."""
    client_key, client_secret = client_key.strip(), client_secret.strip()
    saved = load_app("tiktok") or {}
    if not client_key and not client_secret and saved.get("client_secret"):  # Reconnect: the saved app
        client_key, client_secret = saved["client_key"], saved["client_secret"]
    if not client_key or not client_secret:
        raise SharkyClipsError("Enter the Client key and Client secret of your TikTok app.",
                               "developers.tiktok.com -> Manage apps -> your app -> Credentials.", user_fix=True)
    was_ours = bool(saved.get("official"))
    app = {"client_key": client_key, "client_secret": client_secret, "audited": bool(saved.get("audited")) and not was_ours}
    if not (was_ours and connected("tiktok")):  # else kept with the new sign-in: the running connection needs its own app
        save_app("tiktok", app)
    return _tiktok_sign_in(client_key, port, app)


def _tiktok_sign_in(client_key: str, port: int, app: dict) -> str:
    """TikTok's sign-in page; `app` is saved when it worked."""
    verifier = secrets.token_urlsafe(48)
    # hex, not the usual base64url: "You must use hex encoding of SHA256" (TikTok, Login Kit for Desktop). With base64url
    # the permission page still opens, and TikTok refuses only afterwards (found with the real Sandbox, 2026-12-25)
    challenge = hashlib.sha256(verifier.encode()).hexdigest()
    state = secrets.token_urlsafe(16)
    with _plock:
        _pending.clear()
        _pending[state] = {"verifier": verifier, "redirect": tiktok_redirect(port), "at": time.time(), "app": app}
    q = {"client_key": client_key, "scope": TIKTOK_SCOPES, "response_type": "code",
         "redirect_uri": tiktok_redirect(port), "state": state, "code_challenge": challenge,
         "code_challenge_method": "S256"}
    return f"{tiktok_auth_url()}/v2/auth/authorize/?{urlencode(q)}"


def tiktok_finish(code: str, state: str) -> dict:
    with _plock:
        p = _pending.pop(state, None)
    if p is None or time.time() - p["at"] > 900:
        raise SharkyClipsError("This TikTok sign-in expired.", "Start the connection again.", user_fix=True)
    app = p["app"]
    if app.get("official"):  # 1.2.132: the relay adds our app's secret
        from . import official, relay

        r = relay.ask("tiktok", "tiktok/token", client_key=app["client_key"], code=code, redirect_uri=p["redirect"],
                      code_verifier=p["verifier"])
        tok = _tiktok_json(r, "sign-in")
        if not official.audited("tiktok") and "video.upload" not in str(tok.get("scope") or "").split(","):
            try:  # drafts are all we may send, and this sign-in may not: it isn't kept, here or at TikTok
                relay.ask("tiktok", "tiktok/revoke", client_key=app["client_key"], token=tok["access_token"])
            except SharkyClipsError:
                pass
            raise SharkyClipsError("TikTok is only connected when SharkyClips may send drafts.",
                                   "Press Connect again and leave every switch on TikTok's page on.")
    else:
        r = _http().post(f"{tiktok_api()}/v2/oauth/token/", timeout=30, data={
            "client_key": app.get("client_key"), "client_secret": app.get("client_secret"), "code": code,
            "grant_type": "authorization_code", "redirect_uri": p["redirect"], "code_verifier": p["verifier"]})
        tok = _tiktok_json(r, "sign-in")
    with _refresh_lock:
        save_app("tiktok", app)
        _save_tiktok_token(tok, official=bool(app.get("official")))
    try:
        info = tiktok_call("GET", "/v2/user/info/?fields=open_id,display_name,avatar_url")
        user = (info.get("data") or {}).get("user") or {}
        name = user.get("display_name")
        save_avatar("tiktok", user.get("avatar_url"))
    except SharkyClipsError:
        name = None
    t = load_token("tiktok") or {}
    t["account"] = name
    t["connected_at"] = time.time()
    save_token("tiktok", t)
    note_problem("tiktok", None)
    _connect_note.pop("tiktok", None)
    _creator_cache.clear()
    if not tiktok_drafts_only():  # 1.2.132: that is video.publish, which isn't used before TikTok's audit
        try:
            tiktok_creator_info(fresh=True)  # handle + avatar
        except SharkyClipsError:
            pass
    return status("tiktok")


def _save_tiktok_token(tok: dict, **more) -> None:
    if not tok.get("access_token"):  # an answer without a token is no answer
        raise PlatformError("TikTok didn't answer as expected.", "Try again in a few minutes.", "tiktok", "no_token",
                            "transient", 60.0)
    now = time.time()
    old = load_token("tiktok") or {}
    if tok.get("open_id") and old.get("open_id") != tok["open_id"]:  # another account (or another app): nothing of the old one stays
        old.pop("handle", None)
        old.pop("account", None)
    save_token("tiktok", {**old, **more, "lifetime": float(tok.get("expires_in") or 86400), "access_token": tok["access_token"],
                          "refresh_token": tok.get("refresh_token") or old.get("refresh_token"),
                          "expires_at": now + float(tok.get("expires_in") or 86400),
                          "refresh_expires_at": now + float(tok.get("refresh_expires_in") or 31536000),
                          "scope": tok.get("scope") or old.get("scope") or "", "open_id": tok.get("open_id") or old.get("open_id")})


def _tiktok_json(r, what: str) -> dict:
    try:
        d = r.json()
    except ValueError:
        d = {}
    err = d.get("error")
    if isinstance(err, dict):
        code, msg = err.get("code"), err.get("message")
    else:
        code, msg = err, d.get("error_description")
    if r.status_code >= 400 or (code and code != "ok"):
        raise api_error("tiktok", f"TikTok refused the {what}: {msg or code or r.status_code}.",
                        _tiktok_hint(str(code)), str(code or r.status_code), r.status_code)
    return d


# TikTok: "a user can have at most 5 uploads in any 24-hour period that they haven't yet posted"
DRAFTS_FULL = ("Five drafts are already waiting in your TikTok inbox.",
               "Post or delete one of them in the TikTok app, then share again.")


def _tiktok_hint(code: str) -> str | None:
    return {
        "access_token_invalid": "Connect TikTok again in Settings.",
        "scope_not_authorized": "Your TikTok app needs the Content Posting API with video.publish: add it in the developer portal.",
        "unaudited_client_can_only_post_to_private_accounts": "Until TikTok reviews your app, set your TikTok account to private or use the semi-automatic mode.",
        "spam_risk_too_many_posts": "TikTok's daily posting limit is reached: try again tomorrow.",
        "spam_risk_too_many_pending_share": DRAFTS_FULL[1],
        "rate_limit_exceeded": "Too many requests: wait a minute and try again.",
        "invalid_grant": "Connect TikTok again in Settings.",
        "reached_active_user_cap": "TikTok lets an app that isn't reviewed yet post for 5 accounts a day: try again tomorrow.",
        "privacy_level_option_mismatch": "Pick who can see the video again: TikTok changed the choices.",
        "access_token_expired": "Connect TikTok again in Settings.",
        "url_ownership_unverified": None,
    }.get(code)


def _tiktok_access() -> str:
    tok = load_token("tiktok")
    if not tok or not tok.get("access_token"):
        raise SharkyClipsError("TikTok isn't connected.", "Connect it in Settings, or use the semi-automatic mode.",
            code="not_connected")
    left = tok.get("expires_at", 0) - time.time()
    if left < 120:
        try:
            refresh_tiktok(tok["access_token"])
        except SharkyClipsError as exc:
            if getattr(exc, "code", None) != "relay" or left < 10:
                raise
            return tok["access_token"]  # the relay isn't there: this one still works for a moment
        tok = load_token("tiktok") or {}
        if not tok.get("access_token"):  # disconnected meanwhile
            raise SharkyClipsError("TikTok isn't connected.", "Connect it in Settings, or use the semi-automatic mode.",
                code="not_connected")
    return tok["access_token"]


_refresh_lock = threading.RLock()


def refresh_tiktok(old: str | None = None) -> None:
    """New access token from the refresh token (TikTok, Dec 2026: 2 h access, 180 days refresh). The refresh token changes
    every time and the old one is dead then, so only one renewal runs at a time. old: the access token that didn't work;
    when another thread has renewed it meanwhile there is nothing left to do."""
    asked = time.time()
    with _refresh_lock:
        tok = load_token("tiktok") or {}
        if old and tok.get("access_token") and tok.get("expires_at", 0) - time.time() > 120 \
                and (tok["access_token"] != old or float(tok.get("renewed_at") or 0) >= asked):
            return
        _refresh_tiktok(tok)


def _refresh_tiktok(tok: dict) -> None:
    app = load_app("tiktok") or {}
    try:
        if tok.get("official"):
            from . import relay

            r = relay.ask("tiktok", "tiktok/refresh", client_key=app.get("client_key"), refresh_token=tok.get("refresh_token"))
        else:
            r = _http().post(f"{tiktok_api()}/v2/oauth/token/", timeout=30, data={
                "client_key": app.get("client_key"), "client_secret": app.get("client_secret"),
                "grant_type": "refresh_token", "refresh_token": tok.get("refresh_token")})
        new = _tiktok_json(r, "refresh")
        if not (load_token("tiktok") or {}).get("access_token"):
            return  # disconnected while TikTok answered: it stays disconnected
        _save_tiktok_token(new, renewed_at=time.time())
        note_problem("tiktok", None)
    except SharkyClipsError as exc:
        if getattr(exc, "code", "") in ("invalid_grant", "access_token_invalid", "400", "401"):
            note_problem("tiktok", "signed_out", exc.message)
        raise


def tiktok_call(method: str, path: str, body: dict | None = None) -> dict:
    """One API call; an access token TikTok says is invalid / expired is refreshed once."""
    for attempt in (1, 2):
        access = _tiktok_access()
        if path == "/v2/post/publish/video/init/" and tiktok_drafts_only():  # connected again while this waited for its token
            raise _drafts_only()
        r = _http().request(method, f"{tiktok_api()}{path}", timeout=60, json=body,
                            headers={"Authorization": f"Bearer {access}",
                                     "Content-Type": "application/json; charset=UTF-8"})
        try:
            return _tiktok_json(r, "request")
        except SharkyClipsError as exc:
            if attempt == 1 and getattr(exc, "code", "") in ("access_token_invalid", "access_token_expired"):
                refresh_tiktok(access)
                continue
            raise
    raise SharkyClipsError("TikTok request failed.")


def tiktok_post(file: Path, text: str, on_progress: ProgressFn | None = None,
                poll: float = 3.0, cancel: threading.Event | None = None, ai_label: bool = False) -> dict:
    """Direct Post (FILE_UPLOAD) -> {"publish_id", "status", "privacy"}. Private until audited.
    ai_label: TikTok's "AI-generated content" label (post_info.is_aigc, 1.2.20)."""
    if tiktok_drafts_only():  # 1.2.132: into the inbox, the last step is the user's
        up = tiktok_init(file, None)
        tiktok_send(file, up, lambda f: on_progress and on_progress(0.9 * f), cancel)
        return {"publish_id": up["publish_id"], "status": "drafted", "privacy": None, "drafted_at": time.time()}
    info = tiktok_call("POST", "/v2/post/publish/creator_info/query/")
    opts = (info.get("data") or {}).get("privacy_level_options") or ["SELF_ONLY"]
    audited = bool((load_app("tiktok") or {}).get("audited"))
    privacy = "PUBLIC_TO_EVERYONE" if audited and "PUBLIC_TO_EVERYONE" in opts else "SELF_ONLY"
    if privacy not in opts:
        privacy = opts[0]
    size = file.stat().st_size
    chunk = size if size <= 64 * 1024 * 1024 else CHUNK
    count = max(1, size // chunk)
    post_info = {"title": text[:2200], "privacy_level": privacy, "disable_comment": False,
                 "disable_duet": False, "disable_stitch": False}
    if ai_label:
        post_info["is_aigc"] = True
    init = tiktok_call("POST", "/v2/post/publish/video/init/", {
        "post_info": post_info,
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}})
    data = init.get("data") or {}
    url, pid = data.get("upload_url"), data.get("publish_id")
    if not url or not pid:
        raise SharkyClipsError("TikTok didn't give an upload address.", "Try again later.")
    with open(file, "rb") as f:
        for i in range(count):
            a = i * chunk
            b = size - 1 if i == count - 1 else a + chunk - 1
            f.seek(a)
            part = f.read(b - a + 1)
            r = _http().put(url, data=part, timeout=300, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(part)),
                "Content-Range": f"bytes {a}-{b}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise SharkyClipsError(f"TikTok stopped the upload ({r.status_code}).", "Try again later.")
            if on_progress:
                on_progress(0.9 * (b + 1) / size)
    end = time.time() + 600
    while time.time() < end:
        if cancel is not None and cancel.is_set():
            break
        st = tiktok_call("POST", "/v2/post/publish/status/fetch/", {"publish_id": pid})
        s = (st.get("data") or {}).get("status")
        if s in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
            if on_progress:
                on_progress(1.0)
            return {"publish_id": pid, "status": "published", "privacy": privacy.lower()}
        if s == "FAILED":
            reason = (st.get("data") or {}).get("fail_reason") or "unknown"
            raise SharkyClipsError(f"TikTok couldn't publish the video ({reason}).", _tiktok_hint(reason))
        time.sleep(poll)
    return {"publish_id": pid, "status": "processing", "privacy": privacy.lower()}


# ===================================================================== Instagram


_IG_TEXT = {
    "en": {"bad_token": ("Meta didn't accept this access token.",
                         "Copy it again in full (it starts with EAA or IGAA) and paste it as it is."),
           "no_account": ("This token doesn't reach any Instagram professional account.",
                          "Business settings → System users → assign the Instagram account (full control), then "
                          "generate the token again with instagram_basic and instagram_content_publish."),
           "wrong_account": ("This token belongs to another account: it can't post to {account}.",
                             "Generate the token for {account} (business portfolio → system user → assigned "
                             "assets), or leave the account field empty to connect the token's own account."),
           "no_publish": ("This token sees {account} but isn't allowed to post to it.",
                          "Generate the token again with instagram_content_publish (and instagram_manage_insights "
                          "for views).")},
    "tr": {"bad_token": ("Meta bu erişim token'ını kabul etmedi.",
                         "Token'ı baştan sona yeniden kopyalayın (EAA veya IGAA ile başlar) ve olduğu gibi yapıştırın."),
           "no_account": ("Bu token hiçbir Instagram profesyonel hesabına erişemiyor.",
                          "İşletme ayarları → Sistem kullanıcıları → Instagram hesabını atayın (tam kontrol), sonra "
                          "token'ı instagram_basic ve instagram_content_publish izinleriyle yeniden oluşturun."),
           "wrong_account": ("Bu token başka bir hesaba ait: {account} hesabına paylaşım yapamaz.",
                             "Token'ı {account} için oluşturun (işletme portföyü → sistem kullanıcısı → atanan "
                             "varlıklar) ya da hesap alanını boş bırakın, token'ın kendi hesabı bağlansın."),
           "no_publish": ("Bu token {account} hesabını görüyor ama paylaşım iznine sahip değil.",
                          "Token'ı instagram_content_publish izniyle yeniden oluşturun (görüntülenmeler için "
                          "instagram_manage_insights da ekleyin).")},
    "de": {"bad_token": ("Meta hat dieses Zugriffstoken nicht angenommen.",
                         "Kopiere es noch einmal vollständig (es beginnt mit EAA oder IGAA) und füge es unverändert ein."),
           "no_account": ("Dieses Token erreicht kein professionelles Instagram-Konto.",
                          "Unternehmenseinstellungen → Systemnutzer → Instagram-Konto zuweisen (volle Kontrolle), "
                          "dann das Token mit instagram_basic und instagram_content_publish neu erstellen."),
           "wrong_account": ("Dieses Token gehört zu einem anderen Konto: es kann nicht auf {account} posten.",
                             "Erstelle das Token für {account} oder lass das Kontofeld leer, um das Konto des "
                             "Tokens zu verbinden."),
           "no_publish": ("Dieses Token sieht {account}, darf dort aber nicht posten.",
                          "Erstelle das Token mit instagram_content_publish neu (und instagram_manage_insights "
                          "für Aufrufe).")},
    "hu": {"bad_token": ("A Meta nem fogadta el ezt a hozzáférési tokent.",
                         "Másold ki újra teljes egészében (EAA vagy IGAA az eleje), és illeszd be változatlanul."),
           "no_account": ("Ez a token egyetlen Instagram szakmai fiókot sem ér el.",
                          "Vállalati beállítások → Rendszerfelhasználók → rendeld hozzá az Instagram-fiókot (teljes "
                          "hozzáférés), majd hozd létre újra a tokent instagram_basic és instagram_content_publish "
                          "engedéllyel."),
           "wrong_account": ("Ez a token egy másik fiókhoz tartozik: nem tud posztolni ide: {account}.",
                             "Hozd létre a tokent ehhez: {account}, vagy hagyd üresen a fiók mezőt, hogy a token "
                             "saját fiókja kapcsolódjon."),
           "no_publish": ("Ez a token látja ezt: {account}, de nem posztolhat oda.",
                          "Hozd létre újra a tokent instagram_content_publish engedéllyel (a megtekintésekhez "
                          "instagram_manage_insights is kell).")},
    "pl": {"bad_token": ("Meta nie przyjęła tego tokenu dostępu.",
                         "Skopiuj go jeszcze raz w całości (zaczyna się od EAA lub IGAA) i wklej bez zmian."),
           "no_account": ("Ten token nie ma dostępu do żadnego profesjonalnego konta Instagram.",
                          "Ustawienia firmy → Użytkownicy systemowi → przypisz konto Instagram (pełny dostęp), "
                          "a potem utwórz token jeszcze raz z uprawnieniami instagram_basic i "
                          "instagram_content_publish."),
           "wrong_account": ("Ten token należy do innego konta: nie może publikować na {account}.",
                             "Utwórz token dla {account} albo zostaw pole konta puste, aby połączyć własne konto "
                             "tokenu."),
           "no_publish": ("Ten token widzi {account}, ale nie może tam publikować.",
                          "Utwórz token jeszcze raz z uprawnieniem instagram_content_publish (do wyświetleń "
                          "potrzebne jest też instagram_manage_insights).")},
    "ru": {"bad_token": ("Meta не приняла этот токен доступа.",
                         "Скопируйте его ещё раз целиком (он начинается с EAA или IGAA) и вставьте как есть."),
           "no_account": ("Этот токен не даёт доступа ни к одному профессиональному аккаунту Instagram.",
                          "Настройки компании → Системные пользователи → назначьте аккаунт Instagram (полный "
                          "доступ), затем создайте токен заново с instagram_basic и instagram_content_publish."),
           "wrong_account": ("Этот токен принадлежит другому аккаунту: он не может публиковать в {account}.",
                             "Создайте токен для {account} или оставьте поле аккаунта пустым, чтобы подключить "
                             "аккаунт самого токена."),
           "no_publish": ("Этот токен видит {account}, но не может публиковать.",
                          "Создайте токен заново с instagram_content_publish (и instagram_manage_insights для "
                          "просмотров).")},
    "ar": {"bad_token": ("لم تقبل Meta رمز الوصول هذا.",
                         "انسخه مرة أخرى كاملًا (يبدأ بـ EAA أو IGAA) والصقه كما هو."),
           "no_account": ("هذا الرمز لا يصل إلى أي حساب Instagram احترافي.",
                          "إعدادات الأعمال ← مستخدمو النظام ← عيّن حساب Instagram (تحكم كامل)، ثم أنشئ الرمز من "
                          "جديد مع instagram_basic و instagram_content_publish."),
           "wrong_account": ("هذا الرمز يخص حسابًا آخر: لا يمكنه النشر على {account}.",
                             "أنشئ الرمز لـ {account}، أو اترك حقل الحساب فارغًا لربط حساب الرمز نفسه."),
           "no_publish": ("هذا الرمز يرى {account} لكنه لا يملك إذن النشر.",
                          "أنشئ الرمز من جديد مع instagram_content_publish (و instagram_manage_insights للمشاهدات).")},
    "zh": {"bad_token": ("Meta 不接受这个访问令牌。",
                         "请重新完整复制（以 EAA 或 IGAA 开头）并原样粘贴。"),
           "no_account": ("这个令牌无法访问任何 Instagram 专业账号。",
                          "商务设置 → 系统用户 → 分配该 Instagram 账号（完全控制），然后用 instagram_basic 和 "
                          "instagram_content_publish 重新生成令牌。"),
           "wrong_account": ("这个令牌属于另一个账号：不能发布到 {account}。",
                             "为 {account} 生成令牌，或把账号栏留空以连接令牌自己的账号。"),
           "no_publish": ("这个令牌能看到 {account}，但没有发布权限。",
                          "用 instagram_content_publish 重新生成令牌（查看次数还需 instagram_manage_insights）。")},
}


# 1.2.114: the same two problems after the one-click sign-in (nobody there has a token or a system user)
_IG_OFFICIAL = {
    "en": {"no_account": ('No Instagram professional account was shared with SharkyClips.',
                          'In the Instagram app, switch to a Creator or Business account (free), then press Connect again and tick that account.'),
           "no_publish": ("Instagram didn't allow SharkyClips to post to {account}.",
                          'Press Connect again and leave every permission switched on.')},
    "tr": {"no_account": ('SharkyClips ile paylaşılan bir Instagram profesyonel hesabı yok.',
                          "Instagram uygulamasında İçerik Üretici veya İşletme hesabına geçin (ücretsiz), sonra yeniden Bağlan'a basın ve o hesabı işaretleyin."),
           "no_publish": ("Instagram, SharkyClips'in {account} hesabında paylaşım yapmasına izin vermedi.",
                          "Yeniden Bağlan'a basın ve bütün izinleri açık bırakın.")},
    "es": {"no_account": ('No se compartió ninguna cuenta profesional de Instagram con SharkyClips.',
                          'En la app de Instagram, cambia a una cuenta de creador o de empresa (gratis), pulsa Conectar otra vez y marca esa cuenta.'),
           "no_publish": ('Instagram no permitió que SharkyClips publique en {account}.',
                          'Pulsa Conectar otra vez y deja activados todos los permisos.')},
    "pt": {"no_account": ('Nenhuma conta profissional do Instagram foi compartilhada com o SharkyClips.',
                          'No app do Instagram, mude para uma conta de criador ou comercial (grátis), toque em Conectar de novo e marque essa conta.'),
           "no_publish": ('O Instagram não permitiu que o SharkyClips publique em {account}.',
                          'Toque em Conectar de novo e deixe todas as permissões ativadas.')},
    "de": {"no_account": ('Es wurde kein professionelles Instagram-Konto für SharkyClips freigegeben.',
                          'Wechsle in der Instagram-App zu einem Creator- oder Business-Konto (kostenlos), klicke wieder auf Verbinden und wähle dieses Konto aus.'),
           "no_publish": ('Instagram erlaubt SharkyClips nicht, auf {account} zu posten.',
                          'Klicke wieder auf Verbinden und lass alle Berechtigungen eingeschaltet.')},
    "fr": {"no_account": ("Aucun compte professionnel Instagram n'a été partagé avec SharkyClips.",
                          "Dans l'app Instagram, passe à un compte créateur ou entreprise (gratuit), appuie de nouveau sur Connecter et coche ce compte."),
           "no_publish": ("Instagram n'a pas autorisé SharkyClips à publier sur {account}.",
                          'Appuie de nouveau sur Connecter et laisse toutes les autorisations activées.')},
    "hu": {"no_account": ('Nem osztottál meg Instagram szakmai fiókot a SharkyClipsszel.',
                          'Az Instagram appban válts alkotói vagy üzleti fiókra (ingyenes), majd nyomd meg újra a Csatlakozást, és jelöld be azt a fiókot.'),
           "no_publish": ('Az Instagram nem engedte, hogy a SharkyClips ide posztoljon: {account}.',
                          'Nyomd meg újra a Csatlakozást, és hagyj bekapcsolva minden engedélyt.')},
    "ru": {"no_account": ('Ни один профессиональный аккаунт Instagram не был открыт для SharkyClips.',
                          'В приложении Instagram переключитесь на аккаунт автора или бизнеса (бесплатно), снова нажмите «Подключить» и отметьте этот аккаунт.'),
           "no_publish": ('Instagram не разрешил SharkyClips публиковать в {account}.',
                          'Снова нажмите «Подключить» и оставьте все разрешения включёнными.')},
    "ar": {"no_account": ('لم تتم مشاركة أي حساب Instagram احترافي مع SharkyClips.',
                          'في تطبيق Instagram انتقل إلى حساب منشئ محتوى أو حساب أعمال (مجانًا)، ثم اضغط على ربط مرة أخرى واختر ذلك الحساب.'),
           "no_publish": ('لم يسمح Instagram لـ SharkyClips بالنشر على {account}.',
                          'اضغط على ربط مرة أخرى واترك كل الأذونات مفعّلة.')},
    "zh": {"no_account": ('没有与 SharkyClips 共享任何 Instagram 专业账号。',
                          '请在 Instagram 应用中切换到创作者或商家账号（免费），然后再次点击“连接”并勾选该账号。'),
           "no_publish": ('Instagram 不允许 SharkyClips 发布到 {account}。',
                          '请再次点击“连接”，并保持所有权限开启。')},
    "ja": {"no_account": ('SharkyClips に共有された Instagram プロアカウントがありません。',
                          'Instagram アプリでクリエイターまたはビジネスアカウントに切り替え（無料）、もう一度「接続」を押してそのアカウントを選んでください。'),
           "no_publish": ('Instagram は SharkyClips による {account} への投稿を許可しませんでした。',
                          'もう一度「接続」を押し、すべての権限をオンのままにしてください。')},
    "pl": {"no_account": ('Żadne profesjonalne konto Instagram nie zostało udostępnione SharkyClips.',
                          'W aplikacji Instagram przełącz się na konto twórcy lub firmowe (za darmo), naciśnij ponownie Połącz i zaznacz to konto.'),
           "no_publish": ('Instagram nie pozwolił SharkyClips publikować na {account}.',
                          'Naciśnij ponownie Połącz i zostaw włączone wszystkie uprawnienia.')},
}


def _ig_error(key: str, official: bool = False, **kw) -> SharkyClipsError:
    """A connection error in the UI language (the user reads it while setting the account up)."""
    lang = str(config.get("ui_language") or "en")
    book = _IG_OFFICIAL if official and key in _IG_OFFICIAL["en"] else _IG_TEXT
    msg, hint = (book.get(lang) or book["en"])[key]
    return SharkyClipsError(msg.format(**kw), hint.format(**kw))


def clean_token(token: str) -> str:
    """A pasted token without spaces, line breaks, quotes, "Bearer " or the access_token= around it."""
    t = str(token or "")
    m = re.search(r"access_token=([^&\s]+)", t)
    if m:
        t = m.group(1)
    t = re.sub(r"\s+", "", t).strip("\"'`<>")
    for prefix in ("Bearer", "OAuth"):
        t = t.removeprefix(prefix)
    return t


def token_kind(token: str) -> str | None:
    """facebook (EAA..., graph.facebook.com) | instagram (IGAA... / IGQ..., graph.instagram.com) | None."""
    if token.startswith("EAA"):
        return "facebook"
    if token.startswith("IG"):
        return "instagram"
    return None


def _wanted(account: str | None) -> tuple[str | None, str | None]:
    """The optional account field: an Instagram user id (digits) or a @username / profile link."""
    a = (account or "").strip()
    if not a:
        return None, None
    m = re.search(r"instagram\.com/([A-Za-z0-9._]+)", a)
    if m:
        a = m.group(1)
    a = a.lstrip("@").strip("/")
    return (a, None) if a.isdigit() else (None, a.lower())


def ig_connect(token: str, account: str | None = None) -> dict:
    """Check a pasted Instagram access token and keep it: an Instagram Login token (IGAA...) or a
    Facebook-side one (EAA..., e.g. a business portfolio's system user). `account` (optional): the
    Instagram account it must post to (user id or @username)."""
    meta_guard()
    token = clean_token(token)
    if len(token) < 20:
        raise SharkyClipsError("Paste the long access token of your Instagram app.",
                               "Meta for Developers -> your app -> Instagram -> API setup -> Generate token.", user_fix=True)
    kind = token_kind(token)
    if kind == "facebook":
        return _fb_connect(token, account)
    if kind == "instagram":
        return _ig_save(token, 60 * 86400, account)
    try:  # unknown prefix: Instagram first, then the Facebook side
        return _ig_save(token, 60 * 86400, account)
    except PlatformError as exc:
        if exc.kind not in ("auth", "account"):
            raise
    return _fb_connect(token, account)


def _check_wanted(account: str | None, uid: str, username: str | None) -> None:
    want_id, want_name = _wanted(account)
    if (want_id and want_id != uid) or (want_name and want_name != (username or "").lower()):
        raise _ig_error("wrong_account", account="@" + want_name if want_name else want_id)


def _ig_save(token: str, expires_in: float, account: str | None = None) -> dict:
    r = _http().get(f"{ig_api()}/{IG_VERSION}/me", timeout=30,
                    params={"fields": "user_id,username,account_type,profile_picture_url", "access_token": token})
    d = _ig_json(r, "connection")
    kind = (d.get("account_type") or "").upper()
    if kind and kind not in ("BUSINESS", "MEDIA_CREATOR", "CREATOR"):
        raise SharkyClipsError("Instagram only lets Business or Creator accounts post through its API.",
                               "Switch the account to Creator in the Instagram app (Settings → Account type).")
    uid = str(d.get("user_id") or d.get("id"))
    _check_wanted(account, uid, d.get("username"))
    save_token("reels", {"access_token": token, "graph": "instagram", "user_id": uid,
                         "account": d.get("username"), "saved_at": time.time(), "connected_at": time.time(),
                         "expires_at": time.time() + float(expires_in or 60 * 86400)})
    if load_app("reels") is None:
        save_app("reels", {"audited": False})
    note_problem("reels", None)
    save_avatar("reels", d.get("profile_picture_url"))
    return status("reels")


IG_FIELDS = "id,username,profile_picture_url"


def _fb_get(path: str, token: str, what: str, **params) -> dict:
    r = _http().get(f"{fb_api()}/{FB_VERSION}/{path.lstrip('/')}", timeout=30,
                    params={**params, "access_token": token})
    return _ig_json(r, what)


def _fb_ig_accounts(token: str) -> list[dict]:
    """The Instagram professional accounts a Facebook-side token reaches: the ones the person shared in the
    Unified Login (1.2.114, no Page needed), else through its Pages, and through the Pages of its business
    portfolios (a system user's assigned assets)."""
    found: dict[str, dict] = {}
    try:
        for ig in _fb_get("me/assigned_instagram_accounts", token, "check", fields="id,username", limit="100").get("data") or []:
            if (ig or {}).get("id"):
                found.setdefault(str(ig["id"]), ig)
    except SharkyClipsError:
        pass
    if found:
        return list(found.values())

    def add(pages):
        for pg in pages or []:
            ig = (pg or {}).get("instagram_business_account") or {}
            if ig.get("id"):
                found.setdefault(str(ig["id"]), ig)

    sub = f"instagram_business_account{{{IG_FIELDS}}}"
    try:
        add(_fb_get("me/accounts", token, "check", fields=f"name,{sub}", limit="100").get("data"))
    except SharkyClipsError:
        pass
    if not found:
        try:
            biz = _fb_get("me/businesses", token, "check",
                          fields=f"owned_pages{{{sub}}},client_pages{{{sub}}}", limit="25").get("data") or []
            for b in biz:
                for edge in ("owned_pages", "client_pages"):
                    add(((b or {}).get(edge) or {}).get("data"))
        except SharkyClipsError:
            pass
    return list(found.values())


def adopt_official() -> bool:
    """1.2.116: an Instagram access that was pasted in by hand, but belongs to SharkyClips' own Meta app, is the same
    thing as a one-click sign-in: it counts as connected, nobody has to sign in again. Asked at Meta once."""
    from . import official

    tok, keys = load_token("reels") or {}, official.app("reels")
    if not keys or not official.enabled("reels") or tok.get("official") or tok.get("graph") != "facebook" \
            or not tok.get("access_token") or tok.get("adopt_asked"):
        return False
    try:
        # 1.2.132: the token itself says whose it is, no app secret needed (checked with a real one)
        info = _fb_get("debug_token", tok["access_token"], "check", input_token=tok["access_token"]).get("data") or {}
    except PlatformError as exc:
        if exc.kind in ("transient", "rate_limit"):
            return False
        info = {}
    except Exception:  # noqa: BLE001 - offline: asked again later (never with the address: it holds the secret)
        return False
    ours = str(info.get("app_id")) == keys["app_id"] and bool(info.get("is_valid")) \
        and "instagram_content_publish" in (info.get("scopes") or [])
    save_token("reels", {**tok, "adopt_asked": True, "official": ours})
    if ours:
        save_app("reels", {**keys, "official": True})
        note_problem("reels", None)
    return ours


def _fb_connect(token: str, account: str | None = None, official: bool = False, expires_in: float = 0) -> dict:
    """A Facebook-side token (EAA...): find its Instagram account, check it may post there, keep it.
    System-user tokens never expire (nothing to refresh); a revoked one shows up as signed out.
    official: the token of the one-click sign-in; `expires_in` as Meta sent it (0: it doesn't expire)."""
    if not official:
        meta_guard()
    try:
        _fb_get("me", token, "connection", fields="id")
    except PlatformError as exc:
        if exc.kind in ("auth", "account"):
            raise _ig_error("bad_token") from exc
        raise
    info: dict = {}
    try:
        info = _fb_get("debug_token", token, "check", input_token=token).get("data") or {}
    except SharkyClipsError:
        pass
    want_id, want_name = _wanted(account)
    accounts = _fb_ig_accounts(token)
    old = load_token("reels") or {}
    target = None
    if want_id:
        target = want_id
    elif want_name:
        target = next((str(a["id"]) for a in accounts if (a.get("username") or "").lower() == want_name), None)
        if target is None:
            raise _ig_error("wrong_account" if accounts else "no_account", account="@" + want_name)
    elif accounts:
        ids = [str(a["id"]) for a in accounts]
        target = old.get("user_id") if old.get("user_id") in ids else ids[0]
    if not target:
        raise _ig_error("no_account", official)
    label = "@" + want_name if want_name else target
    try:
        ig = _fb_get(target, token, "connection", fields=IG_FIELDS)
    except PlatformError as exc:
        raise _ig_error("wrong_account", account=label) from exc
    label = "@" + ig["username"] if ig.get("username") else label
    try:  # posting rights: the publishing limit needs instagram_content_publish on this account
        _fb_get(f"{target}/content_publishing_limit", token, "check", fields="quota_usage")
    except PlatformError as exc:
        if exc.kind in ("auth", "fatal", "account"):
            raise _ig_error("no_publish", official, account=label) from exc
    scopes = info.get("scopes") or []
    expires = float(info.get("expires_at") or 0)  # 0: never (system user)
    if not expires and expires_in > 0:
        expires = time.time() + float(expires_in)
    save_token("reels", {"access_token": token, "graph": "facebook", "user_id": str(ig.get("id") or target),
                         "account": ig.get("username"), "handle": ig.get("username"), "saved_at": time.time(),
                         "connected_at": time.time(), "expires_at": expires if expires > time.time() else 0,
                         "token_type": info.get("type"), "official": official,
                         "scope": ",".join(scopes) if isinstance(scopes, list) else ""})
    if load_app("reels") is None:
        save_app("reels", {"audited": False})
    note_problem("reels", None)
    save_avatar("reels", ig.get("profile_picture_url"))
    return status("reels")


def _ig_json(r, what: str) -> dict:
    try:
        d = r.json()
    except ValueError:
        d = {}
    if r.status_code >= 400 or "error" in d:
        e = d.get("error") or {}
        if not isinstance(e, dict):
            e = {"message": str(e)}
        code, sub = e.get("code"), e.get("error_subcode")
        hint = {190: "The sign-in expired or was revoked: connect Instagram again in Settings.",
                10: "The connection has no permission for this: connect Instagram again and allow everything.",
                200: "The connection has no permission for this: connect Instagram again and allow everything.",
                9007: "Instagram is still processing the video: try again in a minute.",
                4: "Instagram's hourly limit is reached: SharkyClips tries again by itself.",
                17: "Instagram's hourly limit is reached: SharkyClips tries again by itself.",
                32: "Instagram's hourly limit is reached: SharkyClips tries again by itself.",
                613: "Instagram's hourly limit is reached: SharkyClips tries again by itself.",
                }.get(code)
        if code == 9 and sub == 2207042:
            hint = "Instagram allows a limited number of API posts per 24 hours: it goes out when there's room again."
        tag = f"{code}:{sub}" if sub else str(code if code is not None else r.status_code)
        raise api_error("reels", f"Instagram refused the {what}: {e.get('message') or r.status_code}.", hint, tag,
                        r.status_code)
    return d


def meta_guard() -> None:
    """Refuses every call to Meta while META_AUTOMATION is off (1.2.50)."""
    if not meta_on():
        raise PlatformError("Instagram automation is off: SharkyClips no longer talks to Meta by itself.",
                            "Post it yourself from the Instagram app (Manual mode).", "reels", "meta_off", "fatal")


def _ig_token() -> dict:
    meta_guard()
    tok = load_token("reels")
    if not tok or not tok.get("access_token"):
        raise SharkyClipsError("Instagram isn't connected.", "Connect it in Settings → Accounts.", code="not_connected")
    if float(tok.get("expires_at") or 0) and float(tok["expires_at"]) < time.time():
        note_problem("reels", "signed_out", "The Instagram sign-in expired.")
        raise api_error("reels", "The Instagram sign-in expired.", "Connect Instagram again in Settings → Accounts.",
                        "190", 401)
    if tok.get("graph") != "facebook" and time.time() - float(tok.get("saved_at") or 0) > IG_REFRESH_AFTER:
        # Instagram Login tokens last 60 days: refreshed weekly (Facebook-side system-user tokens don't expire)
        try:
            refresh_ig()
            tok = load_token("reels") or tok
        except SharkyClipsError:
            pass  # still valid for a while; the next post / health check tries again
    return tok


IG_REFRESH_AFTER = 7 * 86400


def refresh_ig() -> None:
    meta_guard()
    tok = load_token("reels") or {}
    if tok.get("graph") == "facebook":
        return  # nothing to refresh: a system-user token doesn't expire
    r = _http().get(f"{ig_api()}/refresh_access_token", timeout=30,
                    params={"grant_type": "ig_refresh_token", "access_token": tok.get("access_token")})
    try:
        d = _ig_json(r, "token refresh")
    except SharkyClipsError as exc:
        if str(getattr(exc, "code", "")).startswith("190"):
            note_problem("reels", "signed_out", exc.message)
        raise
    tok.update(access_token=d["access_token"], saved_at=time.time(),
               expires_at=time.time() + float(d.get("expires_in") or 60 * 86400))
    save_token("reels", tok)
    note_problem("reels", None)


def ig_post(file: Path, text: str, on_progress: ProgressFn | None = None, poll: float = 3.0,
            cancel: threading.Event | None = None, ai_label: bool = False) -> dict:
    """Reels upload: container (resumable) -> bytes to rupload -> wait FINISHED -> publish.
    ai_label: Instagram's AI self-disclosure (is_ai_generated, 1.2.20)."""
    cid = ig_container(text, ai_label)
    ig_send(file, cid)
    if on_progress:
        on_progress(0.8)
    end = time.time() + 900
    while True:
        if cancel is not None and cancel.is_set():
            raise SharkyClipsError("Cancelled.")
        st = ig_container_status(cid)
        if st == "FINISHED":
            break
        if st in ("ERROR", "EXPIRED"):
            raise SharkyClipsError("Instagram couldn't process the video.",
                                   "Reels need MP4 H.264, 3-180 s; the Reels preset makes that. Try again.")
        if time.time() > end:
            raise SharkyClipsError("Instagram is taking too long with this video.", "Try again later.")
        time.sleep(poll)
    media = ig_publish(cid)
    url = ig_permalink(media)
    if on_progress:
        on_progress(1.0)
    return {"media_id": media, "status": "published", "url": url}


# ===================================================================== per-clip record


def record_path(project) -> Path:
    return project.dir / "platform_uploads.json"


_rlock = threading.RLock()


def records(project) -> dict:
    from .project import read_json_shared

    data = read_json_shared(record_path(project), {})
    return data if isinstance(data, dict) else {}


def record(project, cid: str, platform: str, **data) -> dict:
    from .project import write_json_atomic

    with _rlock:
        all_ = records(project)
        before = dict((all_.get(cid) or {}).get(platform, {}))
        cur = {**before, **data, "at": time.time()}
        all_.setdefault(cid, {})[platform] = cur
        write_json_atomic(record_path(project), all_)
    if "status" in data:  # 1.2.68: a notice per finished / failed post + the upload history
        try:
            from .web import shareevents

            shareevents.on_record(project, cid, platform, before, cur)
        except Exception:  # noqa: BLE001
            pass
    return cur


STATS_KEEP_S = 30 * 86400
STAT_FIELDS = ("views", "likes", "comments", "shares", "stats_at")


def purge_stats(name: str, everything: bool = False, now: float | None = None) -> int:
    """1.2.103 (privacy policy, TikTok / Instagram data): numbers read from the platform are deleted
    after 30 days without a refresh, and all of them at once on Disconnect. Post ids and links stay
    (the app must know which posts are its own). Returns how many records were cleaned."""
    from .project import Project, write_json_atomic

    now = time.time() if now is None else now
    n = 0
    root = config.workspace_dir()
    if not root.is_dir():
        return 0
    for d in root.iterdir():
        path = d / "platform_uploads.json"
        if not path.is_file():
            continue
        with _rlock:
            data = records(Project(d.name, d))
            changed = False
            for plats in data.values():
                r = (plats or {}).get(name)
                if not isinstance(r, dict) or not any(k in r for k in STAT_FIELDS):
                    continue
                if everything or now - float(r.get("stats_at") or 0) > STATS_KEEP_S:
                    for k in STAT_FIELDS:
                        r.pop(k, None)
                    changed = True
                    n += 1
            if changed:
                write_json_atomic(path, data)
    return n


# ===================================================================== 1.2.36: errors, health, avatars


class PlatformError(SharkyClipsError):
    """An API refusal with what the posting engine needs to react: `kind` is one of
    auth (connect again) | rate_limit (try again in a minute or two) | quota (daily cap: later) |
    transient (network / 5xx: try again) | fatal (this post can't work as it is) |
    account (1.2.62: the account is restricted / suspended / lacks a permission: never retried by
    itself, the user is told what to check)."""

    def __init__(self, message: str, hint: str | None, platform: str, code: str, kind: str,
                 retry_after: float | None = None):
        super().__init__(message, hint)
        self.platform, self.code, self.kind, self.retry_after = platform, code, kind, retry_after


_TT_KIND = {"rate_limit_exceeded": "rate_limit", "spam_risk_too_many_posts": "quota",
            "spam_risk_user_banned_from_posting": "account", "reached_active_user_cap": "quota",
            "access_token_invalid": "auth", "access_token_expired": "auth", "invalid_grant": "auth",
            "scope_not_authorized": "auth", "unaudited_client_can_only_post_to_private_accounts": "fatal",
            "privacy_level_option_mismatch": "fatal", "internal_error": "transient",
            "spam_risk_too_many_pending_share": "fatal"}  # only the user can make room: never tried again by itself


# 1.2.62: Meta refusals that are about the account, not this post: permissions (10, 200-299), the
# app's capability (3), a block for policy reasons (368), and the subcodes of a restricted /
# inactive / checkpointed account (2207050) or an unconfirmed / checkpointed user (459, 464).
META_ACCOUNT_CODES = {"3", "10", "368"}
META_ACCOUNT_SUBCODES = {"2207050", "459", "464"}


def _meta_account(code: str) -> bool:
    base, _, sub = code.partition(":")
    return (base in META_ACCOUNT_CODES or (base.isdigit() and 200 <= int(base) <= 299)
            or sub in META_ACCOUNT_SUBCODES)


def api_error(platform: str, message: str, hint: str | None, code: str, http: int = 400) -> PlatformError:
    if platform == "tiktok":
        kind = _TT_KIND.get(code) or ("rate_limit" if http == 429 else "transient" if http >= 500 else
                                      "auth" if http == 401 else "fatal")
    else:
        base = code.split(":")[0]
        kind = ("quota" if code == "9:2207042" else "rate_limit" if base in ("4", "17", "32", "613") or http == 429
                else "account" if _meta_account(code) else
                "auth" if base == "190" or http == 401 else
                "transient" if base in ("1", "2", "-1") or http >= 500 else "fatal")
    retry = {"rate_limit": 90.0, "quota": 6 * 3600.0, "transient": 60.0}.get(kind)
    return PlatformError(message, hint, platform, code, kind, retry)


def note_problem(name: str, kind: str | None, message: str | None = None) -> None:
    """Remember why an account needs you (signed_out / attention), or clear it (kind None)."""
    p = folder(name) / "problem.json"
    if kind is None:
        p.unlink(missing_ok=True)
        return
    folder(name).mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"kind": kind, "message": message, "at": time.time()}), encoding="utf-8")


def problem(name: str) -> dict | None:
    try:
        return json.loads((folder(name) / "problem.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def avatar_path(name: str) -> Path:
    return folder(name) / "avatar.jpg"


def save_avatar(name: str, url: str | None) -> None:
    """The profile picture is kept here (the UI never loads it from the platform)."""
    if not url:
        return
    # Meta's picture server hangs over IPv6 on some lines (5 of 8 tries, 2026-12-19) and answers in 0.2 s over IPv4
    for http in (_http, _http_ipv4, _http_ipv4):
        try:
            r = http().get(url, timeout=6)
            if r.status_code == 200 and r.content and len(r.content) < 3_000_000:
                folder(name).mkdir(parents=True, exist_ok=True)
                tmp = avatar_path(name).with_suffix(".tmp")
                tmp.write_bytes(r.content)
                os.replace(tmp, avatar_path(name))
            return
        except Exception:  # noqa: BLE001 - a missing picture is fine
            pass


def health(name: str) -> dict:
    """Account card state: pill ok (green) | attention (amber) | signed_out (red), with the reason."""
    tok = load_token(name) or {}
    prob = problem(name)
    now = time.time()
    if not tok.get("access_token"):
        signed_out = (prob or {}).get("kind") == "signed_out"
        return {"pill": "signed_out", "reason": "signed_out" if signed_out else "not_connected",
                "message": (prob or {}).get("message")}
    if prob and prob.get("kind") == "signed_out":
        return {"pill": "signed_out", "reason": "signed_out", "message": prob.get("message")}
    if name == "tiktok":
        scope = str(tok.get("scope") or "")
        if scope and ("video.upload" if tiktok_drafts_only() else "video.publish") not in scope:
            return {"pill": "attention", "reason": "scope", "message": None}
        if float(tok.get("refresh_expires_at") or now + 1e9) - now < 7 * 86400:
            return {"pill": "attention", "reason": "expires", "message": None}
    if name == "reels":
        if float(tok.get("expires_at") or now + 1e9) - now < 5 * 86400:
            return {"pill": "attention", "reason": "expires", "message": None}
    if prob:
        return {"pill": "attention", "reason": prob.get("kind") or "attention", "message": prob.get("message")}
    return {"pill": "ok", "reason": None, "message": None}


_fresh: dict[str, float] = {}


def keep_fresh() -> list[str]:
    """Background (publish loop): refresh tokens before they run out. Returns what it did."""
    acts = []
    now = time.time()
    if not _fresh.get("scrubbed"):
        _fresh["scrubbed"] = 1.0
        drop_old_secrets()
    if adopt_official():
        acts.append("adopted:reels")
    tok = load_token("tiktok") or {}
    # 1.2.132: TikTok's tokens last 2 hours now: renewed in the last quarter of their life, not all the time
    early = min(2 * 3600.0, float(tok.get("lifetime") or 86400) / 4)
    if tok.get("access_token") and float(tok.get("expires_at") or 0) - now < early and now >= _fresh.get("again", 0) and \
            (problem("tiktok") or {}).get("kind") != "signed_out":
        try:
            refresh_tiktok(tok["access_token"])
            acts.append("refresh:tiktok")
        except Exception:  # noqa: BLE001 - whatever TikTok or the relay answers: the posts after this still go
            _fresh["again"] = now + 300  # not every minute at a service that isn't answering
            acts.append("refresh_failed:tiktok")
    tok = (load_token("reels") or {}) if meta_on() else {}
    if tok.get("access_token") and tok.get("graph") != "facebook" and \
            now - float(tok.get("saved_at") or 0) > IG_REFRESH_AFTER and \
            (problem("reels") or {}).get("kind") != "signed_out":
        try:
            refresh_ig()
            acts.append("refresh:reels")
        except SharkyClipsError:
            acts.append("refresh_failed:reels")
    return acts


def account(name: str) -> dict:
    """What an Accounts card shows (no secrets)."""
    tok = load_token(name) or {}
    app = load_app(name) or {}
    out = {"platform": name, "connected": bool(tok.get("access_token")),
           "handle": tok.get("handle") or tok.get("account"), "name": tok.get("account"),
           "plain": name == "tiktok" and not tok.get("handle"),  # 1.2.132: only the display name is known: no @ in front
           "avatar": avatar_path(name).is_file(), "health": health(name), "audited": bool(app.get("audited")),
           "official": bool(tok.get("official")), "has_app": bool(app.get("client_key") or app.get("app_id")),
           "app_id": app.get("client_key") or app.get("app_id"), "expires_at": tok.get("expires_at"),
           "connected_at": tok.get("connected_at") or tok.get("saved_at"), "encrypted": True,
           "mode": mode(name), "upload_page": UPLOAD_PAGE.get(name)}
    if name == "tiktok":
        out["scopes"] = [x for x in str(tok.get("scope") or "").split(",") if x]
        from . import tiktok_browser

        b = tiktok_browser.status()
        out["browser"] = b
        if not out["connected"] and b["login_at"]:  # the TikTok Studio login stands in for the API
            blk = b.get("blocked") or {}
            out.update(connected=bool(b["logged_in"]), handle=b["username"], name=b["username"], via="browser",
                       avatar=False, connected_at=b["login_at"], audited=True,
                       health={"pill": b["pill"], "reason": "blocked" if blk else
                               ("signed_out" if b["pill"] == "signed_out" else None),
                               "message": blk.get("message")})
    if name == "reels":
        out["stats"] = "insights" in str(tok.get("scope") or "insights") and meta_on()
        out["meta_off"] = not meta_on()
        out["redirect"] = app.get("redirect")
    return out


# ===================================================================== 1.2.36: TikTok step by step

TIKTOK_DAILY_CAP = 15  # TikTok's own cap per creator account is "around 15 posts a day"
_creator_cache: dict = {}


def tiktok_creator_info(fresh: bool = False) -> dict:
    """creator_info/query (TikTok's UX rules: who posts, the privacy choices, which interactions
    the creator allows, the longest video). Cached a minute (TikTok allows 20 calls a minute)."""
    if not fresh and _creator_cache.get("at", 0) > time.time() - 60:
        return dict(_creator_cache["data"])
    d = tiktok_call("POST", "/v2/post/publish/creator_info/query/").get("data") or {}
    info = {"username": d.get("creator_username"), "nickname": d.get("creator_nickname"),
            "avatar_url": d.get("creator_avatar_url"),
            "privacy_options": list(d.get("privacy_level_options") or ["SELF_ONLY"]),
            "comment_disabled": bool(d.get("comment_disabled")), "duet_disabled": bool(d.get("duet_disabled")),
            "stitch_disabled": bool(d.get("stitch_disabled")),
            "max_seconds": int(d.get("max_video_post_duration_sec") or 600)}
    _creator_cache.update(at=time.time(), data=info)
    tok = load_token("tiktok") or {}
    if info["username"] and (tok.get("handle") != info["username"] or not avatar_path("tiktok").is_file()):
        tok["handle"] = info["username"]
        tok["account"] = info["nickname"] or tok.get("account")
        save_token("tiktok", tok)
        save_avatar("tiktok", info["avatar_url"])
    return dict(info)


def tiktok_post_info(text: str, settings: dict, audited: bool, info: dict, ai_label: bool = False,
                     cover_ms: int | None = None) -> dict:
    """post_info from the user's choices, checked against TikTok's rules (raises when one breaks)."""
    privacy = settings.get("privacy") if audited else "SELF_ONLY"
    if not privacy:
        raise SharkyClipsError("Choose who can see the TikTok video.", user_fix=True)
    if privacy not in info["privacy_options"]:
        raise api_error("tiktok", "TikTok doesn't offer this privacy choice for your account.",
                        _tiktok_hint("privacy_level_option_mismatch"), "privacy_level_option_mismatch")
    disclose = bool(settings.get("disclose"))
    organic, branded = disclose and bool(settings.get("brand_organic")), disclose and bool(settings.get("brand_content"))
    if disclose and not (organic or branded):
        raise SharkyClipsError("Say whether the video promotes you or a brand, or switch the disclosure off.", user_fix=True)
    if branded and privacy == "SELF_ONLY":
        raise SharkyClipsError("Branded content can't be private on TikTok.", user_fix=True)
    out = {"title": text[:CAPTION_MAX["tiktok"]], "privacy_level": privacy,
           "disable_comment": info["comment_disabled"] or not settings.get("allow_comment"),
           "disable_duet": info["duet_disabled"] or not settings.get("allow_duet"),
           "disable_stitch": info["stitch_disabled"] or not settings.get("allow_stitch"),
           "brand_content_toggle": branded, "brand_organic_toggle": organic}
    if cover_ms is not None:
        out["video_cover_timestamp_ms"] = max(0, int(cover_ms))
    if ai_label:
        out["is_aigc"] = True
    return out


def tiktok_can_draft() -> bool:
    """1.2.131: this sign-in may send drafts (video.upload; TikTok lets you say no to a single permission)."""
    return "video.upload" in str((load_token("tiktok") or {}).get("scope") or "").split(",")


def tiktok_init(file: Path, post_info: dict | None) -> dict:
    """Start an upload. post_info None (1.2.131) = a draft: TikTok's inbox upload (video.upload) takes the video and
    nothing else, no text and no settings; the user finishes it from the notification in their TikTok inbox."""
    size = file.stat().st_size
    chunk = size if size <= 64 * 1024 * 1024 else CHUNK
    count = max(1, size // chunk)
    if post_info is not None and tiktok_drafts_only():  # 1.2.132: the last door: nothing gets past it before the audit
        raise _drafts_only()
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}
    if post_info is None:
        try:
            init = tiktok_call("POST", "/v2/post/publish/inbox/video/init/", {"source_info": source})
        except PlatformError as exc:
            if exc.code == "spam_risk_too_many_pending_share":
                exc.message, exc.hint = DRAFTS_FULL
            elif exc.code == "scope_not_authorized":
                exc.hint = "Connect TikTok again in Settings and allow drafts on TikTok's page."
            raise
    else:
        init = tiktok_call("POST", "/v2/post/publish/video/init/", {"post_info": post_info, "source_info": source})
    data = init.get("data") or {}
    if not data.get("upload_url") or not data.get("publish_id"):
        raise api_error("tiktok", "TikTok didn't give an upload address.", "SharkyClips tries again.", "no_url", 500)
    return {"publish_id": data["publish_id"], "upload_url": data["upload_url"], "chunk": chunk, "count": count,
            "size": size, "draft": post_info is None}


def tiktok_send(file: Path, up: dict, on_progress: ProgressFn | None = None,
                cancel: threading.Event | None = None) -> None:
    size, chunk, count = up["size"], up["chunk"], up["count"]
    with open(file, "rb") as f:
        for i in range(count):
            if cancel is not None and cancel.is_set():
                raise SharkyClipsError("Cancelled.")
            a = i * chunk
            b = size - 1 if i == count - 1 else a + chunk - 1
            f.seek(a)
            part = f.read(b - a + 1)
            r = _http().put(up["upload_url"], data=part, timeout=300, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(part)),
                "Content-Range": f"bytes {a}-{b}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise api_error("tiktok", f"TikTok stopped the upload ({r.status_code}).", "SharkyClips tries again.",
                                str(r.status_code), 429 if r.status_code == 429 else max(500, r.status_code))
            if on_progress:
                on_progress((b + 1) / size)


def tiktok_status(publish_id: str) -> dict:
    """{"status": PROCESSING_UPLOAD | PROCESSING_DOWNLOAD | SEND_TO_USER_INBOX | PUBLISH_COMPLETE | FAILED,
    "fail_reason", "post_ids"}"""
    d = tiktok_call("POST", "/v2/post/publish/status/fetch/", {"publish_id": publish_id}).get("data") or {}
    return {"status": d.get("status"), "fail_reason": d.get("fail_reason"),
            "post_ids": [str(x) for x in (d.get("publicaly_available_post_id") or [])]}


# ===================================================================== 1.2.114: Unified Login (SharkyClips' app)

# What the configuration (official.REELS_CONFIG) asks for; the approval texts and the privacy policy name the same.
UNIFIED_SCOPES = "instagram_basic,instagram_content_publish,instagram_manage_insights"


def _unified_finish(code: str, p: dict) -> dict:
    """code -> the person's Business Integration System User token (1.2.132: through the relay, which adds the Meta app's
    secret) -> the Instagram account they shared."""
    from . import official, relay

    keys = official.app("reels") or {}
    d = _ig_json(relay.ask("reels", "meta/token", app_id=keys.get("app_id"), code=code, redirect_uri=p["redirect"]), "sign-in")
    with _plock:
        _last_for["name"] = p.get("for") or "reels"
        _pending.pop("ig", None)
    if not d.get("access_token"):
        raise SharkyClipsError("Instagram didn't send a token.", "Start the connection again.")
    from . import fbpage

    token, ends = str(d["access_token"]), float(d.get("expires_in") or 0)
    ours = {**keys, "official": True, "redirect": p["redirect"]}
    if p.get("for") == "facebook":
        out = fbpage.connect(token, ends)
        save_app("facebook", ours)
        return out
    out = _fb_connect(token, official=True, expires_in=ends)
    save_app("reels", ours)  # only now: a developer app of your own stays when this sign-in ended without an account
    try:  # the same sign-in shared a Facebook Page too: both are connected
        fbpage.connect(token, ends)
    except SharkyClipsError:
        pass
    return out


_last_for: dict[str, str] = {}


# ===================================================================== 1.2.36: Instagram Login (OAuth)

IG_SCOPES = "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_insights"


def ig_auth_host() -> str:
    return _endpoint("SHARKYCLIPS_IG_ENDPOINT", "https://www.instagram.com")


def ig_token_host() -> str:
    return _endpoint("SHARKYCLIPS_IG_ENDPOINT", "https://api.instagram.com")


def ig_redirect(port: int) -> str:
    return f"https://localhost:{port}/api/platforms/reels/callback"


def ig_start(app_id: str, app_secret: str, port: int, redirect: str | None = None) -> str:
    """Save your Meta app (Instagram app ID + secret) and return the Instagram sign-in URL.
    Meta wants an https redirect address: the sign-in ends on https://localhost/..., which the
    browser can't open (SharkyClips runs plain http), so the user pastes that address back."""
    meta_guard()
    app_id, app_secret = app_id.strip(), app_secret.strip()
    saved = load_app("reels") or {}
    if not app_id and not app_secret and saved.get("app_secret"):  # Reconnect: the saved app
        app_id, app_secret = saved["app_id"], saved["app_secret"]
    if not app_id or not app_secret:
        raise SharkyClipsError("Enter the Instagram app ID and app secret of your Meta app.",
                               "developers.facebook.com → your app → Instagram → API setup with Instagram login → "
                               "3. Set up Instagram business login → Business login settings.", user_fix=True)
    app = {} if saved.get("official") else dict(saved)  # your own Meta app replaces SharkyClips' one
    redirect = (redirect or "").strip() or ig_redirect(port)
    save_app("reels", {**app, "app_id": app_id, "app_secret": app_secret, "redirect": redirect})
    state = secrets.token_urlsafe(16)
    with _plock:
        _pending["ig"] = {"state": state, "redirect": redirect, "at": time.time()}
    q = {"client_id": app_id, "redirect_uri": redirect, "response_type": "code", "scope": IG_SCOPES,
         "state": state, "enable_fb_login": "0", "force_reauth": "true"}
    return f"{ig_auth_host()}/oauth/authorize?{urlencode(q)}"


def ig_finish(code: str, state: str | None = None, require_state: bool = False) -> dict:
    """code -> short-lived token -> 60-day token -> profile. `code` may be the whole address the
    browser ended on (the https://localhost page that doesn't load)."""
    from urllib.parse import parse_qs

    code = (code or "").strip()
    if "code=" in code:
        q = {k: v[0] for k, v in parse_qs(urlparse(code).query or code.split("?", 1)[-1]).items()}
        code, state = q.get("code", ""), q.get("state") or state
    code = code.split("#")[0].strip()
    with _plock:
        p = _pending.get("ig")
    # the browser redirect must carry our state; a code pasted by hand on this PC may come alone
    if p is None or time.time() - p["at"] > 1800 or (require_state and not state)             or (state and not hmac.compare_digest(str(state), str(p["state"]))):
        raise SharkyClipsError("This Instagram sign-in expired.", "Start the connection again.", user_fix=True)
    if not code:
        raise SharkyClipsError("Instagram didn't send a sign-in code.",
                               "Copy the whole address from the browser's address bar after you allowed access.",
                               user_fix=True)
    if p.get("official"):
        return _unified_finish(code, p)
    meta_guard()
    app = load_app("reels") or {}
    r = _http().post(f"{ig_token_host()}/oauth/access_token", timeout=30, data={
        "client_id": app.get("app_id"), "client_secret": app.get("app_secret"), "grant_type": "authorization_code",
        "redirect_uri": p["redirect"], "code": code})
    d = _ig_json(r, "sign-in")
    if isinstance(d.get("data"), list) and d["data"]:
        d = d["data"][0]
    short = d.get("access_token")
    if not short:
        raise SharkyClipsError("Instagram didn't send a token.", "Start the connection again.")
    r = _http().get(f"{ig_api()}/access_token", timeout=30, params={
        "grant_type": "ig_exchange_token", "client_secret": app.get("app_secret"), "access_token": short})
    long = _ig_json(r, "sign-in")
    with _plock:
        _pending.pop("ig", None)
    st = _ig_save(long["access_token"], float(long.get("expires_in") or 60 * 86400))
    perms = d.get("permissions")
    tok = load_token("reels") or {}
    tok["scope"] = ",".join(perms) if isinstance(perms, list) else str(perms or IG_SCOPES)
    save_token("reels", tok)
    return st


# ===================================================================== 1.2.36: Instagram step by step


def ig_container(text: str, ai_label: bool = False, thumb_ms: int | None = None) -> str:
    tok = _ig_token()
    data = {"media_type": "REELS", "upload_type": "resumable", "caption": text[:CAPTION_MAX["reels"]],
            "share_to_feed": "true", "access_token": tok["access_token"]}
    if thumb_ms is not None:
        data["thumb_offset"] = str(max(0, int(thumb_ms)))
    if ai_label:
        data["is_ai_generated"] = "true"
    r = _http().post(f"{_ig_graph(tok)}/{tok['user_id']}/media", timeout=60, data=data)
    cid = _ig_json(r, "upload").get("id")
    if not cid:
        raise api_error("reels", "Instagram didn't create the upload.", "SharkyClips tries again.", "no_id", 500)
    return str(cid)


IG_CHUNK = 4 * 1024 * 1024
IG_PROCESSING_FAILED = "processing_failed"


def ig_send(file: Path, container: str, chunk: int | None = None) -> None:
    """The video bytes to rupload, in parts (1.2.44): one 18-19 MB request began to get
    "400 ProcessingFailedError" on 2026-11-14/15 while a 1 MB one passed; the same file sent
    as 4 MB parts (offset + file_size headers, 206 = part taken) goes through. A part that
    fails with a retriable answer is sent again (twice)."""
    tok = _ig_token()
    size = file.stat().st_size
    step = max(256 * 1024, int(chunk or IG_CHUNK))
    url = _ig_upload_url(tok, container)
    off = 0
    with open(file, "rb") as f:
        while True:
            f.seek(off)
            part = f.read(step)
            r = None
            for _try in range(1 + AUTO_RETRY_MAX):
                r = _http().post(url, data=part, timeout=300, headers={
                    "Authorization": f"OAuth {tok['access_token']}", "offset": str(off), "file_size": str(size)})
                if r.status_code in (200, 206) or not _ig_retriable(r):
                    break
                time.sleep(2.0 * (_try + 1))
            if r.status_code == 206:  # this part is in, more to come
                off += len(part)
                if off >= size:  # rupload still wants bytes we don't have: say what it said
                    raise api_error("reels", "Instagram refused the upload: it didn't take the whole file.",
                                    "SharkyClips tries again with a fresh upload.", "partial", 500)
                continue
            if r.status_code >= 400:
                info = _ig_debug(r)
                if "ProcessingFailedError" in (info or ""):
                    # 1.2.45: rupload fails the SAME file now and then (seen 2026-11-15: one try 400,
                    # the next FINISHED): a transient error -> a fresh container, tried again
                    raise PlatformError(f"Instagram refused the upload: {info}.",
                                        "SharkyClips tries again with a fresh upload.", "reels",
                                        IG_PROCESSING_FAILED, "transient", 60.0)
                raise api_error("reels", f"Instagram refused the upload: {info or r.status_code}.", None,
                                str(r.status_code), r.status_code)
            _ig_json(r, "upload")
            return


def _ig_debug(r) -> str | None:
    try:
        d = r.json()
    except ValueError:
        return None
    dbg = d.get("debug_info") if isinstance(d, dict) else None
    if isinstance(dbg, dict) and dbg.get("message"):
        return f"{dbg.get('type') or 'error'}: {dbg['message']}"
    e = d.get("error") if isinstance(d, dict) else None
    return (e.get("message") if isinstance(e, dict) else None) or None


def _ig_retriable(r) -> bool:
    if r.status_code >= 500 or r.status_code == 429:
        return True
    try:
        dbg = (r.json() or {}).get("debug_info") or {}
    except ValueError:
        return False
    return bool(dbg.get("retriable")) and dbg.get("type") != "PartialRequestError"


def ig_container_status(container: str) -> str:
    """IN_PROGRESS | FINISHED | ERROR | EXPIRED | PUBLISHED"""
    tok = _ig_token()
    r = _http().get(f"{_ig_graph(tok)}/{container}", timeout=30,
                    params={"fields": "status_code,status", "access_token": tok["access_token"]})
    return str(_ig_json(r, "upload").get("status_code") or "IN_PROGRESS")


def ig_publish(container: str) -> str:
    tok = _ig_token()
    r = _http().post(f"{_ig_graph(tok)}/{tok['user_id']}/media_publish", timeout=60,
                     data={"creation_id": container, "access_token": tok["access_token"]})
    mid = _ig_json(r, "publish").get("id")
    if not mid:
        raise api_error("reels", "Instagram didn't confirm the post.", "SharkyClips checks again.", "no_id", 500)
    return str(mid)


def ig_recent(limit: int = 12) -> list[dict]:
    """Your newest posts (finds a post whose confirmation got lost, so nothing is posted twice)."""
    tok = _ig_token()
    r = _http().get(f"{_ig_graph(tok)}/{tok['user_id']}/media", timeout=30, params={
        "fields": "id,caption,timestamp,permalink,media_type", "limit": str(limit), "access_token": tok["access_token"]})
    return list(_ig_json(r, "check").get("data") or [])


def ig_permalink(media: str) -> str | None:
    if not meta_on():
        return None
    tok = _ig_token()
    try:
        r = _http().get(f"{_ig_graph(tok)}/{media}", timeout=30,
                        params={"fields": "permalink", "access_token": tok["access_token"]})
        return _ig_json(r, "link").get("permalink")
    except SharkyClipsError:
        return None


def ig_quota() -> dict | None:
    """{"used", "total"} of Instagram's API posts in the last 24 h (cached 10 minutes)."""
    p = folder("reels") / "quota.json"
    try:
        q = json.loads(p.read_text(encoding="utf-8"))
        if q.get("at", 0) > time.time() - 600:
            return q
    except (OSError, ValueError):
        pass
    try:
        tok = _ig_token()
        r = _http().get(f"{_ig_graph(tok)}/{tok['user_id']}/content_publishing_limit", timeout=20,
                        params={"fields": "quota_usage,config", "access_token": tok["access_token"]})
        d = (_ig_json(r, "limit").get("data") or [{}])[0]
        q = {"used": int(d.get("quota_usage") or 0), "total": int((d.get("config") or {}).get("quota_total") or 50),
             "at": time.time()}
        p.write_text(json.dumps(q), encoding="utf-8")
        return q
    except Exception:  # noqa: BLE001 - only shown when it works
        return None


def ig_stats(media: str) -> dict:
    """Views / likes of a Reel (views need the insights permission; likes come with the basic one)."""
    tok = _ig_token()
    out: dict = {}
    r = _http().get(f"{_ig_graph(tok)}/{media}", timeout=30,
                    params={"fields": "like_count,permalink", "access_token": tok["access_token"]})
    d = _ig_json(r, "stats")
    out["likes"], out["url"] = d.get("like_count"), d.get("permalink")
    try:
        r = _http().get(f"{_ig_graph(tok)}/{media}/insights", timeout=30,
                        params={"metric": "views", "access_token": tok["access_token"]})
        for m in _ig_json(r, "stats").get("data") or []:
            if m.get("name") == "views":
                vals = m.get("values") or []
                v = vals[0].get("value") if vals else (m.get("total_value") or {}).get("value")
                out["views"] = int(v or 0)
    except SharkyClipsError:
        pass
    return out


def ig_delete(media: str) -> bool:
    """Delete a post. Meta only allows this for some apps: False means delete it in the Instagram app."""
    if not meta_on():  # 1.2.50: delete it in the Instagram app
        return False
    tok = _ig_token()
    try:
        r = _http().delete(f"{_ig_graph(tok)}/{media}", timeout=30, params={"access_token": tok["access_token"]})
        _ig_json(r, "delete")
        return True
    except SharkyClipsError:
        return False
