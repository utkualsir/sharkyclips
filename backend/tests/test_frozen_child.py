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


def _stopped(p: subprocess.Popen) -> bool:
    return psutil.Process(p.pid).status() == psutil.STATUS_STOPPED


def _frozen(p: subprocess.Popen) -> bool:
    """It stands still. On Linux "stop" is a signal the process takes a moment later (busy CI machine)."""
    end = time.monotonic() + 10
    while not _stopped(p) and time.monotonic() < end:
        time.sleep(0.02)
    return _stopped(p)


def _runs(p: subprocess.Popen) -> bool:
    """It goes on, also a moment later: a "stop" still on its way would show by then."""
    time.sleep(0.3)
    return not _stopped(p)


def test_a_pause_that_ends_while_it_begins_leaves_nothing_frozen(child, slow_suspend):
    p = procs.track(child())
    t = threading.Thread(target=procs.suspend_all)
    t.start()
    assert slow_suspend.wait(5)
    procs.resume_all()
    t.join(10)
    assert _runs(p) and p.pid not in procs._suspended


def test_a_child_started_as_the_pause_ends_is_not_frozen(child, slow_suspend):
    procs.suspend_all()
    p = child()
    t = threading.Thread(target=procs.track, args=(p,))
    t.start()
    assert slow_suspend.wait(5)
    procs.resume_all()
    t.join(10)
    assert _runs(p) and p.pid not in procs._suspended


def test_a_child_paused_in_its_last_moment_still_ends(child):
    """The render has read all of ffmpeg's output and lets go of it, then waits for its end."""
    p = procs.track(child("import time; time.sleep(1.5)"))
    procs.suspend_all()
    assert _frozen(p)
    procs.untrack(p)
    assert p.wait(20) == 0


@pytest.fixture
def lost_wake_up(monkeypatch):
    """macOS 26, seen on a busy CI machine: the first wake-up comes while the stop is still under way and is lost. The
    process counts as running, but stands still until the next wake-up."""
    calls, orig = [], psutil.Process.resume

    def resume(self):
        calls.append(self.pid)
        if calls.count(self.pid) > 1:
            orig(self)

    monkeypatch.setattr(procs, "WAKE_AGAIN", (0.05, 0.1))
    monkeypatch.setattr(psutil.Process, "resume", resume)
    return calls


def test_a_lost_wake_up_is_repeated(child, lost_wake_up):
    p = procs.track(child("import time; time.sleep(0.5)"))
    procs.suspend_all()
    assert _frozen(p)
    procs.resume_all()
    assert p.wait(20) == 0


def test_a_repeated_wake_up_never_ends_a_new_pause(child, monkeypatch):
    monkeypatch.setattr(procs, "WAKE_AGAIN", (0.3,))
    p = procs.track(child())
    procs.suspend_all()
    assert _frozen(p)
    procs.resume_all()
    procs.suspend_all()  # before the repeated wake-up comes
    assert _frozen(p)
    time.sleep(0.8)
    assert _stopped(p)


def test_a_child_is_paused_once_and_goes_on_after_one_resume(child):
    p = procs.track(child())
    procs.suspend_all()
    procs.suspend_all()
    assert _frozen(p)
    procs.resume_all()
    assert _runs(p)


def test_a_pause_ends_with_the_last_job(child, monkeypatch):
    """Paused, then the job ends or is cancelled: nobody works any more, so the pause is over. It used to stay on while the
    app was idle, and an ffmpeg started without a job (a cover picture, a preview) was frozen until the next job."""
    from sharkyclips import governor

    state = {"busy": True}
    g = governor.Governor(busy=lambda: state["busy"])  # not started: driven by hand
    monkeypatch.setattr(governor, "decide", lambda *a, **k: governor.Decision("paused", "busy"))
    monkeypatch.setattr(g, "_scan_processes", lambda cfg: None)
    monkeypatch.setattr(governor, "_unload_llm", lambda: None)
    try:
        g.tick()
        assert g.paused and procs._paused
        state["busy"], g._viewer_at = False, -1e9
        g.tick()
        assert g.light and not g.paused and not procs._paused
        assert _runs(procs.track(child()))
        state["busy"] = True  # the next job is held back again as long as the reason is there
        g.tick()
        assert g.paused
    finally:
        g.stop()
