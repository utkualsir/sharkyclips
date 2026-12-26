"""Integrated loudness (ITU-R BS.1770-4 / EBU R128, the "LUFS" YouTube and TikTok use)
and a look-ahead peak limiter, for 48 kHz float audio shaped (samples, channels)."""

from __future__ import annotations

import numpy as np
from scipy.ndimage import maximum_filter1d, minimum_filter1d, uniform_filter1d
from scipy.signal import lfilter, resample_poly

SR = 48000
# K-weighting at 48 kHz: high shelf (head) + high-pass (RLB), coefficients from the standard.
_SHELF = ([1.53512485958697, -2.69169618940638, 1.19839281085285], [1.0, -1.69065929318241, 0.73248077421585])
_HIGHPASS = ([1.0, -2.0, 1.0], [1.0, -1.99004745483398, 0.99007225036621])


def integrated_lufs(x: np.ndarray, sr: int = SR) -> float:
    """Gated integrated loudness. Silence -> -70.0."""
    if x.ndim == 1:
        x = x[:, None]
    if len(x) < int(0.4 * sr):
        x = np.pad(x, ((0, int(0.4 * sr) - len(x)), (0, 0)))
    y = lfilter(*_SHELF, x, axis=0)
    y = lfilter(*_HIGHPASS, y, axis=0)
    block, step = int(0.4 * sr), int(0.1 * sr)
    sq = np.cumsum(np.concatenate([np.zeros((1, y.shape[1])), y ** 2]), axis=0)
    starts = np.arange(0, len(y) - block + 1, step)
    z = (sq[starts + block] - sq[starts]) / block  # mean square per block and channel
    power = z.sum(axis=1)
    loud = -0.691 + 10 * np.log10(power + 1e-12)
    keep = loud > -70.0
    if not keep.any():
        return -70.0
    rel = -0.691 + 10 * np.log10(power[keep].mean()) - 10.0
    keep &= loud > rel
    if not keep.any():
        return -70.0
    return float(-0.691 + 10 * np.log10(power[keep].mean()))


def limit(x: np.ndarray, ceiling_db: float = -1.0, sr: int = SR, lookahead_s: float = 0.005) -> np.ndarray:
    """Keep every sample under the ceiling with a smooth gain (no clipping distortion)."""
    ceiling = 10 ** (ceiling_db / 20)
    peak = np.abs(x).max(axis=1) if x.ndim == 2 else np.abs(x)
    if peak.max(initial=0.0) <= ceiling:
        return x
    need = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    win = max(1, int(lookahead_s * sr))
    # Each dip starts `win` samples early and ends `win` late, then gets smoothed: the
    # smoothed gain at a peak only averages values that are already low enough.
    gain = minimum_filter1d(need, size=2 * win + 1)
    gain = np.minimum(uniform_filter1d(gain, size=win), need)
    return x * (gain[:, None] if x.ndim == 2 else gain)


def normalize(x: np.ndarray, target_lufs: float = -14.0, ceiling_db: float = -1.0,
              sr: int = SR) -> tuple[np.ndarray, float]:
    """Gain to target loudness, then limit peaks (twice: limiting lowers loudness a bit).
    Returns (audio, measured loudness before)."""
    before = integrated_lufs(x, sr)
    if before <= -69.0:
        return x, before
    y, gain_db = x, target_lufs - before
    for _ in range(6):  # limiting lowers the loudness: add the difference again
        y = limit(x * 10 ** (gain_db / 20), ceiling_db, sr)
        cur = integrated_lufs(y, sr)
        if abs(cur - target_lufs) < 0.15:
            break
        gain_db += target_lufs - cur
    return y.astype(np.float32), before


OVERSAMPLE = 4  # BS.1770-4 annex 2: the true peak is read between the samples too
_CHUNK, _PAD = 10 * SR, 64

QUIET_LUFS = -50.0  # under this there is nothing to make louder (silence, a muted microphone)
NOISE_LUFS = -28.0  # quieter than this AND without any ups and downs = only noise (a fan, a hiss)
NOISE_RANGE_DB = 5.0


def true_peaks(x: np.ndarray) -> np.ndarray:
    """The loudest point of every sample and of the way to the next one, all channels (4 x oversampled)."""
    out = np.empty(len(x), np.float32)
    for a in range(0, len(x), _CHUNK):
        b = min(len(x), a + _CHUNK)
        lo, hi = max(0, a - _PAD), min(len(x), b + _PAD)
        up = np.abs(resample_poly(x[lo:hi].astype(np.float32), OVERSAMPLE, 1, axis=0)).max(axis=1)
        out[a:b] = up[(a - lo) * OVERSAMPLE: (b - lo) * OVERSAMPLE].reshape(-1, OVERSAMPLE).max(axis=1)
    return np.maximum(out, np.abs(x).max(axis=1)) if len(x) else out


def true_peak_db(x: np.ndarray) -> float:
    return float(20 * np.log10(max(1e-9, float(true_peaks(x).max(initial=0.0)))))


def only_noise(x: np.ndarray, lufs: float, sr: int = SR) -> bool:
    """A quiet, even sound without speech or events: a fan, a hiss. Making it louder only makes noise."""
    if lufs >= NOISE_LUFS:
        return False
    hop = int(0.1 * sr)
    k = len(x) // hop
    if k < 10:
        return False
    db = 10 * np.log10(np.mean(x[:k * hop].reshape(k, -1) ** 2, axis=1) + 1e-12)
    return float(np.percentile(db, 95) - np.percentile(db, 20)) < NOISE_RANGE_DB  # (one sound in silence has ups and downs)


def level(x: np.ndarray, target_lufs: float = -14.0, ceiling_db: float = -1.5, max_gain_db: float = 12.0,
          wrap: bool = False, sr: int = SR, swell: np.ndarray | None = None) -> tuple[np.ndarray, float, float]:
    """1.2.130: a clip's sound at `target_lufs`: ONE gain for the whole clip (voice, bleeps, music and slow motion keep
    their balance), never more than +max_gain_db, nothing at all for silence or bare noise, then the true peaks held
    under the ceiling. wrap: the clip loops, the limiter works across its seam.
    swell (1.2.133): how much louder the encoder makes the peaks there, per sample (`swells`): the limiter holds them
    lower by that much, only there, and the loudness is made up for as always.
    Returns (sound, loudness before, gain in dB)."""
    before = integrated_lufs(x, sr)
    top = 0.0 if before <= QUIET_LUFS or only_noise(x, before, sr) else max_gain_db
    gain_db = min(top, target_lufs - before)
    peaks = true_peaks(x) if swell is None else true_peaks(x) * swell
    loudest = float(peaks.max(initial=0.0))
    ceiling = 10 ** (ceiling_db / 20)
    if loudest * 10 ** (gain_db / 20) <= ceiling:  # nothing to limit: a plain gain is exact
        return (x * np.float32(10 ** (gain_db / 20))).astype(np.float32), before, gain_db
    win, mode = int(0.005 * sr), "wrap" if wrap else "nearest"

    def held(g_db: float, ceil: float) -> np.ndarray:
        g = 10 ** (g_db / 20)
        need = np.minimum(1.0, ceil / np.maximum(peaks * g, 1e-9))
        soft = uniform_filter1d(minimum_filter1d(need, size=2 * win + 1, mode=mode), size=win, mode=mode)
        return (x * (np.minimum(soft, need) * g)[:, None]).astype(np.float32)

    y = held(gain_db, ceiling)
    for _ in range(5):  # holding the peaks costs a little loudness: add it again, inside the same +max_gain_db
        miss = target_lufs - integrated_lufs(y, sr)
        more = min(top, gain_db + miss)
        if abs(miss) < 0.15 or abs(more - gain_db) < 0.05:
            break
        gain_db = more
        y = held(gain_db, ceiling)
    after = true_peaks(y) if swell is None else true_peaks(y) * swell
    over = float(after.max(initial=0.0)) / ceiling
    if over > 1.0:  # (a changing gain can move a peak between two samples by a hair)
        y = y / np.float32(over)
    return y, before, gain_db


SWELL_S = 0.045  # an encoder works in blocks: a peak it makes comes from the sound of the two blocks around it


def swells(encoded: np.ndarray, n: int, limit_db: float, sr: int = SR) -> np.ndarray | None:
    """How many times too loud the finished file is around each of the n samples (None = nowhere over limit_db)."""
    lim = 10 ** (limit_db / 20)
    peaks = true_peaks(encoded)[:n]
    if float(peaks.max(initial=0.0)) <= lim:
        return None
    over = np.ones(n, np.float32)
    over[:len(peaks)] = np.maximum(1.0, peaks / lim)
    return maximum_filter1d(over, size=2 * int(SWELL_S / 2 * sr) + 1)


class Meter:
    """integrated_lufs for sound that comes in blocks (1.2.109: a long video never sits in memory as a whole)."""

    def __init__(self, sr: int = SR):
        self.step = int(0.1 * sr)
        self.z1: np.ndarray | None = None
        self.z2: np.ndarray | None = None
        self.rest: np.ndarray | None = None
        self.sums: list[np.ndarray] = []  # energy of every 0.1 s, all channels added up

    def add(self, x: np.ndarray) -> None:
        if not len(x):
            return
        if self.z1 is None:
            self.z1 = self.z2 = np.zeros((2, x.shape[1]))
            self.rest = np.zeros(0)
        y, self.z1 = lfilter(*_SHELF, x, axis=0, zi=self.z1)
        y, self.z2 = lfilter(*_HIGHPASS, y, axis=0, zi=self.z2)
        e = np.concatenate([self.rest, (y ** 2).sum(axis=1)])
        n = len(e) // self.step
        self.sums.append(e[: n * self.step].reshape(n, self.step).sum(axis=1))
        self.rest = e[n * self.step:]

    def lufs(self) -> float:
        s = np.concatenate(self.sums) if self.sums else np.zeros(0)
        if len(s) < 4:
            return -70.0
        power = np.convolve(s, np.ones(4), mode="valid") / (4 * self.step)
        loud = -0.691 + 10 * np.log10(power + 1e-12)
        keep = loud > -70.0
        if not keep.any():
            return -70.0
        keep &= loud > -0.691 + 10 * np.log10(power[keep].mean()) - 10.0
        return float(-0.691 + 10 * np.log10(power[keep].mean())) if keep.any() else -70.0
