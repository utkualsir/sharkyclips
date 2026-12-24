"""1.2.125: two jobs that write a project's meta.json at the same time never undo each other."""

from __future__ import annotations

import threading

from sharkyclips.project import Project, read_json


def _project(tmp_path) -> Project:
    p = Project("p1", tmp_path / "p1")
    p.dir.mkdir()
    p.save_meta({"title": "a", "mode": "gaming", "game": "lol", "highlights": {"count": 1}})
    return p


def test_a_slow_writer_keeps_what_the_others_wrote(tmp_path):
    p = _project(tmp_path)
    slow = p.load_meta()  # reads, then works for a while
    other = p.load_meta()
    other.update(sample=True, title="b")
    other.pop("game")
    p.save_meta(other)
    slow["analysis"] = {"count": 3}
    slow["highlights"]["count"] = 2  # a change inside a value counts too
    p.save_meta(slow)
    want = {"title": "b", "mode": "gaming", "highlights": {"count": 2}, "sample": True, "analysis": {"count": 3}}
    assert read_json(p.meta_path) == want and dict(slow) == want
    slow["title"] = "c"  # the same dict once more: only this change
    q = p.load_meta()
    q["mode"] = "study"
    p.save_meta(q)
    p.save_meta(slow)
    assert read_json(p.meta_path) == {**want, "title": "c", "mode": "study"}


def test_a_new_or_missing_file_is_written_whole(tmp_path):
    p = _project(tmp_path)
    m = p.load_meta()
    p.meta_path.unlink()
    m["x"] = 1
    p.save_meta(m)
    assert read_json(p.meta_path)["title"] == "a" and read_json(p.meta_path)["x"] == 1
    p.save_meta({"title": "new"})  # a plain dict = the whole file
    assert read_json(p.meta_path) == {"title": "new"}


def test_many_writers_at_once(tmp_path):
    p = _project(tmp_path)
    go = threading.Barrier(8)
    errors = []

    def work(n: int) -> None:
        try:
            go.wait(10)
            for i in range(15):
                m = p.load_meta()
                m[f"k{n}"] = i
                p.save_meta(m)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    ts = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    [t.start() for t in ts]
    [t.join(60) for t in ts]
    assert not errors
    m = read_json(p.meta_path)
    assert {f"k{n}": m.get(f"k{n}") for n in range(8)} == {f"k{n}": 14 for n in range(8)} and m["title"] == "a"


def test_a_note_typed_after_the_video_was_dropped_survives_the_import(tmp_path, monkeypatch):
    """"What happened in this match?" (1.2.123): the import wrote its own meta.json over the note."""
    import time
    from types import SimpleNamespace

    from fastapi.testclient import TestClient

    from sharkyclips import config, ingest
    from sharkyclips import project as project_mod
    from sharkyclips.web import easy, live
    from sharkyclips.web.app import app

    monkeypatch.setenv("SHARKYCLIPS_HOME", str(tmp_path / "home"))
    monkeypatch.setattr(live, "on_imported", lambda *a: None)
    config.update(workspace_dir=str(tmp_path / "ws"))
    p = Project("p1", config.workspace_dir() / "p1")
    p.dir.mkdir()
    (p.dir / "source.mp4").write_bytes(b"x")
    monkeypatch.setattr(ingest, "_ingest_file", lambda s: (p, {"title": "match", "type": "link"}))
    monkeypatch.setattr(ingest.audio, "probe", lambda s: {"has_audio": True, "duration": 9.0, "width": 1920, "height": 1080, "fps": 60,
                                                         "video_codec": "h264", "audio_codec": "aac"})
    client = TestClient(app)

    def typed(text):  # while the import takes the sound out of the video
        def extract(*_a, **_k):
            if text is not None:
                r = client.put("/api/projects/p1/story", json={"text": text})
                assert r.status_code == 200 and r.json()["written"] is False and r.json()["sample"] is False
        return extract

    def run(sent, late):
        job = SimpleNamespace(project_id="p1", params={"story": sent} if sent else {}, created=time.time(), persist=False)
        monkeypatch.setattr(ingest.audio, "extract_audio", typed(late))
        monkeypatch.setattr(ingest.audio, "wav_is_valid", lambda *_a: False)
        ingest.ingest("match.mp4", on_project=lambda _p: None)
        assert not project_mod.project_for_id("p1").load_meta().get("importing")
        easy._mark_import(job)
        time.sleep(0.02)
        return client.get("/api/projects/p1/story").json()["text"]

    assert run(None, "penta attım") == "penta attım"  # typed after the drop
    assert run("ilk not", "ilk not, sonra kaybettik") == "ilk not, sonra kaybettik"  # changed after the drop
    assert run("yeni not", None) == "yeni not"  # the same video again with a new note
    assert run("bir not", "") == ""  # emptied after the drop
    assert run(None, None) == ""


def test_the_note_is_on_the_videos_page_while_the_import_still_runs(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from sharkyclips import ingest
    from sharkyclips.highlights.signals import laughter
    from sharkyclips.web import app as app_mod

    p, seen, runs = _project(tmp_path), [], []

    def importing(_source, mode=None, on_project=None):
        on_project(p)
        seen.append(p.load_meta().get("story"))
        raise RuntimeError("the import goes on")

    monkeypatch.setattr(ingest, "ingest", importing)
    monkeypatch.setattr(laughter, "start_download", lambda: None)
    monkeypatch.setattr(app_mod.jobs, "submit", lambda *a, **k: runs.append(a[4]) or SimpleNamespace(id="j1"))
    monkeypatch.setattr(app_mod.jobs, "update", lambda *a, **k: None)
    app_mod.submit_import("match.mp4", "gaming", "tr", "match")
    for note in ("penta attım", "", None):
        p.save_meta({"title": "a"})
        try:
            runs[0](SimpleNamespace(id="j1", persist=False, project_id=None, params={"story": note}))
        except RuntimeError:
            pass
    assert seen == ["penta attım", None, None]
