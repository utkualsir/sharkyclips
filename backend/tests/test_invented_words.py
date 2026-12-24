"""1.2.127: a sentence nobody said never becomes a caption (found on a real recording: "İzlediğiniz için teşekkür
ederim." over 12 silent seconds of a game became a clip's only words)."""

from __future__ import annotations

import pytest

from sharkyclips import transcribe as T
from sharkyclips.project import Project, write_json_atomic


def seg(text: str, lens: list[float], logprob: float, start: float = 10.0) -> dict:
    words, at = [], start
    for w, x in zip(text.split(), lens, strict=True):
        words.append({"start": at, "end": at + x, "word": " " + w, "probability": 0.7})
        at += x
    return {"start": start, "end": at, "text": text, "avg_logprob": logprob, "no_speech_prob": 0.0, "words": words}


REAL = seg("İzlediğiniz için teşekkür ederim.", [1.4, 0.2, 0.02, 5.6], -0.8344)  # as Whisper wrote it


@pytest.mark.parametrize("s", [REAL, seg("Altyazı M.K.", [0.4, 0.5], -0.2), seg("Thanks for watching!", [0.3, 0.2, 4.0], -0.9),
                               seg("Субтитры сделал DimaTorzok", [0.4, 0.4, 0.4], -0.1)])
def test_invented_sentences_are_dropped(s):
    assert T.invented(s)


@pytest.mark.parametrize("s", [
    seg("İzlediğiniz için teşekkür ederim.", [0.5, 0.2, 0.4, 0.4], -0.25),  # said at the end of a stream
    seg("İzlediğiniz için teşekkür ederim.", [0.5, 0.2, 0.4, 0.4], -0.8),  # quietly said, but like speech
    seg("Teşekkür ederim kanka", [0.4, 3.0, 0.3], -0.9),
    seg("Altyazı açık mı?", [0.4, 0.3, 0.2], -0.3),
    seg("Subtítulos por favor, chat, que no se oye nada", [0.3] * 9, -0.1),
    seg("Untertitel von dem Spiel sind kaputt, ich sehe nichts", [0.3] * 9, -0.1),
    seg("Sous-titres par défaut, mais on voit rien", [0.3] * 7, -0.1),
    seg("Subtitles by the way are on, so read them", [0.3] * 9, -0.1),
    seg("Kanka abone olun ya", [0.3, 0.4, 0.4, 0.2], -0.3)])
def test_what_you_said_stays(s):
    assert not T.invented(s)


def test_the_transcript_is_made_without_them(tmp_path):
    chunk = {"model": "m", "backend": "b", "device": "cpu", "compute_type": "int8", "language": "tr", "elapsed": 1,
             "segments": [seg("Kanka geldi", [0.3, 0.3], -0.2, 1.0), REAL, seg("Bu kadar", [0.3, 0.3], -0.2, 30.0)]}
    write_json_atomic(tmp_path / "chunk_0000.json", chunk)
    t = T._assemble(Project("inv", tmp_path), tmp_path, [0], "tr", "m", "tr", 60.0)
    assert [s["text"] for s in t["segments"]] == ["Kanka geldi", "Bu kadar"]
    assert [s["id"] for s in t["segments"]] == [0, 1] and t["stats"]["words"] == 4
