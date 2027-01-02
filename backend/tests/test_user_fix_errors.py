"""1.2.133 (#46, #53): "Connect YouTube first" and "Pick a time ..." are steps of the user, not bugs: no "Report".

One test reads every SharkyClipsError in the code, so a new "Connect ... first" without a code fails here."""

from __future__ import annotations

import ast
import asyncio
import json
import re
import time
from pathlib import Path

import pytest

from sharkyclips import errors
from sharkyclips.errors import SharkyClipsError

CODE = Path(__file__).resolve().parents[1] / "sharkyclips"
FRONT = CODE.parents[1] / "frontend" / "src"
CONNECT = re.compile(r"\b(connect|log in|sign in)\b.*\bfirst\b|^(youtube|tiktok|instagram|facebook|this platform|telegram)\b.*"
                     r"\bisn't (connected|set up)", re.I)
STEP = re.compile(r"^(pick|choose|type|enter|paste) (a|at least|the|what|your)\b", re.I)


def _made(tree: ast.AST):
    """(line, message, user_fix, code) of every SharkyClipsError(...) with a written-out message."""
    for n in ast.walk(tree):
        if not (isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) == "SharkyClipsError" and n.args):
            continue
        text = "".join(x.value for x in ast.walk(n.args[0]) if isinstance(x, ast.Constant) and isinstance(x.value, str))
        kw = {k.arg: getattr(k.value, "value", None) for k in n.keywords}
        yield n.lineno, text, bool(kw.get("user_fix")), kw.get("code") or (getattr(n.args[2], "value", None) if len(n.args) > 2 else None)


def test_every_connect_first_error_is_marked():
    found, bad = 0, []
    for p in sorted(CODE.rglob("*.py")):
        for line, text, fix, code in _made(ast.parse(p.read_text(encoding="utf-8"))):
            if CONNECT.search(text) or STEP.search(text):
                found += 1
                if not (fix or code in errors.USER_FIX):
                    bad.append(f"{p.relative_to(CODE).as_posix()}:{line}: {text}")
    assert found > 40, "the reader still finds the errors"
    assert not bad, "the app would offer \"Report\" for these; give them a code of USER_FIX or user_fix=True:\n" + "\n".join(bad)


def test_the_reader_catches_a_new_one():
    tree = ast.parse('raise SharkyClipsError("Connect Kick first (Settings > Accounts).")\n'
                     'raise SharkyClipsError("Connect Kick first.", code="not_connected")')
    got = [(CONNECT.search(t) is not None, fix or code in errors.USER_FIX) for _l, t, fix, code in _made(tree)]
    assert got == [(True, False), (True, True)]


def _answer(exc: SharkyClipsError) -> dict:
    from sharkyclips.web import app as A

    return json.loads(asyncio.run(A._sharkyclips_error(None, exc)).body)


def test_the_six_places_that_say_connect_youtube_first(monkeypatch):
    from sharkyclips import channelstyle, youtube
    from sharkyclips.web import app as A, fullvideo_api, longedit_api, publishing as WP

    monkeypatch.setattr(youtube, "connected", lambda: False)
    src = {m.__name__: Path(m.__file__).read_text(encoding="utf-8") for m in (channelstyle, A, fullvideo_api, longedit_api, WP)}
    for name, n in ((channelstyle.__name__, 1), (A.__name__, 2), (fullvideo_api.__name__, 1), (longedit_api.__name__, 1), (WP.__name__, 1)):
        made = [(fix, code) for _l, t, fix, code in _made(ast.parse(src[name])) if t.startswith("Connect YouTube first")]
        assert made == [(False, "not_connected")] * n, name
    body = _answer(SharkyClipsError("Connect YouTube first (Settings > YouTube).", code="not_connected"))
    assert body["user_fix"] is True and body["code"] == "not_connected"


def test_a_time_too_close_is_marked():
    from datetime import datetime, timedelta, timezone

    from sharkyclips import publishing as P

    soon = datetime.now(timezone.utc) + timedelta(minutes=2)
    with pytest.raises(SharkyClipsError, match="at least 15 minutes") as e:
        P.place("p:c01", soon, {})
    assert _answer(e.value)["user_fix"] is True


def test_real_bugs_keep_the_report_button():
    for exc in (SharkyClipsError("ffmpeg could not render the clip: x"), SharkyClipsError("Something broke.", code="download_failed"),
                SharkyClipsError("Nothing is left of this clip after the cuts."),
                SharkyClipsError("This video has no audio track, so it can't be transcribed.")):
        assert "user_fix" not in _answer(exc)


def test_a_failed_job_says_it_too():
    from sharkyclips.web import app as A

    def run(exc):
        def fn(job):
            raise exc
        job = A.jobs.submit("render", "io", None, {}, fn, dedupe=False)
        for _ in range(200):
            if A.jobs.get(job.id).status == "error":
                break
            time.sleep(0.05)
        err = A.jobs.get(job.id).error
        A.jobs.forget(job.id)
        return err

    assert run(SharkyClipsError("Connect YouTube first.", code="not_connected"))["user_fix"] is True
    assert "user_fix" not in run(SharkyClipsError("ffmpeg could not render the clip: x"))
    # the app marks them when the job list arrives, before any page shows the error
    assert "j.error?.user_fix" in (FRONT / "jobs.tsx").read_text(encoding="utf-8")


def test_a_wrong_file_or_a_missing_permission_is_no_bug():
    """#65: "Only a .md or .txt file under 250 KB ..." offered "Report": the user picks another file, nothing is broken."""
    steps = ("guide.bad_file", "music.bad_file", "approve.no_youtube", "tts.not_logged_in", "voice.mic_denied")
    shown = {}
    for p in sorted(FRONT.rglob("*.tsx")):
        for call in re.findall(r"toast\(\{ kind: \"err\", text: t\(\"([\w.]+)\"\)([^\n]*)", p.read_text(encoding="utf-8")):
            shown[call[0]] = "noReport: true" in call[1]
    assert {k: shown.get(k) for k in steps} == dict.fromkeys(steps, True)

    from sharkyclips.web import mystyle_api

    for why in ("empty", "not_turkish"):
        assert _answer(mystyle_api._guide_error(ValueError(why)))["user_fix"] is True
