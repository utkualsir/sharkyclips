"""1.2.132: the sign-in relay (relay/ in the repo: a small Cloudflare Worker that keeps nothing).

TikTok and Meta hand out and renew a sign-in only when the request carries the app's secret, and TikTok forbids giving
that secret to users. So the secret lives in the relay alone, and exactly these steps of SharkyClips' OWN apps go through
it: TikTok code -> token, renew, revoke; Meta code -> token. Everything else (account, video, text, status, YouTube) goes
from this computer straight to the platform, and so does a developer app of the user's own.

Not reachable = RelayDown: nobody is signed out for it. A connected account works on for as long as its token lasts, a new
Connect says so in plain words before the platform's page opens, and a clip is prepared for the upload page instead.
"""

from __future__ import annotations

import os
import time

from . import config, official
from .platforms import PlatformError

URL = "https://sharkyclips-relay.utkualsir.workers.dev"  # public; scripts/relay_check.py asks it before a release

_TEXT = {
    "en": ("Connecting doesn't work right now: SharkyClips' sign-in service isn't answering.",
           "Try again in a few minutes. You can still share: the upload page opens with everything ready."),
    "tr": ("Şu anda bağlanılamıyor: SharkyClips'in giriş hizmeti yanıt vermiyor.",
           "Birkaç dakika sonra yeniden deneyin. Paylaşmaya devam edebilirsiniz: yükleme sayfası her şey hazır olarak açılır."),
    "es": ("Ahora no se puede conectar: el servicio de inicio de sesión de SharkyClips no responde.",
           "Inténtalo de nuevo en unos minutos. Puedes seguir compartiendo: la página de subida se abre con todo listo."),
    "pt": ("Não dá para conectar agora: o serviço de login do SharkyClips não responde.",
           "Tente de novo em alguns minutos. Você ainda pode compartilhar: a página de envio abre com tudo pronto."),
    "de": ("Verbinden geht gerade nicht: Der Anmeldedienst von SharkyClips antwortet nicht.",
           "Versuch es in ein paar Minuten noch einmal. Teilen geht weiter: Die Upload-Seite öffnet sich mit allem, was du brauchst."),
    "fr": ("Connexion impossible pour le moment : le service de connexion de SharkyClips ne répond pas.",
           "Réessaie dans quelques minutes. Tu peux toujours partager : la page d'envoi s'ouvre avec tout ce qu'il faut."),
    "hu": ("Most nem lehet csatlakozni: a SharkyClips bejelentkezési szolgáltatása nem válaszol.",
           "Próbáld újra néhány perc múlva. Megosztani továbbra is tudsz: a feltöltő oldal mindennel előkészítve nyílik meg."),
    "ru": ("Сейчас подключиться нельзя: служба входа SharkyClips не отвечает.",
           "Попробуйте через несколько минут. Делиться по-прежнему можно: страница загрузки откроется, всё уже готово."),
    "ar": ("لا يمكن الربط الآن: خدمة تسجيل الدخول في SharkyClips لا تستجيب.",
           "حاول مرة أخرى بعد بضع دقائق. ما زال بإمكانك المشاركة: تُفتح صفحة الرفع وكل شيء جاهز."),
    "zh": ("现在无法连接：SharkyClips 的登录服务没有响应。",
           "请几分钟后再试。你仍然可以分享：上传页面会打开，所需内容都已准备好。"),
    "ja": ("今は接続できません。SharkyClips のサインインサービスが応答していません。",
           "数分後にもう一度お試しください。共有は引き続きできます。必要なものがそろった状態でアップロードページが開きます。"),
    "pl": ("Teraz nie można się połączyć: usługa logowania SharkyClips nie odpowiada.",
           "Spróbuj ponownie za kilka minut. Nadal możesz udostępniać: strona wysyłania otworzy się ze wszystkim gotowym."),
}


class RelayDown(PlatformError):
    """The relay can't be used right now. `why` is for the log, never an address or a token."""

    def __init__(self, platform: str, why: str):
        lang = str(config.get("ui_language") or "en")
        super().__init__(*(_TEXT.get(lang) or _TEXT["en"]), platform, "relay", "transient", 60.0)
        self.why = why


class Answer:
    """The platform's answer, handed on by the relay: what platforms._tiktok_json / _ig_json read."""

    def __init__(self, status: int, data: dict):
        self.status_code, self._data = status, data

    def json(self) -> dict:
        return self._data


def url() -> str:
    """The relay's address; tests point it at this computer (nothing else is taken)."""
    env = os.environ.get("SHARKYCLIPS_RELAY_ENDPOINT")
    if env is not None:
        return env.rstrip("/") if official.is_here(env) else ""
    return URL


def _request(platform: str, method: str, path: str, body: dict | None = None, tries: int = 2) -> dict:
    import requests

    base = url()
    if not base:
        raise RelayDown(platform, "no address")
    why = ""
    for n in range(tries):
        if n:
            time.sleep(0.7)
        try:
            r = requests.request(method, f"{base}{path}", json=body, timeout=(6, 25), allow_redirects=False)
        except requests.RequestException as exc:  # its text can hold what was sent: only the kind is kept
            why = type(exc).__name__
            continue
        try:
            d = r.json()
        except ValueError:
            d = None
        if r.status_code == 200 and isinstance(d, dict):
            return d
        why = f"{r.status_code} {str((d or {}).get('error') or '')[:40]}" if isinstance(d, dict) else str(r.status_code)
        if r.status_code < 500:
            break
    raise RelayDown(platform, why.strip())


def ask(platform: str, action: str, **fields: str) -> Answer:
    """One step at the platform, with the app's secret added on the way. platform: whose words an error uses."""
    d = _request(platform, "POST", f"/v1/{action}", {k: str(v or "") for k, v in fields.items()})
    if d.get("from") != "platform":
        raise RelayDown(platform, "unexpected answer")
    status = int(d.get("status") or 400)
    if "error" in d or status >= 400:  # also when the platform gave no reason (a broken page instead of an answer)
        e = d.get("error")
        if not (e.get("code") or e.get("message") if isinstance(e, dict) else e):
            e = {"code": status, "message": f"HTTP {status}"}
        return Answer(status if status >= 400 else 400, {"error": e})
    return Answer(200, d.get("data") if isinstance(d.get("data"), dict) else {})


def check(platform: str, app_id: str) -> None:
    """Before the platform's page opens: is the relay there, and does it serve this app? RelayDown when not."""
    d = _request(platform, "GET", "/")
    if d.get("tiktok" if platform == "tiktok" else "meta") != app_id:
        raise RelayDown(platform, "it doesn't serve this app")
