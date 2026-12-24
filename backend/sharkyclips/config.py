"""User settings stored as JSON in the user's home directory (~/.sharkyclips/config.json).

Set SHARKYCLIPS_HOME to use a different settings folder (the old CLIPFORGE_HOME still works).
The old ~/.clipforge folder is moved here on the first start (migrate.py).
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Any

from . import languages
from .errors import SharkyClipsError

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORKSPACE = REPO_ROOT / "workspace"

DEFAULTS: dict[str, Any] = {
    "config_version": 1,
    "workspace_dir": None,  # None -> <repo>/workspace (installed copy: Videos/SharkyClips)
    "ui_language": languages.DEFAULT_UI_LANGUAGE,
    # 1.2.97: the app window (desktop.py) and in-app updates (autoupdate.py)
    "window_mode": "window",  # "window" (own app window when possible) | "browser"
    "window_geometry": None,  # {"x", "y", "w", "h", "maximized"} of the last session
    "update_auto_check": True,  # look for a new version at start and once a day
    # 1.2.98: closing the window keeps SharkyClips running in the tray (LoL match data, "Say clip it",
    # running jobs go on); "start_with_windows" = a Startup shortcut that starts it quietly in the tray
    "close_to_tray": True,
    "start_with_windows": False,
    "tray_hint_shown": False,  # the one-time "SharkyClips is still running here" notice
    "output_language": languages.DEFAULT_OUTPUT_LANGUAGE,
    # 1.2.53: the "content language" (= output_language, kept under both names) drives AI titles,
    # descriptions, hashtags, captions and YouTube metadata; UI language stays separate.
    "spanish_variant": "es-419",  # es-419 (Latin America) | es-ES (Spain)
    "default_mode": "gaming",
    # 1.2.109 the long video (longfacts.py): edited | raw | off (None = as "full_upload_default" says)
    "long_video": None,
    "comment_question": False,  # 1.2.109 a question to the viewers at the end of every new Short (question.py)
    "transcribe_language": "auto",
    "transcribe_model": "auto",
    "download_max_height": 1080,
    # 1.2.78 YouTube links: the sign-in of your own browser for YouTube's bot check (ytdlp_tool.py)
    "vod_cookies_browser": "auto",  # 1.2.95: Kick / Twitch sign-in: auto | none | chrome | edge | opera | operagx | brave | vivaldi | firefox
    "telegram_proxy": "",  # 1.2.95 (#43): http://host:port or socks5://host:port, only for Telegram
    "ytdlp_cookies_browser": "",  # "" | firefox | chrome | edge | brave | opera | vivaldi | chromium
    "ytdlp_cookies_file": "",  # or a cookies.txt (Netscape format)
    # Extra highlight trigger words per language, merged with the built-in lists.
    # {"tr": ["kral"]} or {"tr": {"reaction": ["kral"], "study": ["ezber"]}}
    "custom_triggers": {},
    # Preview/clip encoder: "auto" (first working hardware encoder, else CPU) or an ffmpeg
    # name: h264_nvenc, h264_videotoolbox, h264_qsv, h264_amf, libx264
    "video_encoder": "auto",
    # Local LLM (Ollama). "auto" picks by hardware: qwen3.5:9b with 8 GB+ VRAM, else the fallback.
    "llm_enabled": True,
    "llm_model": "auto",
    "llm_fallback_model": "qwen3.5:4b",
    "llm_num_ctx": 8192,
    # "Fast analysis": the small model (llm_fallback_model) and fewer title drafts.
    "fast_analysis": False,
    # Titles / descriptions: "auto" = the big model and more drafts while the PC is idle or in
    # Turbo mode, "best" = always, "normal" = never (quality over speed for titles).
    "metadata_quality": "auto",
    # Run the AI analysis (titles, viral score, ...) by itself after highlights are found.
    "auto_analyze": True,
    # Names and words AI titles must spell exactly like this (game maps, operators, nicknames,
    # your own words). A list, or per output language: {"all": [...], "tr": [...]}.
    "glossary": [],
    # 1.2.78 caption words (vocab.py): {"all": [...], "<game id>": [...]} = Whisper hints + spelling fixes
    "caption_vocab": {},
    "channel_text": None,  # Brand kit > Channel text: channel hashtags, tag names, socials block
    "ollama_url": "http://127.0.0.1:11434",
    # Chat reacts a few seconds after the moment; the chat curve is shifted back by this much.
    "chat_delay": 5,
    # Resource governor (governor.py): "silent" (pauses for games / fullscreen / video, full
    # speed when you're away), "balanced" (throttled, never pauses) or "turbo" (full speed).
    "performance_mode": "silent",
    "perf_idle_minutes": 3,  # no keyboard/mouse input this long (or a locked screen) = full speed
    "perf_pause_games": False,  # 1.2.84: pause while a game's match runs - only when the user turns it on
    "perf_pause_fullscreen": True,
    "perf_pause_video": True,
    "perf_pause_busy": True,  # other apps keep the CPU / GPU busy
    "perf_idle_only": False,  # Silent: only work while you're away
    "perf_gpu_temp_limit": 85,  # degC: pause until 10 degC cooler
    "perf_vram_headroom_mb": 0,  # VRAM always left free for other apps; 0 = auto (2 GB on 8 GB)
    "perf_games": None,  # process names that pause Silent mode; None = built-in list
    # Windows: let Ollama start with Windows (its installer/updater adds a Startup shortcut;
    # SharkyClips moves it away unless this is on - SharkyClips starts Ollama itself when needed).
    "ollama_autostart": False,
    # UI motion: "full", "reduced" (simple fades) or "off". The OS "reduce motion" setting
    # always means at most "reduced". ui_theme: last theme picked in the UI (the launcher's
    # splash page uses it, it can't read the browser's storage).
    "ui_motion": "full",
    "ui_theme": None,
    # 1.2.69 Settings > Personalization: preset, mode, accent, own colours (personal.clean) and the
    # splash page's colours of that theme (welcome.clean_splash).
    "ui_personal": None,
    "ui_splash": None,
    # Editing tools (1.2.4). Word lists per language replace the built-in ones when set:
    # {"tr": ["amk", "siktir*"]} / {"tr": {"sure": ["ııı"], "maybe": ["şey"]}}
    "profanity_lists": {},
    "filler_lists": {},
    "cut_silence_ms": {},  # {"light": 800, "strong": 450}: silences longer than this are cut
    "music_dir": None,  # None -> ~/.sharkyclips/music
    "music_credit": None,  # None -> "Music: {title} by {artist}" (added to YouTube descriptions)
    "music_credit_enabled": True,
    "brand_presets": [],  # brand kit presets (edit/brand.py); the active one is brand_active
    "brand_active": None,
    # YouTube Data API units per day of the user's own Google Cloud project (Google's default).
    "youtube_daily_quota": 10000,
    # 1.2.17 automation + live (watch.py, markers.py, livechat.py, phone.py, web/live.py)
    "auto_clip_enabled": False,  # watch the recording folder(s); a finished recording -> Easy clips
    "watch_folders": None,  # None -> the folder OBS records into (detected)
    "watch_render_top": 6,
    "watch_publish": "off",  # off | plan | now: what happens to the best clips of an auto project
    "watch_publish_top": 3,
    "watch_min_minutes": 2,  # shorter recordings are skipped
    # 1.2.57 channel monitoring (channels.py, web/channels_api.py; the channels in <settings>/channels.json)
    "channel_pause_metered": True,  # no VOD downloads on a metered connection
    "channel_pause_games": False,  # on: a VOD download doesn't start while a match runs (1.2.84: off by default)
    "channel_min_free_gb": 5,  # always left free on the projects drive
    "channel_min_minutes": 5,  # shorter streams / uploads are skipped
    "marker_hotkey": "ctrl+alt+c",
    "marker_hotkey_enabled": True,
    # 1.2.77: say one of these while recording / streaming to mark a moment (found in the transcript
    # afterwards with the local Whisper; 1.2.96: also heard live when "Say clip it" is on)
    "marker_phrases": ["clip it", "klip al", "zrób klipa"],
    "marker_phrases_enabled": True,
    # 1.2.96 "Say clip it": the microphone is heard live (voiceclip.py). OFF until switched on.
    "voice_clip_enabled": False,
    "voice_clip_device": "",  # "" = the first microphone
    "voice_clip_sensitivity": "normal",  # low | normal | high
    "voice_clip_sound": True,  # a short sound when a phrase is heard
    "disk_limit_gb": 0,  # 1.2.96: "SharkyClips uses at most X GB" (0 = no limit; a warning only, never a delete)
    "live_clip_command": "!clip",
    "live_twitch_channel": "",  # read-only: "!clip" from you / your mods + chat for the bubbles
    "live_youtube_chat": False,
    "live_chat_record": True,
    "obs_websocket": "auto",  # auto (OBS's own websocket config) | off
    "phone_send": True,  # ready clips go to the paired Telegram bot
    "phone_send_top": 3,
    "phone_lan": False,
    # 1.2.42: automatic TikTok through TikTok Studio in SharkyClips' own browser profile
    # 1.2.47: days a deleted project / clip stays in the trash (0 = deleted for good at once)
    "trash_keep_days": 30,
    "tiktok_browser": "auto",  # auto (Chrome, then Edge, then Playwright's Chromium) | chrome | msedge | chromium  # the phone approval page on the Wi-Fi (needs an access PIN)
    "replay_smooth": "auto",  # instant replay frames: auto | motion | blend
    # Easy mode clip length target per mode, set from the channel's own views (lengthfit.py):
    # {"gaming": {"min": 30, "max": 45}}. Empty = the built-in targets until enough published
    # clips have views; then the learned target wins.
    "length_targets": {},
    # 1.2.53 Settings > Performance (perf.py): where the AI runs and the Light preset for slow PCs
    "processing_device": "auto",  # auto | cpu | gpu (auto never uses a weak integrated GPU)
    "performance_preset": "auto",  # auto (Light on a weak PC) | light | normal
    "voices_on_light": False,  # voice separation also with the Light preset
    "light_checked": False,
    "light_auto_picked": False,
    # Set by `doctor` when the GPU smoke test fails even after upgrading libraries.
    "force_cpu": False,
    "force_cpu_reason": None,
    # Fingerprint of the last GPU setup that passed the smoke test.
    "gpu_verified": None,
}


def config_dir() -> Path:
    override = os.environ.get("SHARKYCLIPS_HOME") or os.environ.get("CLIPFORGE_HOME")
    return Path(override).expanduser() if override else Path.home() / ".sharkyclips"


def config_path() -> Path:
    return config_dir() / "config.json"


def load() -> dict[str, Any]:
    cfg = dict(DEFAULTS)
    path = config_path()
    try:
        data = json.loads(read_text(path))
        if isinstance(data, dict):
            cfg.update(data)
    except FileNotFoundError:
        cfg["ui_language"] = _first_language()
    except (OSError, ValueError):
        pass  # a broken config falls back to defaults; update() keeps a copy of it
    return cfg


_stuck: dict[Path, float] = {}


def read_text(path: Path, seconds: float = 2.0) -> str:
    """A settings file's text. On Windows a file can't be opened for a moment while it is being replaced or checked by
    an antivirus: that is waited out (1.2.125), because "can't open" was taken for "no settings yet" and the next
    save then wrote the defaults over the user's own. utf-8-sig: Windows editors sometimes save JSON with a BOM."""
    end = time.monotonic() + seconds
    while True:
        try:
            text = path.read_text(encoding="utf-8-sig")
            _stuck.pop(path, None)
            return text
        except PermissionError:
            # only Windows locks for a moment; and a file that stayed shut is not waited for at every single read
            if os.name != "nt" or time.monotonic() < _stuck.get(path, 0):
                raise
            if time.monotonic() >= end:
                _stuck[path] = time.monotonic() + 30
                raise
            time.sleep(0.02)


def _first_language() -> str:
    """1.2.125: no settings at all = somebody new: the language Windows / macOS shows. The first save keeps it. Settings
    that exist never change (they carry a language, or stay English), nor does someone whose videos are already here."""
    from . import appinstall

    try:
        if any(appinstall.default_workspace().glob("*/meta.json")):
            return languages.DEFAULT_UI_LANGUAGE
    except OSError:
        pass
    return languages.system_language()


_lock = threading.RLock()


def save(cfg: dict[str, Any]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        write_text(path, json.dumps(cfg, indent=2, ensure_ascii=False))


def write_text(path: Path, text: str) -> None:
    """Writes a settings file in one step: it holds the old text or the new one, never half of it."""
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    # Windows: replacing fails while another thread / process has config.json open for
    # reading (the governor reads it every few seconds). That lasts milliseconds: retry.
    for attempt in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 39:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.025)


def get(key: str) -> Any:
    return load().get(key, DEFAULTS.get(key))


def update(**values: Any) -> dict[str, Any]:
    with _lock:
        path = config_path()
        if path.is_file():
            try:
                json.loads(read_text(path))
            except PermissionError as exc:  # this change fails, the user's settings stay
                raise SharkyClipsError(f"The settings file can't be opened: {path}",
                                       "It may be in use by another program, or belong to another user of this computer. Try again in a moment.",
                                       code="settings_locked") from exc
            except ValueError:  # broken (or not UTF-8): kept as it is next to the file that is written new
                path.with_name("config.broken.json").write_bytes(path.read_bytes())
        cfg = load()
        cfg.update(values)
        save(cfg)
        return cfg


def workspace_dir() -> Path:
    custom = get("workspace_dir")
    if custom:
        path = Path(custom).expanduser()
    else:  # 1.2.56: an installed copy keeps its projects in Videos/SharkyClips (appinstall.py)
        from . import appinstall

        path = appinstall.default_workspace()
    path.mkdir(parents=True, exist_ok=True)
    return path
