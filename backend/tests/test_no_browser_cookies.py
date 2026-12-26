"""CLAUDE.md rule 7: tests and check scripts never touch the cookies of the browsers on this computer.

SHARKYCLIPS_VOD_COOKIES=none is the switch: with it the app reads no cookies at all, whatever the settings say. Every
script that uses the app sets it by itself, so nobody has to remember it when starting one.
"""

from __future__ import annotations

import ast
import importlib.util
import os
import re
import sys
from pathlib import Path

import pytest

from sharkyclips import browsers, config, ytdlp_tool

ROOT = Path(__file__).resolve().parents[2]
NAME = "SHARKYCLIPS_VOD_COOKIES"
YT = "https://www.youtube.com/watch?v=aqz-KE-bpKQ"
# (backend/tests/*.py run under conftest.py, which sets it for all of them)
FOLDERS = ("scripts", "backend/tests/e2e", "frontend/scripts", "docs")


def _files(*suffixes: str) -> list[Path]:
    return sorted(p for d in FOLDERS for p in (ROOT / d).rglob("*") if p.suffix in suffixes and "__pycache__" not in p.parts)


def _uses_the_app(text: str) -> bool:
    for n in ast.walk(ast.parse(text)):
        names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
        if any(x.split(".")[0] == "sharkyclips" for x in names):
            return True
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.search(r"(^|/)cli\.py$|\b(import|from) sharkyclips\b", n.value):
            return True
    return False


def _sets_it(text: str) -> bool:
    """`os.environ.setdefault("SHARKYCLIPS_VOD_COOKIES", "none")` for the whole script, not somewhere inside a function."""
    return any(isinstance(n, ast.Expr) and ast.unparse(n) == f"os.environ.setdefault('{NAME}', 'none')" for n in ast.parse(text).body)


SCRIPTS = [p for p in _files(".py") if _uses_the_app(p.read_text(encoding="utf-8"))]


def test_the_scripts_are_found():
    names = {p.name for p in SCRIPTS}
    assert {"vod_check.py", "pipeline_bench.py", "quick-check.py", "golden_path.py", "own_keys_check.py", "installer_update_check.py",
            "layout-fixture.py", "record_real.py", "compare_picks.py"} <= names


@pytest.mark.parametrize("path", SCRIPTS, ids=lambda p: p.name)
def test_every_script_turns_cookies_off(path):
    text = path.read_text(encoding="utf-8")
    assert _sets_it(text), f'{path.name}: add os.environ.setdefault("{NAME}", "none") below its imports'
    if re.search(r'not \w+\.startswith\(\(?"SHARKYCLIPS_"', text):  # it starts the app without our variables: set there again
        assert re.search(rf'{NAME}(="none"|": "none")', text), f"{path.name}: the app it starts doesn't get {NAME}"


def test_servers_started_by_ci_or_by_hand_have_it_too():
    """Commands: the CI files, the installer's smoke test, and the ones written down at the top of the browser checks."""
    github = [p for p in (ROOT / ".github").rglob("*.yml")]
    seen = 0
    for p in [*_files(".mjs", ".py", ".sh", ".ps1"), *github, ROOT / "CLAUDE.md"]:
        for m in re.finditer(r"SHARKYCLIPS_HOME=[\"$<](?:[^`]|\n){0,700}?--port \d+", p.read_text(encoding="utf-8")):
            seen += 1
            assert f"{NAME}=none" in m.group(0), f"{p.name}: {m.group(0)[:90]}"
    assert seen >= 6
    smoke = (ROOT / "installer/windows/ci_smoke.ps1").read_text(encoding="utf-8")
    assert smoke.index(f"$env:{NAME} = 'none'") < smoke.index("Start-Process")


def test_nothing_asks_for_a_browser():
    for p in [*_files(".py", ".mjs", ".sh", ".ps1"), *(ROOT / ".github").rglob("*.yml")]:
        text = p.read_text(encoding="utf-8")
        assert not re.search(r"cookies-from-browser|cookiesfrombrowser|browser_cookie3", text), p.name
        for value in re.findall(rf"""{NAME}["']?\]?\s*[=:,]+\s*["']?(\w+)""", text):
            assert value in ("none", "a"), (p.name, value)  # ("a": vod_check's own --cookies, below)


@pytest.mark.parametrize(("args", "want"), [([], "none"), (["--cookies", "firefox"], "firefox")])
def test_vod_check_reads_cookies_only_when_told_to(monkeypatch, args, want):
    spec = importlib.util.spec_from_file_location("vod_check_cookies", ROOT / "scripts" / "vod_check.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    seen = []

    def check(url, *a):
        seen.append(os.environ.get(NAME))
        return {"url": url, "platform": "twitch", "ok": True}

    monkeypatch.setenv(NAME, "chrome")  # left over in the window it is started from
    monkeypatch.setattr(mod, "check", check)
    monkeypatch.setattr(mod.vodfetch, "_http", lambda: None)
    monkeypatch.setattr(sys, "argv", ["vod_check.py", "https://www.twitch.tv/videos/1", *args])
    assert mod.main() == 0 and seen == [want]


def test_the_switch_closes_every_way_to_the_cookies(monkeypatch, tmp_path):
    """Also with a browser and a cookies.txt chosen in the settings (a copy of real settings), and on the Settings page, which
    asks whether each browser can be read by reading it."""
    import yt_dlp.cookies

    from sharkyclips import assist, vodfetch

    read = []
    monkeypatch.setattr(yt_dlp.cookies, "extract_cookies_from_browser", lambda *a, **k: read.append(a) or [1])
    monkeypatch.setattr(assist, "installed", lambda: {"chrome": "chrome.exe", "firefox": "firefox.exe"})
    monkeypatch.setattr(assist, "default_browser", lambda: "chrome")
    monkeypatch.setattr(browsers, "data_dir", lambda k: tmp_path)
    monkeypatch.setattr(browsers, "_cache", {})
    jar = tmp_path / "cookies.txt"
    jar.write_text("# Netscape HTTP Cookie File\n", encoding="utf-8")
    config.update(vod_cookies_browser="chrome", ytdlp_cookies_browser="firefox", ytdlp_cookies_file=str(jar))
    try:
        monkeypatch.setenv(NAME, "none")
        view = browsers.view(check=True)
        assert [b["readable"] for b in view["browsers"]] == [False, False] and view["using"] == "none"
        assert browsers.cookie_opts("chrome") == {} and vodfetch.cookie_ways("https://kick.com/a/videos/b") == (None, [])
        assert ytdlp_tool.cookie_opts(YT) == {}
        assert read == []
        monkeypatch.delenv(NAME)  # a user's own app: as chosen, and "not read" above was not remembered
        assert all(b["readable"] for b in browsers.view(check=True)["browsers"]) and len(read) == 2
        assert ytdlp_tool.cookie_opts(YT) == {"cookiefile": str(jar)}
    finally:
        config.update(vod_cookies_browser="auto", ytdlp_cookies_browser="", ytdlp_cookies_file="")
