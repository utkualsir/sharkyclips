"""1.2.125: Windows refuses to open, move or remove what another program (antivirus, search index) holds at that moment.
A real CI run failed on it (the emptied old settings folder could not be removed), and the same moment on config.json lost
a user's settings. Here a second "program" really holds the files for a while (Windows), or plays it (elsewhere)."""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path

import pytest

from sharkyclips import config, migrate
from sharkyclips.errors import SharkyClipsError

REAL = os.name == "nt"


class Held:
    """Another program has `path` open and shares nothing (share=3: others may read and write, not remove it), for
    `seconds` (None = until the end of the block)."""

    def __init__(self, path: Path, seconds: float | None, share: int = 0) -> None:
        import ctypes
        from ctypes import wintypes

        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.CreateFileW.restype = wintypes.HANDLE
        self.k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD,
                                       wintypes.DWORD, wintypes.HANDLE]
        self.k.CloseHandle.argtypes = [wintypes.HANDLE]
        # GENERIC_READ, OPEN_EXISTING, FILE_FLAG_BACKUP_SEMANTICS (= folders too)
        self.h = self.k.CreateFileW(str(path), 0x80000000, share, None, 3, 0x02000000, None)
        assert self.h not in (None, ctypes.c_void_p(-1).value), f"could not hold {path}"
        self.open = True
        self.t = threading.Timer(seconds, self.release) if seconds else None

    def release(self) -> None:
        if self.open:
            self.open = False
            self.k.CloseHandle(self.h)

    def __enter__(self) -> Held:
        if self.t:
            self.t.start()
        return self

    def __exit__(self, *_a) -> None:
        if self.t:
            self.t.join()
        self.release()


windows = pytest.mark.skipif(not REAL, reason="only Windows locks files like this")


@pytest.fixture
def homes(tmp_path, monkeypatch):
    old, new = tmp_path / ".clipforge", tmp_path / ".sharkyclips"
    old.mkdir()
    (old / "config.json").write_text(json.dumps({"ui_language": "tr", "glossary": ["Delta Force"]}), encoding="utf-8")
    (old / "title_feedback.json").write_text('{"votes": {"x": 1}}', encoding="utf-8")
    monkeypatch.setenv("SHARKYCLIPS_HOME", str(new))
    monkeypatch.setenv("CLIPFORGE_HOME", str(old))
    return old, new


def _cfg(folder: Path) -> dict:
    return json.loads((folder / "config.json").read_text(encoding="utf-8"))


@windows
@pytest.mark.parametrize("share", [3, 0])  # 3 = the CI failure
def test_the_old_folder_is_removed_when_it_was_only_held_for_a_moment(homes, share):
    old, new = homes
    with Held(old, 0.3, share):
        info = migrate.migrate_home()
    assert info["old_folder_removed"] and not old.exists() and info["not_moved_yet"] == []
    assert _cfg(new)["ui_language"] == "tr"


@windows
@pytest.mark.parametrize("both", [False, True])
def test_settings_held_for_a_moment_still_arrive(homes, both):
    old, new = homes
    if both:  # the app ran before the move: its defaults are there already
        new.mkdir()
        (new / "config.json").write_text(json.dumps({"ui_language": "en", "only_new": 1}), encoding="utf-8")
    with Held(old / "config.json", 0.3):
        migrate.migrate_home()
    cfg = _cfg(new)
    assert cfg["ui_language"] == "tr" and cfg["glossary"] == ["Delta Force"] and not old.exists()
    assert not both or cfg["only_new"] == 1


@windows
def test_settings_held_the_whole_time_come_with_the_next_start(homes, monkeypatch):
    old, new = homes
    real = migrate._patient
    monkeypatch.setattr(migrate, "_patient", lambda do, seconds=0.1: real(do, 0.1))
    read = config.read_text
    monkeypatch.setattr(config, "read_text", lambda p, seconds=0.1: read(p, 0.1))
    with Held(old / "config.json", None):
        info = migrate.migrate_home()
    assert info["not_moved_yet"] == [str(old / "config.json")]
    assert json.loads((new / "title_feedback.json").read_text(encoding="utf-8"))["votes"] == {"x": 1}
    # the app starts with defaults meanwhile, and the user changes one thing there
    config.update(performance_mode="turbo")
    (old / "later.txt").write_text("not ours to move any more", encoding="utf-8")
    info = migrate.migrate_home()
    assert info["not_moved_yet"] == [] and "config.json (merged)" in info["moved"]
    cfg = _cfg(new)
    assert cfg["ui_language"] == "tr" and cfg["glossary"] == ["Delta Force"] and cfg["performance_mode"] == "turbo"
    assert set(config.DEFAULTS) <= set(cfg)
    assert (old / "later.txt").is_file() and migrate.migrate_home() is None  # done now, for good


def test_what_you_chose_after_an_unfinished_move_stays(homes):
    """The old settings come one start later: they fill in, they never undo a newer choice."""
    old, new = homes
    new.mkdir()
    (new / migrate.MARKER).write_text(json.dumps({"not_moved_yet": [str(old / "config.json")]}), encoding="utf-8")
    config.update(glossary=["Baron"])  # every other value is only the default
    migrate.migrate_home()
    assert _cfg(new)["glossary"] == ["Baron"] and _cfg(new)["ui_language"] == "tr"


def test_a_broken_old_config_stays_where_it_is(homes):
    old, new = homes
    new.mkdir()
    (new / "config.json").write_text(json.dumps({"ui_language": "de"}), encoding="utf-8")
    (old / "config.json").write_text("{ broken", encoding="utf-8")
    info = migrate.migrate_home()
    assert _cfg(new)["ui_language"] == "de" and info["not_moved_yet"] == []
    assert (old / "config.json").read_text(encoding="utf-8") == "{ broken"


# ---------------------------------------------------------------- the running app's own settings


def _locked_once(monkeypatch, name: str, seconds: float) -> None:
    """Path.read_text of that file raises PermissionError for a while (every system)."""
    real, end = Path.read_text, time.monotonic() + seconds

    def read(self, *a, **k):
        if self.name == name and time.monotonic() < end:
            raise PermissionError(13, "in use", str(self))
        return real(self, *a, **k)

    monkeypatch.setattr(Path, "read_text", read)


@windows
def test_a_change_never_writes_the_defaults_over_settings_that_could_not_be_read(tmp_path, monkeypatch):
    monkeypatch.setenv("SHARKYCLIPS_HOME", str(tmp_path))
    mine = {"ui_language": "tr", "glossary": ["Delta Force"], "onboarding_done": True}
    (tmp_path / "config.json").write_text(json.dumps(mine), encoding="utf-8")
    with monkeypatch.context() as m:
        _locked_once(m, "config.json", 0.3)
        cfg = config.update(performance_mode="turbo")
    assert cfg["ui_language"] == "tr" and _cfg(tmp_path)["glossary"] == ["Delta Force"]
    with monkeypatch.context() as m:
        _locked_once(m, "config.json", 60)
        with pytest.raises(SharkyClipsError, match="settings file"):
            config.update(performance_mode="calm")
        t0 = time.monotonic()  # a file that stays shut never makes the app wait at every read
        for _ in range(20):
            config.get("ui_language")
        assert time.monotonic() - t0 < 1
    assert _cfg(tmp_path)["ui_language"] == "tr" and _cfg(tmp_path)["performance_mode"] == "turbo"


def test_a_broken_settings_file_is_kept_next_to_the_new_one(tmp_path, monkeypatch):
    monkeypatch.setenv("SHARKYCLIPS_HOME", str(tmp_path))
    (tmp_path / "config.json").write_text('{"ui_language": "tr", "glossary": [', encoding="utf-8")
    config.update(performance_mode="turbo")
    assert _cfg(tmp_path)["performance_mode"] == "turbo"
    assert (tmp_path / "config.broken.json").read_text(encoding="utf-8").startswith('{"ui_language": "tr"')


def test_a_settings_file_that_is_not_utf8_never_blocks_the_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("SHARKYCLIPS_HOME", str(tmp_path))
    raw = '{"ui_language": "tr", "glossary": ["ı"]}'.encode("utf-16")
    (tmp_path / "config.json").write_bytes(raw)
    config.update(performance_mode="turbo")
    assert _cfg(tmp_path)["performance_mode"] == "turbo" and (tmp_path / "config.broken.json").read_bytes() == raw


def test_a_changed_marker_never_moves_other_folders(homes):
    old, new = homes
    other = old.parent / "documents"
    other.mkdir()
    (other / "mine.txt").write_text("x", encoding="utf-8")
    new.mkdir()
    (new / migrate.MARKER).write_text(json.dumps({"not_moved_yet": [str(old / ".." / "documents"), str(other)]}), encoding="utf-8")
    migrate.migrate_home()
    assert (other / "mine.txt").is_file() and not (new / "documents").exists()


def test_only_the_last_five_style_backups_stay(tmp_path, monkeypatch):
    from sharkyclips.titles import guide

    monkeypatch.setenv("SHARKYCLIPS_HOME", str(tmp_path))
    d = guide.folder()
    d.mkdir(parents=True)
    (d / "profile.json").write_text("{}", encoding="utf-8")
    old = [f"backup-2026010{n}-000000" for n in range(1, 8)] + ["backup-20260107-000000_2", "backup-20260107-000000_10"]
    for n in old + ["backup-mine", "my notes"]:
        (d / n).mkdir()
        (d / n / "profile.json").write_text("{}", encoding="utf-8")
    (d / "backup-20260101-000000" / "note.txt").write_text("the user's own", encoding="utf-8")
    made = guide.backup()
    left = {p.name for p in d.iterdir() if p.is_dir()}
    assert left == {made.name, "backup-20260107-000000_10", "backup-20260107-000000_2", "backup-20260107-000000",
                    "backup-20260106-000000", "backup-20260101-000000", "backup-mine", "my notes"}
    for _ in range(14):  # many within one second: the newest one always stays
        assert (guide.backup() / "profile.json").is_file()
    assert len([p for p in d.iterdir() if p.name.startswith("backup-2") and p.name != "backup-20260101-000000"]) == 5


@windows
def test_the_style_files_wait_too(tmp_path, monkeypatch):
    """CI, 1.2.125: the channel's style was lost because its file was held for a moment while it was written."""
    from sharkyclips import channelstyle
    from sharkyclips.titles import feedback, guide, style

    monkeypatch.setenv("SHARKYCLIPS_HOME", str(tmp_path))
    channelstyle.folder().mkdir(parents=True)
    for path, write in ((channelstyle.folder() / "style_profile.json", lambda: channelstyle._write("style_profile.json", {"a": 1})),
                        (guide.path(), lambda: guide._write({"a": 1})),
                        (tmp_path / "s.json", lambda: style._write(tmp_path / "s.json", {"a": 1})),
                        (feedback.path(), lambda: feedback._save([{"a": 1}]))):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")
        with Held(path, 0.2, share=3):
            write()
        assert '"a": 1' in path.read_text(encoding="utf-8") and not list(path.parent.glob("*.tmp"))
