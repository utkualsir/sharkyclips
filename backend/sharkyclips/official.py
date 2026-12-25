"""Phase 3 (1.2.103): SharkyClips' OWN TikTok and Instagram apps, behind one switch per platform.

The goal: the user connects an account once ("Connect" -> the platform's own page -> "Allow") and
from then on "Share" posts everywhere by itself, through the official APIs only:
  tiktok  TikTok Content Posting API, Direct Post (Login Kit for Desktop, PKCE, loopback redirect
          http://127.0.0.1:*/api/platforms/tiktok/callback - TikTok allows a wildcard port there)
  reels   Instagram API with Unified Login (1.2.114: Meta closed "Instagram Login" for new apps): Facebook
          Login for Business with the configuration REELS_CONFIG, the person logs in with Instagram or
          Facebook, no Page needed. Meta wants one fixed redirect address, so the sign-in comes back to
          the website's small relay page RELAY, which sends the browser on to
          http://127.0.0.1:<port>/api/platforms/reels/callback; the port rides in the OAuth state, the
          code is good once, for a minute, and only together with our app's secret (at the relay)

Two different yeses of a platform, never mixed up (1.2.132):
  SWITCH   the app is APPROVED: everybody may connect with it
  AUDITED  its posting passed the platform's audit: it may post for everybody to see. TikTok audits the Content
           Posting API on its own, after the approval. Until then every TikTok clip goes as a draft into the user's
           TikTok inbox (platforms.tiktok_drafts_only), and nothing in the app offers anything else. When the audit is
           passed: AUDITED["tiktok"] = True and a release, everything else is there already.

There is no secret here and none in any build (1.2.132): only the apps' public ids, which every sign-in address shows
anyway. The one step that needs an app secret goes through the relay (relay.py, relay/ in the repo).

Tests: SHARKYCLIPS_OFFICIAL_API=tiktok,reels (approved), SHARKYCLIPS_OFFICIAL_AUDITED=tiktok (counts only while TikTok's
address is this computer), SHARKYCLIPS_OFFICIAL_APPS = a JSON file with other ids, or a file that isn't there: none.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

SWITCH = {"tiktok": True, "reels": False, "facebook": False}  # TikTok approved SharkyClips on 2026-12-25
AUDITED = {"tiktok": False, "reels": True, "facebook": True}  # Meta has one review for both: SWITCH says it all there
PLATFORMS = ("tiktok", "reels", "facebook")
# 1.2.116: Meta lets the people with a role on its app (owner, testers) use it before the approval, so Connect shows
# already; anybody else gets Meta's refusal and the helped way (web/helped.py)
BEFORE_APPROVAL = ("reels", "facebook")
RELAY = "https://utkualsir.github.io/sharkyclips-site/connect/instagram.html"
# The Facebook Login for Business configuration of SharkyClips' Meta app. Meta: "The config_id isn't a secret."
REELS_CONFIG = "2405857586618657"
# Public ids (they stand in the address of every sign-in page). Never a secret here: build_installer.py refuses it.
IDS = {"tiktok": {"client_key": "aw4277c4827h2wid"}, "reels": {"app_id": "1174552165136738", "config_id": REELS_CONFIG}}


def _forced() -> set[str] | None:
    raw = os.environ.get("SHARKYCLIPS_OFFICIAL_API")
    if raw is None:
        return None
    return {p.strip() for p in raw.split(",") if p.strip()}


def is_here(url: str | None) -> bool:
    """An address on this computer, and nothing that another reader could take for one somewhere else ("\\", "@")."""
    return bool(re.fullmatch(r"https?://(127\.0\.0\.1|localhost|\[::1\])(:\d{1,5})?(/[\w./~%-]*)?", url or ""))


def switched_on(platform: str) -> bool:
    forced = _forced()
    if forced is not None:
        return platform in forced
    return bool(SWITCH.get(platform))


def audited(platform: str) -> bool:
    """May SharkyClips' own app post there for everybody to see?"""
    if AUDITED.get(platform):
        return True
    raw = {p.strip() for p in (os.environ.get("SHARKYCLIPS_OFFICIAL_AUDITED") or "").split(",")}
    return platform in raw and is_here(os.environ.get("SHARKYCLIPS_TIKTOK_ENDPOINT"))


def app(platform: str) -> dict | None:
    """The public ids of SharkyClips' own app for the platform (never a secret), or None."""
    if platform == "facebook":  # the same Meta app and sign-in as Instagram
        platform = "reels"
    need = "client_key" if platform == "tiktok" else "app_id"
    ids = IDS.get(platform) or {}
    env = os.environ.get("SHARKYCLIPS_OFFICIAL_APPS")
    if env:
        try:
            data = json.loads(Path(env).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        ids = data.get(platform) if isinstance(data, dict) and isinstance(data.get(platform), dict) else {}
    if not str(ids.get(need) or "").strip():
        return None
    out = {need: str(ids[need]).strip()}
    if platform == "reels":
        out["config_id"] = str(ids.get("config_id") or REELS_CONFIG).strip()
    return out


def enabled(platform: str) -> bool:
    """SharkyClips' own app can be used: it is approved, or (Meta) people with a role on it may use it already."""
    if platform not in PLATFORMS:
        return False
    open_now = switched_on(platform) or (_forced() is None and platform in BEFORE_APPROVAL)
    return open_now and app(platform) is not None


def relay() -> str:
    """Instagram's redirect address (the website's sign-in page; tests point it at the fake server, loopback only)."""
    url = os.environ.get("SHARKYCLIPS_OFFICIAL_RELAY")
    if is_here(url):
        return url
    return RELAY
