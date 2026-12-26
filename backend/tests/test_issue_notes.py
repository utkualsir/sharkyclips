"""1.2.133: people who reported a bug hear about its release: one comment per issue and version, with the commit's own words
("Issue-Note #N: ..."), and the release gate says when a commit names an open bug without "Fixes". Nothing here talks to GitHub."""

from __future__ import annotations

import importlib.util
import json
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"sc_{name}", ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def notes():
    return _load("issue_notes")


def test_what_a_commit_says(notes):
    fixed, said, named = notes.read([
        "Join the parts (#57)\n\nFixes #58\nIssue-Note #58: The sound was in another format.\n  It is converted now.\nCo-Authored-By: X <x@y.z>",
        "closes #61, resolves: #53 and also #58\nIssue-Note #58: Add the link again.",
        "Colour #112233, item&#39; and prefix#77 are no issues"])
    assert fixed == [53, 58, 61]
    assert said == {58: ["The sound was in another format. It is converted now.", "Add the link again."]}
    assert named == {57: 0}  # only named: nobody is told


def test_a_note_without_fixes_counts_as_named(notes):
    assert notes.read(["Hide a word\n\nIssue-Note #38: One of the wishes is done."])[2] == {38: -1}


HOSTILE = "$(touch pwned) `touch pwned` ; touch pwned & \"'--> @someone <img src=x> <!-- hidden --> ${GH_TOKEN} \x1b[31m"


def test_a_note_is_only_text(notes):
    t = notes.clean(HOSTILE)
    assert "<" not in t and "@someone" not in t and "\x1b" not in t and "$(touch pwned)" in t
    assert len(notes.clean("word " * 1000)) <= notes.NOTE_MAX + 4
    assert notes.comment("v1.2.3", [t]).count("<!--") == 1  # only our own marker


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args], cwd=cwd,
                   check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    _git(tmp_path, "init", "-q")
    for msg, tag in (("Old\n\nFixes #1", "v1.0.0"), (f"A\n\nFixes #58\nIssue-Note #58: {HOSTILE.replace(chr(27), '')}", None),
                     ("B (#57)\n\nFixes #22\nFixes #59\nFixes #999\nIssue-Note #22: Open \"Only a part of it\".", "v1.0.1"), ("Later\n\nFixes #7", None)):
        _git(tmp_path, "commit", "-q", "--allow-empty", "-m", msg)
        if tag:
            _git(tmp_path, "tag", tag)
    monkeypatch.chdir(tmp_path)
    return tmp_path


class GitHub:
    def __init__(self):
        self.comments: dict[int, list[str]] = {}
        self.asked: list[list[str]] = []

    def __call__(self, cmd, data=None):
        self.asked.append(cmd)
        path = next(x for x in cmd if x.startswith("repos/"))
        n = int(path.split("/")[4].split("?")[0])
        if n == 999:
            raise SystemExit("Not Found")
        if "POST" in cmd:
            self.comments.setdefault(n, []).append(json.loads(data)["body"])
            return "{}"
        if "/comments" in path:
            return json.dumps([[{"body": "hello"}], [{"body": b} for b in self.comments.get(n, [])]])
        return json.dumps({"labels": [{"name": "enhancement" if n == 22 else "bug"}], **({"pull_request": {}} if n == 59 else {})})


def test_every_fixed_issue_is_told_once(notes, repo):
    gh = GitHub()
    assert notes.tell("v1.0.1", run=gh) == [22, 58]  # not the older #1, the later #7, the only named #57, the PR #59
    assert notes.tell("v1.0.1", run=gh) == []  # started again: nobody hears it twice
    assert {n: len(c) for n, c in gh.comments.items()} == {22: 1, 58: 1}
    assert "fixed in **SharkyClips 1.0.1**" in gh.comments[58][0] and "$(touch pwned)" in gh.comments[58][0]
    assert "now in **SharkyClips 1.0.1**" in gh.comments[22][0] and 'Open "Only a part of it".' in gh.comments[22][0]
    assert not (repo / "pwned").exists() and not any("pwned" in x for cmd in gh.asked for x in cmd)


def test_an_issue_that_takes_no_comment_stops_nobody_else(notes, repo):
    gh = GitHub()

    def locked(cmd, data=None):
        if "POST" in cmd and any("/issues/22/" in x for x in cmd):
            raise SystemExit("locked")
        return gh(cmd, data)

    with pytest.raises(SystemExit, match="#22"):
        notes.tell("v1.0.1", run=locked)
    assert list(gh.comments) == [58]


def test_another_version_is_told_again(notes, repo):
    gh = GitHub()
    gh.comments[58] = [notes.comment("v1.0.0", [])]
    assert 58 in notes.tell("v1.0.1", run=gh)


def test_a_try_run_writes_nothing(notes, repo, capsys):
    gh = GitHub()
    notes.tell("v1.0.1", dry=True, run=gh)
    assert not gh.comments and "--- #58" in capsys.readouterr().out


@pytest.mark.parametrize("tag", ["main", "v1.0", "v1.0.1; ls", "--help", "v1.0.1\nx"])
def test_only_a_version_tag(notes, tag):
    with pytest.raises(SystemExit):
        notes.tell(tag, run=lambda *a: pytest.fail("asked"))


def test_the_workflow_only_starts_the_script(notes):
    wf = yaml.safe_load((ROOT / ".github/workflows/release-comment.yml").read_text(encoding="utf-8"))
    step = wf["jobs"]["comment"]["steps"][-1]
    assert step["run"].strip() == 'python3 scripts/issue_notes.py tell --tag "$TAG"' and "${{" not in step["run"]
    assert wf["concurrency"]["group"] == "release-comment"


# ------------------------------------------------------------------ the gate


def _api(issues: dict[int, dict], messages: list[str]):
    def api(path):
        if path.endswith("/releases/latest"):
            return {"tag_name": "v1.0.0"}
        if "/compare/" in path:
            assert path.endswith("/compare/v1.0.0..." + "a" * 40)
            return {"commits": [{"sha": f"{i}" * 40, "commit": {"message": m}} for i, m in enumerate(messages)]}
        n = int(path.rsplit("/", 1)[1])
        if n not in issues:
            raise SystemExit("Not Found")
        return issues[n]

    return api


def _issue(state="open", label="bug", **more):
    return {"state": state, "labels": [{"name": label}], **more}


def test_the_gate_names_an_open_bug_without_fixes(capsys):
    rel = _load("release")
    issues = {57: _issue(), 58: _issue(), 44: _issue("closed"), 38: _issue(label="enhancement"), 59: _issue(pull_request={}), 51: _issue()}
    api = _api(issues, ["Say it again (#57), like #44", "Join\n\nFixes #58", "Updates (#59), step #3, #38", "x\n\nIssue-Note #51: Look first."])
    assert rel.unclosed("a" * 40, api) == [51, 57]
    out = capsys.readouterr().out
    assert "::warning title=Open bug #57::commit 00000000 names it" in out and "#58" not in out


def test_the_warning_never_stops_a_release(capsys):
    rel = _load("release")

    def down(*a):
        raise SystemExit("GitHub is down")

    assert rel.unclosed("a" * 40, down) == [] and "couldn't look" in capsys.readouterr().out
