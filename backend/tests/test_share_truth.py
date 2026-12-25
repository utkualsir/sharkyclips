"""1.2.125: the share sheet says what really happens: frontend/src/sharetruth.ts read from the server's plan."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[2] / "frontend" / "src"


def x(p, mode="api", **kw):
    hand = mode in ("semi", "assist")
    return {"platform": p, "when": "now", "moved": None, "mode": mode, "by_hand": hand, "manual": mode == "semi", "over": None, **kw}


def plan(*rows, waits=()):
    plats = {p: {"waits_reconnect": p in waits} for p in ("youtube", "tiktok", "reels", "facebook")}
    return {"rows": [{"clip_id": f"c{i}", "platforms": list(r)} for i, r in enumerate(rows)], "platforms": plats}


CASES = {
    "youtube": (plan([x("youtube")]), [("auto", 1, ["youtube"])], (["youtube"], [])),
    "nothing connected": (plan([x("tiktok", "semi"), x("reels", "semi")]), [("hand", 1, ["tiktok", "reels"])], ([], ["tiktok", "reels"])),
    "the helper fills it in": (plan([x("tiktok", "assist")]), [("hand", 1, ["tiktok"])], ([], ["tiktok"])),
    "own key": (plan([x("tiktok", "service"), x("reels", "service")]), [("auto", 1, ["tiktok", "reels"])], (["tiktok", "reels"], [])),
    "mixed": (plan([x("youtube"), x("tiktok", "semi")], [x("youtube"), x("tiktok", "semi")]),
              [("auto", 2, ["youtube"]), ("hand", 2, ["tiktok"])], (["youtube"], ["tiktok"])),
    "other counts, other lines": (plan([x("youtube"), x("reels")], [x("youtube")]),
                                  [("auto", 2, ["youtube"]), ("auto", 1, ["reels"])], (["youtube", "reels"], [])),
    "over today's uploads, by hand": (plan([x("youtube")], [x("youtube", "semi", over="manual", force_manual=True)]),
                                      [("auto", 1, ["youtube"]), ("hand", 1, ["youtube"])], (["youtube"], [])),
    "a TikTok draft": (plan([x("youtube"), x("tiktok", draft=True)], [x("youtube"), x("tiktok")]),
                       [("auto", 2, ["youtube"]), ("auto", 1, ["tiktok"]), ("draft", 1, ["tiktok"])], (["youtube", "tiktok"], [])),
    "signed out": (plan([x("youtube"), x("tiktok", "semi")], waits=("youtube",)),
                   [("wait", 1, ["youtube"]), ("hand", 1, ["tiktok"])], (["youtube"], ["tiktok"])),
    "no plan yet": (None, [], ([], [])),
}


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_every_way_is_said_as_it_is(tmp_path):
    f = tmp_path / "t.ts"
    f.write_text((SRC / "sharetruth.ts").read_text(encoding="utf-8") + f"\nconst cases: any[] = {json.dumps([c[0] for c in CASES.values()])};\n"
                 "console.log(JSON.stringify(cases.map((c) => [shareGroups(c), shareWays(c)])));\n", encoding="utf-8")
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(f)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if "bad option" in r.stderr or "Unknown file extension" in r.stderr:
        pytest.skip("this Node can't read TypeScript")
    assert r.returncode == 0, r.stderr[-1500:]
    for (name, (_p, groups, (auto, hand))), (got, ways) in zip(CASES.items(), json.loads(r.stdout)):
        assert [(g["way"], g["n"], g["platforms"]) for g in got] == groups, name
        assert (ways["auto"], ways["hand"]) == (auto, hand), name


def test_written_in_your_style_only_when_the_bank_or_the_ai_wrote_it(tmp_path):
    from sharkyclips.project import Project
    from sharkyclips.web import share

    p = Project("p1", tmp_path / "p1")
    p.dir.mkdir()
    p.save_meta({"title": "x"})

    def styled(style, prefs=None, options=True):
        pub = {"titles": ["Baronu çaldım!"], **({"title_options": [{"text": "Baronu çaldım!", "style": style}, {"text": "Ejder bizde kaldı", "style": "fact"}]}
                                                if options else {})}
        return share.title_choice(p, {"id": "c01", "rank": 1, "text": "ham konuşma", "publish": pub}, {"clips": {"c01": prefs or {}}}, {})["styled"]

    assert styled("fact") and styled("short")
    assert not any(styled(s) for s in ("safe", "template", "quote"))
    assert not styled("fact", {"title": "Kendi yazdığım başlık"})  # typed by the user
    assert not styled("fact", options=False)
