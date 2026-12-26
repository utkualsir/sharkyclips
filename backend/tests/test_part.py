"""1.2.134 (#22): only a part of a video.

A made-up recording (every picture differs, the sound is noise) is served by fake sites; every piece is then looked up in the
original, picture and sound apart (avsync.py): both must be where the project says they are, at both ends.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import uuid
from pathlib import Path

import pytest
from avsync import offsets, recording
from test_vodfetch import ADS, CDN, FakeHTTP, Resp, media, only

from sharkyclips import chat, config, history, ingest, markers, part as P, vodfetch, ytpart
from sharkyclips.errors import SharkyClipsError, is_user_fix, require_tool
from sharkyclips.game import lolmatch
from sharkyclips.project import Project, write_json_atomic

FRAME = 1 / 30
SEG = 3.0


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setenv("SHARKYCLIPS_VOD_WAIT_SCALE", "0")
    monkeypatch.setenv("SHARKYCLIPS_VOD_CAPTURE", "0")


@pytest.fixture(scope="module")
def rec(tmp_path_factory) -> Path:
    return recording(tmp_path_factory.mktemp("rec") / "stream.mp4", 150)


def ff(*a: str) -> None:
    subprocess.run([require_tool("ffmpeg"), "-v", "error", "-y", *a], check=True)


@pytest.fixture(scope="module")
def ts(rec, tmp_path_factory) -> list[bytes]:
    d = tmp_path_factory.mktemp("ts")
    ff("-i", str(rec), "-c", "copy", "-f", "hls", "-hls_time", str(int(SEG)), "-hls_list_size", "0", "-hls_segment_filename",
       (d / "%03d.ts").as_posix(), (d / "l.m3u8").as_posix())
    return [p.read_bytes() for p in sorted(d.glob("*.ts"))]


@pytest.fixture(scope="module")
def fmp4(rec, tmp_path_factory) -> list[bytes]:
    d = tmp_path_factory.mktemp("fmp4")
    ff("-i", str(rec), "-c", "copy", "-f", "hls", "-hls_time", str(int(SEG)), "-hls_list_size", "0", "-hls_segment_type", "fmp4",
       "-hls_fmp4_init_filename", "init.mp4", "-hls_segment_filename", (d / "%03d.m4s").as_posix(), (d / "l.m3u8").as_posix())
    return [(d / "init.mp4").read_bytes(), *(p.read_bytes() for p in sorted(d.glob("*.m4s")))]


# ------------------------------------------------------------------ the times


@pytest.mark.parametrize("text, seconds", [("1:30:00", 5400), ("90:00", 5400), ("5400", 5400), (" 0:05 ", 5), ("", None), (None, None),
                                           (75, 75.0)])
def test_times_people_type(text, seconds):
    assert P.parse_time(text) == seconds


@pytest.mark.parametrize("text", ["1:75", "abc", "-5", "1:2:3:4", "1.5", "1:61:00", float("nan"), -3])
def test_times_nobody_can_read(text):
    with pytest.raises(SharkyClipsError) as e:
        P.parse_time(text)
    assert e.value.code == "part_format" and is_user_fix(e.value)


@pytest.mark.parametrize("start, end, code", [(200, 100, "part_order"), (100, 100, "part_order"), (700, None, "part_past_end"),
                                              (0, 900, "part_past_end"), (100, 130, "part_short"), (570, None, "part_short")])
def test_a_part_that_cannot_be_is_said_plainly_and_is_no_bug(start, end, code):
    with pytest.raises(SharkyClipsError) as e:
        P.check(P.Part(start, end), 600)
    assert e.value.code == code and is_user_fix(e.value)


def test_the_whole_video_is_no_part():
    assert P.of(None) is None and P.of({}) is None and P.of({"start": "", "end": ""}) is None and P.of({"start": 0}) is None
    assert P.check(P.Part(0, 600), 600) is None and P.check(P.Part(0, 600.4), 600) is None
    assert P.check(P.Part(100, 600), 600) == P.Part(100, None), "to the end is to the end, however it is typed"


# ------------------------------------------------------------------ a file


def exact(orig: Path, project: Project, asked: float, ads: int = 0) -> dict:
    """The project's picture and sound are where its meta says, at both ends, and never more than one picture apart.
    (Every ad that is cut out moves what comes after it by some hundredths of a second, picture and sound together, as in a whole video.)"""
    m = project.load_meta()
    start = P.start_of(m)
    o = offsets(orig, project.source_path, start)
    assert max(abs(v - a) for v, a in zip(o["video"], o["audio"], strict=True)) <= FRAME, (start, o)
    assert max(abs(x - start) for x in [*o["video"], *o["audio"]]) <= FRAME + ads * 0.06, (start, o)
    assert start <= asked + 0.01, "nothing you asked for is missing at the start"
    return m


@pytest.fixture
def clean():
    before = {p.name for p in config.workspace_dir().iterdir()}
    yield
    from safe_delete import safe_rmtree

    for p in config.workspace_dir().iterdir():
        if p.name not in before and p.is_dir() and not p.name.startswith("_"):
            safe_rmtree(p)


@pytest.mark.parametrize("name, extra", [("a.mp4", ()), ("b.mkv", ()), ("c.mov", ("-map", "0:v", "-map", "1:a", "-map", "1:a")), ("d.ts", ()),
                                         ("e.flv", ())])
def test_a_file_is_cut_without_touching_it(clean, tmp_path, name, extra):
    src = recording(tmp_path / name, 100, extra=extra)
    before = (src.stat().st_mtime_ns, src.read_bytes())
    p = ingest.ingest(str(src), part={"start": "0:20", "end": "1:25"})
    m = exact(src, p, 20.0)
    assert 17 - 0.1 <= m["part"]["start"] <= 20 and m["part"]["end"] == 85 and m["part"]["asked"] == [20, 85]
    assert m["part"]["full"] == pytest.approx(100, abs=0.2) and m["duration"] == pytest.approx(85 - m["part"]["start"], abs=0.2)
    assert (src.stat().st_mtime_ns, src.read_bytes()) == before and src.stat().st_nlink == 1
    assert sorted(x.name for x in p.dir.iterdir() if x.is_file() and x.name != "game_events.json") == ["audio.wav", "meta.json", "part.json", p.source_path.name]


def _apart(d: Path, order: str, seconds: int) -> tuple[Path, Path]:
    """(an MPEG-TS whose picture and sound don't start together, the same in an MKV to compare with: there each keeps its time)"""
    a, src, ref = recording(d / "a.ts", seconds), d / "b.ts", d / "ref.mkv"
    ff("-itsoffset", "0" if order == "picture first" else "0.4", "-i", str(a), "-itsoffset", "0.2", "-i", str(a), "-map", "0:v", "-map", "1:a",
       "-c", "copy", str(src))
    ff("-i", str(src), "-map", "0:v", "-map", "0:a", "-c", "copy", str(ref))
    return src, ref


@pytest.mark.parametrize("order", ["picture first", "sound first"])
def test_an_mpeg_ts_in_which_one_of_them_starts_earlier(clean, tmp_path, order):
    """ffmpeg 6.0 - 7.1 moved the later one by the file's own start (1.4 s): the sound came late, and nobody said so."""
    src, ref = _apart(tmp_path, order, 100)
    p = ingest.ingest(str(src), part={"start": 20, "end": 85})
    exact(ref, p, 20.0)


@pytest.mark.parametrize("order", ["picture first", "sound first"])
def test_a_whole_mpeg_ts_is_read_at_the_right_time(clean, tmp_path, order):
    """The same mistake in a video that isn't cut: the sound of its clips came late. (Such an ffmpeg gets the video in an MKV.)"""
    import numpy as np
    from avsync import RATE, sound

    from sharkyclips.edit.music import decode

    src, ref = _apart(tmp_path, order, 60)
    p = ingest.ingest(str(src))
    assert p.source_path.suffix == (".mkv" if P._ffmpeg_moves_ts() else ".ts")
    assert history.fingerprint(src) == p.load_meta().get("source_fp", history.fingerprint(p.source_path))
    whole, clip = sound(ref), decode(p.source_path, 30.0, 3.0, sr=RATE, channels=1, on_time=True)
    x = clip[RATE:2 * RATE]
    at = int(np.argmax(np.correlate(whole[28 * RATE:34 * RATE], x, "valid"))) / RATE + 28 - 1
    assert at == pytest.approx(30.0, abs=0.03)


@pytest.mark.parametrize("name", ["v.mp4", "v.mkv", "v.ts", "s.mp4", "s.mkv", "w.wmv"])
def test_files_that_begin_unevenly_are_cut_and_not_refused(clean, tmp_path, name):
    """v: the picture begins 0.3 s after the sound; s: there is no sound for 30 s; w: a WMV began 0.8 s before the time that was noted."""
    a, src = recording(tmp_path / "a.mp4", 90), tmp_path / name
    if name[0] == "w":
        ff("-i", str(a), "-c:v", "wmv2", "-b:v", "1M", "-c:a", "wmav2", str(src))
    else:
        ff("-itsoffset", "0.3" if name[0] == "v" else "0", "-i", str(a), "-itsoffset", "0" if name[0] == "v" else "30", "-i", str(a),
           "-map", "0:v", "-map", "1:a", "-t", "90", "-c", "copy", str(src))
    for start, end in ((0, 61), (12, 80)):
        p = ingest.ingest(str(src), part={"start": start, "end": end})
        at = P.start_of(p.load_meta())
        want, far = P._sounds_after(src, P._begin(src) + at)
        got, _ = P._sounds_after(p.source_path, 0.0)
        assert P._sounds_right(got, want, far), (start, want, got)
        assert at <= start and P.first_picture(p.source_path) == pytest.approx(0.3 if name[0] == "v" and start == 0 else 0.0, abs=0.17)


def _shift(cmd: list[str], picture: float = 0.0, sound: float = 0.0) -> list[str]:
    """An ffmpeg that gets a clock wrong and says that all is fine."""
    out, at = str(cmd[-1]), Path(str(cmd[-1]))
    maps = {"picture": picture, "sound": sound}
    ok = at.with_name(f"shifting-{at.name}")
    at.replace(ok)
    ff("-itsoffset", str(maps["picture"]), "-i", str(ok), "-itsoffset", str(maps["sound"]), "-i", str(ok), "-map", "0:v?", "-map", "1:a?",
       "-c", "copy", "-f", "matroska" if at.suffix == ".mkv" else "mp4", out)
    ok.unlink()
    return cmd


@pytest.fixture
def bad_ffmpeg(monkeypatch):
    from sharkyclips import vodjoin

    real = vodjoin._run_ffmpeg

    def go(**by):
        def run(cmd, feed, check):
            rc = real(cmd, feed, check)
            _shift(cmd, **by)
            return rc
        monkeypatch.setattr(vodjoin, "_run_ffmpeg", run)
        monkeypatch.setattr(ytpart, "_run_ffmpeg", run)
    return go


MOVED = [{"sound": 1.4}, {"sound": 0.3}, {"picture": 1.4}, {"picture": 39.0, "sound": 39.0}]


@pytest.mark.parametrize("by", MOVED, ids=str)
@pytest.mark.parametrize("name", ["a.mp4", "b.mkv", "d.ts"])
def test_a_file_cut_with_a_moved_picture_or_sound_is_never_taken(clean, tmp_path, bad_ffmpeg, name, by):
    src = recording(tmp_path / name, 70)
    bad_ffmpeg(**by)
    with pytest.raises(SharkyClipsError, match="couldn't be cut out"):
        ingest.ingest(str(src), part={"start": 5, "end": 68})
    assert not [f for d in config.workspace_dir().iterdir() if d.is_dir() for f in d.glob("source.*") if d.name.startswith(Path(name).stem + "-")]


def test_an_avi_with_pictures_out_of_order_is_cut(clean, tmp_path):
    """AVI doesn't say when a picture is shown, only in which order they are stored: ffmpeg works it out (all but the last three)."""
    src = recording(tmp_path / "f.avi", 100)
    p = ingest.ingest(str(src), part={"start": 20, "end": 85})
    start = P.start_of(p.load_meta())
    o = offsets(src, p.source_path, start, before_end=3)
    assert start == 18.0 and o["all"] == o["frames"] and max(abs(x - start) for x in [*o["video"], *o["audio"]]) <= FRAME + 0.001, o


def test_two_parts_are_two_projects_and_the_same_part_is_the_same_one(clean, rec):
    whole = ingest.ingest(str(rec))
    st = rec.stat()
    from sharkyclips.project import make_project_id

    assert whole.id == make_project_id(rec.stem, f"file:{rec.resolve()}:{st.st_size}"), "a whole video keeps the id it always had"
    assert "part" not in whole.load_meta() and not (whole.dir / "part.json").exists()
    a, b = ingest.ingest(str(rec), part={"start": 0, "end": 70}), ingest.ingest(str(rec), part={"start": 70})
    assert len({whole.id, a.id, b.id}) == 3
    assert ingest.ingest(str(rec), part={"start": "", "end": "1:10"}).id == a.id
    assert ingest.ingest(str(rec), part={"start": "1:10", "end": "2:30"}).id == b.id
    exact(rec, b, 70.0)


def test_an_import_that_stopped_after_the_cut_still_knows_where_it_starts(clean, rec, monkeypatch):
    real = ingest.audio.extract_audio

    def stop(*a, **kw):
        raise RuntimeError("the app was closed")

    monkeypatch.setattr(ingest.audio, "extract_audio", stop)
    with pytest.raises(RuntimeError):
        ingest.ingest(str(rec), part={"start": 40, "end": 110})
    monkeypatch.setattr(ingest.audio, "extract_audio", real)
    monkeypatch.setattr(P, "cut", lambda *a, **kw: pytest.fail("it is cut already"))
    exact(rec, ingest.ingest(str(rec), part={"start": 40, "end": 110}), 40.0)


def test_past_the_end_makes_no_project(clean, rec):
    n = len(list(config.workspace_dir().iterdir()))
    with pytest.raises(SharkyClipsError) as e:
        ingest.ingest(str(rec), part={"start": 60, "end": 400})
    assert e.value.code == "part_past_end" and "2:30" in e.value.message
    assert len(list(config.workspace_dir().iterdir())) == n


# ------------------------------------------------------------------ Twitch and Kick


def lines(n: int, ext: str = "ts") -> list[str]:
    return [f"#EXTINF:{SEG:.3f},\n{CDN}/{i}.{ext}" for i in range(n)]


def site(parts: list[bytes], entries: list[str], ext: str = "ts", extra: dict | None = None) -> FakeHTTP:
    return FakeHTTP({**{f"{CDN}/{i}.{ext}": Resp(200, b) for i, b in enumerate(parts)}, f"{CDN}/index.m3u8": Resp(200, media(entries)),
                     **(extra or {})})


@pytest.fixture
def vod(clean, monkeypatch):
    """vod(http) -> import a part of the VOD that this site serves."""
    ids = {"id": uuid.uuid4().hex[:8]}

    def go(http, part, platform="twitch", length=150.0):
        info = {"id": ids["id"], "title": "Stream", "duration": length, "extractor_key": "TwitchVod" if platform == "twitch" else "KickVOD"}
        url = f"https://www.twitch.tv/videos/{ids['id']}" if platform == "twitch" else f"https://kick.com/demo/videos/{ids['id']}"
        monkeypatch.setattr(vodfetch, "handles", lambda u: True)
        monkeypatch.setattr(ingest.kick, "canonical", lambda u, http=None: u)
        monkeypatch.setattr(ingest.netguard if hasattr(ingest, "netguard") else __import__("sharkyclips.netguard", fromlist=["x"]),
                            "check_public_url", lambda u, resolve=None: u)
        monkeypatch.setattr(vodfetch, "lookup", lambda u, http=None: vodfetch.Vod(u, platform, info, {"vid": ids["id"]}))
        monkeypatch.setattr(vodfetch, "_http", lambda: http)
        only(monkeypatch, [("one", f"{CDN}/index.m3u8")])
        return ingest.ingest(url, part=part)

    return go


def asked_for(http, ext="ts") -> list[int]:
    return sorted(int(c.rsplit("/", 1)[1].split(".")[0]) for c in set(http.calls) if c.endswith(f".{ext}") and "/ads" not in c)


@pytest.mark.parametrize("platform", ["twitch", "kick"])
@pytest.mark.parametrize("start, end, first, last", [(0, 61, 0, 20), (40, 104, 13, 34), (75, None, 25, 49)], ids=["start", "middle", "to the end"])
def test_only_the_needed_parts_are_downloaded(vod, rec, ts, platform, start, end, first, last):
    http = site(ts, lines(len(ts)))
    p = vod(http, {"start": start, "end": end}, platform)
    assert asked_for(http) == list(range(first, last + 1))
    m = exact(rec, p, start)
    assert m["part"]["start"] == pytest.approx(first * SEG, abs=0.1) and m["part"]["end"] == (last + 1) * SEG and m["part"]["full"] == 150
    assert m["duration"] == pytest.approx((last + 1 - first) * SEG, abs=0.1) and "download_incomplete" not in m


def test_fmp4_from_the_middle(vod, rec, fmp4):
    init, *parts = fmp4
    http = site(parts, [f'#EXT-X-MAP:URI="{CDN}/init.mp4"', *lines(len(parts), "m4s")], "m4s", {f"{CDN}/init.mp4": Resp(200, init)})
    p = vod(http, {"start": 40, "end": 104})
    assert asked_for(http, "m4s") == list(range(13, 35))
    exact(rec, p, 40)


@pytest.mark.parametrize("by", MOVED, ids=str)
@pytest.mark.parametrize("kind", ["ts", "m4s"])
def test_a_download_with_a_moved_picture_or_sound_is_never_taken(vod, ts, fmp4, bad_ffmpeg, kind, by):
    bad_ffmpeg(**by)
    if kind == "ts":
        http = site(ts, lines(len(ts)))
    else:
        init, *parts = fmp4
        http = site(parts, [f'#EXT-X-MAP:URI="{CDN}/init.mp4"', *lines(len(parts), "m4s")], "m4s", {f"{CDN}/init.mp4": Resp(200, init)})
    with pytest.raises(SharkyClipsError) as e:
        vod(http, {"start": 40, "end": 104})
    assert e.value.code == "vod_no_complete_copy"
    assert "starts somewhere else" in e.value.hint or "belong together" in e.value.hint
    assert not list(config.workspace_dir().glob("stream-*/source.*"))


def test_parts_whose_times_cannot_be_read_are_not_taken_unchecked(vod, ts, monkeypatch):
    from sharkyclips import vodjoin

    monkeypatch.setattr(vodjoin, "_firsts", lambda path, init=None: {})
    with pytest.raises(SharkyClipsError) as e:
        vod(site(ts, lines(len(ts))), {"start": 40, "end": 104})
    assert "can't be read" in e.value.hint


def test_an_ad_in_fmp4_is_cut_out_too(vod, rec, fmp4):
    """Two runs, each with its own clock from the middle of the video."""
    init, *parts = fmp4
    here = lines(len(parts), "m4s")
    ad = [f'#EXT-X-DISCONTINUITY\n#EXT-X-CUE-OUT:3\n#EXTINF:3.0,\n{ADS}/0.m4s\n#EXT-X-CUE-IN\n#EXT-X-DISCONTINUITY']
    http = site(parts, [f'#EXT-X-MAP:URI="{CDN}/init.mp4"', *here[:20], *ad, *here[20:]], "m4s", {f"{CDN}/init.mp4": Resp(200, init)})
    exact(rec, vod(http, {"start": 40, "end": 104}), 40, ads=1)


def test_an_ad_inside_the_part_is_cut_out_and_not_counted(vod, rec, ts):
    ad = [f"#EXT-X-DISCONTINUITY\n#EXT-X-CUE-OUT:6\n#EXTINF:3.0,\n{ADS}/0.ts\n#EXTINF:3.0,\n{ADS}/1.ts\n#EXT-X-CUE-IN\n#EXT-X-DISCONTINUITY"]
    all_ = lines(len(ts))
    http = site(ts, [*ad, *all_[:20], *ad, *all_[20:]], extra={f"{ADS}/{i}.ts": Resp(200, ts[i]) for i in range(2)})
    p = vod(http, {"start": 40, "end": 104})
    assert asked_for(http) == list(range(13, 35)) and not [c for c in http.calls if c.startswith(ADS)]
    exact(rec, p, 40, ads=1)


def test_the_protection_against_ads_and_short_copies_still_looks_at_the_whole_vod(vod, ts):
    """The part itself would be there, but this playlist isn't the VOD: nothing of it is taken."""
    http = site(ts, lines(30))
    with pytest.raises(SharkyClipsError) as e:
        vod(http, {"start": 0, "end": 62})
    assert e.value.code == "vod_no_complete_copy" and asked_for(http) == []


def test_a_stopped_download_goes_on(vod, rec, ts):
    http = site(ts, lines(len(ts)))
    http.routes[f"{CDN}/30.ts"] = Resp(404, "")
    with pytest.raises(SharkyClipsError):
        vod(http, {"start": 40, "end": 104})
    here = set(asked_for(http)) - {30}
    kept = {int(f.stem) + 13 for f in next(iter(config.workspace_dir().glob("stream-*/.vodparts-*"))).glob("*.ts")}
    assert kept and kept <= here
    again = site(ts, lines(len(ts)))
    p = vod(again, {"start": 40, "end": 104})
    assert not set(asked_for(again)) & kept, "what is here is not downloaded again"
    exact(rec, p, 40)
    assert not list(p.dir.glob(".vodparts-*"))


def test_cancel_stops_it_and_leaves_no_source(vod, ts, monkeypatch):
    from sharkyclips.governor import JobCancelled

    n = {"n": 0}
    real = vodfetch._fetch_segment

    def seg(*a, **kw):
        n["n"] += 1
        if n["n"] > 4:
            raise JobCancelled()
        return real(*a, **kw)

    monkeypatch.setattr(vodfetch, "_fetch_segment", seg)
    with pytest.raises(JobCancelled):
        vod(site(ts, lines(len(ts))), {"start": 40, "end": 104})
    assert not list(config.workspace_dir().glob("stream-*/source.*"))


# ------------------------------------------------------------------ YouTube


@pytest.fixture(scope="module")
def yt(rec, tmp_path_factory) -> dict:
    """Picture and sound apart, cut at the same places, the sound as packed AAC with Apple's clock tag (as YouTube sends it)."""
    d = tmp_path_factory.mktemp("yt")
    ff("-i", str(rec), "-map", "0:v", "-c", "copy", "-f", "hls", "-hls_time", str(int(SEG)), "-hls_list_size", "0",
       "-hls_segment_filename", (d / "%03d.ts").as_posix(), (d / "l.m3u8").as_posix())
    ff("-i", str(rec), "-map", "0:a", "-c", "copy", "-f", "adts", str(d / "a.aac"))
    video = [p.read_bytes() for p in sorted(d.glob("*.ts"))]
    zero = P.first_picture(sorted(d.glob("*.ts"))[0])
    _, frames = ytpart._frames((d / "a.aac").read_bytes())
    sound: list[list] = [[] for _ in video]
    for n, (frame, rate) in enumerate(frames):
        t = (n - 1) * 1024 / rate  # (the first frame is the encoder's run-up)
        sound[min(len(video) - 1, max(0, int((t + 0.011) // SEG)))].append((t, frame))
    parts = []
    for s in sound:
        clock = int(round((s[0][0] + zero) * 90000)) % 2 ** 33
        priv = ytpart._CLOCK + clock.to_bytes(8, "big")
        body = b"PRIV" + len(priv).to_bytes(4, "big") + b"\0\0" + priv
        size = bytes([(len(body) >> 21) & 127, (len(body) >> 14) & 127, (len(body) >> 7) & 127, len(body) & 127])
        parts.append(b"ID3\x03\x00\x00" + size + body + b"".join(f for _, f in s))
    return {"video": video, "sound": parts}


V, A = "https://yt.example/v", "https://yt.example/a"


def yt_site(yt, broken: bool = False) -> FakeHTTP:
    n = len(yt["video"])
    return FakeHTTP({**{f"{V}/{i}.ts": Resp(200, b) for i, b in enumerate(yt["video"])},
                     **{f"{A}/{i}.ts": Resp(200, b if not broken else b"nothing") for i, b in enumerate(yt["sound"])},
                     f"{V}/l.m3u8": Resp(200, media([f"#EXTINF:3.0,\n{V}/{i}.ts" for i in range(n)])),
                     f"{A}/l.m3u8": Resp(200, media([f"#EXTINF:3.0,\n{A}/{i}.ts" for i in range(n)]))})


FORMATS = [
    {"format_id": "137", "protocol": "https", "url": "https://yt.example/big", "vcodec": "avc1.6", "acodec": "none", "height": 1080},
    {"format_id": "616", "protocol": "m3u8_native", "url": f"{V}/vp9.m3u8", "vcodec": "vp09.0", "acodec": "none", "height": 1080},
    {"format_id": "625", "protocol": "m3u8_native", "url": f"{V}/4k.m3u8", "vcodec": "avc1.7", "acodec": "none", "height": 2160},
    {"format_id": "270", "protocol": "m3u8_native", "url": f"{V}/l.m3u8", "vcodec": "avc1.6", "acodec": "none", "height": 1080},
    {"format_id": "269", "protocol": "m3u8_native", "url": f"{V}/small.m3u8", "vcodec": "avc1.4", "acodec": "none", "height": 144},
    {"format_id": "234-0", "protocol": "m3u8_native", "url": f"{A}/dubbed.m3u8", "vcodec": "none", "acodec": None, "language": "de",
     "language_preference": -1},
    {"format_id": "233-1", "protocol": "m3u8_native", "url": f"{A}/low.m3u8", "vcodec": "none", "acodec": None, "language_preference": 10},
    {"format_id": "234-1", "protocol": "m3u8_native", "url": f"{A}/l.m3u8", "vcodec": "none", "acodec": None, "language_preference": 10}]


@pytest.fixture
def youtube(clean, monkeypatch, rec):
    """youtube(http, part) -> import a part of a video on a made-up YouTube; .whole = how often the whole video was downloaded."""
    import yt_dlp

    from sharkyclips import netguard

    vid = uuid.uuid4().hex[:11]

    class YDL:
        def __init__(self, opts):
            self.opts = opts

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def extract_info(self, url, download=False):
            return {"id": vid, "title": "Talk", "duration": 150, "extractor_key": go.kind, "webpage_url": url, "formats": go.formats}

        def download(self, urls):
            go.whole += 1
            shutil.copyfile(rec, self.opts["outtmpl"].replace("%(ext)s", "mp4"))

    def go(http, part):
        monkeypatch.setattr(vodfetch, "_http", lambda: http)
        return ingest.ingest(f"https://www.youtube.com/watch?v={vid}", part=part)

    go.whole, go.formats, go.kind = 0, FORMATS, "Youtube"
    monkeypatch.setattr(yt_dlp, "YoutubeDL", YDL)
    monkeypatch.setattr(netguard, "check_public_url", lambda u, resolve=None: u)
    return go


@pytest.mark.parametrize("start, end, first, last", [(0, 61, 0, 20), (40, 104, 13, 34), (75, None, 25, 49)], ids=["start", "middle", "to the end"])
def test_youtube_only_the_needed_parts(youtube, rec, yt, start, end, first, last):
    http = yt_site(yt)
    p = youtube(http, {"start": start, "end": end})
    assert youtube.whole == 0
    for base in (V, A):
        got = sorted(int(c.rsplit("/", 1)[1][:-3]) for c in set(http.calls) if c.startswith(base) and c.endswith(".ts"))
        assert got == list(range(first, last + 1))
    m = exact(rec, p, start)
    assert m["part"]["start"] == first * SEG and "whole" not in m["part"]
    assert not list(p.dir.glob(".vodparts-*")) and not (p.dir / "joining-source.mp4").exists()


@pytest.mark.parametrize("why", ["no parts offered", "the sound can't be read", "another site"])
def test_what_cannot_be_downloaded_in_part_is_downloaded_whole_and_cut_and_says_so(youtube, rec, yt, why):
    if why == "no parts offered":
        youtube.formats = FORMATS[:1]
    if why == "another site":
        youtube.kind = "Vimeo"
    p = youtube(yt_site(yt, broken=why == "the sound can't be read"), {"start": 40, "end": 104})
    assert youtube.whole == 1
    m = exact(rec, p, 40)
    assert m["part"]["whole"] is True and not (p.dir / ingest.WHOLE).exists()


def test_youtube_with_a_moved_sound_takes_the_whole_video(youtube, rec, yt, monkeypatch):
    real = ytpart._run_ffmpeg
    monkeypatch.setattr(ytpart, "_run_ffmpeg", lambda cmd, feed, check: (real(cmd, feed, check), _shift(cmd, sound=0.5))[0])
    exact(rec, youtube(yt_site(yt), {"start": 40, "end": 104}), 40)
    assert youtube.whole == 1


def test_a_short_copy_of_the_whole_video_is_never_cut(youtube, yt, monkeypatch):
    """Something is missing in it: every time after the hole would be wrong."""
    youtube.formats = []
    monkeypatch.setattr(ingest.audio, "probe", lambda path, _real=ingest.audio.probe: {**_real(path), "duration": 120.0})
    with pytest.raises(SharkyClipsError, match="on the site is"):
        youtube(yt_site(yt), {"start": 40, "end": 104})
    assert not list(config.workspace_dir().glob("talk-*/source.*"))


def test_the_dubbed_sound_is_never_taken():
    v, a = ytpart.pick(FORMATS, 1080)
    assert (v["format_id"], a["format_id"]) == ("270", "234-1")
    assert ytpart.pick(FORMATS, 480)[0]["format_id"] == "269"


# ------------------------------------------------------------------ everything that belongs to the original's clock


def made(start: float, end: float, full: float, source: dict | None = None) -> Project:
    d = config.workspace_dir() / f"part-{uuid.uuid4().hex[:8]}"
    d.mkdir(parents=True)
    write_json_atomic(d / "meta.json", {"id": d.name, "title": "t", "mode": "gaming", "duration": end - start,
                                        "part": {"start": start, "end": end, "asked": [start, end], "full": full}, "source": source or {}})
    return Project(d.name, d)


def test_chat_is_the_parts_own(clean):
    p = made(100, 200, 1000)
    data = chat._save(p, "x", [(50, "before", "a"), (99.9, "just before", "a"), (100, "first", "b"), (150.5, "middle", "a"), (200, "after", "a")])
    assert [(m[0], m[1]) for m in data["messages"]] == [(0.0, "first"), (50.5, "middle")]


def test_twitch_chat_is_only_asked_for_the_part(clean, monkeypatch):
    asked: list[float] = []

    def page(http, vid, offset=None, cursor=None):
        asked.append(offset)
        t = [x for x in range(0, 9000, 10) if x >= offset][:50]
        return {"edges": [{"node": {"id": f"m{x}", "contentOffsetSeconds": x, "message": {"fragments": [{"text": f"m{x}"}]},
                                    "commenter": {"login": "u"}}} for x in t]}

    monkeypatch.setattr(chat, "_twitch_page", page)
    p = made(3000, 6000, 9000, {"type": "url", "extractor": "TwitchVod", "webpage_url": "https://www.twitch.tv/videos/123456"})
    msgs = chat.ensure_chat(p)["messages"]
    assert min(asked) >= 3000 and max(asked) < 6000
    assert [m[0] for m in msgs] == [float(x) for x in range(0, 3000, 10)] and msgs[0][1] == "m3000"


def test_kick_chat_is_only_asked_for_the_part(clean, monkeypatch):
    from datetime import datetime, timezone

    asked = []
    monkeypatch.setattr(ingest.kick, "chat_plan", lambda url, d: (7, datetime(2026, 12, 1, tzinfo=timezone.utc), d or 9000))
    monkeypatch.setattr(ingest.kick, "chat_segment", lambda cid, t0, a, b, on: asked.append((a, b)) or [(t, "hi", "u") for t in range(int(a), int(b), 60)])
    p = made(3000, 6000, 9000, {"type": "url", "extractor": "KickVOD", "webpage_url": "https://kick.com/demo/videos/1"})
    msgs = chat.ensure_chat(p)["messages"]
    assert min(a for a, _ in asked) == 3000 and max(b for _, b in asked) == 6005
    assert msgs[0][0] == 0.0 and msgs[-1][0] < 3000


def test_match_data_uses_the_whole_recordings_times(clean):
    from test_lol_match_data import _match, _obs_name, _video

    start = 1_765_100_000.0
    p = _video(f"pm-{uuid.uuid4().hex[:6]}", _obs_name(start), start)  # 40 minutes, the match starts at 5:00
    whole = lolmatch.find(p, [(Path("m.json"), _match(start + 300.0))])
    m = p.load_meta()
    m.update(duration=900.0, part={"start": 1200.0, "end": 2100.0, "asked": [1200, 2100], "full": 2400.0})
    p.save_meta(m)
    got = lolmatch.find(p, [(Path("m.json"), _match(start + 300.0))])
    assert got["used"] and got["confidence"] == whole["confidence"] == "high"
    want = [(e["code"], round(e["t"] - 1200, 2)) for e in whole["events"] if 1200 <= e["t"] <= 2100]
    assert want and [(e["code"], e["t"]) for e in got["events"]] == want
    assert got["video_start_wall"] == start + 1200


def test_marks_move_with_the_part(clean, monkeypatch):
    p = made(100, 200, 1000)
    marks = [{"id": str(i), "at": 5000.0 + t, "source": "key"} for i, t in enumerate((50, 130, 199, 300))]
    monkeypatch.setattr(markers, "load_all", lambda: marks)
    assert [m["t"] for m in markers.attach(p, 5000.0, 6000.0)] == [30.0, 99.0]


def test_a_clip_shared_from_the_whole_recording_is_known_in_a_part_of_it(clean, rec):
    p = ingest.ingest(str(rec), part={"start": 60, "end": 130})
    assert p.load_meta()["source_fp"] == history.fingerprint(rec)
    posts = [{"key": "k", "project_id": "another", "clip_id": "c09", "platform": "youtube", "fingerprint": history.fingerprint(rec),
              "start": 90.0, "end": 110.0}]
    config.config_dir().mkdir(parents=True, exist_ok=True)
    history._save({**history.load(), "posts": posts})
    history._match_cache.clear()
    try:
        zero = P.start_of(p.load_meta())
        cands = [{"id": "c01", "start": 0.0, "end": 20.0}, {"id": "c02", "start": 90.0 - zero, "end": 110.0 - zero}]
        assert set(history.shared_clips(p, cands)) == {"c02"}
    finally:
        history._save({**history.load(), "posts": []})
        history._match_cache.clear()


def test_the_full_video_never_goes_up_from_a_part(clean, monkeypatch):
    from sharkyclips import fullvideo, longfacts
    from sharkyclips.web import longedit_api

    p = made(100, 700, 1000)
    write_json_atomic(p.meta_path, {**p.load_meta(), "width": 1920})
    (p.dir / "source.mp4").write_bytes(b"x")
    assert fullvideo.request(p, True) == {**fullvideo.load(p)} and fullvideo.load(p)["status"] == "skipped" and fullvideo.load(p)["why"] == "part"
    assert longedit_api.after_clips(p) is None and longedit_api.possible(p), "the long video can still be made"
    monkeypatch.setattr(longfacts, "mode", lambda: "raw")
    assert not longedit_api.possible(p) and longedit_api.view(p)["raw_part"] is True
    with pytest.raises(SharkyClipsError) as e:
        fullvideo.source_file(p)
    assert e.value.code == "part_full" and is_user_fix(e.value)


# ------------------------------------------------------------------ the app: queue, retry, restart


@pytest.fixture
def client(monkeypatch):
    from fastapi.testclient import TestClient

    from sharkyclips.web import app as A

    seen: list = []

    def fake(source, mode="gaming", on_project=None, part=None):
        seen.append(part)
        raise SharkyClipsError("stopped here", code="no_network")

    monkeypatch.setattr(ingest, "ingest", fake)
    c = TestClient(A.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    return c, seen, A


def done(A, jid: str):
    import time

    for _ in range(200):
        j = A.jobs.get(jid)
        if j.status not in ("queued", "running"):
            return j
        time.sleep(0.05)
    raise AssertionError("the job never ended")


@pytest.mark.parametrize("url", ["/api/easy/projects", "/api/projects"])
def test_the_part_travels_with_the_job_also_over_a_restart(client, rec, url):
    c, seen, A = client
    r = c.post(url, json={"path": str(rec), "part": {"start": "1:00", "end": 125}})
    assert r.status_code == 200, r.text
    j = done(A, r.json()["id"])
    assert seen == [{"start": 60.0, "end": 125.0}] and j.params["part"] == {"start": 60.0, "end": 125.0}
    saved = json.loads(json.dumps(j.to_dict()))  # what a restart reads from the disk
    done(A, A.rebuild_job({**saved, "project_id": None}, 2).id)
    assert seen[1] == {"start": 60.0, "end": 125.0}


def test_without_the_option_nothing_changes(client, rec):
    c, seen, A = client
    j = done(A, c.post("/api/easy/projects", json={"path": str(rec)}).json()["id"])
    assert seen == [None] and "part" not in j.params


def test_a_dropped_file_and_wrong_times(client, rec):
    c, seen, A = client
    r = c.put("/api/uploads", params={"filename": "x.mp4", "easy": "true", "part_start": "60", "part_end": "130"}, content=b"abc")
    done(A, r.json()["id"])
    assert seen == [{"start": 60.0, "end": 130.0}]
    for body in ({"start": 100, "end": 50}, {"start": "x"}, {"start": 10, "end": 30}):
        r = c.post("/api/easy/projects", json={"path": str(rec), "part": body})
        assert r.status_code == 400 and r.json()["code"].startswith("part_") and r.json()["user_fix"] is True
    r = c.put("/api/uploads", params={"filename": "x.mp4", "easy": "true", "part_start": "100", "part_end": "50"}, content=b"abc")
    assert r.status_code == 400 and len(seen) == 1, "said before the video is sent"


def test_the_length_is_known_before_the_import(client, rec):
    c, _, _ = client
    assert c.post("/api/import/length", json={"source": str(rec)}).json()["duration"] == pytest.approx(150, abs=0.2)
    assert c.post("/api/import/length", json={"source": "nothing"}).json() == {"duration": None}


def test_the_length_is_no_door(client, rec, monkeypatch):
    """Nobody else on the network learns which files are here, no link leads into the home network, no slow site blocks the app."""
    from sharkyclips.web import import_api

    c, _, A = client
    monkeypatch.setattr(A, "_is_local", lambda request: False)
    assert c.post("/api/import/length", json={"source": str(rec)}).json() == {"duration": None}
    monkeypatch.setattr(A, "_is_local", lambda request: True)
    asked: list = []
    monkeypatch.setattr(ingest, "length_of", lambda s: asked.append(s) or 9.0)
    assert c.post("/api/import/length", json={"source": "http://192.168.1.1/video.mp4"}).status_code == 400 and asked == []
    assert import_api._looking.acquire(blocking=False) and import_api._looking.acquire(blocking=False)
    try:
        assert c.post("/api/import/length", json={"source": str(rec)}).json() == {"duration": None} and asked == []
    finally:
        import_api._looking.release()
        import_api._looking.release()
    assert c.post("/api/import/length", json={"source": str(rec)}).json() == {"duration": 9.0}


def test_the_length_of_an_unknown_page_is_never_looked_up():
    """yt-dlp's way for any page follows redirects by itself (also into the home network): not while somebody is typing."""
    import http.server
    import threading

    hits: list = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(404)
            self.end_headers()

        do_HEAD = do_GET

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        assert ingest.length_of(f"http://127.0.0.1:{srv.server_port}/page") is None and hits == []
    finally:
        srv.shutdown()
        srv.server_close()


# ------------------------------------------------------------------ review of 1.2.134


def test_a_part_from_the_beginning_never_starts_before_it(vod, ts):
    p = vod(site(ts, lines(len(ts))), {"start": 0, "end": 61})
    assert P.start_of(p.load_meta()) == 0.0, "the page would say -0:00"


@pytest.mark.parametrize("first", ["parts", "whole"])
def test_a_part_added_again_starts_where_it_did(youtube, rec, yt, monkeypatch, first):
    """The video was deleted to free space, the clips are still here: another way of downloading may not move them."""
    keys = iter([39.0, 36.0] if first == "parts" else [36.0])  # (the whole video from the site has other keyframes)
    real = P.keyframe_before
    monkeypatch.setattr(P, "keyframe_before", lambda path, t: real(path, next(keys, 36.0) if first == "whole" else 36.0))
    ways = [yt_site(yt), yt_site(yt, broken=True)]
    if first == "whole":
        ways.reverse()
    p = youtube(ways[0], {"start": 40, "end": 104})
    was = P.start_of(p.load_meta())
    p.source_path.unlink()  # (made by this test)
    again = youtube(ways[1], {"start": 40, "end": 104})
    assert again.id == p.id and youtube.whole == 1
    exact(rec, again, 40)
    assert P.start_of(again.load_meta()) == pytest.approx(was, abs=0.05)


def test_nothing_is_left_when_the_way_changes(youtube, yt, monkeypatch):
    monkeypatch.setattr(ytpart, "_sound", lambda *a: (_ for _ in ()).throw(vodfetch.PathFailed("no")))
    p = youtube(yt_site(yt), {"start": 40, "end": 104})
    assert youtube.whole == 1 and not [x.name for x in p.dir.iterdir() if x.is_dir()]


def test_nothing_is_left_of_a_stopped_whole_download(youtube, yt, monkeypatch):
    real = ytpart.fetch

    def once(info, part, project_dir, *a, **kw):
        (project_dir / ingest.WHOLE).mkdir(parents=True)
        (project_dir / ingest.WHOLE / "source.mp4.part").write_bytes(b"half a video")
        return real(info, part, project_dir, *a, **kw)

    monkeypatch.setattr(ytpart, "fetch", once)
    p = youtube(yt_site(yt), {"start": 40, "end": 104})
    assert youtube.whole == 0 and not [x.name for x in p.dir.iterdir() if x.is_dir()]
