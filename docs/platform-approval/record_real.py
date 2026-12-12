"""Record a platform-approval video with the platform's OWN consent screen (real-consent.md is the guide).

    .venv/Scripts/python docs/platform-approval/record_real.py check  google|tiktok|instagram
    .venv/Scripts/python docs/platform-approval/record_real.py login  google|tiktok|instagram
    .venv/Scripts/python docs/platform-approval/record_real.py record google|tiktok|instagram [--dry-run]
    .venv/Scripts/python docs/platform-approval/record_real.py go       (the consent page is on the screen: film it)
    .venv/Scripts/python docs/platform-approval/record_real.py clean    (removes the browser profiles it made)

The same storyboard as record_demos.py (the app's scenes are driven by it), but with the real platform:

* The consent page opens in a plain browser window (Chrome, else Edge) on its own empty profile: nothing
  automates that window and the owner's own browser is never touched. The OWNER signs in and presses Authorize /
  Allow. This script never types, reads or asks for a password.
* Only that one window is filmed, and only after "go": signing in is never on the video. Other windows can't get
  into the picture, even when they cover it (Windows.Graphics.Capture of that window; needs FFmpeg 8 or newer).
* SharkyClips runs on a throwaway settings folder with the sample stream. At the end, also after an error, the
  test sign-in is disconnected (revoked) and the folder with its token is deleted.

WHAT GETS POSTED on the test account: Google = one private, scheduled video that is cancelled (deleted) again in
the video; TikTok = one "Only me" post; Instagram = one PUBLIC Reel (Meta has no private one; delete it by hand).

--dry-run = the whole thing against record_demos.py's local stand-in servers (nothing real is contacted); the
stand-in page presses its own button. Videos: docs/platform-approval/videos/real/, dry runs: --out.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import record_demos as D  # noqa: E402 - also puts the backend, its tests and scripts on the path

PLATFORM = {"google": "youtube", "tiktok": "tiktok", "instagram": "reels"}
LOGIN = {"google": "https://accounts.google.com/", "tiktok": "https://www.tiktok.com/login",
         "instagram": "https://www.instagram.com/accounts/login/"}
CAPTION = {"google": "Google's own consent screen. The address bar shows the OAuth client ID of SharkyClips.",
           "tiktok": "TikTok's own consent screen: user.info.basic, video.upload, video.publish.",
           "instagram": "Instagram's own consent screen: the permissions SharkyClips asks for."}
BASE = Path(tempfile.gettempdir()) / "sharkyclips-consent"
GO = BASE / "go"
SETTINGS = Path(os.environ.get("SHARKYCLIPS_HOME") or Path.home() / ".sharkyclips")


def profile(name: str) -> Path:
    return BASE / f"profile-{name}"


def browser() -> str | None:
    roots = [os.environ.get(k) for k in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA")]
    for rel in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
        for r in roots:
            if r and (Path(r) / rel).is_file():
                return str(Path(r) / rel)
    return None


def keys_file(name: str) -> Path:
    return SETTINGS / ("google_client.json" if name == "google" else "official_apps.json")


def problems(name: str) -> list[str]:
    """What is still missing before a real recording (never prints a key)."""
    out = []
    if os.name != "nt":
        out.append("Filming the window works on Windows only.")
    if not browser():
        out.append("No Chrome or Edge found.")
    r = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True, creationflags=D.FLAGS)
    if "gfxcapture" not in r.stdout:
        out.append("This FFmpeg can't film a single window (needs version 8 or newer, with gfxcapture).")
    f = keys_file(name)
    try:
        data = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return [*out, f"{f} is missing: the platform's app has to be made first (real-consent.md, step 1)."]
    need = {"google": ("installed", "client_id"), "tiktok": ("tiktok", "client_key"), "instagram": ("reels", "app_id")}[name]
    if not (data.get(need[0]) or {}).get(need[1]):
        out.append(f"{f} has no {need[0]}.{need[1]} yet (real-consent.md, step 1).")
    return out


# ------------------------------------------------------------------ the plain browser window


def windows_of(prof: Path) -> list[int]:
    """The visible top-level windows of the browser running on OUR profile folder (and no other browser)."""
    import psutil

    pids = set()
    for p in psutil.process_iter(["name", "cmdline"]):
        if (p.info["name"] or "").lower() in ("chrome.exe", "msedge.exe") and \
                any(str(prof).lower() in a.lower() for a in p.info["cmdline"] or []):
            pids.add(p.pid)
    user32 = ctypes.windll.user32
    found: list[int] = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def each(hwnd, _):
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(ctypes.c_void_p(hwnd)) and \
                user32.GetWindowTextLengthW(ctypes.c_void_p(hwnd)) > 0:
            found.append(int(hwnd))
        return True

    user32.EnumWindows(each, None)
    return found


def open_window(name: str, url: str) -> None:
    from sharkyclips import procs

    prof = profile(name)
    prof.mkdir(parents=True, exist_ok=True)
    procs.launch_app([browser(), f"--user-data-dir={prof}", "--no-first-run", "--no-default-browser-check",
                      "--lang=en-US", "--window-size=1600,940", "--window-position=60,40", "--new-window", url])


def close_windows(name: str) -> None:
    """Ask our own browser windows to close, the same as pressing their X."""
    for hwnd in windows_of(profile(name)):
        ctypes.windll.user32.PostMessageW(ctypes.c_void_p(hwnd), 0x0010, 0, 0)  # WM_CLOSE
    end = time.time() + 15
    while windows_of(profile(name)) and time.time() < end:
        time.sleep(0.5)


class Film:
    """One window -> MP4, 1920x1080, with the caption bar of the other scenes."""

    def __init__(self, hwnd: int, dst: Path, caption: str):
        txt = dst.with_suffix(".txt")
        txt.write_text(caption, encoding="utf-8")
        font = (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/segoeuib.ttf").as_posix().replace(":", r"\:")
        graph = (f"gfxcapture=hwnd={hwnd}:max_framerate=30:resize_mode=scale_aspect,hwdownload,format=bgra,"
                 "scale=1920:1080:force_original_aspect_ratio=decrease:flags=lanczos,"
                 "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x0b1020,fps=30,"
                 f"drawtext=fontfile='{font}':textfile='{txt.name}':fontsize=28:fontcolor=white:box=1:"
                 "boxcolor=0x0a0e18@0.9:boxborderw=18:x=(w-tw)/2:y=h-th-40,format=yuv420p[v]")
        self.dst = dst
        self.log = open(dst.with_suffix(".log"), "w", encoding="utf-8")  # noqa: SIM115 - closed in stop()
        self.proc = subprocess.Popen(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "warning", "-filter_complex", graph, "-map", "[v]",
             "-t", "300", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", dst.name],
            cwd=str(dst.parent), stdin=subprocess.PIPE, stdout=self.log, stderr=self.log, creationflags=D.FLAGS)

    def stop(self) -> None:
        if self.proc.poll() is None:
            try:
                self.proc.stdin.write(b"q")
                self.proc.stdin.flush()
                self.proc.wait(timeout=20)
            except (OSError, subprocess.TimeoutExpired):
                self.proc.kill()
        self.log.close()
        if not self.dst.is_file() or self.dst.stat().st_size < 10_000:
            raise RuntimeError("the consent window could not be filmed: "
                               + self.dst.with_suffix(".log").read_text(encoding="utf-8", errors="replace")[-300:])


class Consent:
    """What record_demos.main needs for the real page: opens it, films it after "go", waits for the sign-in."""

    def __init__(self, name: str, dry: bool, wait_s: float):
        self.name, self.dry, self.wait_s = name, dry, wait_s
        self.keys = None if dry else keys_file(name)
        self.clips: dict[str, Path] = {}

    def connected(self, app: str) -> bool:
        return bool(D.get(app, "/api/accounts/simple").get(PLATFORM[self.name], {}).get("connected"))

    def film(self, app: str, url: str, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        GO.unlink(missing_ok=True)
        before = set(windows_of(profile(self.name)))
        open_window(self.name, url)
        hwnd = D.wait("the consent window", lambda: next(
            (h for h in windows_of(profile(self.name)) if h not in before), None), 40, 0.5)
        if self.dry:
            time.sleep(2)
        else:
            D.log("WAITING FOR THE OWNER: sign in if asked (not filmed). When the consent page shows, don't press "
                  "Allow yet: run  record_real.py go")
            D.wait("\"go\" (the consent page is ready)", GO.exists, self.wait_s, 0.5)
            GO.unlink(missing_ok=True)
        if self.connected(app):
            raise RuntimeError("already connected before the filming started; start again and wait for \"go\"")
        film = Film(hwnd, folder / "consent.mp4", CAPTION[self.name])
        try:
            if not self.dry:
                D.log("FILMING: read the page for a few seconds, then press Authorize / Allow")
            D.wait("the account connected", lambda: self.connected(app), 280, 0.5)
            time.sleep(3.5)  # the platform's "you can close this tab" page
        finally:
            film.stop()
            close_windows(self.name)
        self.clips["consent"] = film.dst

    def sign_out(self, srv) -> None:
        """Whatever happened: the test sign-in doesn't outlive the recording."""
        try:
            if srv.proc is None or srv.proc.poll() is not None:
                srv.proc = None
                srv.start()
            if not self.connected(srv.app):
                return
            p = PLATFORM[self.name]
            tok = D.token_of(srv.app)
            if p == "youtube":
                D.get(srv.app, "/api/youtube/disconnect", tok, {})
            else:
                D.get(srv.app, f"/api/accounts/{p}", tok, method="DELETE")
            D.log("the test sign-in was disconnected")
        except Exception as exc:  # noqa: BLE001 - say it, then go on cleaning up
            D.log(f"COULD NOT DISCONNECT ({type(exc).__name__}): remove SharkyClips in the account's own settings")


def main() -> int:
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=("check", "login", "record", "go", "clean"))
    ap.add_argument("platform", nargs="?", choices=tuple(PLATFORM))
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--out", default=str(D.HERE / "videos" / "real"))
    ap.add_argument("--wait", type=float, default=540.0, help="seconds to wait for \"go\" (sign-in links last 10 minutes)")
    a = ap.parse_args()
    if a.step == "go":
        BASE.mkdir(parents=True, exist_ok=True)
        GO.write_text("go", encoding="utf-8")
        return 0
    if a.step == "clean":
        from safe_delete import safe_rmtree

        for name in PLATFORM:
            close_windows(name)
        if BASE.is_dir():
            safe_rmtree(BASE)
        return 0
    if not a.platform:
        ap.error("which platform?")
    bad = [] if a.dry_run else problems(a.platform)
    for b in bad:
        print("MISSING: " + b)
    if a.step == "check" or bad:
        if not bad:
            print(f"Ready to record {a.platform}.")
        return 1 if bad else 0
    if a.step == "login":
        open_window(a.platform, LOGIN[a.platform])
        print("A browser window is open: the owner signs in to the TEST account there, then closes the window.")
        return 0
    out = Path(a.out)
    if a.dry_run and out == D.HERE / "videos" / "real":
        ap.error("--dry-run needs its own --out folder")
    return D.main(["--only", a.platform, "--out", str(out), "--timeout", "1700"],
                  consent=Consent(a.platform, a.dry_run, a.wait))


if __name__ == "__main__":
    sys.exit(main())
