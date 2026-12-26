"""1.2.130 (owner decision): a short clip is as loud as the long video: -14 LUFS, true peaks at most -1.5 dBTP, a quiet clip
at most +12 dB, silence and noise never louder, the balance inside the clip and the timing untouched."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from sharkyclips import config
from sharkyclips.edit import audiomix, loudness
from sharkyclips.edit.music import decode
from sharkyclips.edit.plan import EditPlan
from sharkyclips.project import Project, write_json_atomic

SR = 48000


def speechy(seconds: float, rms: float, seed: int = 1) -> np.ndarray:
    """Noise in the rhythm of speech (syllables and pauses), stereo."""
    n = int(seconds * SR)
    t = np.arange(n) / SR
    env = np.clip(np.sin(2 * np.pi * 3 * t), 0, 1) * (np.sin(2 * np.pi * 0.4 * t) > -0.6)
    x = np.random.default_rng(seed).standard_normal(n) * env
    x = np.convolve(x, np.ones(8) / 8, "same")
    x *= rms / np.sqrt(np.mean(x ** 2))
    return np.repeat(x[:, None], 2, axis=1).astype(np.float32)


@pytest.mark.parametrize("rms", [0.3, 0.1, 0.05])
def test_a_clip_ends_at_minus_14(rms):
    y, before, gain = loudness.level(speechy(12, rms))
    assert loudness.integrated_lufs(y) == pytest.approx(-14.0, abs=0.6) and loudness.true_peak_db(y) <= -1.49
    assert gain <= 12.0


def test_a_quiet_clip_gets_12_db_at_most_also_when_the_peaks_are_held():
    x = speechy(12, 0.004)
    y, before, gain = loudness.level(x)
    assert before < -40 and gain == 12.0
    assert loudness.integrated_lufs(y) == pytest.approx(before + 12, abs=0.1)
    x[SR * 2: SR * 2 + 40] = 0.9  # a bang: the limiter holds it, the rest may still not grow over +12 dB
    y, before, gain = loudness.level(x)
    assert gain <= 12.0 and loudness.true_peak_db(y) <= -1.49
    calm = slice(SR * 6, SR * 11)
    assert 20 * np.log10(np.sqrt(np.mean(y[calm] ** 2)) / np.sqrt(np.mean(x[calm] ** 2))) == pytest.approx(gain, abs=0.05)


def test_silence_and_noise_are_not_blown_up():
    rng = np.random.default_rng(3)
    hiss = (rng.standard_normal((SR * 8, 2)) * 0.004).astype(np.float32)  # about -42 LUFS, no ups and downs
    louder = (rng.standard_normal((SR * 8, 2)) * 0.01).astype(np.float32)  # a loud fan is still only noise
    for x in (np.zeros((SR * 5, 2), np.float32), speechy(8, 0.001), hiss, louder):
        y, _before, gain = loudness.level(x)
        assert gain <= 0.0 and np.abs(y).max() <= np.abs(x).max() + 1e-6


def test_one_even_sound_in_silence_is_no_noise():
    x = np.zeros((SR * 8, 2), np.float32)
    x[SR * 3: SR * 5] = (np.random.default_rng(5).standard_normal((SR * 2, 2)) * 0.03).astype(np.float32)
    assert loudness.level(x)[2] > 3.0


def test_true_peaks_are_read_between_the_samples():
    t = np.arange(SR) / SR
    x = np.sin(2 * np.pi * (SR / 4) * t + np.pi / 4)[:, None].astype(np.float32)  # every sample lies at 0.707
    assert np.abs(x).max() < 0.72 and loudness.true_peak_db(x[1000:-1000]) == pytest.approx(0.0, abs=0.2)
    y, _b, _g = loudness.level(np.repeat(x, 2, axis=1))
    assert loudness.true_peak_db(y) <= -1.49


def test_the_limiter_works_across_the_seam_of_a_loop():
    x = speechy(6, 0.1)
    x[-30:] = 0.95  # loud right before the seam
    y, _b, _g = loudness.level(x, wrap=True)
    z, _b, _g = loudness.level(x, wrap=False)
    head = slice(0, 100)
    assert np.sqrt(np.mean(y[head] ** 2)) < 0.9 * np.sqrt(np.mean(z[head] ** 2)) or not np.any(x[head])


def _source(pid: str, sound: np.ndarray, late: float = 0.0) -> Project:
    proj = Project(pid, config.workspace_dir() / pid)
    proj.dir.mkdir(parents=True, exist_ok=True)
    wav = proj.dir / "in.wav"
    audiomix.write_wav(wav, sound)
    secs = len(sound) / SR + late
    subprocess.run([shutil.which("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"color=c=gray:s=640x360:r=30:d={secs}", "-itsoffset", str(late), "-i", str(wav), "-c:v", "libx264", "-preset",
                    "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", str(proj.dir / "source.mkv")], check=True, capture_output=True)
    write_json_atomic(proj.dir / "meta.json", {"title": "T", "duration": secs, "width": 640, "height": 360, "fps": 30,
                                               "audio_codec": "pcm_s16le", "mode": "gaming", "source_file": "source.mkv"})
    write_json_atomic(proj.dir / "transcript.json", {"language": "en", "segments": [
        {"start": 0.5, "end": 4.0, "words": [{"start": 2.0, "end": 2.6, "word": " shit"}, {"start": 3.0, "end": 3.6, "word": " works"}]}]})
    return proj


def _click_at(y: np.ndarray, around: float) -> float:
    a = int((around - 0.3) * SR)
    return (a + int(np.abs(y[a: a + int(0.6 * SR)]).max(axis=1).argmax())) / SR


@pytest.mark.requires_ffmpeg
@pytest.mark.parametrize("late", [0.0, 0.4])
def test_the_sound_stays_on_time(tmp_path, late):
    """Clicks at known times, also in a recording whose sound begins later than its picture."""
    x = np.zeros((SR * 9, 2), np.float32)
    for t in (1.5, 3.0, 6.0):
        x[int(t * SR): int(t * SR) + 24] = 0.8
    p = _source(f"loud-sync-{late}", x, late)
    for start in (0.0, 1.0):
        audiomix.plain(p.source_path, start, 7.0, tmp_path / "p.wav")
        audiomix.build(p.source_path, EditPlan(start, start + 7.0, 30.0, [(start, start + 7.0)]), tmp_path / "b.wav")
        for f in ("p.wav", "b.wav"):
            y = decode(tmp_path / f, sr=SR, channels=2)
            assert len(y) == 7 * SR
            for t in (1.5, 3.0, 6.0):
                assert _click_at(y, t + late - start) == pytest.approx(t + late - start, abs=0.002), (f, start, t)


@pytest.mark.requires_ffmpeg
def test_every_way_to_render_ends_at_the_same_loudness(tmp_path):
    from sharkyclips.clips import ClipOptions, OutputSpec, render_clip

    p = _source("loud-render", speechy(8, 0.06))
    cand = {"id": "c01", "rank": 1, "start": 0.0, "end": 7.0, "duration": 7.0, "peak": 3.0, "reasons": []}
    for name, opts in (("plain", {"profanity": "off"}), ("flash", {"profanity": "off", "hook_flash": True}),
                       ("edited", {"profanity": "off", "zoom": "strong"}), ("bleep", {"profanity": "bleep"})):
        res = render_clip(p, cand, ClipOptions.from_dict({"layout": "fit", "hook": False, **opts}), None, tmp_path / f"{name}.mp4",
                          spec=OutputSpec())
        y = decode(tmp_path / f"{name}.mp4", sr=SR, channels=2)
        assert loudness.integrated_lufs(y) == pytest.approx(-14.0, abs=1.0), name
        assert loudness.true_peak_db(y) <= audiomix.PEAK_DB, name
        assert res.info["lufs"] == pytest.approx(loudness.integrated_lufs(y), abs=0.4), name


def test_bleeps_keep_their_place_under_the_voice():
    """A bleep of a quiet clip: 3 dB under the voice before and after the levelling."""
    x = speechy(10, 0.01)
    y = audiomix.apply_bleeps(x.copy(), [(4.0, 4.6)], "bleep")
    z, _b, gain = loudness.level(y)
    tone = slice(int(4.1 * SR), int(4.5 * SR))
    want = audiomix.clip_voice_rms(x) * 0.71
    assert np.sqrt(np.mean(y[tone] ** 2)) == pytest.approx(want, rel=0.03)
    assert np.sqrt(np.mean(z[tone] ** 2)) == pytest.approx(want * 10 ** (gain / 20), rel=0.03)


@pytest.mark.requires_ffmpeg
def test_a_video_without_sound_still_renders(tmp_path):
    from sharkyclips.clips import ClipOptions, OutputSpec, render_clip

    p = _source("loud-none", np.zeros((SR * 4, 2), np.float32))
    src = Path(p.dir / "source.mkv")
    subprocess.run([shutil.which("ffmpeg"), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src), "-an", "-c", "copy",
                    str(tmp_path / "s.mkv")], check=True, capture_output=True)
    src.write_bytes((tmp_path / "s.mkv").read_bytes())
    write_json_atomic(p.dir / "meta.json", {**p.load_meta(), "audio_codec": None})
    cand = {"id": "c01", "rank": 1, "start": 0.0, "end": 3.0, "duration": 3.0, "peak": 1.0, "reasons": []}
    res = render_clip(p, cand, ClipOptions.from_dict({"profanity": "off", "layout": "fit"}), None, tmp_path / "o.mp4", spec=OutputSpec())
    assert res.size_bytes > 0


def hard(k: int, seconds: float = 12.0) -> np.ndarray:
    """1.2.133: shots, pulse-train voices and clipped beeps: sound an encoder swells by up to 3 dB."""
    r = np.random.default_rng(k)
    n = int(seconds * SR)
    x = np.zeros(n)
    for _ in range(36):
        a, m = r.integers(0, n - SR // 2), int(SR * r.uniform(0.05, 0.3))
        x[a: a + m] += r.standard_normal(m) * np.exp(-np.arange(m) / (m / 5)) * r.uniform(0.2, 1)
    for _ in range(8):
        a, m, f = r.integers(0, n - SR * 2), int(SR * r.uniform(0.4, 1.6)), r.uniform(90, 320)
        x[a: a + m] += np.sign(np.sin(2 * np.pi * f * np.arange(m) / SR) - 0.6) * 0.3 * np.hanning(m)
    for _ in range(5):
        a, m = r.integers(0, n - SR), int(SR * r.uniform(0.1, 0.6))
        x[a: a + m] += np.clip(np.sin(2 * np.pi * r.uniform(800, 9000) * np.arange(m) / SR) * 2, -1, 1) * 0.4
    return np.repeat((np.clip(x * r.uniform(0.5, 3), -1, 1) * 0.9)[:, None], 2, 1).astype(np.float32)


HARD = (23, 27, 39)  # (39: the AAC encoder makes a -2 dB peak +7 dB)


@pytest.mark.requires_ffmpeg
@pytest.mark.parametrize("k", HARD)
def test_the_peaks_hold_in_the_finished_file_too(tmp_path, k):
    """The encoder moves the peaks: what counts is the file people hear, not the mix handed to the encoder."""
    from sharkyclips import export
    from sharkyclips.clips import ClipOptions, OutputSpec, render_clip

    p = _source(f"loud-hard-{k}", hard(k))
    cand = {"id": "c01", "rank": 1, "start": 0.0, "end": 11.0, "duration": 11.0, "peak": 3.0, "reasons": []}
    made = {}
    for name, opts, spec in (("plain", {}, OutputSpec()), ("edited", {"zoom": "strong"}, OutputSpec()),
                             ("webm", {}, OutputSpec(codec="vp9", audio="opus", container="webm", audio_k=128, width=360, height=640))):
        made[name] = tmp_path / f"{name}.{'webm' if name == 'webm' else 'mp4'}"
        res = render_clip(p, cand, ClipOptions.from_dict({"layout": "fit", "hook": False, "profanity": "off", **opts}), None,
                          made[name], spec=spec)
        assert res.info["lufs"] == pytest.approx(-14.0, abs=0.4), name
    for fmt in ("m4a", "mp3"):
        made[fmt] = tmp_path / f"a.{fmt}"
        export._render_audio(p, cand, export.FORMATS[fmt], made[fmt], None)
    peaks = {n: round(loudness.true_peak_db(decode(f, sr=SR, channels=2)), 2) for n, f in made.items()}
    lufs = {n: round(loudness.integrated_lufs(decode(f, sr=SR, channels=2)), 2) for n, f in made.items()}
    assert max(peaks.values()) <= audiomix.PEAK_DB, peaks
    assert all(abs(x + 14.0) <= 0.8 for x in lufs.values()), lufs
