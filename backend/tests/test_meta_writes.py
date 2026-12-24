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
