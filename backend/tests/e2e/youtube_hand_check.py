"""1.2.136 sharing to YouTube without a connected account, in a real browser: frontend/scripts/youtube-hand-check.mjs on a real server.
The website's status file is a small server here ("full"). Nothing leaves this computer and nothing is uploaded.

    python backend/tests/e2e/youtube_hand_check.py [--port 8207] [--shots folder]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

os.environ.setdefault("SHARKYCLIPS_VOD_COOKIES", "none")  # never this computer's browser cookies (CLAUDE.md rule 7)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import golden_path as G  # noqa: E402

PID = "layout-check-stream-0001"


class Status(BaseHTTPRequestHandler):
    asked: list[dict] = []

    def do_GET(self):  # noqa: N802
        self.asked.append(dict(self.headers))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"youtube_connect": "full"}')

    def log_message(self, *a):
        pass


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8207)
    ap.add_argument("--shots", default=None)
    args = ap.parse_args()
    sys.path.insert(0, str(G.REPO / "scripts"))
    import game_guard  # CLAUDE.md rule 5: never while a game runs

    if game_guard.check("the YouTube by-hand check (short renders)") != 0:
        return 3
    from safe_delete import safe_rmtree

    root = Path(tempfile.mkdtemp(prefix="sharkyclips-ythand-"))
    fx, shots = root / "fx", Path(args.shots) if args.shots else root / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(G.REPO / "frontend/scripts/layout-fixture.py"), str(fx)],
                       capture_output=True, text=True, encoding="utf-8", timeout=300)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        return 2
    home = fx / "home"
    cfg = json.loads((home / "config.json").read_text(encoding="utf-8"))
    cfg.update(easy_swear_strict=False, performance_mode="turbo", ui_language="en", publish_targets=["youtube"])
    (home / "config.json").write_text(json.dumps(cfg), encoding="utf-8")
    hl = Path(cfg["workspace_dir"]) / PID / "highlights.json"
    data = json.loads(hl.read_text(encoding="utf-8"))
    for c in data["candidates"]:
        if c["id"] in ("c11", "c12"):
            c["start"] = min(c["start"], 50.0)
            c.update(end=c["start"] + 5.0, duration=5.0, peak=c["start"] + 2.0)
    hl.write_text(json.dumps(data), encoding="utf-8")
    client = root / "client.json"  # a made-up built-in Google app, so that "new" means what it means for real users
    client.write_text(json.dumps({"installed": {"client_id": "1-x.apps.googleusercontent.com", "client_secret": "s"}}), encoding="utf-8")
    site = HTTPServer(("127.0.0.1", 0), Status)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    env = {**G.env_for(home, "http://127.0.0.1:9"), "SHARKYCLIPS_LIVE_LOOP": "0", "SHARKYCLIPS_LOL_EVENTS": "0",
           "SHARKYCLIPS_LOL_DEFAULT_PORT": "0", "SHARKYCLIPS_NO_BLEEP_CHECK": "1", "SHARKYCLIPS_NO_CPU_CHECK": "1",
           "SHARKYCLIPS_SHARED_CLIENT": str(client), "SHARKYCLIPS_NO_LAUGH_DOWNLOAD": "1", "APPDATA": str(root / "appdata"),
           "SHARKYCLIPS_STATUS_URL": f"http://127.0.0.1:{site.server_port}/status.json"}
    (root / "appdata").mkdir()
    proc, ok, server_log = None, False, root / "server.log"
    try:
        out = open(server_log, "w", encoding="utf-8")  # noqa: SIM115 - closed when the process ends
        proc = subprocess.Popen([sys.executable, str(G.BACKEND / "cli.py"), "serve", "--no-browser", "--port", str(args.port)],
                                env=env, cwd=str(G.BACKEND), stdout=out, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        app = f"http://127.0.0.1:{args.port}"
        G.wait_for("server up", lambda: G.get(app, "/api/app").get("version"), 120, 0.5)
        res = subprocess.run(["node", str(G.REPO / "frontend/scripts/youtube-hand-check.mjs"), app, str(shots)],
                             cwd=str(G.REPO / "frontend"), timeout=420)
        if res.returncode != 0:
            raise RuntimeError("youtube-hand-check.mjs failed (see above)")
        helped = [json.loads(x) for x in (home / "helped.jsonl").read_text(encoding="utf-8").splitlines()]
        assert helped and all(h["page"] == "https://www.youtube.com/upload" and h["file_there"] and h["text"] for h in helped), helped
        assert len(Status.asked) == 1, f"the status file was asked for {len(Status.asked)} times"
        ok = True
        G.log(f"YouTube by hand OK, pictures in {shots}")
    except Exception as exc:  # noqa: BLE001
        G.log(f"FAILED: {exc}")
    finally:
        if proc is not None:  # our own server, by its PID
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True) if os.name == "nt" else proc.kill()
            proc.wait(20)
            out.close()
        site.shutdown()
        site.server_close()
        if not ok:
            print(server_log.read_text(encoding="utf-8", errors="replace")[-6000:])
            print(f"kept for a look: {root}")
        elif not args.shots:
            time.sleep(0.5)
            safe_rmtree(root)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
