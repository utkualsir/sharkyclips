"""1.2.95 (#37): Kick and Twitch VODs that arrive whole, with no ads, or not at all.

Why: in Dec 2026 Kick sent its VODs through an ad-insertion proxy (AWS MediaTailor behind
web.kick.com/api/v1/stream/manifest.m3u8). From some countries (the report: Turkey, signed in) that
playlist was a 30 s PUBG ad instead of a 6 h stream; yt-dlp downloaded it "successfully" and the
import failed only at the end. Twitch can stitch ads into a playlist the same way.

How:
  1. lookup(): the VOD's real length from the site's own data (Kick's video list / playback info,
     Twitch's GQL), and the clear "impossible" cases at once (deleted, subscribers only, region).
  2. Download paths, tried in order until one passes the check:
       Kick:   official source playlist (stream.kick.com, what the VOD page carries: no ad proxy)
               -> yt-dlp (+ impersonation when curl_cffi is installed) -> yt-dlp without cookies
               -> yt-dlp with the cookies of each other installed browser -> the site's own player
               in a background browser (we read the playlist it asks for)
       Twitch: yt-dlp -> official GQL token + usher playlist -> without cookies -> other browsers
               -> background browser
  3. Before downloading, each path's playlist is read: ad segments are removed (CUE-OUT / CUE-IN,
     ad DATERANGEs such as Twitch's "twitch-stitched-ad", ad segment titles, short runs between
     discontinuities served from another place than the stream) and the rest must match the VOD's
     length. If not, nothing is downloaded and the next path is tried.
  4. Our own HLS download: parallel segments with waits and retries (403 / 405 / 429 / 5xx /
     network), kept in a parts folder so a broken download continues where it stopped, muxed by
     ffmpeg (copy, no re-encode). The finished file's length is checked again.

Twitch's muted parts (copyright) are normal segments: they stay. Which path worked, and every
path that was tried, goes into the log and the project's meta (bug reports show it).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Callable
from urllib.parse import urljoin, urlparse

from . import kick
from .errors import SharkyClipsError
from .vodjoin import PathFailed, Run, disk_full, is_disk_full, join

if TYPE_CHECKING:
    from .part import Part

UA = kick.UA
TWITCH_CLIENT_ID = "kimne78kx3ncx6brgo4mv6wki5h1ko"  # the public web player's id (what yt-dlp uses too)
AD_CLASSES = ("twitch-stitched-ad", "twitch-ad", "twitch-maf-ad", "twitch-ad-quartile", "com.apple.hls.interstitial")
AD_TITLE = re.compile(r"amazon|stitched|(^|\W)ad(s)?(\W|$)|^ad[-_|]", re.I)
RETRY_STATUS = (403, 405, 408, 425, 429, 500, 502, 503, 504)
WORKERS = 6


def _gql() -> str:
    return os.environ.get("SHARKYCLIPS_TWITCH_GQL", "https://gql.twitch.tv/gql")


def _usher() -> str:
    return os.environ.get("SHARKYCLIPS_TWITCH_USHER", "https://usher.ttvnw.net").rstrip("/")


def _sleep(s: float) -> None:
    time.sleep(s * float(os.environ.get("SHARKYCLIPS_VOD_WAIT_SCALE", "1")))


# ======================================================================= which links


_TWITCH_VOD = re.compile(r"^https?://(?:(?:www|m|go|player)\.)?twitch\.tv/(?:[^/?#]+/)?(?:videos?|v)/(\d+)", re.I)
_TWITCH_PLAYER = re.compile(r"^https?://player\.twitch\.tv/.*[?&]video=v?(\d+)", re.I)


def twitch_id(url: str) -> str | None:
    m = _TWITCH_VOD.match(url.strip()) or _TWITCH_PLAYER.match(url.strip())
    return m.group(1) if m else None


def handles(url: str) -> bool:
    """A Kick VOD or a Twitch VOD (clips keep the normal yt-dlp download: short MP4s, no HLS ads)."""
    if os.environ.get("SHARKYCLIPS_VOD_GUARD") == "0":
        return False
    link = kick.parse(url)
    return (link is not None and link.kind == "vod") or twitch_id(url) is not None


def platform(url: str) -> str:
    return "kick" if kick.is_kick(url) else "twitch"


# ======================================================================= HTTP


def _http():
    import requests

    from . import netguard

    own = {urlparse(u).netloc for u in (_gql(), _usher())}
    known: dict[str, bool] = {}

    class Public(requests.Session):
        """1.2.133: a playlist says where its parts are: never on this computer or the home network (redirects too)."""

        def send(self, request, **kw):
            at = urlparse(request.url)
            if at.netloc not in own:
                if at.netloc not in known:
                    known[at.netloc] = netguard.points_inside(f"{at.scheme}://{at.netloc}/")
                if known[at.netloc]:
                    raise PathFailed("the site's playlist points into the local network")
            return super().send(request, **kw)

    s = Public()
    s.headers.update({"User-Agent": UA})
    return s


def get_text(http, url: str, headers: dict | None = None, tries: int = 4) -> str:
    """A playlist (text) with waits and retries on temporary errors; PathFailed when it won't come."""
    last = ""
    for attempt in range(tries):
        try:
            r = http.get(url, timeout=30, headers=headers or {})
            if r.status_code == 200:
                return r.text
            last = f"HTTP {r.status_code}"
            if r.status_code not in RETRY_STATUS:
                break
        except PathFailed:
            raise
        except Exception as exc:  # noqa: BLE001 - network: wait and retry
            last = type(exc).__name__
        _sleep(min(20.0, 1.5 * 2 ** attempt))
    raise PathFailed(f"playlist not readable ({last})")


# ======================================================================= playlists


@dataclass
class Seg:
    url: str
    dur: float
    ad: bool = False
    span: tuple[int, int] | None = None  # EXT-X-BYTERANGE: (first byte, how many) of a bigger file
    name: str = ""  # what it is called on disk when its link never stays the same (YouTube)
    init: "Seg | None" = None  # EXT-X-MAP: the fMP4 start section this part needs
    locked: str = ""  # EXT-X-KEY: how the part is encrypted ("" = it isn't)
    group: int = 0  # goes up at every break (EXT-X-DISCONTINUITY)


@dataclass
class Playlist:
    url: str
    segments: list[Seg]
    headers: dict = field(default_factory=dict)

    @property
    def content(self) -> list[Seg]:
        return [s for s in self.segments if not s.ad]

    @property
    def content_s(self) -> float:
        return sum(s.dur for s in self.content)

    @property
    def ads_s(self) -> float:
        return sum(s.dur for s in self.segments if s.ad)


def _attrs(line: str) -> dict[str, str]:
    body = line.split(":", 1)[1] if ":" in line else ""
    return {k.upper(): v.strip().strip('"') for k, v in re.findall(r'([A-Za-z0-9-]+)=("[^"]*"|[^,]*)', body)}


def is_master(text: str) -> bool:
    return "#EXT-X-STREAM-INF" in text


def pick_variant(text: str, base: str, max_height: int) -> str:
    """The best video variant up to max_height (the smallest one when all are taller); never audio-only."""
    lines = text.splitlines()
    variants: list[tuple[int, int, str]] = []
    for i, line in enumerate(lines):
        if not line.startswith("#EXT-X-STREAM-INF"):
            continue
        a = _attrs(line)
        uri = next((u.strip() for u in lines[i + 1:] if u.strip() and not u.startswith("#")), "")
        if not uri:
            continue
        h = int(a["RESOLUTION"].split("x")[1]) if "x" in a.get("RESOLUTION", "") else 0
        if h == 0 and "audio" in (a.get("VIDEO", "") + uri).lower():
            continue
        variants.append((h, int(float(a.get("BANDWIDTH", "0") or 0)), urljoin(base, uri)))
    if not variants:
        raise PathFailed("the playlist lists no video")
    fit = [v for v in variants if v[0] and v[0] <= max_height] or [min(variants, key=lambda v: (v[0] or 99999, v[1]))]
    return max(fit, key=lambda v: (v[0], v[1]))[2]


def _dir_of(url: str) -> str:
    p = urlparse(url)
    return f"{p.netloc}{p.path.rsplit('/', 1)[0]}"


def _span(text: str, url: str, ends: dict[str, int]) -> tuple[int, int] | None:
    """"<bytes>[@<first byte>]"; without a start it goes on where the last piece of the same file ended."""
    m = re.fullmatch(r"\s*(\d+)(?:@(\d+))?\s*", text)
    if not m:
        return None
    first = int(m.group(2)) if m.group(2) else ends.get(url, 0)
    ends[url] = first + int(m.group(1))
    return first, int(m.group(1))


def parse_media(text: str, base: str) -> list[Seg]:
    """The segments of a media playlist, ads marked (see the module notes for the rules)."""
    segs: list[Seg] = []
    groups: list[list[Seg]] = [[]]
    dur, title = 0.0, ""
    in_cue = False
    ad_range = False
    init: Seg | None = None
    inits: dict[tuple, Seg] = {}
    ends: dict[str, int] = {}
    span_text, locked = "", ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        up = line.upper()
        if up.startswith("#EXTINF"):
            head, _, title = line.split(":", 1)[1].partition(",")
            try:
                dur = float(head)
            except ValueError:
                dur = 0.0
        elif up.startswith("#EXT-X-CUE-OUT") and not up.startswith("#EXT-X-CUE-OUT-CONT"):
            in_cue = True
        elif up.startswith("#EXT-X-CUE-IN"):
            in_cue = False
        elif up.startswith("#EXT-X-DATERANGE"):
            a = _attrs(line)
            cls = a.get("CLASS", "").lower()
            if cls in AD_CLASSES or a.get("ID", "").lower().startswith(("stitched-ad", "ad-")) or \
                    any(k.startswith("X-TV-TWITCH-AD") for k in a):
                ad_range = True
        elif up.startswith("#EXT-X-DISCONTINUITY") and not up.startswith("#EXT-X-DISCONTINUITY-SEQUENCE"):
            ad_range = False
            groups.append([])
        elif up.startswith("#EXT-X-MAP"):  # fMP4: what comes before the next parts (it can change on the way)
            a = _attrs(line)
            url = urljoin(base, a.get("URI", ""))
            span = _span(a["BYTERANGE"], url, {}) if a.get("BYTERANGE") else None
            init = inits.setdefault((url, span), Seg(url, 0.0, span=span)) if a.get("URI") else None
        elif up.startswith("#EXT-X-KEY"):
            method = _attrs(line).get("METHOD", "").upper()
            locked = "" if method in ("", "NONE") else method
        elif up.startswith("#EXT-X-BYTERANGE"):
            span_text = line.split(":", 1)[1] if ":" in line else ""
        elif not line.startswith("#"):
            url = urljoin(base, line)
            seg = Seg(url, dur, ad=in_cue or ad_range or bool(title and AD_TITLE.search(title)),
                      span=_span(span_text, url, ends) if span_text else None, init=init, locked=locked,
                      group=len(groups) - 1)
            span_text = ""
            segs.append(seg)
            groups[-1].append(seg)
            dur, title = 0.0, ""
    # short runs between discontinuities served from somewhere else than the stream = inserted ads
    weight: dict[str, float] = {}
    for g in groups:
        for s in g:
            weight[_dir_of(s.url)] = weight.get(_dir_of(s.url), 0.0) + s.dur
    if len(groups) > 1 and weight:
        main = max(weight, key=weight.get)  # type: ignore[arg-type]
        for g in groups:
            if g and sum(s.dur for s in g) <= 240 and all(_dir_of(s.url) != main for s in g):
                for s in g:
                    s.ad = True
    return segs


def load(http, url: str, max_height: int = 1080, headers: dict | None = None) -> Playlist:
    text = get_text(http, url, headers)
    if not text.lstrip().startswith("#EXTM3U"):
        raise PathFailed("the answer is not a playlist")
    if is_master(text):
        url = pick_variant(text, url, max_height)
        text = get_text(http, url, headers)
    return Playlist(url, parse_media(text, url), dict(headers or {}))


def only_part(pl: Playlist, start: float, end: float | None) -> tuple[Playlist, float, float]:
    """1.2.134 (#22): the parts that hold [start, end) of the video, counted without the ads -> (them, where they really
    begin, where they really end). Ads between them stay marked, so the pieces around them are joined as always."""
    at = 0.0
    chosen: list[tuple[int, float, float]] = []
    for k, s in enumerate(pl.segments):
        if s.ad:
            continue
        if at + s.dur > start + 0.01 and (end is None or at < end - 0.01):
            chosen.append((k, at, at + s.dur))
        at += s.dur
    if not chosen:
        raise PathFailed("the playlist has nothing at that place")
    return Playlist(pl.url, pl.segments[chosen[0][0]:chosen[-1][0] + 1], pl.headers), chosen[0][1], chosen[-1][2]


def fits(content: float, expected: float | None) -> bool:
    """The playlist (ads removed) is the VOD. Longer than the site says by more than 10 s = something
    was added (an ad the markers didn't show); shorter by more than 1 % / 20 s = parts are missing.
    (Real VODs: the playlist and the site's length differ by under 1 s.) Short videos: 3 %, at least 1 s."""
    if not expected:
        return content > 0
    if expected < 120:
        return abs(content - expected) <= max(1.0, 0.03 * expected)
    return -max(20.0, 0.01 * expected) <= content - expected <= 10.0


def describe(pl: Playlist) -> str:
    from .ui import fmt_time

    ads = f", {fmt_time(pl.ads_s)} of ads removed" if pl.ads_s else ""
    return f"{fmt_time(pl.content_s)}{ads}"


# ======================================================================= what the site says


@dataclass
class Vod:
    url: str
    platform: str
    info: dict  # yt-dlp-like keys: id, title, duration, uploader, upload_date, extractor_key, webpage_url, categories
    extra: dict = field(default_factory=dict)  # Kick playback answer / Twitch login

    @property
    def expected(self) -> float | None:
        try:
            d = float(self.info.get("duration") or 0)
        except (TypeError, ValueError):
            return None
        return d or None


def _twitch_gql(http, payload: dict, tries: int = 4) -> dict:
    last = ""
    for attempt in range(tries):
        try:
            r = http.post(_gql(), json=payload, headers={"Client-ID": TWITCH_CLIENT_ID}, timeout=30)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
            if r.status_code not in RETRY_STATUS:
                break
        except Exception as exc:  # noqa: BLE001
            last = type(exc).__name__
        _sleep(min(20.0, 1.5 * 2 ** attempt))
    raise PathFailed(f"Twitch isn't answering ({last})")


def _twitch_lookup(url: str, http) -> Vod:
    vid = twitch_id(url)
    assert vid
    q = ('query { video(id: "%s") { id title lengthSeconds broadcastType status createdAt '
         'owner { login displayName } game { name } } }' % vid)
    v = ((_twitch_gql(http, {"query": q}).get("data") or {}).get("video"))
    if not v:
        raise SharkyClipsError("This Twitch video can't be found: it was deleted, or it is private.",
                               "Twitch keeps VODs for a limited time. Check the link on twitch.tv.", code="vod_gone")
    owner = v.get("owner") or {}
    info = {"id": f"v{vid}", "title": v.get("title") or f"Twitch VOD {vid}", "duration": v.get("lengthSeconds"),
            "uploader": owner.get("displayName") or owner.get("login"), "uploader_id": owner.get("login"),
            "upload_date": (v.get("createdAt") or "")[:10].replace("-", "") or None, "extractor_key": "TwitchVod",
            "webpage_url": f"https://www.twitch.tv/videos/{vid}",
            "categories": [(v.get("game") or {}).get("name")] if v.get("game") else [],
            "is_live": v.get("status") == "RECORDING"}
    out = Vod(url, "twitch", info, {"vid": vid})
    try:  # subscribers only / region: known at once (then only signed-in ways are tried, see paths())
        out.extra["usher"] = _twitch_usher(out, http)
    except SharkyClipsError as exc:
        out.extra["restricted"] = exc
    except PathFailed:
        pass
    return out


def lookup(url: str, http=None) -> Vod:
    """The VOD's facts (its real length) or a clear error for what can never work."""
    http = http or _http()
    if platform(url) == "kick":
        info = kick.vod(url, http)
        return Vod(url, "kick", info, {"playback": info.pop("_playback", {})})
    return _twitch_lookup(url, http)


# ======================================================================= paths


@dataclass
class Candidate:
    name: str
    url: str  # master or media playlist
    headers: dict = field(default_factory=dict)


def _twitch_official(vod: Vod, http) -> list[Candidate]:
    return [Candidate("twitch-official", vod.extra.pop("usher", None) or _twitch_usher(vod, http))]


def _twitch_usher(vod: Vod, http) -> str:
    """The usher playlist link for an anonymous viewer (SharkyClipsError: subscribers only / region)."""
    vid = vod.extra["vid"]
    q = ('query PlaybackAccessToken($vodID: ID!, $playerType: String!, $platform: String!) { '
         'videoPlaybackAccessToken(id: $vodID, params: {platform: $platform, playerBackend: "mediaplayer", '
         'playerType: $playerType}) { value signature } }')
    tok = ((_twitch_gql(http, {"operationName": "PlaybackAccessToken", "query": q,
                               "variables": {"vodID": vid, "playerType": "site", "platform": "web"}})
            .get("data") or {}).get("videoPlaybackAccessToken")) or {}
    if not tok.get("value"):
        raise PathFailed("no playback token")
    r = http.get(f"{_usher()}/vod/{vid}.m3u8", timeout=30,
                 params={"nauth": tok["value"], "nauthsig": tok["signature"], "allow_source": "true",
                         "allow_audio_only": "true", "player": "twitchweb", "playlist_include_framerate": "true"})
    if r.status_code == 403:
        _twitch_restricted(r.text)
        raise PathFailed("Twitch refused the playlist (HTTP 403)")
    if r.status_code != 200:
        raise PathFailed(f"usher HTTP {r.status_code}")
    return str(r.url)


def _twitch_restricted(body: str) -> None:
    """Raise the clear message when usher says what is wrong (subscribers only, region)."""
    try:
        data = json.loads(body)
    except ValueError:
        return
    items = data if isinstance(data, list) else [data]
    codes = " ".join(str(i.get("error_code", "")) + " " + str(i.get("error", "")) for i in items if isinstance(i, dict))
    low = codes.lower()
    if "restricted" in low or "sub" in low:
        raise SharkyClipsError("This Twitch VOD is for the channel's subscribers only.",
                               "Sign in to Twitch in your browser with a subscribed account and pick that browser in "
                               "Settings (Downloads), or download the video yourself and drop the file in.",
                               code="vod_subscriber_only")
    if "geo" in low or "region" in low or "country" in low:
        raise SharkyClipsError("Twitch doesn't show this VOD in your country.",
                               "Download the video another way and drop the file into SharkyClips.", code="vod_region")


def _kick_official(vod: Vod, http) -> list[Candidate]:
    out = [Candidate(name, u) for name, u in kick.vod_playlists(vod.info, vod.extra.get("playback") or {}, http)]
    if not out:
        raise PathFailed("Kick gave no playlist")
    return out


def _ytdlp(vod: Vod, max_height: int, cookies: dict, label: str) -> list[Candidate]:
    """yt-dlp's own pick for this VOD (its HLS playlist; the download is ours)."""
    from . import ingest

    yt_dlp = ingest.require_module("yt_dlp", "yt-dlp[default]")
    opts = {"quiet": True, "noplaylist": True, "skip_download": True, "socket_timeout": 30, "retries": 3,
            "logger": ingest._YdlLogger(), **cookies}
    if impersonate_available():
        opts["impersonate"] = _impersonate_target()
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(vod.info.get("webpage_url") or vod.url, download=False)
    except Exception as exc:  # noqa: BLE001
        text = re.sub(r"\s+", " ", ingest._ANSI.sub("", str(exc)).replace("ERROR:", "")).strip()
        if cookies and _cookie_error(text):
            raise PathFailed(f"cookies not readable ({text[:120]})") from exc
        raise PathFailed(text[:160]) from exc
    fmts = [f for f in info.get("formats") or [] if str(f.get("protocol", "")).startswith("m3u8")
            and f.get("vcodec") != "none" and f.get("url")]
    if not fmts:
        raise PathFailed("yt-dlp found no HLS video")
    fmts = [f for f in fmts if f.get("acodec") != "none"]
    if not fmts:  # the sound is a stream of its own there: this way would give a video without sound
        raise PathFailed("yt-dlp found only video without sound")
    fit = [f for f in fmts if (f.get("height") or 0) <= max_height] or fmts
    best = max(fit, key=lambda f: ((f.get("height") or 0), (f.get("tbr") or 0)))
    return [Candidate(label, best["url"], dict(best.get("http_headers") or {}))]


def _cookie_error(text: str) -> bool:
    from . import ytdlp_tool

    return any(m in text.lower() for m in ytdlp_tool.COOKIE_MARKERS)


def impersonate_available() -> bool:
    try:
        import curl_cffi  # noqa: F401

        return True
    except Exception:  # noqa: BLE001
        return False


def _impersonate_target():
    try:
        from yt_dlp.networking.impersonate import ImpersonateTarget

        return ImpersonateTarget("chrome")
    except Exception:  # noqa: BLE001
        return None


def _capture(vod: Vod, max_height: int) -> list[Candidate]:
    """Last way: the VOD page in a background browser (installed Edge / Chrome, a fresh SharkyClips
    profile, nothing clicked): the playlist the site's own player asks for."""
    if os.environ.get("SHARKYCLIPS_VOD_CAPTURE") == "0":
        raise PathFailed("background browser turned off")
    try:
        from playwright.sync_api import sync_playwright
    except Exception as exc:  # noqa: BLE001
        raise PathFailed("no background browser") from exc
    found: list[str] = []
    page_url = vod.info.get("webpage_url") or vod.url
    with sync_playwright() as p:
        browser = None
        for channel in ("msedge", "chrome"):
            try:
                browser = p.chromium.launch(channel=channel, headless=True)
                break
            except Exception:  # noqa: BLE001
                continue
        if browser is None:
            raise PathFailed("no background browser")
        try:
            ctx = browser.new_context(user_agent=UA)
            ctx.on("request", lambda r: found.append(r.url) if ".m3u8" in r.url else None)
            page = ctx.new_page()
            page.goto(page_url, wait_until="domcontentloaded", timeout=45000)
            html = page.content()
            for m in re.findall(r'https?://[^"\'\s\\]+?\.m3u8[^"\'\s\\]*', html):
                found.append(m)
            deadline = time.time() + 25
            while time.time() < deadline and not found:
                page.wait_for_timeout(1000)
        finally:
            browser.close()
    seen: list[str] = []
    for u in found:
        if u not in seen and "subtitles" not in u:
            seen.append(u)
    if not seen:
        raise PathFailed("the page asked for no playlist")
    masters = [u for u in seen if "master" in u or "usher" in u] or seen
    return [Candidate("browser-capture", u) for u in masters[:3]]


def cookie_ways(url: str) -> tuple[dict | None, list[tuple[str, dict]]]:
    """(the chosen browser's cookie options or None, [(label, options) of the other browsers])."""
    from . import browsers

    chosen = browsers.cookie_choice()
    first = browsers.cookie_opts(chosen) if chosen not in ("", "none") else None
    others = [(f"yt-dlp + {k} cookies", o) for k in browsers.cookie_order() if k != chosen
              and (o := browsers.cookie_opts(k))]
    return first, others


def paths(vod: Vod, max_height: int, http) -> list[tuple[str, Callable[[], list[Candidate]]]]:
    first, others = cookie_ways(vod.url)
    if vod.extra.get("restricted") is not None:  # only a signed-in browser can open it
        ways = ([("yt-dlp + browser cookies", first)] if first else []) + others
        return [(label, lambda o=opts, lb=label: _ytdlp(vod, max_height, o, lb)) for label, opts in ways]
    yt_main = ("yt-dlp" + (" + browser cookies" if first else ""),
               lambda: _ytdlp(vod, max_height, first or {}, "yt-dlp" + (" + browser cookies" if first else "")))
    official = ("official", (lambda: _kick_official(vod, http)) if vod.platform == "kick"
                else (lambda: _twitch_official(vod, http)))
    out = [official, yt_main] if vod.platform == "kick" else [yt_main, official]
    if first:
        out.append(("yt-dlp without cookies", lambda: _ytdlp(vod, max_height, {}, "yt-dlp without cookies")))
    for label, opts in others:
        out.append((label, lambda o=opts, lb=label: _ytdlp(vod, max_height, o, lb)))
    out.append(("browser-capture", lambda: _capture(vod, max_height)))
    only = os.environ.get("SHARKYCLIPS_VOD_PATHS")  # tests: a comma list of path name prefixes
    if only:
        keep = [x.strip() for x in only.split(",") if x.strip()]
        out = [p for p in out if any(p[0].startswith(k) for k in keep)]
    return out


# ======================================================================= the download


class Protected(PathFailed):
    """The parts are encrypted (EXT-X-KEY)."""


def _ident(seg: Seg) -> str:
    """What a part is, without its signed link: its path, for a piece of a bigger file which bytes."""
    path = seg.name or urlparse(seg.url).path
    return f"{path}#{seg.span[0]}+{seg.span[1]}" if seg.span else path


def _parts_dir(project_dir: Path, pl: Playlist) -> Path:
    names: list[str] = []
    init = None
    for s in pl.content:
        if s.init is not None and s.init is not init:  # other start section = other video, never the kept parts
            names.append("map:" + _ident(s.init))
        init = s.init
        names.append(_ident(s))
    key = hashlib.sha1("\n".join(names).encode()).hexdigest()[:12]
    return project_dir / f".vodparts-{key}"


def _part_name(i: int, seg: Seg) -> str:
    return f"{i:06d}.{'m4s' if seg.init is not None else 'ts'}"


def _save(r, seg: Seg, tmp: Path, stop: threading.Event) -> int:
    """The answer's bytes -> tmp. A server that ignores "Range" sends the whole file: only our piece is kept."""
    skip, want = (seg.span[0] if r.status_code == 200 else 0, seg.span[1]) if seg.span else (0, None)
    n = 0
    with open(tmp, "wb") as f:
        for chunk in r.iter_content(256 * 1024):
            if stop.is_set():
                raise PathFailed("stopped")
            if skip:
                cut = min(skip, len(chunk))
                skip, chunk = skip - cut, chunk[cut:]
            if want is not None:
                chunk = chunk[:want - n]
            f.write(chunk)
            n += len(chunk)
            if want is not None and n >= want:
                break
    if n == 0 or (want is not None and n < want):
        raise OSError("empty segment")
    return n


def _fetch_segment(http, seg: Seg, dest: Path, headers: dict, stop: threading.Event,
                   refresh: Callable[[], None] | None) -> int:
    if dest.is_file():
        return dest.stat().st_size
    if seg.span:
        headers = {**headers, "Range": f"bytes={seg.span[0]}-{seg.span[0] + seg.span[1] - 1}"}
    tmp = dest.with_suffix(".part")
    url = seg.url
    last = ""
    for attempt in range(8):
        if stop.is_set():
            raise PathFailed("stopped")
        try:
            r = http.get(url, timeout=60, headers=headers, stream=True)
            if r.status_code == 200 or (r.status_code == 206 and seg.span):
                n = _save(r, seg, tmp, stop)
                tmp.replace(dest)
                return n
            last = f"HTTP {r.status_code}"
            if r.status_code in (403, 404) and "-unmuted" in url:
                url = url.replace("-unmuted", "-muted")  # Twitch: the unmuted copy of a muted part is gone
                continue
            if r.status_code == 404 and attempt >= 2:
                break
            if r.status_code in (403, 410) and attempt == 2 and refresh is not None:
                refresh()  # signed segment links expired: read the playlist again
                url = seg.url
        except PathFailed:
            raise
        except Exception as exc:  # noqa: BLE001 - network: wait and retry
            if is_disk_full(exc):  # waiting doesn't help, and neither does another way
                stop.set()
                tmp.unlink(missing_ok=True)
                raise disk_full() from exc
            last = type(exc).__name__
        _sleep(min(30.0, 1.5 * 2 ** attempt))
    raise PathFailed(f"a part of the video didn't download ({last})")


def _runs(pl: Playlist, files: list[Path], init_at: dict[int, Path]) -> list[Run]:
    """The parts in pieces that ffmpeg can read in one go (vodjoin.py): a new one where an ad was cut out, and in an
    fMP4 stream at every break and every new start section."""
    out: list[Run] = []
    last: Seg | None = None
    at = -2
    kept = iter(files)
    for k, seg in enumerate(pl.segments):
        if seg.ad:
            continue
        new = last is None or k != at + 1 or seg.init is not last.init or (seg.init is not None and seg.group != last.group)
        if new:
            out.append(Run(init_at[id(seg.init)] if seg.init is not None else None, [], []))
        out[-1].parts.append(next(kept))
        out[-1].durs.append(seg.dur)
        last, at = seg, k
    return out


def get_parts(pl: Playlist, project_dir: Path, http=None,
              on_progress: Callable[[float, float], None] = lambda done, total: None,
              reload: Callable[[], Playlist] | None = None) -> tuple[Path, list[Path], dict[int, Path]]:
    """The playlist's content segments -> their folder, their files, and where the start sections are. Those that are
    already there from a stopped download are kept."""
    http = http or _http()
    segs = pl.content
    if any(s.locked for s in segs):
        raise Protected("the video is protected (encrypted)")
    parts = _parts_dir(project_dir, pl)
    try:
        parts.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        if is_disk_full(exc):
            raise disk_full() from exc
        raise
    inits = list({id(s.init): s.init for s in segs if s.init is not None}.values())
    init_at = {id(s): parts / f"init-{k:03d}.mp4" for k, s in enumerate(inits)}
    files = [parts / _part_name(i, s) for i, s in enumerate(segs)]
    total = sum(s.dur for s in segs)
    stop = threading.Event()
    lock = threading.Lock()
    refreshed = {"at": 0.0}

    def refresh() -> None:
        if reload is None:
            return
        with lock:
            if time.time() - refreshed["at"] < 60:
                return
            refreshed["at"] = time.time()
            try:
                fresh = reload().content
            except Exception:  # noqa: BLE001
                return
            by_name = {_ident(s): s.url for f in fresh for s in (f, f.init) if s is not None}
            for s in [*segs, *inits]:
                s.url = by_name.get(_ident(s), s.url)

    done = sum(s.dur for s, f in zip(segs, files) if f.is_file())
    on_progress(done, total)
    pool = ThreadPoolExecutor(max_workers=WORKERS)
    try:
        jobs = [(s, init_at[id(s)]) for s in inits] + list(zip(segs, files))
        futs = {pool.submit(_fetch_segment, http, s, f, pl.headers, stop, refresh if reload else None): s
                for s, f in jobs if not f.is_file()}
        for fut in as_completed(futs):
            fut.result()
            done += futs[fut].dur
            on_progress(done, total)  # the job's progress sink: raises when the job is cancelled
    except BaseException as exc:
        stop.set()
        pool.shutdown(wait=True, cancel_futures=True)
        if isinstance(exc, PathFailed):  # the others only stopped because one of them found the disk full: that is the reason
            for fut in futs:
                if not fut.cancelled() and getattr(fut.exception(), "code", None) == "disk_full":
                    raise fut.exception() from exc
        raise
    pool.shutdown(wait=True)
    return parts, files, init_at


def download(pl: Playlist, project_dir: Path, dest: Path, http=None,
             on_progress: Callable[[float, float], None] = lambda done, total: None,
             reload: Callable[[], Playlist] | None = None, compare: bool = False) -> Path:
    """The playlist's content segments -> dest (MP4, stream copy). Resumes from the parts folder. `compare`: see vodjoin.join."""
    parts, files, init_at = get_parts(pl, project_dir, http, on_progress, reload)
    total = sum(s.dur for s in pl.content)
    join(_runs(pl, files, init_at), dest, parts, lambda: on_progress(total, total), compare)
    shutil.rmtree(parts, ignore_errors=True)  # the download's own parts folder (resume data), never user files
    return dest


# ======================================================================= main


@dataclass
class Result:
    path: Path
    way: str
    attempts: list[dict]
    ads_removed_s: float = 0.0
    start: float = 0.0  # of a part: where it really begins and ends in the video
    end: float | None = None


def fetch(vod: Vod, project_dir: Path, max_height: int = 1080, http=None,
          status: Callable[[str], None] = lambda s: None,
          on_progress: Callable[[float, float], None] = lambda d, t: None,
          probe: Callable[[Path], float | None] | None = None, part: "Part | None" = None,
          on_part: Callable[[Path, float, float], None] = lambda file, start, end: None) -> Result:
    """Tries the paths in order; the first whose playlist AND finished file match the VOD wins. With a part the whole
    playlist is compared with the VOD all the same (an ad, a short copy), then only the part is downloaded."""
    from .ui import console, fmt_time

    http = http or _http()
    expected = vod.expected
    attempts: list[dict] = []
    dest = project_dir / "source.mp4"
    probe = probe or _probe_duration
    locked = False
    for name, make in paths(vod, max_height, http):
        if attempts:
            status("other_way")
        try:
            cands = make()
        except SharkyClipsError:
            raise  # subscribers only / region: no other path changes that
        except Exception as exc:  # noqa: BLE001
            attempts.append({"way": name, "result": _short(exc)})
            console.print(f"[dim]Download path {name}: {_short(exc)}[/]", soft_wrap=True)
            continue
        for cand in cands:
            try:
                pl = load(http, cand.url, max_height, cand.headers)
            except Exception as exc:  # noqa: BLE001
                attempts.append({"way": cand.name, "result": _short(exc)})
                continue
            if not fits(pl.content_s, expected):
                msg = f"playlist is {describe(pl)}, the VOD is {fmt_time(expected)}: not downloaded"
                attempts.append({"way": cand.name, "result": msg})
                console.print(f"[yellow]Download path {cand.name}: {msg}[/]", soft_wrap=True)
                continue
            status("downloading")
            want, begin, stop = expected, 0.0, None
            file = dest if part is None else dest.with_name("joined-source.mp4")  # (a part gets its name when its start is known)
            try:
                if part is not None:
                    pl, begin, stop = only_part(pl, part.start, part.end)
                    want = stop - begin
                download(pl, project_dir, file, http, on_progress,
                         reload=lambda c=cand: load(http, c.url, max_height, c.headers), **({"compare": True} if part is not None else {}))
            except PathFailed as exc:
                locked = locked or isinstance(exc, Protected)
                attempts.append({"way": cand.name, "result": _short(exc)})
                console.print(f"[yellow]Download path {cand.name}: {_short(exc)}[/]", soft_wrap=True)
                continue
            got = probe(file)
            if want and not fits(float(got or 0), want):
                bad = dest.with_name("rejected-download.mp4")
                file.replace(bad)
                attempts.append({"way": cand.name, "result": f"file is {fmt_time(got)}, the VOD is {fmt_time(want)}"})
                continue
            attempts.append({"way": cand.name, "result": "ok", "length": got, "ads_removed": round(pl.ads_s, 1)})
            console.print(f"Download path [bold]{cand.name}[/] worked: {describe(pl)} "
                          f"(after {len(attempts) - 1} other try/tries).", soft_wrap=True)
            if part is not None:
                from .part import first_picture

                begin -= first_picture(file) or 0.0  # the first picture can come some frames after the file's 0:00
                on_part(file, begin, float(stop or 0))
                file.replace(dest)
            return Result(dest, cand.name, attempts, pl.ads_s, begin, stop)
    if vod.extra.get("restricted") is not None:
        raise vod.extra["restricted"]  # no signed-in browser could open it: the clear message
    if locked:
        raise SharkyClipsError("This video is protected by the site, so SharkyClips can't download it.",
                               "If it is your own video, get the file from the site (or your recording) and drop it into "
                               "SharkyClips.", code="vod_protected")
    tried = "; ".join(f"{a['way']}: {a['result']}" for a in attempts)[:600]
    raise SharkyClipsError(
        f"SharkyClips tried {len(attempts)} ways, but the site sent no complete copy of this video "
        f"({fmt_time(expected)}).",
        "Try again in a few minutes, or download the video yourself and drop the file into SharkyClips. "
        f"Tried: {tried}", code="vod_no_complete_copy")


def _short(exc: BaseException) -> str:
    return (str(exc) or type(exc).__name__).replace("\n", " ")[:200]


def _probe_duration(path: Path) -> float | None:
    from . import audio

    try:
        return audio.probe(path).get("duration")
    except Exception:  # noqa: BLE001
        return None
