"""1.2.130: a version is public only when all its files are there and checked (1.2.129 stood on GitHub without its installer).
scripts/release.py + installer.yml; nothing here talks to GitHub."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import zipfile
from pathlib import Path

import pytest
import yaml

from sharkyclips import updater

ROOT = Path(__file__).resolve().parents[2]
SHA = "a" * 40
V = "9.9.9"


@pytest.fixture
def rel(monkeypatch):
    spec = importlib.util.spec_from_file_location("sc_release", ROOT / "scripts" / "release.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "MIN_SETUP", 10)
    monkeypatch.setattr(mod, "version", lambda root=None: V)
    monkeypatch.setattr(mod, "gh", lambda *a: pytest.fail(f"asked GitHub: {a}"))
    return mod


def _files(folder: Path, v: str = V, site_version: str | None = None) -> Path:
    setup, sh = b"MZ" + b"x" * 50, b"#!/bin/bash\n"
    h = {"setup": hashlib.sha256(setup).hexdigest(), "install_sh": hashlib.sha256(sh).hexdigest()}
    (folder / f"SharkyClips-Setup-{v}.exe").write_bytes(setup)
    (folder / f"SharkyClips-Setup-{v}.exe.sha256").write_text(f"{h['setup']} *SharkyClips-Setup-{v}.exe\n")
    (folder / "install.sh").write_bytes(sh)
    (folder / "install.sh.sha256").write_text(f"{h['install_sh']}  install.sh\n")
    for web in ("website", "website-sharkyclips.com"):
        with zipfile.ZipFile(folder / f"{web}-{v}.zip", "w") as z:
            z.writestr("release.json", json.dumps({"version": site_version or v, "files": {k: {"sha256": x} for k, x in h.items()}}))
            z.writestr("download.html", " ".join(h.values()))
    return folder


# ------------------------------------------------------------------ the gate

LOST = {"name": "Backend (macOS)", "id": 7, "conclusion": "cancelled", "runner_name": "", "steps": []}
RED = {"name": "Golden path", "id": 8, "conclusion": "failure", "runner_name": "GitHub Actions 1", "steps": [{"name": "x"}]}
OK = {"name": "Frontend", "id": 9, "conclusion": "success", "runner_name": "GitHub Actions 2", "steps": [{"name": "x"}]}


def _gate(rel, answers: list[tuple[str, str | None, list[dict]]]):
    """answers: what CI says each time it is asked (status, conclusion, jobs)."""
    state, asked, t = {"i": 0}, [], {"now": 0.0}

    def api(*a):
        if a[0] == "-X":
            asked.append(a[2])
            state["i"] += 1
            return {}
        status, concl, _jobs = answers[min(state["i"], len(answers) - 1)]
        if "/jobs" in a[0]:
            return {"jobs": answers[state["i"]][2]}
        return {"workflow_runs": [{"id": 1, "run_number": 5, "head_sha": SHA, "status": status, "conclusion": concl}]}

    def sleep(s):
        t["now"] += s
        if answers[state["i"]][0] != "completed" and state["i"] < len(answers) - 1:
            state["i"] += 1

    rel.gate(SHA, 3600, api=api, sleep=sleep, clock=lambda: t["now"])
    return asked


def test_the_gate_waits_for_a_green_ci(rel):
    assert _gate(rel, [("in_progress", None, []), ("completed", "success", [OK])]) == []


def test_a_red_test_stops_the_release_and_is_never_run_again(rel):
    with pytest.raises(SystemExit, match="Golden path"):
        _gate(rel, [("completed", "failure", [OK, RED])])
    with pytest.raises(SystemExit, match="Golden path"):  # also when a machine was missing in the same run
        _gate(rel, [("completed", "failure", [RED, LOST])])


def test_a_job_that_never_got_a_machine_is_asked_for_once(rel):
    asked = _gate(rel, [("completed", "cancelled", [OK, LOST]), ("in_progress", None, []), ("completed", "success", [OK])])
    assert len(asked) == 1 and asked[0].endswith("/actions/jobs/7/rerun")
    with pytest.raises(SystemExit, match="macOS"):
        _gate(rel, [("completed", "cancelled", [LOST]), ("completed", "cancelled", [LOST])])
    assert not rel.never_started({**LOST, "steps": [{"name": "Tests"}]})  # it ran: a cancelled test is not "no machine"


def test_no_ci_for_the_commit_stops_the_release(rel):
    t = {"now": 0.0}
    with pytest.raises(SystemExit, match="push it to main"):
        rel.gate(SHA, 1e9, api=lambda *a: {"workflow_runs": []}, sleep=lambda s: t.__setitem__("now", t["now"] + s), clock=lambda: t["now"])


# ------------------------------------------------------------------ the files


def test_a_complete_release_is_ready(rel, tmp_path):
    assert rel.problems(_files(tmp_path), V) == []


@pytest.mark.parametrize("name", [f"SharkyClips-Setup-{V}.exe", f"SharkyClips-Setup-{V}.exe.sha256", "install.sh", "install.sh.sha256", f"website-{V}.zip",
                                  f"website-sharkyclips.com-{V}.zip"])
def test_a_missing_file_keeps_it_a_draft(rel, tmp_path, name):
    _files(tmp_path)
    (tmp_path / name).unlink()
    assert rel.problems(tmp_path, V) == [f"{name} is missing"]


def test_wrong_files_keep_it_a_draft(rel, tmp_path):
    setup = _files(tmp_path) / f"SharkyClips-Setup-{V}.exe"
    good = setup.read_bytes()
    setup.write_bytes(good[:-1] + b"y")
    assert any("does not fit" in p for p in rel.problems(tmp_path, V)) and any("website" in p for p in rel.problems(tmp_path, V))
    setup.write_bytes(good)
    assert any("GitHub's own" in p for p in rel.problems(tmp_path, V, {setup.name: "sha256:" + "0" * 64}))
    rel.MIN_SETUP = 1000
    assert any("bytes" in p for p in rel.problems(tmp_path, V))
    rel.MIN_SETUP = 10
    _files(tmp_path, site_version="9.9.8")
    assert any("offers 9.9.8" in p for p in rel.problems(tmp_path, V))


def _github(rel, monkeypatch, tmp_path, release: dict | None, src: Path):
    calls, made = [], [release] if release else []

    def gh(*a):
        calls.append(a)
        if a[:2] == ("api", "--paginate"):
            return json.dumps([made])
        if a[:2] == ("release", "create"):
            made.append({"id": 9, "tag_name": a[2], "name": f"SharkyClips {V}", "draft": True, "target_commitish": a[a.index("--target") + 1], "assets": []})
        if "PATCH" in a:  # as GitHub does it: a draft changed without its tag name loses it
            new = dict(x.split("=", 1) for x in a if isinstance(x, str) and "=" in x and not x.startswith("body="))
            made[0].update(tag_name=new.get("tag_name", "untagged-f008da13"), draft=new.get("draft", "true") == "true",
                           **({"target_commitish": new["target_commitish"]} if "target_commitish" in new else {}))
        if a[:2] == ("release", "download"):
            for f in src.iterdir():
                shutil.copy(f, a[-1])
        if "matching-refs" in a[-1]:
            return "[]"
        return "{}"

    monkeypatch.setattr(rel, "gh", gh)
    return calls


def test_publishing_needs_every_file(rel, monkeypatch, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    r = {"id": 3, "tag_name": f"v{V}", "draft": True, "target_commitish": SHA, "assets": []}
    calls = _github(rel, monkeypatch, tmp_path, r, _files(src))
    (src / "install.sh.sha256").unlink()
    with pytest.raises(SystemExit, match="stays a draft"):
        rel.publish(SHA)
    assert not any("draft=false" in c for c in calls)
    _files(src)
    with pytest.raises(SystemExit, match="belongs to"):
        rel.publish("b" * 40)
    rel.publish(SHA)
    assert [c for c in calls if "draft=false" in c] and "make_latest=true" in calls[-1]


def test_an_old_run_never_touches_a_public_or_newer_release(rel, monkeypatch, tmp_path):
    """"Re-run failed jobs" of an older run: its build must not replace the files of the release that is out."""
    src = tmp_path / "src"
    src.mkdir()
    f = str(_files(src) / "install.sh")
    r = {"id": 3, "tag_name": f"v{V}", "draft": True, "target_commitish": SHA, "assets": []}
    calls = _github(rel, monkeypatch, tmp_path, r, src)
    rel.attach(SHA, [f])
    assert calls[-1][:3] == ("release", "upload", f"v{V}")
    for change, why in (({"target_commitish": "b" * 40}, "belongs to"), ({"draft": False}, "never change")):
        calls = _github(rel, monkeypatch, tmp_path, {**r, **change}, src)
        with pytest.raises(SystemExit, match=why):
            rel.attach(SHA, [f])
        assert not any(c[1] == "upload" for c in calls)
    with pytest.raises(SystemExit, match="belongs to"):  # public, but from another commit: not "already done"
        _github(rel, monkeypatch, tmp_path, {**r, "draft": False, "target_commitish": "b" * 40}, src)
        rel.publish(SHA)
    with pytest.raises(SystemExit, match="not files of release"):
        rel.attach(SHA, [str(tmp_path / "other.exe")])


def test_a_draft_never_replaces_a_public_release(rel, monkeypatch, tmp_path):
    monkeypatch.setattr(rel, "notes", lambda v: "x\n")
    calls = _github(rel, monkeypatch, tmp_path, None, tmp_path)
    rel.draft(SHA)
    made = next(c for c in calls if c[:2] == ("release", "create"))
    assert "--draft" in made and made[made.index("--target") + 1] == SHA
    _github(rel, monkeypatch, tmp_path, {"id": 3, "tag_name": f"v{V}", "draft": False}, tmp_path)
    with pytest.raises(SystemExit, match="already published"):
        rel.draft(SHA)


@pytest.mark.parametrize("name", [f"v{V}", "untagged-f008da13"])
def test_the_draft_of_a_stopped_release_is_used_again(rel, monkeypatch, tmp_path, name):
    """1.2.132: the second try found the first one's draft, and GitHub took its tag name away: no file could be attached."""
    monkeypatch.setattr(rel, "notes", lambda v: "x\n")
    left = {"id": 3, "tag_name": name, "name": f"SharkyClips {V}", "draft": True, "target_commitish": "b" * 40, "assets": [{"id": 7, "name": "install.sh"}]}
    calls = _github(rel, monkeypatch, tmp_path, left, tmp_path)
    rel.draft(SHA)
    assert not any(c[:2] == ("release", "create") for c in calls) and any("DELETE" in c for c in calls)
    d = rel.own_draft(SHA)
    assert d["id"] == 3 and d["tag_name"] == f"v{V}" and d["draft"]


# ------------------------------------------------------------------ afterwards


def test_the_public_link_is_really_downloaded(rel, tmp_path):
    src = _files(tmp_path)

    def fetch(url, dest):
        shutil.copy(src / url.rsplit("/", 1)[1], dest)

    assert rel.live(V, fetch=fetch) == hashlib.sha256((src / f"SharkyClips-Setup-{V}.exe").read_bytes()).hexdigest()

    def gone(url, dest):
        raise OSError("404")

    with pytest.raises(SystemExit, match="does not give"):
        rel.live(V, tries=2, sleep=lambda s: None, fetch=gone)


def test_the_readmes_move_together_and_only_after_the_download_worked(rel, monkeypatch, tmp_path):
    for f in rel.README_FILES:
        shutil.copy(ROOT / f, tmp_path / f)
    assert len(rel.README_FILES) == 12 and len(rel.move_readmes(V, tmp_path)) == 12
    for f in rel.README_FILES:
        t = (tmp_path / f).read_text(encoding="utf-8")
        assert f"/v{V}/SharkyClips-Setup-{V}.exe" in t and f"-{V}-0E1A33" in t
    monkeypatch.setattr(rel, "live", lambda: (_ for _ in ()).throw(SystemExit("no installer")))
    monkeypatch.setattr(rel, "move_readmes", lambda v: pytest.fail("moved without a working download"))
    with pytest.raises(SystemExit, match="no installer"):
        rel.main(["readme"])


def test_the_next_versions_news_waits_for_its_release(rel, tmp_path):
    """docs/readme/news.json may hold the next version's lines: they show up when the READMEs move to it, never before."""
    news = json.loads((ROOT / "docs" / "readme" / "news.json").read_text(encoding="utf-8"))["versions"]
    num = lambda v: [int(x) for x in v.split(".")]  # noqa: E731
    newest = max(news, key=num)
    before = f"{newest.rsplit('.', 1)[0]}.{num(newest)[-1] - 1}"
    for lang in news[newest]:
        new, old = rel.news_block(lang, newest), rel.news_block(lang, before)
        assert all(x in new and x not in old for x in news[newest][lang]), lang
        assert new.count("\n- ") <= 5 and old.count("\n- ") <= 5
    for f in rel.README_FILES:
        shutil.copy(ROOT / f, tmp_path / f)
    rel.move_readmes(newest, tmp_path)
    assert news[newest]["ja"][0] in (tmp_path / "README.ja.md").read_text(encoding="utf-8")
    assert news[newest]["en"][0] in (tmp_path / "README.md").read_text(encoding="utf-8")


def test_the_readmes_take_the_new_address_with_the_next_release(rel, tmp_path):
    (tmp_path / ".github" / "ISSUE_TEMPLATE").mkdir(parents=True)
    for f in (*rel.README_FILES, ".github/ISSUE_TEMPLATE/config.yml"):
        shutil.copy(ROOT / f, tmp_path / f)
    rel.move_site_links(tmp_path)
    for f in rel.README_FILES:
        t = (tmp_path / f).read_text(encoding="utf-8")
        lang = "" if f == "README.md" else f.split(".")[1] + "/"
        assert "sharkyclips-site" not in t and f"[sharkyclips.com](https://sharkyclips.com/{lang})" in t, f
        assert f"https://sharkyclips.com/{lang}privacy.html" in t, f
    assert rel.move_site_links(tmp_path) == []


def test_no_release_while_the_address_the_app_links_to_does_not_open(rel):
    seen = []
    rel.site_opens(fetch=lambda url, dest: seen.append(url))
    assert seen == ["https://sharkyclips.com/privacy.html", "https://sharkyclips.com/terms.html"]
    with pytest.raises(SystemExit, match="does not open"):
        rel.site_opens(fetch=lambda url, dest: (_ for _ in ()).throw(OSError("no such host")))


# ------------------------------------------------------------------ the workflow


def test_the_workflow_publishes_last():
    wf = yaml.safe_load((ROOT / ".github" / "workflows" / "installer.yml").read_text(encoding="utf-8"))
    on = wf.get("on") or wf[True]
    text = (ROOT / ".github" / "workflows" / "installer.yml").read_text(encoding="utf-8")
    assert "gh release upload" not in text and text.count("release.py attach") == 3  # only with the draft's own commit
    assert text.count("${{ inputs.release && secrets.") == text.count("secrets.") == 1  # a test build gets no keys; 1.2.132: only Google's client is left
    assert set(on) == {"workflow_dispatch"}  # never by a tag: the tag comes from publishing
    jobs = wf["jobs"]
    assert jobs["draft"]["needs"] == ["gate"] and jobs["build-test-release"]["needs"] == jobs["macos-script"]["needs"] == ["draft"]
    assert set(jobs["website"]["needs"]) == {"macos-script", "build-test-release"} and jobs["publish"]["needs"] == ["website"]
    runs = {k: "\n".join(s.get("run") or "" for s in j["steps"]) for k, j in jobs.items()}
    assert "release.py gate" in runs["gate"] and "refs/heads/main" in runs["gate"]
    assert runs["publish"].index("release.py publish") < runs["publish"].index("release.py live")
    assert [k for k, r in runs.items() if "release.py publish" in r or "draft=false" in r] == ["publish"]
    ci = yaml.safe_load((ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    assert "tags" not in (ci.get("on") or ci[True])["push"] and (ci.get("on") or ci[True])["push"]["branches"] == ["**"]


# ------------------------------------------------------------------ the app


def test_the_app_never_offers_a_version_without_files(monkeypatch):
    setup = {"name": "x", "url": "https://x", "size": 1, "digest": ""}
    for got, want in (({"version": V, "setup": setup}, True), ({"version": V, "setup": None}, False), ({"version": "9.9.8", "setup": setup}, False)):
        monkeypatch.setattr(updater, "latest_release", lambda g=got: g)
        assert updater.files_out(V) is want
    monkeypatch.setattr(updater, "latest_release", lambda: (_ for _ in ()).throw(updater.SharkyClipsError("offline")))
    assert updater.files_out(V) is None
