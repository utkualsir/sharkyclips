"""Where a cut piece really is in the original video: every picture is looked up by its content, the sound by correlation."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np

from sharkyclips.errors import require_tool

RATE = 16000


def pictures(path: Path) -> list[tuple[float, str]]:
    """(time from the file's 0:00, fingerprint) of every decoded picture."""
    r = subprocess.run([require_tool("ffmpeg"), "-v", "error", "-copyts", "-start_at_zero", "-i", str(path), "-map", "0:v:0",
                        "-fps_mode", "passthrough", "-enc_time_base", "1:90000", "-f", "framemd5", "-"], capture_output=True, text=True, check=True)
    out = []
    for line in r.stdout.splitlines():
        if line and not line.startswith("#"):
            f = [x.strip() for x in line.split(",")]
            out.append((int(f[2]) / 90000.0, f[5]))
    return out


def sound(path: Path) -> np.ndarray:
    """The sound from the file's 0:00 on (a late start is silence in front)."""
    r = subprocess.run([require_tool("ffmpeg"), "-v", "error", "-i", str(path), "-map", "0:a:0", "-af", "aresample=async=1:min_hard_comp=0.01:first_pts=0",
                        "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32)


def offsets(orig: Path, piece: Path, start: float, before_end: int = 0) -> dict:
    """{"video": [first, last], "audio": [near the beginning, near the end]}: where the piece's 0:00 is in the original, each
    measured on its own. `start` = roughly where to look. `before_end` = look that many pictures before the last one."""
    at: dict[str, list[float]] = {}
    for t, h in pictures(orig):
        at.setdefault(h, []).append(t)
    seen = [(t, at[h]) for t, h in pictures(piece) if h in at]
    assert seen, "no picture of the piece is in the original"
    video = [min(ts, key=lambda x: abs(x - t - start)) - t for t, ts in (seen[0], seen[-1 - before_end])]
    a, b = sound(orig), sound(piece)
    n, audio = RATE, []
    for frm in (int(0.3 * RATE), len(b) - n - int(0.3 * RATE)):
        x = b[frm:frm + n]
        lo = max(0, int(start * RATE) + frm - RATE)
        y = a[lo:lo + n + 2 * RATE]
        c = np.correlate(y, x, "valid")
        audio.append((lo + int(np.argmax(c)) - frm) / RATE)
    return {"video": video, "audio": audio, "frames": len(seen), "all": len(pictures(piece)), "seconds": len(b) / RATE}


def recording(dest: Path, seconds: int = 100, fps: int = 30, gop: int = 90, extra: tuple = (), noise: int = 7) -> Path:
    """A made-up recording: every picture differs, the sound is noise (so both have only one right place)."""
    subprocess.run([require_tool("ffmpeg"), "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=size=160x90:rate={fps}",
                    "-f", "lavfi", "-i", f"anoisesrc=r=48000:a=0.4:seed={noise}", "-t", str(seconds), "-c:v", "libx264", "-preset", "veryfast",
                    "-bf", "3", "-g", str(gop), "-keyint_min", str(gop), "-sc_threshold", "0", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    "-b:a", "96k", *extra, str(dest)], check=True)
    return dest
