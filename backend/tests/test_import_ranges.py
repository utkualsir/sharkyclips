"""Timestamp ranges stay separate from full imports and keep source-time context."""

import importlib
import subprocess

import pytest

from sharkyclips import audio, chat, config, fullvideo, ingest, netguard, procs
from sharkyclips.errors import SharkyClipsError
from sharkyclips.web.jobs import JobManager


@pytest.mark.parametrize(("start", "end", "expected"), [
    (None, " ", None),
    ("1:02:03.250", "1:02:04", {"start": 3723.25, "end": 3724}),
    ("2", None, {"start": 2, "end": None}),
    (None, "0:04", {"start": 0, "end": 4}),
])
def test_parse_range(start, end, expected):
    assert ingest.parse_range(start, end) == expected


@pytest.mark.parametrize(("start", "end"), [
    ("-1", "2"), ("0", "0"), ("NaN", "3"), ("1:60", "3:00"), ("3", "2"),
])
def test_invalid_range(start, end):
    with pytest.raises(SharkyClipsError):
        ingest.parse_range(start, end)


def test_resolve_range_requires_duration_for_open_end():
    with pytest.raises(SharkyClipsError, match="duration is unavailable"):
        ingest._resolve_range({"start": 2, "end": None}, None)
    with pytest.raises(SharkyClipsError, match="exceeds"):
        ingest._resolve_range({"start": 20, "end": None}, 20)
    with pytest.raises(SharkyClipsError, match="exceeds"):
        ingest._resolve_range({"start": 1, "end": 21}, 20)


@pytest.mark.requires_ffmpeg
def test_local_range_and_full_import(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "workspace_dir", lambda: tmp_path)
    file = tmp_path / "original.mp4"
    subprocess.run(
        [ingest.require_tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=25",
         "-f", "lavfi", "-i", "sine", "-t", "5", "-c:v", "libx264", "-c:a", "aac", str(file)],
        check=True, **procs.no_window(),
    )
    full = ingest.ingest(str(file))
    partial = ingest.ingest(str(file), segment=ingest.parse_range("2.25", None))
    assert full.id != partial.id
    assert full.load_meta()["duration"] == pytest.approx(5, abs=0.05)
    assert partial.load_meta()["source"]["range"] == {"start": 2.25, "end": 5}
    assert audio.wav_duration(partial.audio_path) == pytest.approx(2.75, abs=0.05)
    assert ingest.ingest(str(file), segment=ingest.parse_range("2.25", "5")).id == partial.id
    with pytest.raises(SharkyClipsError, match="disabled"):
        fullvideo.source_file(partial)


def test_queued_range_upload_cleans_up(tmp_path, monkeypatch):
    app = importlib.import_module("sharkyclips.web.app")
    jobs = JobManager()
    jobs.set_paused(True)
    monkeypatch.setattr(app, "jobs", jobs)
    upload_dir = tmp_path / "upload"
    upload_dir.mkdir()
    file = upload_dir / "video.mp4"
    file.write_bytes(b"fixture")
    job = app.submit_import(str(file), "gaming", "auto", file.name, cleanup=file,
                            extra={"range": {"start": 2, "end": None}}, cleanup_dir=upload_dir)
    assert job.status == "queued"
    jobs.cancel(job.id)
    assert job.status == "cancelled"
    assert not upload_dir.exists()


def test_twitch_chat_is_fetched_and_rebased_to_range(tmp_path, monkeypatch):
    from sharkyclips.project import Project

    def fetch(video_id, start, end, _progress):
        assert (video_id, start, end) == ("123456", 60, 65)
        return [(61.25, "hello", "viewer")]

    monkeypatch.setattr(chat, "_twitch_segment", fetch)
    result = chat._download_twitch(Project("test", tmp_path), "https://www.twitch.tv/videos/123456",
                                   5, {"start": 60, "end": 65})
    assert result["messages"] == [[1.25, "hello", 0]]


def test_url_range_checks_source_kind_and_duration(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "workspace_dir", lambda: tmp_path)
    monkeypatch.setattr(netguard, "check_public_url", lambda url: url)
    metadata = {"_type": "playlist"}

    class YoutubeDL:
        def __init__(self, _opts):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

        def extract_info(self, _url, *, download):
            assert not download
            return metadata

    monkeypatch.setattr(ingest, "require_module", lambda *_args: type("Ydl", (), {"YoutubeDL": YoutubeDL}))
    url = "https://www.twitch.tv/videos/123456"
    with pytest.raises(SharkyClipsError, match="playlist"):
        ingest.ingest(url, segment=ingest.parse_range("1", "2"))
    metadata.clear()
    metadata.update(live_status="is_live")
    with pytest.raises(SharkyClipsError, match="livestream"):
        ingest.ingest(url, segment=ingest.parse_range("1", "2"))
    metadata.clear()
    metadata.update(duration=30)
    with pytest.raises(SharkyClipsError, match="exceeds"):
        ingest.ingest(url, segment=ingest.parse_range("29", "31"))
