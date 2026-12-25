"""1.2.132: SharkyClips pauses its ffmpeg while a game / a busy computer needs the machine. An ffmpeg that was paused at the
very moment the pause ended (or its output did) stayed frozen: the render never finished and never failed."""

from __future__ import annotations

import subprocess
import sys
import threading
import time

import psutil
import pytest

from sharkyclips import procs


@pytest.fixture
def child():
    made = []

    def start(code: str = "import time; time.sleep(60)", **kw) -> subprocess.Popen:
        p = subprocess.Popen([sys.executable, "-c", code], **kw, **procs.no_window())
        made.append(p)
        return p

    procs.resume_all()
    yield start
    procs.resume_all()
    for p in made:
        procs.untrack(p)
        try:
            psutil.Process(p.pid).resume()
        except psutil.Error:
            pass
        p.kill()
        p.wait(10)


@pytest.fixture
def slow_suspend(monkeypatch):
    """The pause is caught in the middle: `inside` is set while a process is being suspended, which then takes a moment."""
    inside, orig = threading.Event(), psutil.Process.suspend

    def suspend(self):
        inside.set()
        time.sleep(0.4)
        orig(self)

    monkeypatch.setattr(psutil.Process, "suspend", suspend)
    return inside


def _frozen(p: subprocess.Popen) -> bool:
    return psutil.Process(p.pid).status() == psutil.STATUS_STOPPED


def test_a_pause_that_ends_while_it_begins_leaves_nothing_frozen(child, slow_suspend):
    p = procs.track(child())
    t = threading.Thread(target=procs.suspend_all)
    t.start()
    assert slow_suspend.wait(5)
    procs.resume_all()
    t.join(10)
    assert not _frozen(p) and p.pid not in procs._suspended


def test_a_child_started_as_the_pause_ends_is_not_frozen(child, slow_suspend):
    procs.suspend_all()
    p = child()
    t = threading.Thread(target=procs.track, args=(p,))
    t.start()
    assert slow_suspend.wait(5)
    procs.resume_all()
    t.join(10)
    assert not _frozen(p) and p.pid not in procs._suspended


def test_a_child_paused_in_its_last_moment_still_ends(child):
    """The render has read all of ffmpeg's output and lets go of it, then waits for its end."""
    p = procs.track(child("import time; time.sleep(1.5)"))
    procs.suspend_all()
    assert _frozen(p)
    procs.untrack(p)
    assert p.wait(20) == 0


def test_a_child_is_paused_once_and_goes_on_after_one_resume(child):
    p = procs.track(child())
    procs.suspend_all()
    procs.suspend_all()
    assert _frozen(p)
    procs.resume_all()
    assert not _frozen(p)
