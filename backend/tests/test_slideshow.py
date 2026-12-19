"""Photo slideshow (1.2.72, rebuilt in 1.2.117): order, undo / redo, EXIF rotation, HEIC / AVIF / huge photos, nobody
is cut off, the length and its limit, the words without any AI, the song, the render (1080x1920 H.264 + AAC), the
editor API down to the Share flow, and that the same photos never go out twice. The browser part (and the live
preview against the video) is e2e/slideshow_check.py."""

from __future__ import annotations

import importlib.util
import io
import itertools
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from sharkyclips import config, photovision as V, slideframes as F, slideshow as S, slidewords as W
from test_multipost import _client
from test_publishing import _idle, _wait, cfg  # noqa: F401 - fixture

ROOT = Path(__file__).resolve().parents[2]
FF = shutil.which("ffmpeg")
needs_ffmpeg = pytest.mark.skipif(FF is None, reason="ffmpeg not installed")


_shade = itertools.count()


def _jpeg(w: int, h: int, color=None, *, orient: int | None = None, date: str | None = None,
          split: bool = False, fmt: str = "JPEG") -> bytes:
    if color is None:  # every photo another one: the same one twice is refused
        i = next(_shade)
        color = (60 + i * 7 % 180, 40 + i * 13 % 200, 30 + i * 29 % 210)
    img = Image.new("RGB", (w, h), color)
    if split:  # left half red, right half blue: shows which way up a photo was turned
        ImageDraw.Draw(img).rectangle([w // 2, 0, w, h], fill=(0, 0, 255))
        ImageDraw.Draw(img).rectangle([0, 0, w // 2 - 1, h], fill=(255, 0, 0))
    buf = io.BytesIO()
    if fmt == "JPEG":
        exif = Image.Exif()
        if orient:
            exif[274] = orient
        if date:
            exif.get_ifd(0x8769)[36867] = date
        img.save(buf, "JPEG", quality=92, exif=exif.tobytes())
    else:
        img.save(buf, fmt)
    return buf.getvalue()


@pytest.fixture
def show():
    p = S.create("Test slideshow")
    yield p
    shutil.rmtree(p.dir, ignore_errors=True)  # under the throwaway test workspace (conftest checks)


def _probe(path: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                          "stream=codec_type,codec_name,profile,width,height,pix_fmt,r_frame_rate,sample_rate,channels"
                          ":format=duration", "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


# ===================================================================== order, undo


def test_order_by_photo_date_then_upload_order(show):
    S.add_photo(show, "c.jpg", _jpeg(40, 30, date="2026:03:03 10:00:00"))
    S.add_photo(show, "nodate1.png", _jpeg(40, 30, fmt="PNG"))
    S.add_photo(show, "a.jpg", _jpeg(40, 30, date="2026:03:01 08:00:00"))
    S.add_photo(show, "nodate2.webp", _jpeg(40, 30, fmt="WEBP"))
    S.add_photo(show, "b.jpg", _jpeg(40, 30), modified_ms=datetime(2026, 3, 2, 12).timestamp() * 1000)
    names = [p["name"] for p in S.active(S.load(show))]
    # EXIF date, else the file's date; no date at all keeps the upload order, at the end
    assert names == ["a.jpg", "b.jpg", "c.jpg", "nodate1.png", "nodate2.webp"]
    data = S.load(show)
    sources = {p["name"]: p["date_source"] for p in S.active(data)}
    assert sources["a.jpg"] == "exif" and sources["b.jpg"] == "file" and sources["nodate1.png"] is None


def test_drag_order_keeps_every_photo_and_date_sort_comes_back(show):
    for i in range(4):
        S.add_photo(show, f"p{i}.jpg", _jpeg(40, 30, date=f"2026:01:0{i + 1} 10:00:00"))
    data = S.load(show)
    ids = [p["id"] for p in S.active(data)]
    # a stale browser: one id missing, one unknown -> nothing is lost, the missing one goes last
    S.apply_order(data, [ids[3], "nope", ids[1], ids[0]])
    assert [p["id"] for p in S.active(data)] == [ids[3], ids[1], ids[0], ids[2]] and data["order_mode"] == "manual"
    S.save(show, data)
    S.add_photo(show, "late.jpg", _jpeg(40, 30, date="2020:01:01 10:00:00"))  # manual order: added at the end
    assert S.active(S.load(show))[-1]["name"] == "late.jpg"
    data = S.sort_by_date(S.load(show))
    assert [p["name"] for p in S.active(data)][0] == "late.jpg" and data["order_mode"] == "date"


def test_undo_and_redo_bring_everything_back(show):
    for i in range(3):
        S.add_photo(show, f"p{i}.jpg", _jpeg(40, 30, date=f"2026:01:0{i + 1} 10:00:00"), batch="one")
    ids = [p["id"] for p in S.active(S.load(show))]
    S.remove_photo(show, ids[1])
    with S.edit(show) as data:
        data["length"] = 12.0
    with S.edit(show) as data:
        S.apply_order(data, [ids[2], ids[0]])
    assert S.step_back(show) and [p["id"] for p in S.active(S.load(show))] == [ids[0], ids[2]]
    assert S.step_back(show) and S.load(show)["length"] is None
    assert S.step_back(show) and [p["id"] for p in S.active(S.load(show))] == ids  # the photo is back in its place
    assert S.step_back(show, redo=True) and len(S.active(S.load(show))) == 2
    with S.edit(show) as data:
        data["outro"] = False
    assert not S.step_back(show, redo=True)  # something new: nothing to redo any more
    assert S.step_back(show) and S.load(show)["outro"] is True
    assert S.step_back(show) and S.step_back(show)  # photos chosen together are one step
    assert S.active(S.load(show)) == [] and not S.step_back(show)


def test_thirty_photos_and_not_one_more(show):
    ids = [S.add_photo(show, f"p{i}.jpg", _jpeg(20, 20))["id"] for i in range(S.MAX_PHOTOS)]
    assert S.MAX_PHOTOS == 30
    with pytest.raises(S.SharkyClipsError) as e:
        S.add_photo(show, "x.jpg", _jpeg(20, 20))
    assert e.value.code == "photo_full"
    S.remove_photo(show, ids[0])
    S.add_photo(show, "x.jpg", _jpeg(20, 20))
    with pytest.raises(S.SharkyClipsError):  # Undo can't go over the limit either
        S.remove_photo(show, ids[0], removed=False)


def test_bad_files_and_twins_are_refused_clearly(show):
    for name, data, code in (("clip.mp4", b"12345", None), ("broken.jpg", b"not really a jpeg", "photo_bad"), ("empty.jpg", b"", "photo_bad")):
        with pytest.raises(S.SharkyClipsError) as e:
            S.add_photo(show, name, data)
        assert code is None or e.value.code == code
    same = _jpeg(50, 50)
    S.add_photo(show, "a.jpg", same)
    with pytest.raises(S.SharkyClipsError) as e:
        S.add_photo(show, "b.jpg", same)
    assert e.value.code == "photo_twice"
    assert S.add_photo(show, "b.jpg", same, twice=True)  # "Add anyway"
    assert not list(S.photos_dir(show).glob("*.part*")) and len(S.active(S.load(show))) == 2


# ===================================================================== picture


def _frame(show, photo, w=270, h=480):
    return F.compose(S.open_image(S.photos_dir(show) / photo["file"]), photo["look"], w, h)


def test_exif_rotation_is_fixed(show):
    # stored landscape, orientation 6 = shown turned 90 degrees clockwise (a phone held upright)
    photo = S.add_photo(show, "phone.jpg", _jpeg(400, 200, orient=6, split=True))
    assert (photo["width"], photo["height"]) == (200, 400)
    frame = _frame(show, photo)
    top, bottom = frame[150, 135], frame[330, 135]
    assert top[0] > 150 and top[2] < 90, top  # the red left half is on top now
    assert bottom[2] > 150 and bottom[0] < 90, bottom


@pytest.mark.parametrize("size", [(1080, 1920), (1920, 1080), (1000, 1000), (3000, 4000), (1, 1), (7, 5000), (5000, 7),
                                  (37, 23), (1081, 1919), (4032, 3024)])
def test_every_shape_fits_without_stretching_or_black_bars(show, size):
    w, h = size
    photo = S.add_photo(show, f"p{w}x{h}.png", _jpeg(w, h, color=(250, 60, 60), fmt="PNG"))
    look = photo["look"]
    (x0, y0, x1, y1), (_, _, pw, ph) = look["crop"], look["place"]
    if min(w, h) > 30:  # same shape: the cut part of the photo has the shape of its place in the frame
        assert ((x1 - x0) * w) / ((y1 - y0) * h) == pytest.approx(pw * S.W / (ph * S.H), rel=0.02)
    frame = _frame(show, photo, 360, 640)
    assert frame.shape == (640, 360, 3)
    for y, x in ((8, 180), (631, 180), (320, 4), (320, 355)):
        assert frame[y, x].max() > 15, (y, x, frame[y, x])  # never a black bar
    assert look["low"] is (max(w, 1) < 600) or min(w, h) < 30


def test_nobody_is_cut_off():
    """Faces anywhere in the photo, in every shape: they are whole in the frame, also at the end of the zoom."""
    rng = np.random.default_rng(7)
    for _ in range(400):
        w, h = (int(rng.integers(600, 4000)) for _ in range(2))
        boxes = []
        for _ in range(int(rng.integers(1, 6))):
            fw, fh = rng.uniform(0.04, 0.3, 2)
            x, y = rng.uniform(0, 1 - fw), rng.uniform(0, 1 - fh)
            boxes.append([x, y, x + fw, y + fh, "face"])
        lay = V.layout(w, h, boxes, None)
        x0, y0, x1, y1 = lay["crop"]
        for b in boxes:
            assert b[0] >= x0 - 1e-4 and b[2] <= x1 + 1e-4 and b[1] >= y0 - 1e-4 and b[3] <= y1 + 1e-4, (w, h, b, lay)
        framed = V.in_frame(boxes, lay)
        m = V.motion(framed)
        assert 1.0 <= m["z"] <= 1.061
        for b in framed:
            for lo, hi, f in ((b[0], b[2], m["fx"]), (b[1], b[3], m["fy"])):
                assert f + (lo - f) * m["z"] >= -0.002 and f + (hi - f) * m["z"] <= 1.002, (b, m)


def test_heic_photos_open(show):
    """An iPhone-style HEIC (tests/data, made once with pillow-heif): read, dated, turned once."""
    if not S._heif():
        pytest.skip("no HEIC decoder installed (pi-heif)")
    data = (Path(__file__).parent / "data" / "slideshow-tiny.heic").read_bytes()
    photo = S.add_photo(show, "IMG_0001.HEIC", data)
    # stored 300 x 200 with "rotate 90": shown upright as 200 x 300, the red left half on top
    assert (photo["width"], photo["height"]) == (200, 300) and photo["file"].endswith(".jpg")
    assert photo["taken_at"] == "2026-04-05T06:07:08" and photo["date_source"] == "exif"
    assert photo["look"]["low"] is True
    frame = _frame(show, photo, 180, 320)
    assert frame[110, 90][0] > 150 and frame[110, 90][1] < 110, frame[110, 90]
    assert frame[210, 90][1] > 130 and frame[210, 90][0] < 110, frame[210, 90]


def test_a_huge_photo_is_made_smaller_once(show):
    photo = S.add_photo(show, "big.jpg", _jpeg(8200, 6150))  # 50 million pixels
    stored = Image.open(S.photos_dir(show) / photo["file"])
    assert max(stored.size) <= S.WORK_SIDE and stored.size == (photo["width"], photo["height"])
    assert photo["width"] / photo["height"] == pytest.approx(8200 / 6150, abs=0.01)


# ===================================================================== length, texts


def test_two_seconds_a_photo_and_never_over_the_limit():
    assert S.auto_length(10) == 20.0 and S.max_length() <= 180
    for n in (1, 2, 3, 10, 29, 30):
        for outro in (True, False):
            for total in (S.min_length(n, outro), S.auto_length(n), 33.5, S.max_length()):
                tl = S.timeline(n, total, outro)
                segs = tl["segments"]
                assert tl["frames"] == round(total * S.FPS) and len(segs) == n
                assert segs[0]["start"] == 0 and segs[-1]["start"] + segs[-1]["len"] + tl["outro_frames"] == tl["frames"]
                assert all(a["start"] + a["len"] == b["start"] for a, b in zip(segs, segs[1:], strict=False))
                assert max(s["len"] for s in segs) - min(s["len"] for s in segs) <= 1  # shared evenly
    assert S.clean_length(9999, 10, True) == S.max_length() and S.clean_length(0, 10, True) == S.min_length(10, True) == 12
    assert S.clean_length("x", 3, True) is None and S.clean_length(float("nan"), 3, True) is None


def test_the_preview_and_the_video_agree_on_every_moment():
    tl = S.timeline(5, 14.0, True)
    for i in range(tl["frames"]):
        assert F.moment(tl, i) is not None
    starts = [s["start"] for s in tl["segments"]]
    assert F.moment(tl, 0)["a"] == 0 and F.moment(tl, starts[3] + tl["xfade"] + 1)["a"] == 3


def test_labels_and_fonts_in_every_language(show):
    assert set(S.LABELS) == {"en", "tr", "es", "pt", "de", "fr", "hu", "pl", "ru", "ar", "zh", "ja"}
    for lang in S.LABELS:
        b, d, a = S.label_texts(3, lang)
        assert b and d and a and len({b, d, a}) == 3 and S.label_texts(2, lang) == [b, a]
        assert F.font_for(lang)
    assert [S.upper(x, "tr") for x in ("Önce", "Sonuç", "ilk")] == ["ÖNCE", "SONUÇ", "İLK"] and S.FONT_FILE.is_file()


def test_own_text_wins_and_is_cleaned(show):
    ids = [S.add_photo(show, f"{i}.jpg", _jpeg(20, 20))["id"] for i in range(2)]
    with S.edit(show) as data:
        data["labels"] = True
        data["photos"][0]["text"] = S.clean_text("  day {\\an8} 1\n ")
    data = S.load(show)
    assert S.texts(data, "en")[1] == "RESULT" and "{" not in S.texts(data, "en")[0] and "\\" not in S.texts(data, "en")[0]
    assert len(ids) == 2


def test_the_text_at_the_start_keeps_off_the_faces():
    tl = S.timeline(1, 5.0, False)

    def place(box):
        data = {**S.defaults(), "hook_text": "A lovely day out", "photos": [{"id": "a", "look": {"boxes": [[*box, "face"]]}}]}
        return next(o["place"] for o in F.overlays(data, tl, "en") if o["kind"] == "hook")

    assert place([0.3, 0.1, 0.6, 0.3]) == "low"
    assert place([0.3, 0.55, 0.7, 0.75]) == "top"


@needs_ffmpeg
def test_text_stays_between_the_buttons_of_the_platforms(show):
    for lang, text in (("en", "The longest words that somebody could write at the very start"), ("ja", "家族みんなで過ごした楽しい夏の一日の思い出です"), ("ar", "يوم جميل مع العائلة")):
        for place in ("top", "low"):
            o = {"kind": "hook", "text": text[:S.HOOK_MAX], "place": place, "start": 0, "end": 60, "key": f"t{lang}{place}"}
            box = Image.open(F.overlay_png(show, o, lang)).convert("RGBA").getchannel("A").point(lambda a: 255 if a > 90 else 0).getbbox()
            assert box and box[0] >= S.SAFE["left"] and box[2] <= S.W - S.SAFE["right"] + 30, (lang, place, box)
            assert box[1] >= S.SAFE["top"] and box[3] <= S.H - S.SAFE["bottom"] + 30, (lang, place, box)


def test_words_without_any_ai_in_every_language(show):
    from sharkyclips.titles import locales

    for i in range(3):
        S.add_photo(show, f"IMG_{i}.jpg", _jpeg(40, 30, date=f"2026:07:0{i + 1} 10:00:00"))
    for lang in S.LABELS:
        t = W.plain(S.load(show), lang)
        assert len(set(t["titles"])) >= 3 and t["description"] and t["hashtags"] and t["tags"], (lang, t)
        assert not any(locales.wrong_language(x, lang) for x in t["titles"]), (lang, t["titles"])
        assert not any("IMG" in x for x in t["titles"])


def test_words_fall_back_when_the_model_fails(show, monkeypatch):
    S.add_photo(show, "a.jpg", _jpeg(40, 30))

    def broken(*_a, **_k):
        raise S.SharkyClipsError("no model")

    monkeypatch.setattr(W, "eyes", broken)
    with pytest.raises(S.SharkyClipsError):
        W.write(show)
    t = W.final(show, S.load(show))
    assert len(t["titles"]) >= 3 and t["title"]


def test_outro_uses_the_logo_geometry_of_the_app():
    spec = importlib.util.spec_from_file_location("make_icons", ROOT / "installer" / "make_icons.py")
    mi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mi)
    assert (S.FIN, S.PLAY, S.WAVE, S.WAVE_Y, S.WAVE_W) == (mi.FIN, mi.PLAY, mi.WAVE, mi.WAVE_Y, mi.WAVE_W)
    assert (S.TILE_R, S.EDGE_W, S.GLYPH) == (mi.TILE_R, mi.EDGE_W, mi.GLYPH)
    assert (S.NAVY, S.TILE_DARK, S.EDGE_DARK, S.WHITE, S.BLUE, S.GOLD) == (
        mi.NAVY, mi.TILE_DARK, mi.EDGE_DARK, mi.WHITE, mi.BLUE, mi.GOLD)


def test_outro_animates_and_ends_on_a_clean_logo():
    first, mid, last = (S.outro_frame(t, 216, 384) for t in (0.0, 0.5, S.OUTRO_S - 1 / S.FPS))

    def white(img) -> int:  # the fin and the wordmark (the background is navy)
        return int((np.asarray(img).min(axis=2) > 235).sum())

    assert white(first) == 0 and white(last) > 1000 and 0 < white(mid)  # it moves, the logo lands
    assert first.getpixel((5, 5)) == last.getpixel((5, 5))  # same deep-water background


# ===================================================================== render, song


def _song(path: Path, seconds: float, codec: str) -> Path:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=330:d={seconds}:r=44100", "-af", "volume=0.1",
                    "-c:a", codec, str(path)], check=True)
    return path


@needs_ffmpeg
@pytest.mark.parametrize(("ext", "codec", "seconds"), [(".mp3", "libmp3lame", 40), (".wav", "pcm_s16le", 4), (".m4a", "aac", 12)])
def test_the_song_fits_the_video(show, tmp_path, ext, codec, seconds):
    from sharkyclips.edit import music

    S.add_photo(show, "a.jpg", _jpeg(40, 30))
    with S.edit(show) as data:
        data["length"] = 10.0
    F.song_dir(show).mkdir(parents=True, exist_ok=True)
    F.set_song(show, f"tune{ext}", _song(tmp_path / f"t{ext}", seconds, codec))
    track = F.song_track(show, S.load(show))
    x = music.decode(track, 0.0, None, 48000, 1)
    assert len(x) / 48000 == pytest.approx(10.0, abs=0.08)  # cut, or played again when it is short
    rms = [float(np.sqrt((x[int(a * 48000):int((a + 0.2) * 48000)] ** 2).mean())) for a in (0.0, 5.0, 9.7)]
    assert rms[1] > 0.08 and rms[0] < rms[1] * 0.7 and rms[2] < rms[1] * 0.5  # loud enough, soft start and end


def test_a_file_that_is_no_song_is_refused(show, tmp_path):
    F.song_dir(show).mkdir(parents=True, exist_ok=True)
    bad = tmp_path / "x.mp3"
    bad.write_bytes(b"nothing to hear")
    with pytest.raises(S.SharkyClipsError) as e:
        F.set_song(show, "x.mp3", bad)
    assert e.value.code == "song_bad" and S.load(show)["music"] == "none"


@needs_ffmpeg
@pytest.mark.parametrize("transition", S.TRANSITIONS)
def test_render_every_transition(show, tmp_path, transition):
    for i, size in enumerate(((600, 900), (900, 600), (700, 700))):
        S.add_photo(show, f"{i}.jpg", _jpeg(*size, color=[(230, 60, 60), (60, 200, 60), (60, 60, 230)][i], date=f"2026:01:0{i + 1} 10:00:00"))
    with S.edit(show) as data:
        data.update(transition=transition, hook_text="Hello")
    r = F.render(show, tmp_path / "out.mp4", preview=True)
    info = _probe(tmp_path / "out.mp4")
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    assert v["codec_name"] == "h264" and v["r_frame_rate"] == "30/1" and v["pix_fmt"] == "yuv420p"
    assert r["duration"] == 6.0 and float(info["format"]["duration"]) == pytest.approx(6.0, abs=0.06)


@needs_ffmpeg
def test_full_size_video_is_what_the_platforms_want(show, monkeypatch, tmp_path):
    from sharkyclips import render as R, shortsfmt

    monkeypatch.setattr(R, "pick_encoder", lambda: (R.ENCODERS["libx264"], []))
    S.add_photo(show, "a.jpg", _jpeg(1200, 1600))
    out = tmp_path / "out.mp4"
    F.render(show, out)
    info = {s["codec_type"]: s for s in _probe(out)["streams"]}
    assert (info["video"]["codec_name"], info["video"]["width"], info["video"]["height"]) == ("h264", 1080, 1920)
    assert info["audio"]["codec_name"] == "aac" and shortsfmt.probe(out)


def test_no_photo_is_a_clear_error(show, tmp_path):
    with pytest.raises(S.SharkyClipsError) as e:
        F.render(show, tmp_path / "x.mp4")
    assert e.value.code == "no_photos"


# ===================================================================== API


def _up(c, pid: str, name: str, body: bytes, more: str = ""):
    return c.put(f"/api/slideshow/{pid}/photos?filename={name}{more}", content=body, headers={"Content-Type": "application/octet-stream"})


@needs_ffmpeg
def test_api_from_photos_to_the_share_board(cfg, monkeypatch):  # noqa: F811
    from sharkyclips import render as R
    from sharkyclips.project import get_project
    from sharkyclips.web import multipost as M, slideshow_api as SA

    monkeypatch.setattr(R, "pick_encoder", lambda: (R.ENCODERS["libx264"], []))
    monkeypatch.setattr(S, "W", 216)  # small pictures: this test is about the steps
    monkeypatch.setattr(S, "H", 384)
    monkeypatch.setattr(SA, "WAIT_FOR_WORDS_S", 1.0)
    config.update(llm_enabled=False)
    c = _client()
    pid = c.post("/api/slideshow", json={"title": "Kitchen"}).json()["id"]
    twin = c.post("/api/slideshow", json={}).json()["id"]
    assert pid.startswith(S.ID_PREFIX)
    for p in (pid, twin):  # other tests leave another content language set
        S.save(get_project(p), {**S.load(get_project(p)), "language": "en"})
    photos = [_jpeg(w, h, date=f"2026:02:0{3 - i} 10:00:00") for i, (w, h) in enumerate([(600, 800), (800, 600), (500, 500)])]
    try:
        for i, b in enumerate(photos):
            assert _up(c, pid, f"p{i}.jpg", b).status_code == 200
        assert _up(c, pid, "x.gif", b"GIF89a").status_code == 400
        assert _up(c, pid, "again.jpg", photos[0]).json()["code"] == "photo_twice"
        v = c.get(f"/api/slideshow/{pid}").json()
        assert [p["name"] for p in v["photos"]] == ["p2.jpg", "p1.jpg", "p0.jpg"]  # by date
        assert v["length"]["total"] == 6.0 and v["timeline"]["frames"] == 180 and len(v["words"]["titles"]) >= 3
        ids = [p["id"] for p in v["photos"]]
        for what in ("thumb", "view"):
            assert c.get(f"/api/slideshow/{pid}/photos/{ids[0]}/{what}").status_code == 200
        v = c.put(f"/api/slideshow/{pid}", json={"order": ids[::-1], "length": 500, "transition": "slide", "labels": True,
                                                  "texts": {ids[1]: "Day 3"}, "hook_text": "Our kitchen"}).json()
        assert [p["id"] for p in v["photos"]] == ids[::-1] and v["length"]["total"] == v["length"]["max"] <= 180
        assert "DAY 3" in [o["text"] for o in v["overlays"]] and v["hook_text"] == "Our kitchen"
        assert all(c.get(f"/api/slideshow/{pid}/text/{o['key']}.png").status_code == 200 for o in v["overlays"])
        v = c.post(f"/api/slideshow/{pid}/undo").json()
        assert v["length"]["total"] == 6.0 and v["redo"] == 1 and [p["id"] for p in v["photos"]] == ids
        v = c.post(f"/api/slideshow/{pid}/photos/{ids[0]}/remove").json()
        assert len(v["photos"]) == 2
        v = c.post(f"/api/slideshow/{pid}/photos/{ids[0]}/restore").json()
        assert len(v["photos"]) == 3
        # a stream project's lists don't show slideshows (they have their own)
        assert pid not in [p["id"] for p in c.get("/api/projects").json()]
        assert pid not in [p["id"] for p in c.get("/api/easy/projects").json()]
        listed = c.get("/api/slideshow").json()
        assert pid in [r["id"] for r in listed["rows"]] and listed["guide"] is True
        assert c.post("/api/slideshow/guide", json={"hidden": True}).json() == {"guide": False}
        j = c.post(f"/api/slideshow/{pid}/export").json()
        assert j["kind"] == "slideshow_export" and j["lane"] == "share"
        _wait(_idle, 200)
        v = c.get(f"/api/slideshow/{pid}").json()
        assert v["export"]["fresh"] and v["export"]["duration"] == 6.0, v["jobs"]
        assert v["hook_text"]  # nothing written: the plain text starts the video
        started = v["hook_text"]
        whole = "We walked by the sea until the sun went down, and then we all sat together on the sand and talked until late. A lovely day."
        c.put(f"/api/slideshow/{pid}", json={"own": {"description": whole}})
        cand = S.read_json(get_project(pid).dir / "highlights.json")["candidates"][0]
        for platform in ("reels", "tiktok"):  # the sentences go out whole, never "until…"
            assert whole in M.social_caption(get_project(pid), cand, platform)
        c.put(f"/api/slideshow/{pid}", json={"own": {"description": None}})
        late = S.load(get_project(pid))  # texts that come after the video was made: new titles, the same video
        S.save(get_project(pid), {**late, "words": {"titles": ["A", "B", "C"], "hook": "Something else", "lang": "en"}})
        v = c.get(f"/api/slideshow/{pid}").json()
        assert v["hook_text"] == started and v["export"]["fresh"]
        S.save(get_project(pid), late)
        title = v["words"]["titles"][1]
        v = c.put(f"/api/slideshow/{pid}", json={"pick": title}).json()
        assert v["words"]["title"] == title and v["export"]["fresh"]  # a title never makes the video again
        assert c.get(f"/api/slideshow/{pid}/video.mp4").status_code == 200
        # the normal Share board: one clip, the finished video, nothing shared yet
        b = c.get(f"/api/share/{pid}").json()
        assert [x["id"] for x in b["clips"]] == [S.CID] and b["clips"][0]["video"]["kind"] == "clip"
        assert b["clips"][0]["status"]["kind"] == "not_shared" and b["kind"] == "slideshow"
        assert c.get(f"/api/projects/{pid}/frame.jpg?t=1.0&w=640").status_code == 200  # the card's picture
        pv = c.get(f"/api/publish/{pid}/{S.CID}?platforms=youtube,tiktok,reels").json()
        assert pv["drafts"]["youtube"]["title"] == title and "#" in pv["drafts"]["tiktok"]["caption"]
        assert pv["source"] == "clip" and pv["ready"]
        # "I'll add music myself": these two wait for the user, whatever is connected
        body = {"clips": [S.CID], "platforms": [], "everywhere": True, "by_hand": ["reels", "tiktok"]}
        rows = {x["platform"]: x for x in c.post(f"/api/share/{pid}/plan", json=body).json()["rows"][0]["platforms"]}
        assert {"reels", "tiktok"} <= set(rows) and all(rows[p].get("by_hand") for p in ("reels", "tiktok")), rows
        # the same photos in another slideshow: not sent a second time where the first one is out
        for i, b in enumerate(photos[::-1]):
            assert _up(c, twin, f"q{i}.jpg", b).status_code == 200
        assert [p.id for p in S.twins(get_project(twin))] == [pid]
        c.post(f"/api/slideshow/{twin}/export")
        _wait(_idle, 200)
        real = M.clip_states
        monkeypatch.setattr(M, "clip_states", lambda p, cid: {**real(p, cid), "tiktok": {"status": "published", "url": "https://tt/1"}}
                            if p.id == pid else real(p, cid))
        row = c.post(f"/api/share/{twin}/plan", json=body).json()["rows"][0]
        assert [x["platform"] for x in row["already"] if x.get("twin")] == ["tiktok"]
        assert "tiktok" not in [x["platform"] for x in row["platforms"]]
        assert pid not in [o["project_id"] for o in c.get("/api/queue/accepted").json()]  # never in "Render all accepted"
        # changing the video makes it "not up to date" until it's made again
        v = c.put(f"/api/slideshow/{pid}", json={"outro": False}).json()
        assert v["export"]["fresh"] is False and v["timeline"]["outro_at"] is None
        # Save + Open folder: into Downloads/SharkyClips/<title>/ (the test home's)
        folder = Path(c.post(f"/api/slideshow/{pid}/save").json()["folder"])
        assert folder.is_dir() and str(folder).startswith(str(config.config_dir()))
        assert sorted(p.suffix for p in folder.iterdir()) == [".mp4", ".txt"]
        assert c.post(f"/api/slideshow/{pid}/open-folder").json()["opened"] is False  # never in tests
    finally:
        _wait(_idle, 120)
        config.update(slideshow_guide_hidden=False)
        for p in (pid, twin):
            shutil.rmtree(config.workspace_dir() / p, ignore_errors=True)


def test_api_refuses_unknown_and_non_slideshow_projects(cfg):  # noqa: F811
    from test_publishing import _project

    c = _client()
    assert c.get("/api/slideshow/nope-123").status_code == 404
    assert c.get("/api/slideshow/..%2F..%2Fetc").status_code == 404
    p = _project("pub-ss-stream", 1)
    try:
        assert c.get(f"/api/slideshow/{p.id}").status_code == 404  # a stream project isn't a slideshow
    finally:
        shutil.rmtree(p.dir, ignore_errors=True)


def test_a_slideshow_made_before_this_version_still_opens(show):
    """1.2.72-1.2.116 stored seconds per photo and no "look": it opens, with its photos, its order and its length."""
    ids = [S.add_photo(show, f"p{i}.jpg", _jpeg(60, 80))["id"] for i in range(4)]
    old = S.load(show)
    photos = [{k: v for k, v in p.items() if k not in ("look", "digest")} for p in old["photos"]]
    S.path_of(show).write_text(json.dumps({"version": 1, "photos": photos, "order_mode": "manual", "seconds": 3.0, "transition": "crossfade",
                                           "labels": True, "outro": True}), encoding="utf-8")
    data = S.complete(show)
    assert [p["id"] for p in S.active(data)] == ids and all(p["look"]["place"] for p in data["photos"])
    assert S.length_of(data) == pytest.approx(13.5) and data["labels"] is True
