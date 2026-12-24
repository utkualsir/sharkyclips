"""1.2.125 (before: English for everybody, 1.2.58): a NEW user starts in the language Windows / macOS shows, English when
it is none of the app's 12; a language someone already has stays.

- a fresh settings folder: config, /api/settings, the page itself, the content language, the splash page
- an existing config with another language keeps it: loading, saving other settings, skipping
  the onboarding and the What's new / Updates "seen" calls never reset it
- the UI falls back to English (i18n DEFAULT) and shows the language switcher in both top bars
  and on the Easy home screen
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from sharkyclips import config, languages, welcome

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "frontend" / "src"


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    h.mkdir()
    (h / "workspace").mkdir()
    monkeypatch.setenv("SHARKYCLIPS_HOME", str(h))
    from sharkyclips import appinstall

    monkeypatch.setattr(appinstall, "default_workspace", lambda *a: h / "workspace")  # not this computer's own videos
    return h


def _write(home: Path, data: dict) -> None:
    (home / "config.json").write_text(json.dumps({"workspace_dir": str(home / "workspace"), **data}), encoding="utf-8")


@pytest.mark.parametrize("system, want", [("tr", "tr"), ("tr-TR", "tr"), ("de_DE", "de"), ("zh-Hans-CN", "zh"), ("pt-BR", "pt"),
                                          ("sv-SE", "en"), ("en-US", "en"), ("", "en")])
def test_new_user_gets_the_system_language(home, monkeypatch, system, want):
    monkeypatch.setenv("SHARKYCLIPS_SYSTEM_LANGUAGE", system)
    assert config.load()["ui_language"] == want  # no config.json at all
    assert languages.content_language() == want  # titles and texts too
    from sharkyclips.web.app import app

    with TestClient(app) as c:
        assert c.get("/api/settings").json()["ui_language"] == want
        assert f'<meta name="sharkyclips-lang" content="{want}"' in c.get("/").text
    config.update(performance_mode="balanced")  # the first save keeps it ...
    monkeypatch.setenv("SHARKYCLIPS_SYSTEM_LANGUAGE", "fr")
    assert config.load()["ui_language"] == want  # ... also when Windows changes later


def test_someone_who_already_uses_the_app_keeps_their_language(home, monkeypatch, tmp_path):
    monkeypatch.setenv("SHARKYCLIPS_SYSTEM_LANGUAGE", "de")
    _write(home, {"ui_language": "tr"})
    assert config.load()["ui_language"] == "tr"
    _write(home, {"onboarding_done": True})  # never chose one: English, as it always was
    assert config.load()["ui_language"] == "en"
    (home / "config.json").write_text("{ broken", encoding="utf-8")
    assert config.load()["ui_language"] == "en"
    (home / "config.json").unlink()
    from sharkyclips import appinstall

    ws = tmp_path / "videos"
    (ws / "a-video").mkdir(parents=True)
    (ws / "a-video" / "meta.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(appinstall, "default_workspace", lambda *a: ws)
    assert config.load()["ui_language"] == "en"  # the settings are gone, the videos are here: not new


def test_the_command_line_keeps_the_language_after_the_first_video(home, monkeypatch, tmp_path):
    """Without the app nothing had saved settings before the first project existed: then it was "not new" any more."""
    from sharkyclips import ingest

    monkeypatch.setenv("SHARKYCLIPS_SYSTEM_LANGUAGE", "tr")

    def one(source, mode):
        (home / "workspace" / "v").mkdir()
        (home / "workspace" / "v" / "meta.json").write_text("{}", encoding="utf-8")

    monkeypatch.setattr(ingest, "_ingest", one)
    ingest.ingest("video.mp4")
    assert config.load()["ui_language"] == "tr" and languages.content_language() == "tr"


def test_the_real_system_answers(monkeypatch):
    monkeypatch.delenv("SHARKYCLIPS_SYSTEM_LANGUAGE")
    assert languages.system_language() in languages.codes()


def test_existing_choice_is_kept(home):
    _write(home, {"ui_language": "tr", "onboarding_done": True, "seen_version": "1.2.56"})
    assert config.load()["ui_language"] == "tr"
    config.update(performance_mode="balanced")
    assert config.load()["ui_language"] == "tr"
    welcome.finish_onboarding({})  # "Skip" sends nothing: the language stays
    welcome.mark_seen()
    welcome.mark_updates_seen()
    assert config.load()["ui_language"] == "tr"
    from sharkyclips.web.app import app

    with TestClient(app) as c:
        assert c.get("/api/settings").json()["ui_language"] == "tr"
        c.post("/api/app/whats-new-seen", json={})
        c.post("/api/app/updates-seen", json={})
        assert c.get("/api/settings").json()["ui_language"] == "tr"


def test_splash_follows_the_config(home):
    out = welcome.write_splash("http://127.0.0.1:8000/")
    assert out is not None and '"en"' in out.read_text(encoding="utf-8")
    _write(home, {"ui_language": "tr"})
    out = welcome.write_splash("http://127.0.0.1:8000/")
    assert '"tr"' in out.read_text(encoding="utf-8")


def test_the_ui_falls_back_to_english_and_shows_the_switcher():
    i18n = (SRC / "i18n" / "index.tsx").read_text(encoding="utf-8")
    assert re.search(r'const DEFAULT = "en";', i18n)
    app = (SRC / "App.tsx").read_text(encoding="utf-8")
    # both top bars (Easy + Pro) carry the switcher inside the "..." menu (1.2.81)
    assert app.count("<MoreMenu") >= 2
    assert "chooseLanguage" in (SRC / "components" / "MoreMenu.tsx").read_text(encoding="utf-8")
    assert "<LanguageSwitcher big />" in (SRC / "pages" / "EasyHome.tsx").read_text(encoding="utf-8")
    assert "<LanguageSwitcher" in (SRC / "pages" / "Library.tsx").read_text(encoding="utf-8")
    # the server's choice wins unless this browser picked one itself (meta.tsx)
    assert 'localStorage.getItem("cf-lang-set") === "1"' in (SRC / "meta.tsx").read_text(encoding="utf-8")
