"""1.2.133 (#57): one empty line never throws away a clip's whole translation.

The local AI is a script here (its answers one after the other), the checks and retries are the real ones."""

from __future__ import annotations

import json
import re

import pytest

from sharkyclips import analyze, llm
from sharkyclips.errors import SharkyClipsError

LINES = [{"start": i * 2.0, "end": i * 2.0 + 1.5, "text": t} for i, t in enumerate(("one", "two", "three", "four"))]


class Model(llm.LLM):
    """The real LLM.json (validation, retries) with an Ollama that answers from a list."""

    def __init__(self, monkeypatch, *answers):
        self.model, self.num_ctx, self.placement = "fake", 4096, {}
        self.calls = self.retries = self.tokens_out = 0
        self.seconds = self.gen_seconds = 0.0
        self.asked: list[list[str]] = []
        self.answers = list(answers)
        outer = self

        class Http:
            class exceptions:
                class Timeout(Exception):
                    pass

            @staticmethod
            def post(url, json=None, timeout=None):  # noqa: A002
                first = next(m["content"] for m in json["messages"] if m["role"] == "user")
                outer.asked.append(re.findall(r"^\d+\. (.*)$", first, re.M))
                a = outer.answers.pop(0) if len(outer.answers) > 1 else outer.answers[0]
                return Answer(a)

        monkeypatch.setattr(llm, "_http", lambda: Http)

    def _safe_point(self):
        pass


class Answer:
    ok = True

    def __init__(self, texts):
        rows = texts if isinstance(texts, dict) else {i + 1: t for i, t in enumerate(texts)}
        self.body = {"message": {"content": json.dumps({"lines": [{"i": i, "text": t} for i, t in rows.items()]})}}

    def json(self):
        return self.body


def texts(out):
    assert [(x["start"], x["end"]) for x in out] == [(x["start"], x["end"]) for x in LINES]
    return [x["text"] for x in out]


def run(m):
    return analyze.translate_lines(m, LINES, "en", "de", "a game")


def test_only_the_missing_line_is_asked_again(monkeypatch):
    m = Model(monkeypatch, ["eins", "zwei", "", "vier"], ["drei"])
    assert texts(run(m)) == ["eins", "zwei", "drei", "vier"]
    assert m.asked == [["one", "two", "three", "four"], ["three"]]


def test_a_line_that_stays_empty_keeps_its_original_text(monkeypatch):
    m = Model(monkeypatch, ["eins", "zwei", " ", "vier"], [""])
    assert texts(run(m)) == ["eins", "zwei", "three", "vier"]
    assert len(m.asked) <= 4, "a few tries, not for ever"


def test_a_line_left_out_of_the_answer_counts_as_missing(monkeypatch):
    m = Model(monkeypatch, {1: "eins", 2: "zwei", 4: "vier"}, ["drei"])
    assert texts(run(m)) == ["eins", "zwei", "drei", "vier"]


def test_a_failed_second_question_keeps_what_is_there(monkeypatch):
    m = Model(monkeypatch, ["eins", "", "drei", ""], {7: "nonsense"})
    assert texts(run(m)) == ["eins", "two", "drei", "four"]


def test_fewer_lines_than_asked_may_be_shifted_and_are_asked_again(monkeypatch):
    """1..3 for four lines: two were probably put together, so no line can be trusted to be the right one."""
    m = Model(monkeypatch, ["eins und zwei", "drei", "vier"], ["eins", "zwei", "drei", "vier"])
    assert texts(run(m)) == ["eins", "zwei", "drei", "vier"]


def test_nothing_translated_is_still_an_error(monkeypatch):
    with pytest.raises(SharkyClipsError):
        run(Model(monkeypatch, ["", "", "", ""]))


def test_the_export_keeps_the_other_lines_too(monkeypatch, tmp_path):
    """The second caller: subtitles of one clip in another language."""
    from contextlib import contextmanager

    from sharkyclips.project import Project, write_json_atomic

    p = Project("tr", tmp_path)
    write_json_atomic(tmp_path / "highlights.json", {"candidates": [{"id": "c1", "start": 0, "end": 10, "text": "x"}]})
    monkeypatch.setattr(Project, "load_transcript", lambda self: {"language": "en"})
    monkeypatch.setattr(analyze, "sentences", lambda *a: LINES)
    m = Model(monkeypatch, ["eins", "zwei", "", "vier"], [""])

    @contextmanager
    def session(*a, **kw):
        yield m

    monkeypatch.setattr(llm, "session", session)
    assert texts(analyze.translate_clip(p, "c1", "de")) == ["eins", "zwei", "three", "vier"]
