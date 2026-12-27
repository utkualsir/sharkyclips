"""Tests run against a throwaway settings folder and workspace, never the real ones."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

_home = Path(tempfile.mkdtemp(prefix="sharkyclips-test-home-"))
(_home / "workspace").mkdir()
(_home / "config.json").write_text(json.dumps({"workspace_dir": str(_home / "workspace"),
                                               "llm_enabled": False}), encoding="utf-8")
os.environ["SHARKYCLIPS_HOME"] = str(_home)
os.environ["SHARKYCLIPS_NO_MIGRATE"] = "1"  # never touch the real shortcuts / ~/.clipforge
os.environ["SHARKYCLIPS_SYSTEM_LANGUAGE"] = "en"  # 1.2.125: never this computer's display language in a test
os.environ["SHARKYCLIPS_NO_UPDATE_CHECK"] = "1"  # 1.2.97: no GitHub / git fetch from a test server
os.environ["SHARKYCLIPS_WINDOW"] = "0"  # 1.2.97: tests never open the app window
os.environ["SHARKYCLIPS_PUBLISH_LOOP"] = "0"  # tests tick the publish scheduler themselves
os.environ["SHARKYCLIPS_SHORTS_CHECK"] = "0"  # 1.2.108: never ask the real youtube.com from a test
os.environ["SHARKYCLIPS_STATUS_URL"] = ""  # 1.2.136: never ask the real sharkyclips.com from a test
os.environ["SHARKYCLIPS_LIVE_LOOP"] = "0"  # no watcher / hotkey / chat / Telegram threads in tests
os.environ["SHARKYCLIPS_LOL_EVENTS"] = "0"  # 1.2.89: no LoL match recorder thread in tests
os.environ["SHARKYCLIPS_NO_PREFETCH"] = "1"  # 1.2.98: no early game scan thread (test_speed_first_look turns it on)
os.environ["SHARKYCLIPS_NO_LAUGH_DOWNLOAD"] = "1"  # 1.2.107: no model download thread (test_laugh_model turns it on)
os.environ["SHARKYCLIPS_LOST_CHECKS"] = "0"  # 1.2.127: test projects never had a voice pass (test_goes_on_after_restart turns it on)
os.environ["SHARKYCLIPS_VOD_COOKIES"] = "none"  # 1.2.95: never read a real browser sign-in in tests
os.environ["SHARKYCLIPS_VOD_CAPTURE"] = "0"  # 1.2.95: no background browser for Kick / Twitch pages
os.environ["SHARKYCLIPS_YTDLP_AUTOUPDATE"] = "0"  # 1.2.95: no yt-dlp update on server start
os.environ["SHARKYCLIPS_LOL_DEFAULT_PORT"] = "0"  # never read a real game on 127.0.0.1:2999 from a test
# 1.2.132: no SharkyClips TikTok / Meta app and never the real sign-in relay, unless a test brings its own
os.environ["SHARKYCLIPS_OFFICIAL_APPS"] = str(_home / "no-official-apps.json")
os.environ["SHARKYCLIPS_RELAY_ENDPOINT"] = "http://127.0.0.1:9"
os.environ.pop("SHARKYCLIPS_OFFICIAL_AUDITED", None)
os.environ["SHARKYCLIPS_STUCK_GAMES"] = "0"  # 1.2.102: never report the real PC's games from a test
os.environ.pop("SHARKYCLIPS_STUCK_GAMES_FAKE", None)
os.environ.pop("SHARKYCLIPS_TG_ENDPOINT", None)
os.environ.pop("SHARKYCLIPS_TWITCH_IRC", None)
os.environ["OBS_HOME"] = str(_home / "no-obs")  # never read the real OBS settings
os.environ["SHARKYCLIPS_NO_KEYCHAIN"] = "1"  # macOS: never touch the real login Keychain
os.environ.pop("SHARKYCLIPS_YT_ENDPOINT", None)
os.environ["SHARKYCLIPS_NO_BROWSER"] = "1"  # "Connect with Google" must not open a real browser
os.environ["SHARKYCLIPS_ASSIST_DEFAULT"] = "semi"  # 1.2.70: no assisted upload (a real browser) unless a test asks
os.environ.pop("SHARKYCLIPS_ASSIST_BROWSER", None)
os.environ.pop("SHARKYCLIPS_ASSIST_CMD", None)
os.environ["SHARKYCLIPS_NO_BLEEP_CHECK"] = "1"  # renders never load Whisper to re-listen to bleeps (tested directly)
os.environ["SHARKYCLIPS_NO_CPU_CHECK"] = "1"  # 1.2.83: no subprocess model check on CPU (tested directly)
# no built-in Google client unless a test sets one (the shipped google_client.json may be filled in)
os.environ["SHARKYCLIPS_SHARED_CLIENT"] = str(_home / "no-shared-client.json")
# never the real Downloads/SharkyClips (semi-automatic posts) or ~/SharkyClips (publish queue):
# 1.2.40's tests left 16 "Stream pub-mp-*" folders in a real Downloads folder
os.environ["SHARKYCLIPS_DOWNLOADS"] = str(_home / "downloads" / "SharkyClips")
os.environ["SHARKYCLIPS_QUEUE_HOME"] = str(_home / "queue-home")
# 1.2.56: the first-run downloads / GPU wheels / updates folder (never %LOCALAPPDATA%/SharkyClips)
os.environ["SHARKYCLIPS_RUNTIME"] = str(_home / "runtime")
os.environ.pop("SHARKYCLIPS_INSTALL_KIND", None)
os.environ.pop("SHARKYCLIPS_UPDATE_API", None)
os.environ.pop("CLIPFORGE_HOME", None)
os.environ.pop("SHARKYCLIPS_SUPERVISED", None)
os.environ["SHARKYCLIPS_ALLOWED_HOSTS"] = "testserver"  # TestClient's Host name (web/security.py)


def _guard_deletes() -> None:
    """CLAUDE.md "Safe deletes": during tests shutil.rmtree only removes things inside a temp
    folder (safe_delete.py); anything else (the real ~/.sharkyclips, projects, videos, the repo)
    raises UnsafeDelete instead of being deleted."""
    import safe_delete

    shutil.rmtree = safe_delete.guarded_rmtree


_guard_deletes()


def _token_by_default() -> None:
    """1.2.52: the UI sends the install's API token with every write request (web/security.py);
    TestClient does the same by default, like the UI. test_security.py drops it on purpose."""
    from starlette import testclient

    orig = testclient.TestClient.__init__
    if getattr(orig, "_sc_token", False):
        return

    def init(self, *a, **kw):
        from sharkyclips.web.security import TOKEN_HEADER, token

        headers = dict(kw.pop("headers", None) or {})
        headers.setdefault(TOKEN_HEADER, token())
        orig(self, *a, headers=headers, **kw)

    init._sc_token = True  # type: ignore[attr-defined]
    testclient.TestClient.__init__ = init  # type: ignore[method-assign]


_token_by_default()


def _offline_dns() -> None:
    """Import links in tests never need real DNS: names resolve to a public documentation
    address (netguard.py's SSRF check). test_security.py checks the real logic with its own resolver."""
    from sharkyclips import netguard

    netguard._resolve = lambda host: ["93.184.216.34"]


_offline_dns()


# 1.2.75 (docs/test-speed.md): files that start real browsers / servers / child processes and wait
# for them with short timeouts. Under parallel load (pytest -n) they time out, so the parallel pass
# runs `-m "not serial"` and a second, serial pass runs `-m serial`. Plain `pytest` runs everything.
SERIAL_FILES = {"test_assisted_upload.py", "test_cancel_final.py", "test_governor.py", "test_instance.py",
                "test_no_window.py", "test_stuck_exit.py", "test_tiktok_browser.py", "test_update_restart.py"}


def pytest_collection_modifyitems(config, items):
    """Mark the serial files; skip tests that need ffmpeg when it is not installed (CI installs it)."""
    for item in items:
        if item.path.name in SERIAL_FILES:
            item.add_marker(pytest.mark.serial)
    if shutil.which("ffmpeg"):
        return
    skip = pytest.mark.skip(reason="ffmpeg is not installed")
    for item in items:
        if "requires_ffmpeg" in item.keywords:
            item.add_marker(skip)


def pytest_collection_finish(session):
    """1.2.90 dev guard (CLAUDE.md rule 5, scripts/game_guard.py): a big test run doesn't start while
    a game's match runs on this PC (a few targeted tests still may). Off in CI; on when the owner says
    "run during the game" (SHARKYCLIPS_RUN_DURING_GAME=1)."""
    if hasattr(session.config, "workerinput") or len(session.items) < 150:
        return
    sys.path.insert(0, str(BACKEND.parent / "scripts"))
    try:
        import game_guard
    except ImportError:
        return
    if game_guard.check(f"the test run ({len(session.items)} tests)") != 0:
        pytest.exit("a game is running: test run not started (scripts/game_guard.py)", returncode=3)


@pytest.fixture(autouse=True)
def _fresh_length_target():
    """The channel length target is cached for 10 minutes: every test starts without it."""
    from sharkyclips import lengthfit

    lengthfit.clear_cache()
    yield
    lengthfit.clear_cache()


@pytest.fixture(autouse=True)
def _no_leaked_targets():
    """1.2.121 flake: a post remembers its platforms (publish "remember", Share), so a test that posted to Instagram
    / Facebook only left the next test file of that worker without YouTube (its title checks then never ran).
    Every test gets back the platform choice it started with."""
    from sharkyclips import config

    before = config.get("publish_targets")
    yield
    if config.get("publish_targets") != before:
        config.update(publish_targets=before)


def _calm_computer() -> None:
    """1.2.132: the governor of an app a test starts sees a calm computer. With the real sensors the parallel workers were
    "another program needs the CPU" for each other: they paused each other's ffmpeg until a test ran out of time (or, with
    the bug of test_frozen_child.py, for ever: CI's hung Linux job). test_governor.py makes its own Governor()."""
    from dataclasses import replace

    from sharkyclips import governor, sysmon

    orig = governor.install

    def install(busy=lambda: False, start=True):
        new = governor._gov is None
        g = orig(busy, start=False)
        if new:
            real = g.monitor.sample
            g.monitor.sample = lambda *a, **kw: replace(
                real(*a, **kw), cpu=5.0, cpu_ours=0.0, gpu=None, gpu_ours=None, gpu_temp=None, cpu_temp=None, video_decode=False,
                video_apps=set(), video_encode_pids=[], gpu_pids={}, user=sysmon.UserState(idle_seconds=0.0))
            g._scan_processes = lambda cfg: None  # no game / OBS of this computer
            if start:
                g.start()
        return g

    governor.install = install


_calm_computer()


@pytest.fixture(autouse=True)
def _no_leaked_pause():
    """A test that ticks a real Governor reads this PC's real state: while someone plays a game or
    watches a fullscreen video it decides to pause, and procs.suspend_all() then suspends every
    ffmpeg the NEXT tests start (an export hung forever). Never let a pause or an installed
    governor outlive its test."""
    from sharkyclips import governor, procs

    gov = governor._gov
    yield
    if procs._paused or procs._suspended:
        procs.resume_all()
    if governor._gov is not gov:
        if governor._gov is not None:
            governor._gov.stop()  # its thread too: every app a test started left one behind, and it went on pausing
        governor._gov = gov
    governor.set_current_job(None)



@pytest.fixture
def old_limits(monkeypatch):
    """1.2.50 capped automatic posting (3 a day per platform, one automatic retry). Tests of the
    retry / limit machinery itself run with the old, wider numbers."""
    from sharkyclips import platforms as PF, publishing as P
    from sharkyclips.web import multipost as M

    monkeypatch.setattr(M, "MAX_TRIES", 6)
    monkeypatch.setattr(PF, "AUTO_RETRY_MAX", 2)
    monkeypatch.setattr(P, "BACKOFF_S", [60, 300, 900, 3600, 3 * 3600])
    monkeypatch.setattr(P, "DAILY_MAX", 50)
    yield


@pytest.fixture
def meta_on(monkeypatch, old_limits):
    """1.2.50: Meta automation is off in the product (platforms.META_AUTOMATION). The tests of the
    Instagram API engine turn it on, so that code stays tested should it ever come back."""
    from sharkyclips import platforms as PF

    monkeypatch.setattr(PF, "META_AUTOMATION", True)
    yield
