"""1.2.125: no English server sentence reaches the screen of another language (frontend/src/plainerror.ts, run in Node):
every error the server can raise is replaced, an unknown one by the general answer, and the original goes only into the
report. The sample project's "can't be posted" has its own words."""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
FRONT = REPO / "frontend"

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")


def _text(n: ast.AST) -> str | None:
    if isinstance(n, ast.Constant) and isinstance(n.value, str):
        return n.value
    if isinstance(n, ast.JoinedStr):
        return "".join(str(v.value) if isinstance(v, ast.Constant) else "X1" for v in n.values)
    if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
        a, b = _text(n.left), _text(n.right)
        return a + b if a and b else None
    return None


def server_errors() -> list[list[str]]:
    out = []
    for f in sorted((REPO / "backend" / "sharkyclips").rglob("*.py")):
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", "")) == "SharkyClipsError" and n.args:
                m = _text(n.args[0])
                if m and m.replace("X1", "").strip(" :.") != "":
                    out.append([m, (_text(n.args[1]) if len(n.args) > 1 else None) or ""])
    return out


def run(tmp_path: Path, rows: list, lang: str = "tr") -> list[dict]:
    src = (FRONT / "src" / "plainerror.ts").read_text(encoding="utf-8")
    line = 'import { langNow, tNow } from "./i18n";'
    assert line in src
    src = src.replace(line, f'const langNow = () => "{lang}"; const tNow = (k: string) => `<${{k}}>`;')
    f = tmp_path / "plain.ts"
    f.write_text(src + f"\nconst rows = {json.dumps(rows)};\nconsole.log(JSON.stringify(rows.map((r) => "
                 "{ const p = plainError(r[0], r[1] || null, r[2] ?? null); return { ...p, raw: rawError(p.message) }; })));\n", encoding="utf-8")
    r = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(f)], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if "bad option" in r.stderr or "Unknown file extension" in r.stderr:
        pytest.skip("this Node can't read TypeScript")
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


def test_no_server_sentence_reaches_another_language(tmp_path):
    rows = server_errors()
    assert len(rows) > 500
    got = run(tmp_path, rows)
    raw = [r[0] for r, g in zip(rows, got) if not g["message"].startswith("<plainerr.")]
    assert raw == []
    assert all((g["hint"] or "<").startswith("<") and "(" not in (g["hint"] or "") for g in got)  # the original is not in the hint either


def test_an_unknown_error_shows_no_english_but_keeps_it_for_the_report(tmp_path):
    got = run(tmp_path, [["This frobnicator has no sprockets.", "Turn it off and on."]])[0]
    assert got["message"] == "<plainerr.other>" and got["hint"] == "<plainerr.other_do>"
    assert got["raw"] == "This frobnicator has no sprockets. - Turn it off and on."


def test_the_speech_models_four_answers_have_their_own_words(tmp_path):
    from sharkyclips import models

    got = run(tmp_path, [[e.message, e.hint] for e in (models.offline(), models.no_space(10**9), models.blocked(),
                                                       models.wrong_file())])
    assert [g["message"] for g in got] == ["<plainerr.model_net>", "<plainerr.model_disk>", "<plainerr.model_blocked>",
                                          "<plainerr.model_wrong>"]
    assert [g["hint"] for g in got] == ["<plainerr.model_net_do>", "<plainerr.model_disk_do>", "<plainerr.model_blocked_do>",
                                       "<plainerr.model_wrong_do>"]


def test_the_sample_has_its_own_words(tmp_path):
    said = ["This is the sample project: it can't be posted.", "Try SharkyClips with a video of your own to post clips."]
    got = run(tmp_path, [said, ["Something else about that.", "", "sample"]])
    assert [g["message"] for g in got] == ["<plainerr.sample>"] * 2 and got[0]["hint"] == "<plainerr.sample_do>"


def test_texts_the_app_wrote_itself_stay(tmp_path):
    mine = [["Bu bağlantı açılamıyor.", "Adresi kontrol edin."], ['Klip bulma başarısız: "The first clip with a win"', ""],
            ["Dieses Video ist zu lang.", ""], ["Ce fichier est trop grand.", ""]]
    assert [g["message"] for g in run(tmp_path, mine)] == [m[0] for m in mine]
