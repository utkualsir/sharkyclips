"""1.2.133: the parts of a Kick / Twitch VOD become one whole video, whatever they are made of.

Real ffmpeg parts from a fake site: fMP4 (start section, one that changes, byte ranges), MPEG-TS whose sound
starts late, sound MP4 can't carry, ffmpeg stopping early, a full disk, protected parts. A video that lost its
sound is never a success.
"""

from __future__ import annotations

import errno
import json
import subprocess
from pathlib import Path

import pytest
from test_vodfetch import CDN, FakeHTTP, Resp, media, only, vod

from sharkyclips import vodfetch, vodjoin
from sharkyclips.errors import SharkyClipsError, require_tool

pytestmark = pytest.mark.requires_ffmpeg


@pytest.fixture(autouse=True)
def _fast(monkeypatch):
    monkeypatch.setenv("SHARKYCLIPS_VOD_WAIT_SCALE", "0")
    monkeypatch.setenv("SHARKYCLIPS_VOD_CAPTURE", "0")


def ff(*args: str) -> None:
    subprocess.run([require_tool("ffmpeg"), "-v", "error", "-y", *args], check=True)


def streams(path: Path) -> dict[str, dict]:
    """codec_type -> {codec, start, end} of the finished file."""
    out = subprocess.run([require_tool("ffprobe", "ffmpeg"), "-v", "error", "-print_format", "json", "-show_streams",
                          str(path)], capture_output=True, text=True, check=True).stdout
    return {s["codec_type"]: {"codec": s["codec_name"], "start": float(s.get("start_time") or 0),
                              "end": float(s.get("start_time") or 0) + float(s.get("duration") or 0)}
            for s in json.loads(out)["streams"]}


def frames_ok(path: Path) -> int:
    """Every picture decodes without a complaint; how many there are."""
    r = subprocess.run([require_tool("ffmpeg"), "-v", "error", "-i", str(path), "-map", "0:v:0", "-f", "framecrc", "-"],
                       capture_output=True, text=True)
    assert r.returncode == 0 and not r.stderr.strip(), r.stderr[:400]
    return sum(1 for x in r.stdout.splitlines() if x and not x.startswith("#"))


def fmp4(d: Path, name: str, src: str = "testsrc=size=160x90:rate=10", seconds: int = 6, extra: tuple = ()) -> list[Path]:
    """An fMP4 stream of 2 s parts; [start section, part, part, ...]."""
    ff("-f", "lavfi", "-i", src, "-f", "lavfi", "-i", "sine=f=440", "-t", str(seconds), "-c:v", "libx264", "-g", "20",
       *extra, "-c:a", "aac", "-f", "hls", "-hls_time", "2", "-hls_segment_type", "fmp4", "-hls_fmp4_init_filename",
       f"{name}-init.mp4", "-hls_segment_filename", (d / f"{name}%d.m4s").as_posix(), (d / f"{name}.m3u8").as_posix())
    return [d / f"{name}-init.mp4", *sorted(d.glob(f"{name}[0-9]*.m4s"))]


def served(files: dict[str, bytes], playlist: str) -> FakeHTTP:
    routes = {f"{CDN}/{k}": Resp(200, v) for k, v in files.items()}
    routes[f"{CDN}/index.m3u8"] = Resp(200, playlist)
    return FakeHTTP(routes)


def got(http: FakeHTTP, tmp_path: Path) -> Path:
    pl = vodfetch.load(http, f"{CDN}/index.m3u8")
    return vodfetch.download(pl, tmp_path, tmp_path / "source.mp4", http)


# ------------------------------------------------------------------ a) fMP4


def test_fmp4_parts_with_their_start_section_are_joined(tmp_path):
    init, *parts = fmp4(tmp_path, "f")
    http = served({"init.mp4": init.read_bytes(), **{f"{i}.m4s": p.read_bytes() for i, p in enumerate(parts)}},
                  media(['#EXT-X-MAP:URI="init.mp4"'] + [f"#EXTINF:2.0,\n{i}.m4s" for i in range(3)]))
    s = streams(got(http, tmp_path))
    assert s["video"]["end"] == pytest.approx(6.0, abs=0.11) and s["audio"]["end"] == pytest.approx(6.0, abs=0.11)
    assert frames_ok(tmp_path / "source.mp4") == 60
    assert http.calls.count(f"{CDN}/init.mp4") == 1, "the start section is fetched once, not for every part"


def test_the_start_section_may_change_between_parts(tmp_path):
    """Another encoder run after a break: its own start section, its clock starts at 0 again."""
    a_init, *a = fmp4(tmp_path, "a")
    b_init, *b = fmp4(tmp_path, "b", "testsrc2=size=160x90:rate=10", 4, ("-bf", "0", "-preset", "ultrafast"))
    assert a_init.read_bytes() != b_init.read_bytes()
    files = {"a.mp4": a_init.read_bytes(), "b.mp4": b_init.read_bytes(),
             **{f"a{i}.m4s": p.read_bytes() for i, p in enumerate(a)}, **{f"b{i}.m4s": p.read_bytes() for i, p in enumerate(b)}}
    http = served(files, media(['#EXT-X-MAP:URI="a.mp4"', *[f"#EXTINF:2.0,\na{i}.m4s" for i in range(3)],
                                "#EXT-X-DISCONTINUITY", '#EXT-X-MAP:URI="b.mp4"',
                                *[f"#EXTINF:2.0,\nb{i}.m4s" for i in range(2)]]))
    s = streams(got(http, tmp_path))
    assert s["video"]["end"] == pytest.approx(10.0, abs=0.15) and s["audio"]["end"] == pytest.approx(10.0, abs=0.15)
    assert frames_ok(tmp_path / "source.mp4") == 100


def test_another_start_section_is_another_parts_folder(tmp_path):
    lines = [f"#EXTINF:2.0,\n{i}.m4s" for i in range(3)]
    one, two = (vodfetch.Playlist("u", vodfetch.parse_media(media([f'#EXT-X-MAP:URI="{n}"', *lines]), CDN + "/i.m3u8"))
                for n in ("a.mp4", "b.mp4"))
    assert vodfetch._parts_dir(tmp_path, one) != vodfetch._parts_dir(tmp_path, two)


def test_ts_parts_keep_their_folder_name(tmp_path):
    """A download stopped before the update goes on after it: the same key as in 1.2.132."""
    pl = vodfetch.Playlist("u", vodfetch.parse_media(media([f"#EXTINF:2.0,\n{i}.ts" for i in range(3)]), CDN + "/i.m3u8"))
    import hashlib

    key = hashlib.sha1("\n".join(f"/vod/1080p/{i}.ts" for i in range(3)).encode()).hexdigest()[:12]
    assert vodfetch._parts_dir(tmp_path, pl).name == f".vodparts-{key}"


@pytest.mark.parametrize("ranges", [True, False], ids=["server knows Range", "server sends the whole file"])
def test_byte_ranges_of_one_file(tmp_path, ranges):
    init, *parts = fmp4(tmp_path, "f")
    blobs = [init.read_bytes(), *[p.read_bytes() for p in parts]]
    whole = b"".join(blobs)
    asked: list[str] = []

    class RangeHTTP(FakeHTTP):
        def get(self, url, headers=None, **kw):
            r = self._serve(url)
            want = (headers or {}).get("Range")
            if url.endswith("all.mp4"):
                asked.append(want)
                if ranges and want:
                    a, b = want.removeprefix("bytes=").split("-")
                    return Resp(206, whole[int(a):int(b) + 1], url)
            return r

    n0, n1, n2, n3 = map(len, blobs)
    text = media([f'#EXT-X-MAP:URI="all.mp4",BYTERANGE="{n0}@0"',
                  f"#EXTINF:2.0,\n#EXT-X-BYTERANGE:{n1}@{n0}\nall.mp4",
                  f"#EXTINF:2.0,\n#EXT-X-BYTERANGE:{n2}\nall.mp4",  # no start: right after the one before
                  f"#EXTINF:2.0,\n#EXT-X-BYTERANGE:{n3}\nall.mp4"])
    http = RangeHTTP({f"{CDN}/all.mp4": Resp(200, whole), f"{CDN}/index.m3u8": Resp(200, text)})
    out = got(http, tmp_path)
    assert frames_ok(out) == 60 and streams(out)["audio"]["end"] == pytest.approx(6.0, abs=0.11)
    assert sorted(asked)[:1] == [f"bytes=0-{n0 - 1}"] and len(asked) == 4


def test_protected_parts_say_so(tmp_path, monkeypatch):
    text = media(['#EXT-X-KEY:METHOD=SAMPLE-AES,URI="skd://x"', *[f"#EXTINF:2.0,\n{i}.ts" for i in range(3)]])
    http = served({}, text)
    only(monkeypatch, [("a", f"{CDN}/index.m3u8"), ("b", f"{CDN}/index.m3u8")])
    with pytest.raises(SharkyClipsError) as e:
        vodfetch.fetch(vod(6.0), tmp_path, http=http)
    assert e.value.code == "vod_protected" and "protected" in e.value.message
    assert not any(c.endswith(".ts") for c in http.calls), "nothing was downloaded for nothing"


def test_key_none_is_not_protected():
    segs = vodfetch.parse_media(media(['#EXT-X-KEY:METHOD=AES-128,URI="k"', "#EXTINF:2.0,\n0.ts", "#EXT-X-KEY:METHOD=NONE",
                                       "#EXTINF:2.0,\n1.ts"]), CDN + "/i.m3u8")
    assert [bool(s.locked) for s in segs] == [True, False]


# ------------------------------------------------------------------ b) sound


@pytest.fixture(scope="module")
def late(tmp_path_factory) -> list[bytes]:
    """30 s of 6 Mbit/s video, the sound starts at 20 s (its first parts name a sound without saying what it is)."""
    d = tmp_path_factory.mktemp("late")
    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30,noise=alls=40:allf=t", "-itsoffset", "20", "-f", "lavfi", "-i",
       "sine=f=440:duration=10", "-t", "30", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "ultrafast",
       "-b:v", "6M", "-minrate", "6M", "-maxrate", "6M", "-bufsize", "6M", "-g", "60", "-c:a", "aac", "-f", "hls",
       "-hls_time", "2", "-hls_segment_filename", str(d / "%02d.ts"), str(d / "l.m3u8"))
    return [p.read_bytes() for p in sorted(d.glob("*.ts"))]


def ts_site(parts: list[bytes], seconds: float = 2.0) -> FakeHTTP:
    return served({f"{i}.ts": b for i, b in enumerate(parts)},
                  media([f"#EXTINF:{seconds:.1f},\n{i}.ts" for i in range(len(parts))]))


def test_sound_that_starts_late_is_kept_at_its_time(late, tmp_path):
    s = streams(got(ts_site(late), tmp_path))
    assert s["video"]["end"] == pytest.approx(30.0, abs=0.05)
    assert s["audio"]["start"] == pytest.approx(20.0, abs=0.05) and s["audio"]["end"] == pytest.approx(30.0, abs=0.1)
    assert s["audio"]["codec"] == "aac"


def test_sound_the_first_parts_do_not_even_name(tmp_path):
    """Without the check this ended as a "whole" video without any sound."""
    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30,noise=alls=40:allf=t", "-t", "12", "-c:v", "libx264", "-preset",
       "ultrafast", "-b:v", "6M", "-g", "60", "-f", "mpegts", str(tmp_path / "x0.ts"))
    ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30", "-f", "lavfi", "-i", "sine", "-t", "4", "-output_ts_offset",
       "12", "-c:v", "libx264", "-preset", "ultrafast", "-g", "60", "-c:a", "aac", "-f", "mpegts", str(tmp_path / "x1.ts"))
    parts = [(tmp_path / f"x{i}.ts").read_bytes() for i in range(2)]
    s = streams(got(ts_site(parts), tmp_path))
    assert s["audio"]["start"] == pytest.approx(12.0, abs=0.1) and s["audio"]["end"] == pytest.approx(16.0, abs=0.1)


def test_sound_mp4_cannot_carry_is_encoded_again_and_only_the_sound(tmp_path):
    ff("-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi", "-i", "sine=f=440", "-t", "6", "-c:v", "libx264",
       "-g", "20", "-c:a", "s302m", "-strict", "-2", "-ar", "48000", "-ac", "2", "-f", "hls", "-hls_time", "2",
       "-hls_segment_filename", str(tmp_path / "p%d.ts"), str(tmp_path / "p.m3u8"))
    parts = [p.read_bytes() for p in sorted(tmp_path.glob("p?.ts"))]
    s = streams(got(ts_site(parts), tmp_path))
    assert s["audio"]["codec"] == "aac" and s["video"]["codec"] == "h264"
    assert s["audio"]["end"] == pytest.approx(6.0, abs=0.1) and frames_ok(tmp_path / "source.mp4") == 60


def test_a_file_that_lost_its_sound_is_no_success(late, tmp_path, monkeypatch):
    """Whatever ffmpeg says: the parts have sound, the file has none -> the next way is tried."""
    real = vodjoin._join_run
    monkeypatch.setattr(vodjoin, "_join_run", lambda *a, **kw: real(*a, **{**kw, "sound": "drop"}))
    with pytest.raises(vodfetch.PathFailed, match="sound"):
        got(ts_site(late), tmp_path)
    assert not (tmp_path / "source.mp4").exists() and not list(tmp_path.glob("*.part"))


def test_a_video_without_any_sound_is_still_joined(tmp_path):
    ff("-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-t", "6", "-c:v", "libx264", "-g", "20", "-f", "hls",
       "-hls_time", "2", "-hls_segment_filename", str(tmp_path / "q%d.ts"), str(tmp_path / "q.m3u8"))
    s = streams(got(ts_site([p.read_bytes() for p in sorted(tmp_path.glob("q?.ts"))]), tmp_path))
    assert "audio" not in s and s["video"]["end"] == pytest.approx(6.0, abs=0.1)


# ------------------------------------------------------------------ c) ffmpeg stops early, full disk


def test_ffmpeg_that_stops_early_lets_the_other_ways_try(tmp_path, monkeypatch):
    junk = [b"\x00" * 3_000_000 for _ in range(3)]  # far more than a pipe holds: the write breaks
    good = tmp_path / "g"
    good.mkdir()
    ff("-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", "-f", "lavfi", "-i", "sine", "-t", "6", "-c:v", "libx264", "-g",
       "20", "-c:a", "aac", "-f", "hls", "-hls_time", "2", "-hls_segment_filename", str(good / "%d.ts"), str(good / "g.m3u8"))
    files = {f"j{i}.ts": b for i, b in enumerate(junk)} | {f"{i}.ts": (good / f"{i}.ts").read_bytes() for i in range(3)}
    http = served(files, media([f"#EXTINF:2.0,\nj{i}.ts" for i in range(3)]))
    http.routes[f"{CDN}/good.m3u8"] = Resp(200, media([f"#EXTINF:2.0,\n{i}.ts" for i in range(3)]))
    only(monkeypatch, [("broken", f"{CDN}/index.m3u8"), ("good", f"{CDN}/good.m3u8")])
    res = vodfetch.fetch(vod(6.0), tmp_path, http=http)
    assert res.way == "good" and "joined" in res.attempts[0]["result"]


def test_a_broken_pipe_is_a_failed_way_not_a_crash(late, tmp_path, monkeypatch):
    class Gone:
        def write(self, b):
            raise BrokenPipeError(errno.EPIPE, "Broken pipe")

        def close(self):
            raise OSError(errno.EINVAL, "Invalid argument")

    real = subprocess.Popen

    def popen(cmd, *a, **kw):
        p = real(cmd, *a, **kw)
        if kw.get("stdin") == subprocess.PIPE:
            p.stdin.close()
            p.stdin = Gone()
        return p

    monkeypatch.setattr(vodjoin.subprocess, "Popen", popen)
    with pytest.raises(vodfetch.PathFailed):
        got(ts_site(late), tmp_path)


def test_a_full_disk_stops_at_once_with_its_own_words(late, tmp_path, monkeypatch):
    http = ts_site(late)
    monkeypatch.setattr(vodfetch, "WORKERS", 1)
    real = open

    def full(p, mode="r", *a, **kw):
        if str(p).endswith("000002.part"):
            raise OSError(errno.ENOSPC, "No space left on device")
        return real(p, mode, *a, **kw)

    monkeypatch.setattr(vodfetch, "open", full, raising=False)
    only(monkeypatch, [("a", f"{CDN}/index.m3u8"), ("b", f"{CDN}/index.m3u8")])
    with pytest.raises(SharkyClipsError) as e:
        vodfetch.fetch(vod(30.0), tmp_path, http=http)
    assert e.value.code == "disk_full" and "full" in e.value.message
    assert http.calls.count(f"{CDN}/2.ts") == 1 and http.calls.count(f"{CDN}/index.m3u8") == 1, "no second try, no other way"
    assert list(tmp_path.glob(".vodparts-*/000000.ts")), "what is there stays for the next try"


def test_a_disk_that_fills_up_while_joining(late, tmp_path, monkeypatch):
    monkeypatch.setattr(vodjoin, "_run_ffmpeg", lambda *a, **kw: (1, ["[mp4 @ 0x1] x", "av_interleaved_write_frame(): No space "
                                                                      "left on device"]))
    with pytest.raises(SharkyClipsError) as e:
        got(ts_site(late), tmp_path)
    assert e.value.code == "disk_full"


def test_a_full_disk_is_the_reason_also_when_another_part_stops_first(late, tmp_path, monkeypatch):
    """The other workers only stop because of it: "stopped" would send it on to the next way."""
    real_open, real_done = open, vodfetch.as_completed

    def full(p, mode="r", *a, **kw):
        if str(p).endswith("000001.part"):
            raise OSError(errno.ENOSPC, "No space left on device")
        return real_open(p, mode, *a, **kw)

    def stopped_first(futs):
        done = list(real_done(futs))
        return sorted(done, key=lambda f: getattr(f.exception(), "code", None) == "disk_full")

    real_fetch = vodfetch._fetch_segment

    def fetch(http, seg, dest, headers, stop, refresh):
        if not dest.name.startswith("000001"):
            stop.wait(10)
        return real_fetch(http, seg, dest, headers, stop, refresh)

    monkeypatch.setattr(vodfetch, "open", full, raising=False)
    monkeypatch.setattr(vodfetch, "as_completed", stopped_first)
    monkeypatch.setattr(vodfetch, "_fetch_segment", fetch)
    with pytest.raises(SharkyClipsError) as e:
        got(ts_site(late[:4]), tmp_path)
    assert e.value.code == "disk_full"


# ------------------------------------------------------------------ pieces whose sound differs (an ad was cut out between them)


def _piece(tmp_path: Path, name: str, *sound: str) -> vodjoin.Run:
    p = tmp_path / f"{name}.ts"
    ff("-f", "lavfi", "-i", "testsrc=size=160x90:rate=10", *(("-f", "lavfi", "-i", "sine=f=440:r=48000") if sound else ()), "-t", "4", "-c:v",
       "libx264", "-g", "20", *(("-c:a", "aac", *sound) if sound else ()), "-f", "mpegts", p.as_posix())
    return vodjoin.Run(None, [p], [4.0])


def _loud(path: Path, a: float, b: float) -> tuple[float, float]:
    """(how loud, which tone in Hz) between two times of the finished file."""
    import numpy as np

    from sharkyclips.edit.music import decode

    y = decode(path, a, b - a, sr=48000)
    f = np.abs(np.fft.rfft(y * np.hanning(len(y))))
    return float(np.sqrt(np.mean(y ** 2))), float(f.argmax() * 48000 / len(y))


@pytest.mark.parametrize("first,second", [((), ("-ar", "48000")), (("-ar", "48000"), ()), (("-ar", "48000"), ("-ar", "44100")),
                                          (("-ar", "48000", "-ac", "2"), ("-ar", "48000", "-ac", "1"))],
                         ids=["silent first", "silent last", "another rate", "stereo then mono"])
def test_pieces_with_different_sound(tmp_path, first, second):
    out = vodjoin.join([_piece(tmp_path, "a", *first), _piece(tmp_path, "b", *second)], tmp_path / "source.mp4", tmp_path)
    s = streams(out)
    assert s["video"]["end"] == pytest.approx(8.0, abs=0.15) and s["audio"]["end"] == pytest.approx(8.0, abs=0.2)
    assert frames_ok(out) == 80
    for sound, (a, b) in ((first, (1.0, 3.0)), (second, (5.0, 7.0))):
        level, tone = _loud(out, a, b)
        assert (level > 0.05 and tone == pytest.approx(440, abs=3)) if sound else level < 0.001, (sound, level, tone)
    assert not list(tmp_path.glob("run-*"))


def test_pieces_with_the_same_sound_are_only_copied(tmp_path, monkeypatch):
    seen = []
    real = vodjoin._run_ffmpeg
    monkeypatch.setattr(vodjoin, "_run_ffmpeg", lambda cmd, *a: seen.append(cmd) or real(cmd, *a))
    vodjoin.join([_piece(tmp_path, "a", "-ar", "48000"), _piece(tmp_path, "b", "-ar", "48000")], tmp_path / "source.mp4", tmp_path)
    assert len(seen) == 3 and not any("aac" in c for c in seen)


# ------------------------------------------------------------------ d) what went wrong


def test_the_message_names_the_cause():
    text = """[h264 @ 000001] non-existing PPS 0 referenced
[mp4 @ 0000023cdf143140] sample rate not set
[out#0/mp4 @ 0000023cdf081440] Could not write header (incorrect codec parameters ?): Invalid argument
Error opening output file C:\\some\\where\\a very long folder name\\source.mp4.part.
Error opening output files: Invalid argument"""
    assert vodjoin.first_cause(text.splitlines()) == "sample rate not set"
    assert vodjoin.first_cause(["", "Error opening output files: Invalid argument"]) == \
        "Error opening output files: Invalid argument"
    assert vodjoin.first_cause([]) == "ffmpeg gave no reason"


def test_cancel_while_joining_leaves_nothing_behind(late, tmp_path):
    http = ts_site(late)
    pl = vodfetch.load(http, f"{CDN}/index.m3u8")
    calls = {"after": 0}

    class Cancelled(Exception):
        pass

    def progress(done, total):
        if done >= total:
            calls["after"] += 1
            if calls["after"] > 2:
                raise Cancelled

    with pytest.raises(Cancelled):
        vodfetch.download(pl, tmp_path, tmp_path / "source.mp4", http, progress)
    assert not (tmp_path / "source.mp4").exists() and not list(tmp_path.glob("*.part"))
    assert len(list(tmp_path.glob(".vodparts-*/*.ts"))) == len(late), "the parts stay: the next try only joins them"


# ------------------------------------------------------------------ a playlist never leads into the home network


class _Lan:
    """A small web server on this computer (what a planted playlist would like to reach); .hits = what it was asked."""

    def __enter__(self):
        import http.server
        import threading

        self.hits = hits = []

        class H(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                hits.append(self.path)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"#EXTM3U\n")

            def log_message(self, *a):
                pass

        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        return self

    def __exit__(self, *a):
        self.srv.shutdown()
        self.srv.server_close()


def test_addresses_from_a_playlist_never_reach_this_computer():
    with _Lan() as lan:
        for ask in (lambda h: vodfetch.get_text(h, f"{lan.url}/list.m3u8"), lambda h: h.get(f"{lan.url}/part.ts", stream=True)):
            with pytest.raises(vodjoin.PathFailed, match="local network"):
                ask(vodfetch._http())
        assert lan.hits == []


def test_a_redirect_into_the_home_network_is_not_followed(monkeypatch):
    import requests

    def away(self, request, **kw):  # a public site that sends you to the router
        r = requests.Response()
        r.status_code, r.url, r.request = 302, request.url, request
        r.headers["Location"] = "http://192.168.1.1/admin"
        r.raw = type("Raw", (), {"release_conn": lambda s: None, "read": lambda s, *a, **k: b"", "close": lambda s: None})()
        asked.append(request.url)
        return r

    asked: list[str] = []
    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", away)
    with pytest.raises(vodjoin.PathFailed, match="local network"):
        vodfetch._http().get("https://93.184.216.34/list.m3u8")
    assert asked == ["https://93.184.216.34/list.m3u8"]


def test_a_part_is_only_read_as_a_part(tmp_path):
    """A "part" that is really a list of other files: ffprobe must not open them."""
    ff("-f", "lavfi", "-i", "sine=f=440", "-t", "1", "-c:a", "aac", str(tmp_path / "private.ts"))
    fake = tmp_path / "seg-0001.ts"
    fake.write_text(f"#EXTM3U\n#EXT-X-TARGETDURATION:1\n#EXTINF:1,\n{(tmp_path / 'private.ts').as_posix()}\n#EXT-X-ENDLIST\n",
                    encoding="utf-8", newline="\n")
    assert vodjoin._streams(tmp_path / "private.ts"), "a real part is read"
    assert vodjoin._streams(fake) == []
